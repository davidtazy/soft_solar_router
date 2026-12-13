## Pilotage du chauffe-eau

| Terme | Nom dans le code | Définition |
|---|---|---|
| Chauffe de jour | `sunny` | Période de la journée, hors jour rouge, où le chauffe-eau essaie de s'allumer. Il s'arrête si l'import est trop fort. |
| Chauffe de nuit | `forced` | Période de la nuit où le chauffe-eau s'allume si demain est un jour rouge ou nuageux, ou sur demande manuelle. |
| Chauffe immédiate | `immediate` | Chauffe demandée depuis la page web, qui démarre tout de suite. Elle s'arrête quand le chauffe-eau est plein, à la demande, ou après une durée maximale. |
| Plein | `full` | État du chauffe-eau allumé alors que la maison ne consomme presque rien : l'eau est chaude. |

## Énergie de la maison

| Terme | Nom dans le code | Définition |
|---|---|---|
| Import | | Puissance que la maison tire du réseau et de la batterie réunis. |
| Import réseau | `imported_from_grid` | Part de l'import qui vient du réseau, sans la batterie. |
| Charge minimale | `min_soc` | Niveau que la batterie doit garder en réserve. |

## Prévisions

| Terme | Nom dans le code | Définition |
|---|---|---|
| Jour rouge | `red` | Jour Tempo où l'électricité est la plus chère. |
| Jour nuageux | `cloudy` | Jour où trop peu d'heures de soleil sont prévues. |

## Suivi par l'utilisateur

| Terme | Nom dans le code | Définition |
|---|---|---|
| Demande manuelle | `manual_request` | Chauffe de nuit demandée depuis la page web. |
