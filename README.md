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

  Un noeud sans `progression` hérite des niveaux de son parent.
- Les niveaux vont de `presco4` à `sec5`.
- `libelle` reprend la formulation du Ministère **mot pour mot**. Chaque noeud pointe vers son PDF et sa page (`source`).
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
| Histoire du Québec et du Canada (sec3-sec4) | `data/secondaire/univers-social/histoire-quebec-canada.json` | 8 périodes, 103 thèmes, 428 connaissances, 24 concepts particuliers, 5 concepts communs, 4 critères, 7 opérations intellectuelles |
