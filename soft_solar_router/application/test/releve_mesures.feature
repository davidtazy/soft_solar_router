# language: fr
@heating.orchestration @energy.power
Fonctionnalité: Relever les mesures de la maison

  Règle: Toutes les 5 secondes, le compteur solaire et la batterie sont enregistrés dans l'historique

    @MESURES-1
    Scénario: Le compteur solaire et la batterie répondent
      Étant donné un compteur solaire qui mesure 500 W d'import réseau et 1200 W de production
      Et une batterie à 60 % qui fournit 300 W
      Quand le routeur relève les mesures
      Alors l'historique reçoit l'import réseau, la production, le niveau et la puissance de la batterie
