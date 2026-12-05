"""Construit data/primaire/francais/francais.json à partir du Programme de français, langue d'enseignement,
du primaire (2026), dont les tableaux de progression sont intégrés au programme.

Usage : python3 scripts/build_francais_primaire.py <programme.pdf> <sortie.json>

Correspondance des statuts (légende du programme → schéma commun) :
  → appropriation → amorce;  ★ consolidation → maitrise;  ҉ réutilisation → reinvestissement.
Une case « ★→ » (deux symboles) garde « maitrise » dans progression, et attributs.symboles donne la suite
exacte des symboles de la case.
Les lettres O, L, É sous les symboles (compétences visées) vont dans attributs.modalites.
Les tableaux de savoir-faire ont deux colonnes de texte (oral | lecture ou écriture) : une rangée qui les
couvre toutes deux donne un seul noeud; sinon chaque côté donne le sien, avec la même progression.
"""
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(__file__))
import extract_pfeq_texte  # noqa: E402

PID = "prim-francais"
SRC = "PFEQ-Programme-francais-langue-enseignement-primaire.pdf"
DRIVE = "1RhhEjsKpzwtl0RNzqVEKyGuZ0GyAqpva"
NIVEAUX = ["prim1", "prim2", "prim3", "prim4", "prim5", "prim6"]
STATUT = {"appropriation": "amorce", "consolidation": "maitrise", "reutilisation": "reinvestissement"}
ETIQ = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$")

# arborescence : (code, libellé, code du parent, type)
SECTIONS = [
    ("intention", "Intention de communication", None, "partie"),
    ("savoir-faire", "Composantes et savoir-faire des compétences", None, "partie"),
    ("reception", "Composantes et savoir-faire liés à la posture de réception", "savoir-faire", "section"),
    ("production", "Composantes et savoir-faire liés à la posture de production", "savoir-faire", "section"),
    ("ressources", "Ressources langagières et culturelles", None, "partie"),
    ("genres-formes-supports", "Genres, formes et supports", "ressources", "section"),
    ("genres", "Genres", "genres-formes-supports", "sous-section"),
    ("formes", "Formes", "genres-formes-supports", "sous-section"),
    ("supports", "Supports", "genres-formes-supports", "sous-section"),
    ("grammaire-texte", "Grammaire du texte", "ressources", "section"),
    ("grammaire-phrase", "Grammaire de la phrase", "ressources", "section"),
    ("lexique", "Lexique", "ressources", "section"),
    ("code-graphique", "Code graphique", "ressources", "section"),
    ("conscience-langagiere", "Conscience langagière", "ressources", "section"),
    ("geste-graphomoteur", "Geste graphomoteur", "ressources", "section"),
    ("elements-verbaux", "Éléments verbaux, paraverbaux et non verbaux", "ressources", "section"),
    ("outils", "Outils de soutien à l’apprentissage", "ressources", "section"),
]
# tableau → section parente (titre de l'en-tête du tableau dans le PDF)
TABLEAUX = {
    "Intention de communication": "intention", "Énonciatrice ou énonciateur": "intention",
    "Destinataire": "intention", "Contexte": "intention",
    "Décodage": "reception", "Compréhension": "reception", "Interprétation": "reception",
    "Réaction": "reception", "Jugement critique": "reception",
    "Idéation": "production", "Énonciation": "production", "Encodage": "production", "Matérialisation": "production",
    "Genres à dominante narrative": "genres", "Genres à dominante descriptive": "genres",
    "Genres à dominante explicative": "genres", "Genres à dominante justificative": "genres",
    "Album": "formes", "Bande dessinée": "formes", "Causerie": "formes", "Conversation": "formes",
    "Documentaire": "formes", "Exposé oral": "formes", "Journal": "formes", "Lettre": "formes",
    "Revue": "formes", "Roman": "formes", "Poésie": "genres-formes-supports",
    "Papier": "supports", "Numérique": "supports",
    "Unité du sujet": "grammaire-texte", "Organisation et progression de l’information": "grammaire-texte",
    "Reprise de l’information": "grammaire-texte", "Non-contradiction": "grammaire-texte",
    "Phrase": "grammaire-phrase", "Groupes syntaxiques": "grammaire-phrase", "Classes de mots": "grammaire-phrase",
    "Accords": "grammaire-phrase", "Conjugaison": "grammaire-phrase",
    "Connaissance du mot": "lexique", "Relation de sens entre les mots": "lexique",
    "Connaissance des lettres": "code-graphique", "Système orthographique": "code-graphique",
    "Conscience langagière à l’oral": "conscience-langagiere", "Conscience langagière à l’écrit": "conscience-langagiere",
    "Écriture manuscrite": "geste-graphomoteur", "Écriture tapuscrite": "geste-graphomoteur",
    "Éléments verbaux": "elements-verbaux", "Éléments paraverbaux": "elements-verbaux",
    "Éléments non verbaux": "elements-verbaux",
    "Outils de soutien à l’apprentissage": "outils",
}
COMPOSANTES = {"Décodage": "Traitement phonologique", "Encodage": "Composition phonologique"}


