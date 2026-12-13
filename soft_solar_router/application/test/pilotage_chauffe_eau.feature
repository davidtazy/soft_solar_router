# language: fr
Fonctionnalité: Piloter le chauffe-eau

  Règle: En journée, le chauffe-eau s'arrête quand la maison importe trop

    @CHAUFFE-1
    Scénario: La maison importe plus de 1000 W pendant une minute
      Étant donné un chauffe-eau qui chauffe en journée
      Et un import maximal réglé à 1000 W pendant 1 minute
      Quand la maison importe 1001 W pendant 1 minute
      Alors le chauffe-eau s'arrête

  Règle: Après un arrêt, il repart quand l'import est faible et que le soleil suffit

    @CHAUFFE-2
    Scénario: Le soleil revient
      Étant donné un chauffe-eau arrêté en journée à cause d'un import trop fort
      Et une reprise réglée sous 300 W d'import et au-dessus de 1000 W de soleil, pendant 1 minute
      Quand la maison importe 299 W et que les panneaux produisent 1001 W pendant 1 minute
      Alors le chauffe-eau se remet à chauffer

  Règle: Un chauffe-eau allumé qui ne consomme presque rien est plein

    @CHAUFFE-3
    Scénario: La maison consomme moins que les trois quarts de la puissance du chauffe-eau
      Étant donné un chauffe-eau de 2000 W, allumé depuis plus d'une minute
      Et une détection réglée sur 1 minute
      Quand toute la maison consomme 1499 W pendant 1 minute
      Alors le chauffe-eau est considéré comme plein

  Règle: La nuit, le chauffe-eau chauffe si le lendemain manque de soleil

    @CHAUFFE-4
    Scénario: Une seule heure de soleil est prévue demain
      Étant donné une chauffe de nuit réglée de 22 h à 2 h
      Et un besoin réglé à 5 heures de soleil au-dessus de 600 W/m²
      Et une seule heure prévue demain au-dessus de ce seuil
      Quand il est 22 h
      Alors le chauffe-eau chauffe
      Et il s'arrête à 2 h
