# Clarion

### Analyse territoriale des ressources sanitaires et de l'accessibilité aux soins dans la région Tanger-Tétouan-Al Hoceima

---

## 1. Présentation du projet

**Clarion** est un projet d'analyse de données territoriales développé dans le cadre du **Datathon – Forum national Data-Territoires 2026**.

Il vise à étudier la répartition des ressources sanitaires dans la région Tanger-Tétouan-Al Hoceima (TTA), au Maroc, et à évaluer dans quelle mesure cette répartition répond aux besoins de la population.

Le projet repose sur le croisement de données démographiques, sanitaires et géographiques afin d'identifier les éventuelles disparités territoriales en matière de disponibilité des infrastructures médicales et d'accessibilité aux soins.

L'objectif est de dépasser une simple représentation de la localisation des établissements de santé pour construire une analyse territoriale permettant de mieux comprendre les écarts entre les besoins de la population, les ressources disponibles et les contraintes géographiques.

## 2. Problématique

**Dans quelle mesure la répartition des ressources sanitaires dans la région Tanger-Tétouan-Al Hoceima correspond-elle aux besoins de la population, notamment dans les zones rurales et montagneuses, et où se situent les principales disparités territoriales ?**

Cette problématique s'articule autour de trois dimensions complémentaires :

- **Adéquation des ressources sanitaires :** les infrastructures, le personnel médical et les équipements disponibles sont-ils proportionnels aux besoins des populations ?
- **Accessibilité géographique :** dans quelle mesure les habitants peuvent-ils accéder aux établissements de santé compte tenu de la configuration du territoire et du réseau routier ?
- **Disparités territoriales :** quels territoires présentent des écarts potentiels entre les besoins démographiques, les ressources sanitaires et l'accessibilité aux soins ?

## 3. Périmètre géographique

L'étude porte sur l'ensemble de la région Tanger-Tétouan-Al Hoceima, composée de huit provinces et préfectures :

- Tanger-Assilah
- Tétouan
- M'Diq-Fnideq
- Fahs-Anjra
- Larache
- Chefchaouen
- Ouezzane
- Al Hoceima

Une attention particulière sera accordée aux différences entre les centres urbains, les communes rurales et les zones montagneuses ou géographiquement isolées.

L'échelle communale sera privilégiée lorsque les données disponibles le permettent. L'échelle provinciale ou régionale pourra être utilisée lorsque la granularité des données ne permet pas une analyse plus détaillée.

## 4. Sources de données

Clarion repose sur le croisement de plusieurs sources complémentaires.

| Source                                        | Données recherchées                                                                                     | Utilisation                                |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| **HCP – RGPH 2024**                           | Population, densité, structure démographique, répartition urbaine et rurale                             | Évaluation des besoins démographiques      |
| **Ministère de la Santé – Carte sanitaire**   | Établissements de santé, hôpitaux, centres de santé, personnel médical, lits et équipements disponibles | Évaluation de l'offre sanitaire            |
| **OpenStreetMap (OSM)**                       | Réseau routier, infrastructures géographiques et localisation des établissements                        | Analyse spatiale et accessibilité          |
| **Sources institutionnelles complémentaires** | Adresses, spécialités et informations publiques sur les établissements                                  | Enrichissement et vérification des données |

Les données seront documentées avec leurs sources, leurs dates de référence et leurs éventuelles limites.

**Sources officielles :**

