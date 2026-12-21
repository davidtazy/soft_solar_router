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

  Règle: Une panne du compteur solaire n'empêche pas d'enregistrer la batterie

    @MESURES-2
    Scénario: Le jeton du compteur solaire a expiré
      Étant donné un compteur solaire qui refuse l'accès
      Et une batterie à 60 % qui fournit 300 W
      Quand le routeur relève les mesures
      Alors l'historique reçoit le niveau et la puissance de la batterie
      Et il ne reçoit aucune mesure du compteur solaire
      Et la panne du compteur solaire est notée dans le journal
