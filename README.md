# Curriculum Hub

Base de données du Programme de formation de l'école québécoise (PFEQ), structurée pour qu'une application puisse générer des exercices pour **n'importe quel enseignant, de n'importe quel niveau**.

## Principe

- **Un fichier JSON = un programme** (ex. Histoire du Québec et du Canada, Mathématique primaire).
- Tous les fichiers suivent le même format : `schema/curriculum.schema.json`.
- Le contenu est un **arbre de noeuds** (liste à plat, reliée par `parent`). Chaque programme déclare ses propres types de noeuds dans `typesNoeuds` (période, thème, connaissance en histoire; champ, concept, savoir en math...). Une interface générique peut donc afficher n'importe quelle discipline sans code particulier.
- Chaque noeud peut avoir une **progression par année** :

| Statut | Sens | Symbole des PDA |
|---|---|---|
| `amorce` | L'élève apprend avec l'intervention de l'enseignant | flèche |
| `maitrise` | L'élève le fait par lui-même à la fin de l'année | étoile |
| `reinvestissement` | L'élève réutilise | zone grisée |
| `prescrit` | Au programme cette année, sans progression détaillée | — |

  Quand un programme a des parcours ou des séquences (STE, ATS; CST, TS, SN), leur progression propre est dans `progressionParcours`.
  Un noeud sans `progression` : ses années se déduisent de ses enfants s'il en a, sinon de son parent.
