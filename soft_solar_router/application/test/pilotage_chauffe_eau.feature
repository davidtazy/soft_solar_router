# language: fr
@heating.rules
Fonctionnalité: Piloter le chauffe-eau

  Règle: Pendant la chauffe de jour, le chauffe-eau s'arrête quand l'import est trop fort

    @CHAUFFE-1 @heating.state_machine
    Scénario: L'import dépasse le maximum
      Étant donné un chauffe-eau allumé pendant la chauffe de jour
      Et un import maximal de [too_much_import_watts = 1000 W] pendant [too_much_import_duration = 1 min]
      Quand l'import est de 1001 W pendant 1 minute
      Alors le chauffe-eau s'arrête

  Règle: Après un arrêt, il repart quand l'import est faible et que le soleil suffit

    @CHAUFFE-2 @heating.state_machine
    Scénario: Le soleil revient
      Étant donné un chauffe-eau arrêté pendant la chauffe de jour à cause d'un import trop fort
      Et une reprise sous [no_import_watts = 300 W] d'import pendant [no_import_duration = 1 min]
      Et une production au-dessus de [is_enough_sun_minimal_watts = 1000 W] pendant [is_enough_sun_duration = 1 min]
      Quand l'import est de 299 W et que les panneaux produisent 1001 W pendant 1 minute
      Alors le chauffe-eau se remet à chauffer

  Règle: Un chauffe-eau allumé alors que la maison ne consomme presque rien est plein

    @CHAUFFE-3
    Scénario: La maison consomme moins que les trois quarts de la puissance du chauffe-eau
      Étant donné un chauffe-eau de [water_heater_consumption_watts = 2000 W], allumé depuis plus d'une minute
      Et une détection au bout de [no_production_when_switch_on = 1 min]
      Quand toute la maison consomme 1499 W pendant 1 minute
      Alors le chauffe-eau est considéré comme plein

  Règle: La chauffe de nuit a lieu si demain est un jour nuageux

    @CHAUFFE-4 @heating.state_machine
    Scénario: Une seule heure de soleil est prévue demain
      Étant donné une chauffe de nuit qui commence à [forced_hour_begin = 22 h] et dure [forced_hour_duration = 4 h]
      Et un besoin de [minimal_daily_solar_hours = 5 h] de soleil au-dessus de [minimal_solar_irradiance_wm2 = 600 W/m²]
      Et une seule heure prévue demain au-dessus de ce seuil
      Quand il est 22 h
      Alors le chauffe-eau chauffe
      Et il s'arrête à 2 h
