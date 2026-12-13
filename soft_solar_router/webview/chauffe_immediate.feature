# language: fr
@tracking.webview @heating.orchestration @heating.state_machine
Fonctionnalité: Chauffer l'eau tout de suite depuis la page web

  Règle: Une chauffe immédiate démarre à toute heure, sans attendre le soleil ni la nuit

    @IMMEDIATE-1
    Scénario: L'eau est froide le matin
      Étant donné un chauffe-eau éteint à 6 h 30
      Quand j'active « Chauffer l'eau maintenant »
      Alors le chauffe-eau s'allume en moins d'une minute
      Et la page montre que la chauffe immédiate est en cours

    @IMMEDIATE-2
    Scénario: Un jour rouge, avec un import trop fort pour la chauffe de jour
      Étant donné un jour rouge
      Et un import maximal de [too_much_import_watts = 1000 W] pour la chauffe de jour
      Et une chauffe immédiate en cours
      Quand l'import est de 3000 W pendant 10 minutes
      Alors le chauffe-eau continue de chauffer

  Règle: Une chauffe immédiate s'arrête d'elle-même, puis le pilotage habituel reprend

    @IMMEDIATE-3 @heating.rules @energy.balance
    Scénario: L'eau est chaude
      Étant donné une chauffe immédiate démarrée à 6 h 30
      Quand le chauffe-eau est plein à 8 h
      Alors le chauffe-eau s'arrête
      Et la page montre que la chauffe immédiate est terminée

    @IMMEDIATE-4
    Scénario: Le plein n'est jamais détecté
      Étant donné une chauffe immédiate démarrée à 6 h 30
      Et une durée maximale de [immediate_max_duration = 4 h]
      Quand il est 10 h 30 et que le chauffe-eau n'est toujours pas plein
      Alors le chauffe-eau s'arrête
      Et la page montre que la chauffe immédiate est terminée

  Règle: Je peux arrêter une chauffe immédiate

    @IMMEDIATE-5
    Scénario: Je change d'avis
      Étant donné une chauffe immédiate démarrée à 6 h 30
      Quand je la désactive à 7 h
      Alors le chauffe-eau s'arrête en moins d'une minute
      Et la page montre que la chauffe immédiate est arrêtée
