# language: fr
@tracking.webview @tracking.manual_request
Fonctionnalité: Forcer le chauffe-eau depuis la page web

  Règle: Une demande manuelle déclenche la chauffe de nuit, même si demain est ensoleillé

    @DEMANDE-1 @heating.orchestration @heating.rules @heating.state_machine
    Scénario: Je force le chauffe-eau dans l'après-midi
      Étant donné une chauffe de nuit qui commence à [forced_hour_begin = 22 h] et dure [forced_hour_duration = 4 h]
      Et que demain n'est ni un jour rouge ni un jour nuageux
      Quand j'active « Forcer l'allumage du chauffe eau ce soir » à 15 h
      Alors la page montre que la demande est active
      Et le chauffe-eau reste éteint jusqu'à 22 h
      Et il chauffe de 22 h à 2 h

    @DEMANDE-2 @heating.orchestration @heating.rules @heating.state_machine
    Scénario: J'annule pendant la chauffe de nuit
      Étant donné un chauffe-eau qui chauffe à 22 h à cause de ma demande manuelle
      Quand je désactive la demande à 23 h
      Alors la page montre que la demande est inactive
      Et le chauffe-eau s'arrête

  Règle: Une demande manuelle ne vaut que pour une nuit

    @DEMANDE-3 @heating.orchestration @heating.rules @heating.state_machine
    Scénario: Le soir suivant
      Étant donné une demande manuelle qui a fait chauffer l'eau la nuit dernière
      Et que demain n'est ni un jour rouge ni un jour nuageux
      Quand il est 22 h le soir suivant
      Alors le chauffe-eau reste éteint

  Règle: Une demande manuelle survit à un redémarrage

    @DEMANDE-4 @heating.orchestration @heating.rules @heating.state_machine
    Scénario: Le routeur redémarre avant la nuit
      Étant donné une demande manuelle faite à 15 h
      Quand le routeur redémarre avant 22 h
      Alors le chauffe-eau chauffe à 22 h

  Règle: Une demande faite après la fin de la chauffe de nuit compte pour le soir qui vient

    @DEMANDE-5 @heating.orchestration @heating.rules @heating.state_machine
    Scénario: Je force le chauffe-eau à 4 h du matin
      Étant donné une chauffe de nuit qui commence à [forced_hour_begin = 22 h] et dure [forced_hour_duration = 4 h]
      Et que demain n'est ni un jour rouge ni un jour nuageux
      Quand j'active « Forcer l'allumage du chauffe eau ce soir » à 4 h
      Alors la page montre que la demande est active toute la journée
      Et le chauffe-eau chauffe à 22 h le soir même

  Règle: La page reste utilisable quand l'historique ne contient aucun « Plein » récent

    @DEMANDE-6 @tracking.history
    Scénario: Le chauffe-eau n'a pas été plein depuis 5 jours
      Étant donné un chauffe-eau qui n'a pas été plein depuis plus de 5 jours
      Quand j'ouvre la page web
      Alors la page indique « Dernier Full : il y a plus de 5 jours »
      Et je peux activer la demande manuelle
