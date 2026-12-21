import argparse
from datetime import datetime, time, timedelta
import sys
from time import sleep
import logging
from logging.handlers import RotatingFileHandler
import os
import urllib3

from dotenv import load_dotenv
from soft_solar_router.application.interfaces.grid import Grid
from soft_solar_router.application.interfaces.monitoring import MonitorData, Monitoring
from soft_solar_router.application.interfaces.notifications import Notifications
from soft_solar_router.application.interfaces.battery import Battery
from soft_solar_router.monitoring.fake import FakeMonitoring
from soft_solar_router.monitoring import influx
from soft_solar_router.application.utils import (
    merge_consumptions,
    extract_solar_prod,
    home_consumptions,
)

from soft_solar_router.application.state_machine import (
    SolarRouterStateMachine,
    LogObserver,
)
from soft_solar_router.application.immediate_heating import ImmediateHeating
from soft_solar_router.application.interfaces.settings import Settings
from soft_solar_router.application.events import (
    get_forced_period_end_hour,
    is_forced_period_window,
    is_cloudy_tomorrow,
    is_low_hour_period_window,
    is_sunny_now,
    is_no_importing,
    is_sunny_period_window,
    is_too_much_import,
    is_enough_sun,
    not_enought_consumption_when_switch_on,
)
from soft_solar_router.application.interfaces.switch import Switch
from soft_solar_router.application.interfaces.power import Power
from soft_solar_router.application.interfaces.weather import Weather

from soft_solar_router.weather.open_meteo import OpenMeteo
from soft_solar_router.power.envoy import Envoy

# from soft_solar_router.switch.sonoff import SonOff
from soft_solar_router.switch.fake import FakeSwitch
from soft_solar_router.switch.shelly1pro import Shelly1Pro

# from soft_solar_router.grid.edf import Edf
from soft_solar_router.grid.api_couleur_tempo import ApiCouleurTempo as Edf

from soft_solar_router.notifications.ntfy import Ntfy

from soft_solar_router.battery.victron_modbus_tcp import VictronModbusTcp

from soft_solar_router.persistence.file import FilePersistence


from fastapi import FastAPI
import uvicorn
from apscheduler.schedulers.background import BackgroundScheduler
from soft_solar_router.webview.router import create_router

load_dotenv()