def slug(t):
    t = unicodedata.normalize("NFKD", t.replace("’", "-")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def joindre(lignes):
    t = ""
    for l in lignes:
        t = t + l if t.endswith("-") and not t.endswith(" -") else (t + " " + l if t else l)
    return re.sub(r"\s+", " ", t).strip()


def titre_tableau(brut):
    t = re.split(r"\s+Communiquer oralement", brut)[0].strip()
    for tab, comp in COMPOSANTES.items():
        if t == f"{comp} {tab}":
            return tab
    return t


def construire(pdf):
    lignes = extract_pfeq_texte.extraire(pdf, range(20, 128))
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            n["id"] += "-bis"
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    ordres = {}
    premiere_page = {}
    for l in lignes:
        premiere_page.setdefault(titre_tableau(l["titre"]), l["page"])
    for code, lib, parent, typ in SECTIONS:
        parent_id = None if parent is None else next(n["id"] for n in noeuds if n["id"].endswith("." + parent))
        nid = f"{PID}.{code}" if parent is None else f"{parent_id}.{code}"
        ordres[parent_id] = ordres.get(parent_id, 0) + 1
        pages = [premiere_page[t] for t, s in TABLEAUX.items() if s == code and t in premiere_page]
        ajouter({"id": nid, "parent": parent_id, "type": typ, "libelle": lib, "ordre": ordres[parent_id],
                 "source": {"fichier": SRC, "page": min(pages) if pages else 1}})

    tables = {}
    piles = {}
    for l in lignes:
        titre = titre_tableau(l["titre"])
        if titre not in TABLEAUX:
            alertes.append(f"p.{l['page']} tableau inconnu : {l['titre'][:60]}")
            continue
        if titre not in tables:
            parent_id = next(n["id"] for n in noeuds if n["id"].endswith("." + TABLEAUX[titre]))
            ordres[parent_id] = ordres.get(parent_id, 0) + 1
            t = {"id": f"{parent_id}.{slug(titre)}", "parent": parent_id, "type": "tableau", "libelle": titre,
                 "ordre": ordres[parent_id], "source": {"fichier": SRC, "page": l["page"]}}
            if titre in COMPOSANTES:
                t["attributs"] = {"composante": COMPOSANTES[titre]}
            tables[titre] = ajouter(t)
            piles[titre] = {None: [(0, tables[titre])], "gauche": [(0, tables[titre])], "droite": [(0, tables[titre])]}
        table = tables[titre]
        production = TABLEAUX[titre] == "production"
        prog, symboles, mods = {}, {}, {}
        for annee, (syms, codes) in l["cases"].items():
            k = NIVEAUX[annee - 1]
            prog[k] = STATUT[syms[0]] if len(set(syms)) == 1 else "maitrise"
            if len(syms) > 1:
                symboles[k] = syms
            if codes:
                mods[k] = codes
        for sg in l["segments"]:
            m = ETIQ.match(sg["lignes"][0]["texte"])
            if not m:
                alertes.append(f"p.{l['page']} rangée sans numéro : {sg['lignes'][0]['texte'][:60]}")
                continue
            etiq = m.group(1)
            rang = etiq.count(".") + 1
            cote = sg["cote"] if l["deuxColonnes"] else None
            pile = piles[titre][cote]
            while pile[-1][0] >= rang:
                pile.pop()
            parent = pile[-1][1]
            prefixe = {"gauche": "o.", "droite": ("e." if production else "l."), None: ""}[cote]
            nid = f"{table['id']}.{prefixe}" + ".".join(f"{int(x):02d}" for x in etiq.split("."))
            n = {"id": nid, "parent": parent["id"], "type": "enonce", "code": etiq,
                 "libelle": joindre([m.group(2)] + [x["texte"] for x in sg["lignes"][1:]]), "ordre": int(etiq.split(".")[-1])}
            if prog:
                n["progression"] = dict(sorted(prog.items()))
            attributs = {}
            if l["deuxColonnes"]:
                attributs["competences"] = {"gauche": "O", "droite": "É" if production else "L"}.get(cote, "OÉ" if production else "OL")
            if mods:
                attributs["modalites"] = dict(sorted(mods.items()))
            if symboles:
                attributs["symboles"] = dict(sorted(symboles.items()))
            if attributs:
                n["attributs"] = attributs
            n["source"] = {"fichier": SRC, "page": l["page"]}
            n = ajouter(n)
            pile.append((rang, n))
            if cote is None and l["deuxColonnes"]:
                # une rangée pleine largeur est le parent des deux colonnes
                for c in ("gauche", "droite"):
                    p = piles[titre][c]
                    while p[-1][0] >= rang:
                        p.pop()
                    p.append((rang, n))
    # page d'une partie ou d'une section : première page de ses tableaux
    for n in reversed(noeuds):
        if n["type"] in ("partie", "section", "sous-section"):
            pages = [m["source"]["page"] for m in noeuds if m["parent"] == n["id"]]
            if pages:
                n["source"]["page"] = min(pages)
    return noeuds, alertes


def document(noeuds):
    c = lambda i, lib, **kw: {"id": f"{PID}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    retro = "Peut faire l’objet d’une rétroaction, mais n’entre pas dans le résultat au bulletin"
    criteres = [
        c(1, "Maîtrise des connaissances",
          description="Acquisition, compréhension juste ou application appropriée d’une ou plusieurs connaissances du programme"),
        c(2, "Compréhension juste d’un discours ou d’un texte"),
        c(3, "Interprétation fondée d’un discours ou d’un texte"),
        c(4, "Réaction fondée à un discours ou à un texte"),
        c(5, "Jugement critique fondé sur un discours ou un texte"),
        c(6, "Adaptation à la situation de communication"),
        c(7, "Cohérence du discours"),
        c(8, "Utilisation d’éléments verbaux, paraverbaux et non verbaux appropriés",
          description="La prononciation appropriée : rétroaction seulement"),
        c(9, "Décodage efficace d’un texte", description="Rythme de lecture respectant la ponctuation : rétroaction seulement"),
        c(10, "Compréhension juste d’un texte"),
        c(11, "Interprétation fondée d’un texte"),
        c(12, "Réaction fondée à un texte"),
        c(13, "Jugement critique fondé sur un texte"),
        c(14, "Cohérence du texte"),
        c(15, "Utilisation d’un vocabulaire approprié"),
        c(16, "Syntaxe et ponctuation appropriées"),
        c(17, "Respect de normes relatives à l’orthographe lexicale et à l’orthographe grammaticale"),
        c(18, "Geste graphomoteur et mise en page (dont la calligraphie)", auBulletin=False, description=retro),
    ]
    p = lambda a, b, cc: {"prim1": a, "prim2": a, "prim3": b, "prim4": b, "prim5": cc, "prim6": cc}  # noqa: E731
    compet = [
        {"id": f"{PID}.comp1", "numero": 1, "enonce": "Communiquer oralement selon des modalités variées",
         "ponderation": p(30, 30, 20), "criteres": [f"{PID}.crit{i}" for i in (2, 3, 4, 5, 6, 7, 8, 1)]},
        {"id": f"{PID}.comp2", "numero": 2, "enonce": "Lire des textes variés",
         "ponderation": p(50, 40, 40), "criteres": [f"{PID}.crit{i}" for i in (9, 10, 11, 12, 13, 1)]},
        {"id": f"{PID}.comp3", "numero": 3, "enonce": "Écrire des textes variés",
         "ponderation": p(20, 30, 40), "criteres": [f"{PID}.crit{i}" for i in (6, 14, 15, 16, 17, 1, 18)]},
    ]
    types = [
        {"type": "partie", "etiquette": "Partie du programme", "evaluable": True},
        {"type": "section", "etiquette": "Section", "evaluable": True},
        {"type": "sous-section", "etiquette": "Sous-section", "evaluable": True},
        {"type": "tableau", "etiquette": "Tableau de progression", "evaluable": True},
        {"type": "enonce", "etiquette": "Énoncé", "evaluable": True},
    ]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID, "titre": "Français, langue d’enseignement", "domaine": "Langues",
            "discipline": "Français, langue d’enseignement", "ordre": "primaire", "niveaux": NIVEAUX,
            "anneePublication": 2026,
            "sources": [{"fichier": SRC, "driveId": DRIVE, "role": "programme"},
                        {"fichier": SRC, "driveId": DRIVE, "role": "progression"},
                        {"fichier": SRC, "driveId": DRIVE, "role": "cadre-evaluation"}],
        },
        "competences": compet,
        "criteresEvaluation": criteres,
        "typesNoeuds": types,
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, alertes = construire(sys.argv[1])
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
