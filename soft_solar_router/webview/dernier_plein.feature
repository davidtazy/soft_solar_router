# language: fr
@tracking.webview @tracking.history
Fonctionnalité: Savoir quand le chauffe-eau a été plein

  Règle: La page indique le dernier plein, de jour comme de nuit

    @PLEIN-1
    Scénario: Plein pendant la chauffe de jour
      Étant donné un chauffe-eau qui a cessé d'être plein il y a 3 heures, à la fin de la chauffe de jour
      Quand j'ouvre la page web
      Alors la page indique « Dernier Full : il y a 3 heures »

    @PLEIN-2
    Scénario: Plein pendant la chauffe de nuit
      Étant donné un chauffe-eau qui a cessé d'être plein il y a 8 heures, à la fin de la chauffe de nuit
      Et qui n'a pas été plein de jour depuis plus de 5 jours
      Quand j'ouvre la page web
      Alors la page indique « Dernier Full : il y a 8 heures »