logging.basicConfig(
    handlers=[
        RotatingFileHandler("soft_solar_router.log", maxBytes=10240000, backupCount=5)
    ],
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s  %(message)s",
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.getLogger("urllib3.connectionpool").setLevel(logging.INFO)
logging.getLogger("apscheduler.executors.default").setLevel(logging.WARNING)
logging.info("----- Start application -----")

app = FastAPI()


@app.get("/hello")
def hello():
    return {"message": "hello"}


@app.get("/status")
def status():
    if sm is None:
        return {"state": "unknown"}
    
    return {
        "state": sm.current_state.name,
        "expected_switch_state": sm.expected_switch_state,
    }


# Globals
settings = None
sm = None
weather = None
power = None
switch = None
monitoring = None
grid = None
ntf = None
battery = None
persistence = None
immediate_heating = None
webview_router = None


def update_power():
    now = datetime.now()
    try:
        if power is None or battery is None or monitoring is None:
            raise ValueError("power or battery interface not initialized")
        monitor_data = MonitorData(now)
        logging.debug("update power")
        try:
            sample = power.update(now)
            monitor_data.power_import = sample.imported_from_grid
            monitor_data.instant_solar_production = sample.instant_solar_production
            monitor_data.total_solar_production = sample.total_solar_production
        except Exception as e:
            # the battery is still recorded when the power meter fails
            logging.exception(e)

        sample = battery.update(now=now)
        monitor_data.instant_battery_soc = sample.soc_percent
        monitor_data.instant_battery_power = sample.instant_power

        monitoring.push(monitor_data)
    except Exception as e:
        logging.exception(e)


def update_sm():
    now = datetime.now()
    try:
        monitor_data = MonitorData(now)
        logging.debug("generate immediate events")
        if immediate_heating.is_active(now):
            sm.event_start_immediate()
        else:
            sm.event_stop_immediate()

        logging.debug("generate forced events")

        # forced_period_window is 22pm to 6am
        # now - 6hours ensure that edf.is_red_tomorrow target the expected day
        grid_now = now - timedelta(hours=6)
        if is_forced_period_window(now, settings) and (
            grid.is_red_tomorrow(grid_now) or is_cloudy_tomorrow(now, weather, settings) 
            or persistence.is_waterheater_on_manually_requested_today(now)
        ):
            sm.event_start_forced()
            ntf.on_start_forced(grid_now)

        else:
            sm.event_stop_forced()

        # set min_soc according to grid and weather
        if is_low_hour_period_window(now) and (grid.is_red_tomorrow(grid_now)):
            min_soc = 90 if is_cloudy_tomorrow(now, weather, settings) else 60
        else:
            min_soc = 5 if grid.is_red_today(now) else 20
        battery.ensure_min_soc(min_soc)

        logging.debug("generate sunny events")
        if not grid.is_red_today(now) and is_sunny_period_window(now, settings):
            sm.event_start_sunny()
            ntf.on_start_sunny(now)
        else:
            sm.event_stop_sunny()
            solar_heater_powered_on_duration = (
                monitoring.get_solar_heater_powered_on_duration()
            )
            ntf.on_stop_sunny(now, solar_heater_powered_on_duration)

        logging.debug("generate import event")

        imported = merge_consumptions(now, power, battery)

        if is_too_much_import(now, imported, settings):
            logging.debug("too_much_import events")
            sm.event_too_much_import()

        solar_prod = extract_solar_prod(now, power)
        if is_no_importing(now, imported, settings) and is_enough_sun(
            now, solar_prod, settings
        ):
            logging.debug("no_importing events and enough sun")
            sm.event_no_importing()

        home_loads_consumption = home_consumptions(now, battery=battery, power=power)
        if not_enought_consumption_when_switch_on(
            now, home_loads_consumption, switch.history(), settings
        ):
            if sm.current_state == sm.immediate_on:
                # the water is hot: the request is fulfilled
                immediate_heating.stop()
            sm.event_not_enought_consumption_when_switch_on()

        if sm.current_state == sm.full:
            ntf.on_full_water_heater(now)

        switch.set(now, sm.expected_switch_state)

        monitor_data.switch_state = sm.expected_switch_state
        monitor_data.soft_solar_router_state = sm.current_state.name

        monitoring.push(monitor_data)
    except Exception as e:
        logging.exception(e)


def init():
    global settings, sm, weather, power, switch, monitoring, grid, ntf, battery,webview_router,persistence,immediate_heating
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    dry_run = parser.parse_args().dry_run

    settings = Settings(
        minimal_solar_irradiance_wm2=330,
        forced_hour_begin=22,
        forced_hour_duration=4,
        minimal_daily_solar_hours=4,
        too_much_import_duration=time(minute=1),
        too_much_import_watts=1000,
        no_import_duration=time(minute=5),
        no_import_watts=300,
        solar_time_begin=time(hour=11, minute=30),
        solar_time_end=time(hour=16, minute=30),
        no_production_when_switch_on=timedelta(minutes=3),
        water_heater_consumption_watts=2000,
        is_enough_sun_duration=time(minute=1),
        is_enough_sun_minimal_watts=1100,
        immediate_max_duration=timedelta(hours=4),
    )

    # build
    now = datetime.now()
    sm = SolarRouterStateMachine()
    sm.add_observer(LogObserver())
    weather = OpenMeteo()
    power = Envoy(
        host="envoy",
        token=os.getenv("ENVOY_TOKEN"),
        max_duration=time(minute=15),
    )

    ntf = Ntfy()

    influx_token = os.environ.get("INFLUXDB_TOKEN")
    influx_url = os.environ.get("INFLUXDB_URL")
    influx_org = os.environ.get("INFLUXDB_ORG")

    switch_history_duration = settings.no_production_when_switch_on + timedelta(
        minutes=1
    )

    battery = VictronModbusTcp(
        host="192.168.1.41",
        max_duration=time(minute=15),
    )

    persistence = FilePersistence(
        file_path="soft_solar_router_db.json",
        night_end_hour=get_forced_period_end_hour(settings),
    )

    immediate_heating = ImmediateHeating(settings.immediate_max_duration)

    if dry_run:
        switch = FakeSwitch(history_duration=switch_history_duration)
        monitoring = FakeMonitoring()
    else:
        api_key = os.getenv("SONOFF_API_KEY")
        if not api_key:
            raise ValueError("SONOFF_API_KEY not defined")
        # switch = SonOff(
        #    history_duration=switch_history_duration,
        #    ip_address="192.168.1.27",
        #    api_key=api_key,
        #    device_id="1000bb555e",
        # )

        switch = Shelly1Pro(
            history_duration=switch_history_duration,
            ip_address="192.168.1.37",
            device_id="0",
        )

    

        # disable switch command
        # switch = FakeSwitch(history_duration=switch_history_duration)

        if not influx_token:
            raise ValueError("env values influx_token not set")
        if not influx_url:
            raise ValueError("env values influx_url not set")
        if not influx_org:
            raise ValueError("env values influx_org not set")
        monitoring = influx.Influx(influx_url, influx_org, influx_token)
        grid = Edf()
    
    webview_router = create_router(
        weather, settings, monitoring, persistence, immediate_heating
    )
    app.include_router(webview_router)


if __name__ == "__main__":
    try:
        init()
         # run event loop
        scheduler = BackgroundScheduler()
        scheduler.add_job(update_power, "interval", seconds=5)
        scheduler.add_job(update_sm, "interval", minutes=1)
        scheduler.start()

        uvicorn.run(app, host="0.0.0.0", port=8000)
    except Exception as e:
        logging.exception(e)
        Ntfy().on_fatal_error(datetime.now(),str(e))
        sys.exit(1)