- Les niveaux vont de `presco4` à `sec5`.
- `libelle` reprend la formulation du Ministère **mot pour mot**. Chaque noeud pointe vers son PDF et sa page (`source.page` = page du PDF, pas le numéro imprimé, pour ouvrir le fichier au bon endroit).
- Les `id` sont stables : ne jamais modifier un id publié (les exercices et les résultats des élèves s'y rattachent).

## Arborescence

```
schema/curriculum.schema.json
data/<ordre>/<domaine>/<programme>.json
scripts/build_<programme>.py
```

## Programmes convertis

| Programme | Fichier | Contenu |
|---|---|---|
| Science et technologie (prim1-prim6) | `data/primaire/science-technologie/science-technologie.json` | 3 univers, 18 sections, 66 savoirs, 173 énoncés avec progression; 74 énoncés « à mettre en accent » (gras dans le PDF) marqués `accent`; 24 stratégies en 3 groupes |
| Géographie, histoire et éducation à la citoyenneté (prim1-prim6) | `data/primaire/univers-social/univers-social.json` | 5 volets (organisation, changement, diversité, démarche de recherche, techniques), 21 sections (dont les sociétés de 1500 à 1980), 270 énoncés avec progression |
| Mathématique (prim1-prim6) | `data/primaire/mathematique/mathematique.json` | 5 champs, 3 sous-champs, 23 sections, 143 savoirs, 84 précisions, 42 blocs de vocabulaire et symboles, chacun avec sa progression année par année; 3 compétences avec pondérations; 10 critères |
| Anglais, langue seconde (prim1-prim6) | `data/primaire/anglais/anglais.json` | 5 catégories (langage contextuel et fonctionnel, stratégies, conventions linguistiques, composantes d'un texte, repères et produits culturels), 63 thèmes, 144 énoncés : 44 du 1er cycle (familiarisation, `cycle: 1`) et 100 des 2e et 3e cycles avec progression de la 3e à la 6e année (`cycle: 23`); compétences et critères des deux programmes (1er cycle; 2e et 3e cycles) |
| Français, langue d'enseignement (prim1-prim6), programme 2026 | `data/primaire/francais/francais.json` | Progression intégrée au nouveau programme : intention et situation de communication, savoir-faire des compétences (réception et production), ressources langagières et culturelles (genres, formes, supports, grammaire du texte et de la phrase, lexique, code graphique, conscience langagière, geste graphomoteur, éléments verbaux, outils); 51 tableaux, 919 énoncés dont 679 avec progression; compétences visées O / L / É dans `modalites`; cases « ★→ » détaillées dans `symboles`; 3 compétences (oral 30-20 %, lecture 50-40 %, écriture 20-40 % selon le cycle), 18 critères |
| Mathématique (sec1-sec5), séquences CST, TS, SN | `data/secondaire/mathematique/mathematique.json` | 7 domaines, 15 sous-domaines, 30 sections, 258 savoirs, 193 précisions, 33 sous-précisions; colonne 6e primaire gardée (`prim6`) pour la continuité; progression par séquence en 4e et 5e dans `progressionParcours`; 65 notes du Ministère; 30 énoncés avec formule marqués `aVerifier`; 3 compétences (30 % / 70 %), 12 critères |
| Science et technologie (sec1-sec4) et STE (sec4) | `data/secondaire/science-technologie/science-technologie.json` | 4 univers + techniques + stratégies, 27 sections, 295 concepts, 46 sous-concepts, 645 énoncés avec progression année par année (STE dans `progressionParcours`); énoncés propres à ST marqués `stSeulement`; acquis du primaire par section; 3 compétences (pratique 40 %, théorie 60 %), 9 critères |
| ATS (sec3-sec4) et SE (sec4), avec ST 1er cycle | `data/secondaire/science-technologie/applications-technologiques-scientifiques.json` | 951 éléments, dont 582 énoncés; ST 1re-2e dans `progression`, ATS et SE dans `progressionParcours`; énoncés propres à ATS marqués `atsSeulement`; stratégies vues au primaire (`acquisPrimaire`) |
| Chimie (sec5, optionnel) | `data/secondaire/science-technologie/chimie.json` | 4 thèmes + techniques + stratégies, 145 énoncés; 28 concepts préalables avec leur progression en ATS, ATS-SE, ST, ST-STE; rappel du 1er cycle par thème |
| Physique (sec5, optionnel) | `data/secondaire/science-technologie/physique.json` | 4 thèmes + techniques + stratégies, 133 énoncés; 18 concepts préalables; rappel du 1er cycle par thème |
| Monde contemporain, 2 unités (sec5) | `data/secondaire/univers-social/monde-contemporain.json` | 3 thèmes (angle d'entrée, 2 enjeux, concepts prescrits), 17 sections, 23 sous-sections, 124 connaissances; 7 opérations intellectuelles |
| Éducation financière (sec5) | `data/secondaire/univers-social/education-financiere.json` | 3 enjeux financiers, 10 concepts, 14 sections, 66 connaissances |
| Histoire du Québec et du Canada (sec3-sec4) | `data/secondaire/univers-social/histoire-quebec-canada.json` | 8 périodes, 103 thèmes, 428 connaissances, 24 concepts particuliers, 5 concepts communs, 4 critères, 7 opérations intellectuelles |
| Français, langue d'enseignement (sec1-sec5) | `data/secondaire/francais/francais.json` | 7 modes de discours (description à poésie) et 4 ressources de la langue (nommer et caractériser, situer dans le temps, discours rapportés, modaliser); 1062 éléments, dont 739 avec progression; modalités L / É / O de chaque case dans `attributs.modalites`, et `statutsParModalite` quand une case porte deux symboles (19 cas); renvois en petites capitales (`renvois`), pages des programmes P1 / P2 (`pagesProgramme`), notions vues au primaire (`acquisPrimaire`); 3 compétences (écrire 50 % et oral 10 % en 5e), 16 critères |
| Anglais, langue seconde, programme de base (sec1-sec5) | `data/secondaire/anglais/anglais-base.json` | 5 volets (culture, répertoire linguistique, stratégies, démarches, textes), 158 éléments avec progression; définition de chaque stratégie dans `description`; listes (domaines généraux de formation, compétences transversales) en éléments; Culture et Stratégies marqués `auBulletin: false` (rétroaction seulement); 3 compétences (40 / 30 / 30 %), 10 critères |
| Anglais, langue seconde, programme enrichi (sec1-sec5) | `data/secondaire/anglais/anglais-enrichi.json` | Même structure, avec les sections de réflexion (B.2, C.2, D.2…); 165 éléments avec progression; pondérations 40 / 30 / 30 % (sec1-sec3) et 34 / 33 / 33 % (sec4-sec5) |

## Ressources complémentaires

Le dossier `ressources/` contient des données utiles aux exercices, qui ne suivent pas le format des programmes.

| Ressource | Fichier | Contenu |
|---|---|---|
| Liste orthographique, primaire | `ressources/primaire/francais/liste-orthographique.json` | 2 642 entrées (mot, formes, classe de mot, année), tirées du document de référence de 2019. Une forme entre parenthèses dans la liste est marquée `attendue: false` (maîtrise non attendue au terme de l'année). Le programme de 2026 a redistribué certains mots entre les années : la répartition est celle du document de 2019. |

## API

Les programmes sont servis par une API (fonction Netlify) : filtres par programme, année, statut et parcours, contenu d'une année, critères d'évaluation, contexte prêt pour un modèle de langue, liste orthographique. Voir [docs/API.md](docs/API.md).

## Reconstruire un fichier

Les scripts lisent le PDF officiel (pas une copie retapée), ce qui permet de refaire la conversion si le Ministère publie une mise à jour.

- `scripts/extract_precision.py` : lecteur générique des listes « Précision des apprentissages » (1. / 1.1. / a.) du secondaire.
- `scripts/extract_pda.py` : lecteur générique des tableaux de Progression des apprentissages. Il lit la géométrie du PDF (flèches et étoiles sont des images, le réinvestissement est une case bleue), parce que l'extraction de texte seule perd ces symboles.
- `extract_pda.lire_cases` : relecture des cases dans le rendu de la page, symbole par symbole. Elle sert au français (une case peut porter une étoile pour L et une flèche pour É, que la lecture des images fusionnerait) et à l'anglais (le bleu du réinvestissement y est codé en CMJN, que la lecture par couleur PDF ne reconnaît pas).
- `scripts/extract_pfeq_texte.py` : lecteur des tableaux de progression des programmes récents (français primaire 2026), où flèches, étoiles et symboles de réutilisation sont des caractères, et non des images. Correspondance : appropriation → `amorce`, consolidation → `maitrise`, réutilisation → `reinvestissement`.
- Dépendances : Python 3, `pdfplumber`, `Pillow`, et `pdftoppm` (poppler).

Chaque modification de `extract_pda.py` est vérifiée en reconstruisant les programmes déjà convertis : la sortie doit rester identique, ou chaque différence doit être une correction vérifiée.

```
python3 scripts/build_mathematique_primaire.py PFEQ-progression-apprentissages-mathematique-primaire.pdf data/primaire/mathematique/mathematique.json
python3 scripts/build_sciences_optionnelles.py chimie PFEQ-progression-apprentissages-chimie-secondaire.pdf data/secondaire/science-technologie/chimie.json
```
