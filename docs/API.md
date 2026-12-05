# API du Curriculum Hub

Service en lecture seule sur les programmes convertis (`data/`) et les ressources (`ressources/`).
Il tourne comme fonction Netlify (`netlify/functions/api.mjs`). Chaque fusion dans `main` le reconstruit.

## Accès

- Adresse : `https://<site>.netlify.app/api/…`
- Clé : en-tête `x-api-key: <clé>` ou `Authorization: Bearer <clé>`. Elle est définie dans Netlify, variable `CURRICULUM_API_KEY`.
- Appelle l'API **depuis le serveur** de tes applications (fonction Netlify, Apps Script, backend), jamais depuis du JavaScript exécuté dans le navigateur, sinon la clé devient visible.
- Toutes les réponses sont en JSON, sauf `contexte` avec `format=texte`.
- Erreurs : `400` (paramètre manquant), `401` (clé absente ou invalide), `404` (programme, noeud ou route inconnus), `500`.

Niveaux : `presco4`, `presco5`, `prim1` à `prim6`, `sec1` à `sec5`.
Statuts : `amorce`, `maitrise`, `reinvestissement`, `prescrit`.

## Héritage de la progression

Un élément sans progression propre suit son ancêtre le plus proche qui en a une (règle du schéma).
Ainsi, en histoire, tous les concepts d'une période sont « prescrits » l'année de cette période.
Dans les réponses, `progressionHeritee` indique la progression reçue de cette façon.
Les titres (éléments qui ont des enfants mais pas de progression propre) ne sont pas renvoyés par les filtres de niveau : ils apparaissent dans le `chemin` de leurs éléments.

## Routes

### `GET /api/sante`
Sans clé. Indique si le service fonctionne et donne le nombre de programmes et d'éléments.

### `GET /api/programmes`
Liste des programmes, avec leurs compétences et pondérations.
Filtres : `ordre` (`primaire`, `secondaire`), `niveau`.

### `GET /api/programmes/{id}`
Résumé d'un programme et ses éléments de premier niveau. Avec `complet=1`, le fichier JSON complet.

### `GET /api/noeuds`
Filtre les éléments. Tous les paramètres sont facultatifs et se combinent :

| Paramètre | Effet |
|---|---|
| `programme` | ex. `prim-francais`, `sec-mathematique` |
| `niveau` | ex. `prim4` |
| `statut` | un ou plusieurs, séparés par des virgules : `maitrise,amorce` |
| `parcours` | ex. `CST`, `TS`, `SN`, `STE`, `ATS` : la progression propre au parcours complète la progression commune |
| `type` | type de noeud du programme (ex. `enonce`, `concept`) |
| `sous` | id d'un élément : seulement ses descendants |
| `q` | texte à chercher dans les libellés (les accents sont ignorés) |
| `evaluables` | `true` : exclut les titres sans progression |
| `limite`, `decalage` | pagination (100 par défaut, 1000 au plus) |

Chaque résultat contient le noeud, son `programme` et son `chemin` (les titres au-dessus de lui).

```
/api/noeuds?programme=prim-francais&niveau=prim4&statut=maitrise
/api/noeuds?programme=sec-mathematique&niveau=sec4&parcours=SN&q=fonction
/api/noeuds?q=subordonnee
```

### `GET /api/noeuds/{id}`
Un élément avec `ancetres`, `enfants`, `chemin` et sa source (PDF et page). Avec `descendants=1`, tout son sous-arbre.

### `GET /api/annee?programme=…&niveau=…`
Contenu d'une année, regroupé par statut : `amorce`, `maitrise`, `reinvestissement`, `prescrit`, avec leurs `totaux`.
Paramètres facultatifs : `parcours`, `sous`.

### `GET /api/criteres?programme=…[&niveau=…]`
Compétences, pondération de l'année demandée et critères d'évaluation. `auBulletin: false` signale un critère en rétroaction seulement.

### `GET /api/contexte?programme=…&niveau=…`
Texte court et structuré à donner à un modèle de langue pour générer des exercices alignés sur le programme. Il contient :
- les éléments de l'année, en arbre indenté et regroupés par statut ;
- l'identifiant stable de chaque élément, à garder avec l'exercice ;
- les modalités (L, É, O) ;
- les compétences, leur pondération et leurs critères.

Paramètres facultatifs : `sous` (une partie du programme), `statut`, `parcours`, `max` (200 éléments par défaut), `format=texte` (texte brut plutôt que JSON).

```
/api/contexte?programme=sec-francais&niveau=sec2&sous=sec-francais.discours-rapportes&statut=maitrise&format=texte
```

### `GET /api/mots`
Liste orthographique du primaire (document de référence de 2019).

| Paramètre | Effet |
|---|---|
| `annee` | `prim1` à `prim6`, une ou plusieurs séparées par des virgules |
| `classe` | ex. `v.`, `n. f.`, `adj.` |
| `q` | texte dans le mot ou ses formes |
| `aleatoire=1` et `n` | tire `n` mots au hasard |
| `graine` | rend le tirage reproductible (même dictée pour tout un groupe) |

```
/api/mots?annee=prim3&classe=v.&aleatoire=1&n=10&graine=groupe-301
```

## Exemple d'appel (fonction Netlify de Corrige.moi)

```js
const r = await fetch(
  "https://<site>.netlify.app/api/contexte?programme=sec-hqc&niveau=sec4&format=texte",
  { headers: { "x-api-key": process.env.CURRICULUM_API_KEY } },
);
const contexte = await r.text(); // à insérer dans la consigne envoyée au modèle
```

## Développement

```
npm test          # génère le module de données, puis lance les tests sur les vraies données
```

Le build de Netlify (`netlify.toml`) exécute `scripts/generer-donnees-api.mjs`. Ce script écrit `netlify/lib/donnees.generated.mjs`, qui n'est pas versionné. Un programme ajouté dans `data/` est donc servi par l'API dès la fusion, sans autre changement.