- HCP : [https://www.hcp.ma/](https://www.hcp.ma/)
- Ministère de la Santé : [https://www.sante.gov.ma/](https://www.sante.gov.ma/)
- Carte sanitaire : [https://cartesanitaire.sante.gov.ma/](https://cartesanitaire.sante.gov.ma/)
- OpenStreetMap : [https://www.openstreetmap.org/](https://www.openstreetmap.org/)

## 5. Méthodologie

Le projet suit une démarche analytique structurée en plusieurs étapes.

### 5.1. Collecte des données

- Extraction des données sanitaires à partir de la Carte sanitaire.
- Récupération des établissements de santé et de leurs coordonnées géographiques.
- Extraction du réseau routier et des infrastructures géographiques à partir d'OpenStreetMap.
- Collecte des données démographiques issues du RGPH 2024.

### 5.2. Nettoyage et préparation des données

- Harmonisation des formats et des variables.
- Normalisation des noms et identifiants géographiques.
- Détection et traitement des doublons.
- Identification des valeurs manquantes et incohérences.
- Vérification de la cohérence géographique et temporelle des différentes sources.

### 5.3. Intégration des données

Les différentes sources seront rapprochées afin de constituer un jeu de données analytique cohérent.

Cette étape comprend notamment :

- Le rapprochement des données démographiques et sanitaires selon les unités administratives.
- La géolocalisation des établissements de santé.
- L'intégration du réseau routier.
- La vérification des correspondances entre les différentes sources.

### 5.4. Construction des indicateurs

Les indicateurs définitifs dépendront de la disponibilité et de la qualité des données collectées.

**Indicateurs relatifs aux ressources sanitaires :**

- Nombre de médecins pour 10 000 habitants.
- Nombre de lits hospitaliers pour 1 000 habitants.
- Nombre d'établissements de santé rapporté à la population.
- Disponibilité des équipements médicaux, lorsque les données le permettent.

**Indicateurs démographiques :**

- Population totale.
- Densité de population.
- Répartition de la population urbaine et rurale.

**Indicateurs d'accessibilité :**

- Distance entre les zones de population et les établissements de santé.
- Distance par réseau routier.
- Identification des zones potentiellement éloignées des infrastructures sanitaires.

### 5.5. Analyse statistique et spatiale

Les données intégrées feront l'objet de traitements statistiques et géospatiaux permettant :

- De comparer la disponibilité des ressources entre les territoires.
- D'étudier les différences entre zones urbaines et rurales.
- D'examiner la relation entre les caractéristiques démographiques et l'offre sanitaire.
- De cartographier les établissements et les disparités territoriales.
- D'identifier les territoires présentant des déficits potentiels en matière de ressources ou d'accessibilité.

### 5.6. Visualisation et interprétation

Les résultats seront présentés sous forme de cartes, de graphiques et d'indicateurs synthétiques afin de faciliter leur interprétation et leur utilisation dans la prise de décision.

## 6. Technologies et outils

| Technologie   | Utilisation                                                   |
| ------------- | ------------------------------------------------------------- |
| Python        | Collecte, traitement et intégration des données               |
| Pandas        | Manipulation et nettoyage des données tabulaires              |
| GeoPandas     | Traitement des données géospatiales                           |
| OSMnx         | Extraction et manipulation des réseaux routiers OpenStreetMap |
| BeautifulSoup | Extraction de données depuis des pages web, si nécessaire     |
| QGIS          | Cartographie et analyse spatiale                              |

Des outils complémentaires pourront être intégrés selon les besoins de l'analyse.

## 7. Installation et utilisation

### Prérequis

- Python 3.10 ou version ultérieure.
- Git.
- QGIS pour les analyses cartographiques.

## 8. Limites et précautions méthodologiques

L'interprétation des résultats devra tenir compte de plusieurs contraintes :

- La disponibilité variable des données selon les unités géographiques.
- Les différences entre les dates de référence des sources.
- L'éventuelle incomplétude des données OpenStreetMap.
- Les limites de la géolocalisation des établissements.
- La distinction entre l'existence d'un établissement et sa capacité réelle à fournir des soins.
- Les hypothèses nécessaires à l'estimation des distances et des temps de trajet.

Les indicateurs statistiques et géographiques constituent des outils d'aide à l'analyse. Ils ne permettent pas, à eux seuls, de mesurer la qualité des soins ou d'établir des relations de causalité.

## 9. Impact et utilité territoriale

Clarion ambitionne de fournir des éléments d'aide à la décision aux collectivités territoriales, aux services sanitaires régionaux et aux acteurs impliqués dans la planification de l'offre de soins.

Les résultats pourront contribuer à :

- Repérer les territoires où les ressources sanitaires semblent insuffisantes au regard de la population.
- Identifier les zones géographiquement éloignées des infrastructures de santé.
- Mettre en évidence les disparités entre territoires.
- Orienter les réflexions sur la répartition et le renforcement des ressources sanitaires.
- Identifier les zones géographiques optimales pour l’implantation de nouveaux établissements de santé.

##

