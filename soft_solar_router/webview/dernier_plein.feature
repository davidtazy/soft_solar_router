# language: fr
Fonctionnalité: Savoir quand le chauffe-eau a été plein

  Règle: La page indique le dernier plein

    @PLEIN-1
    Scénario: Plein pendant la chauffe de jour
      Étant donné un chauffe-eau devenu plein il y a 3 heures, pendant la chauffe de jour
      Quand j'ouvre la page web
      Alors la page indique « Dernier Full : il y a 3 heures »
