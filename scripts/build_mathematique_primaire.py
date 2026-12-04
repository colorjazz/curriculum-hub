"""Construit data/primaire/mathematique/mathematique.json
à partir du PDF de la Progression des apprentissages (2009) et du cadre d'évaluation (2011).

Usage : python3 scripts/build_mathematique_primaire.py <pda.pdf> <sortie.json>
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

PID = "prim-mathematique"
SRC_PDA = "PFEQ-progression-apprentissages-mathematique-primaire.pdf"
SRC_CADRE = "PFEQ-cadre-evaluation-mathematique-primaire.pdf"
NIVEAUX = ["prim1", "prim2", "prim3", "prim4", "prim5", "prim6"]
CYCLE = {"prim1": "cycle1", "prim2": "cycle1", "prim3": "cycle2", "prim4": "cycle2", "prim5": "cycle3", "prim6": "cycle3"}

# (pages, id, champ, sous-champ) — découpage de la table des matières de la PDA
DECOUPAGE = [
    (range(5, 9), "ari", "Arithmétique", ("sen", "Sens et écriture des nombres")),
    (range(9, 11), "ari", "Arithmétique", ("sop", "Sens des opérations sur des nombres")),
    (range(11, 14), "ari", "Arithmétique", ("ope", "Opérations sur des nombres")),
    (range(14, 17), "geo", "Géométrie", None),
    (range(17, 20), "mes", "Mesure", None),
    (range(20, 21), "sta", "Statistique", None),
    (range(21, 23), "pro", "Probabilité", None),
]

ETIQ = re.compile(r"^(?:(?P<sec>[A-H])|(?P<num>\d+)|(?P<let>[a-z]))\.\s+(?P<txt>.*)$")


def joindre(lignes):
    return re.sub(r"\s+", " ", " ".join(lignes)).strip()


def vocabulaire(lignes):
    voc, sym, cible = [], [], None
    for l in lignes:
        if l in ("Vocabulaire",):
            cible = voc
        elif l in ("Symbole", "Symboles"):
            cible = sym
        elif cible is not None:
            cible.append(l)
    return voc, sym


def libelle_vocabulaire(voc, sym):
    morceaux = []
    if voc:
        morceaux.append("Vocabulaire : " + "; ".join(voc))
    if sym:
        morceaux.append("Symboles : " + "; ".join(sym))
    return " | ".join(morceaux)


def construire(pdf_path):
    lignes = extract_pda.extraire(pdf_path, range(5, 23), NIVEAUX)
    noeuds, alertes = [], []
    par_id = {}

    def ajouter(n):
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    ordre_champ = 0
    for pages, cid, champ, sous in DECOUPAGE:
        champ_id = f"{PID}.{cid}"
        if champ_id not in par_id:
            ordre_champ += 1
            ajouter({"id": champ_id, "parent": None, "type": "champ", "libelle": champ, "ordre": ordre_champ,
                     "source": {"fichier": SRC_PDA, "page": pages[0]}})
        racine = champ_id
        if sous:
            racine = f"{champ_id}.{sous[0]}"
            nb = sum(1 for n in noeuds if n["parent"] == champ_id)
            ajouter({"id": racine, "parent": champ_id, "type": "sous-champ", "libelle": sous[1], "ordre": nb + 1,
                     "source": {"fichier": SRC_PDA, "page": pages[0]}})

        section, savoir, dernier = None, None, None
        n_sections = n_vocab = 0
        n_savoirs = {}
        for l in (x for x in lignes if x["page"] in pages):
            texte = l["texte"]
            premier = texte[0] if texte else ""
            m = ETIQ.match(premier)
            # suite d'une ligne coupée par un saut de page
            if l["top"] < 20 and not m and not premier.startswith("Vocabulaire") and dernier is not None:
                if dernier["type"] == "vocabulaire":
                    voc, sym = vocabulaire(dernier["_lignes"] + texte)
                    dernier["_lignes"] += texte
                    dernier["libelle"] = libelle_vocabulaire(voc, sym)
                    dernier["attributs"] = {"vocabulaire": voc, "symboles": sym}
                elif texte:
                    dernier["libelle"] = joindre([dernier["libelle"]] + texte)
                for niv, st in l["progression"].items():
                    dernier.setdefault("progression", {}).setdefault(niv, st)
                continue
            if not texte or premier.startswith("L’élève apprend") or (sous and joindre(texte) == sous[1]):
                continue
            if premier.startswith(("Vocabulaire", "Symbole")):
                n_vocab += 1
                parent = section["id"] if section else racine
                voc, sym = vocabulaire(texte if premier.startswith("Vocabulaire") else ["Symboles"] + texte[1:])
                dernier = ajouter({
                    "id": f"{parent}.v{n_vocab}", "parent": parent, "type": "vocabulaire",
                    "libelle": libelle_vocabulaire(voc, sym), "ordre": 900 + n_vocab,
                    "progression": l["progression"], "attributs": {"vocabulaire": voc, "symboles": sym},
                    "source": {"fichier": SRC_PDA, "page": l["page"]}, "_lignes": texte,
                })
                continue
            if not m:
                alertes.append(f"p.{l['page']} ligne ignorée : {premier[:60]}")
                continue
            if m["sec"]:
                n_sections += 1
                attributs = {}
                balises = {}
                for niv, t in l["cases"].items():
                    if re.fullmatch(r"(\d(re|e)\s*)+", t):
                        continue  # en-tête 1re 2e 3e…
                    balises.setdefault(CYCLE[niv], []).append(t)
                if balises:
                    attributs["balises"] = {c: " ".join(v) for c, v in balises.items()}
                section = ajouter({
                    "id": f"{racine}.{m['sec'].lower()}", "parent": racine, "type": "section", "code": m["sec"],
                    "libelle": joindre([m["txt"]] + texte[1:]), "ordre": n_sections,
                    "source": {"fichier": SRC_PDA, "page": l["page"]},
                    **({"attributs": attributs} if attributs else {}),
                })
                savoir, n_vocab = None, 0
                continue
            if m["num"]:
                parent = section["id"] if section else racine
                num = int(m["num"])
                attendu = n_savoirs.get(parent, 0) + 1
                if not l["progression"] and num != attendu:
                    continue  # note de bas de page (numérotée 1., 2. sous le tableau)
                if num != attendu:
                    alertes.append(f"p.{l['page']} numérotation : {num} au lieu de {attendu} ({parent})")
                n_savoirs[parent] = num
                src = l["texteLarge"] if l["large"] else texte
                savoir = dernier = ajouter({
                    "id": f"{parent}.{num:02d}", "parent": parent, "type": "savoir", "code": m["num"],
                    "libelle": joindre([ETIQ.match(src[0])["txt"]] + src[1:]), "ordre": num,
                    "source": {"fichier": SRC_PDA, "page": l["page"]},
                    **({"progression": l["progression"]} if l["progression"] else {}),
                })
                continue
            if m["let"]:
                if savoir is None:
                    alertes.append(f"p.{l['page']} sous-élément sans parent : {premier[:60]}")
                    continue
                rang = ord(m["let"]) - ord("a") + 1
                freres = sum(1 for n in noeuds if n["parent"] == savoir["id"])
                if rang != freres + 1:
                    alertes.append(f"p.{l['page']} lettre {m['let']} inattendue sous {savoir['id']}")
                dernier = ajouter({
                    "id": f"{savoir['id']}.{m['let']}", "parent": savoir["id"], "type": "sous-savoir", "code": m["let"],
                    "libelle": joindre([m["txt"]] + texte[1:]), "ordre": rang,
                    "progression": l["progression"], "source": {"fichier": SRC_PDA, "page": l["page"]},
                })

    for n in noeuds:
        n.pop("_lignes", None)
        if n.get("type") in ("savoir", "sous-savoir", "vocabulaire") and not n.get("progression") \
                and not any(c["parent"] == n["id"] for c in noeuds):
            alertes.append(f"{n['id']} : aucune progression lue")
    return noeuds, alertes


def document(noeuds):
    crit = lambda i, lib, bulletin=True, desc=None: {  # noqa: E731
        "id": f"{PID}.crit{i}", "libelle": lib, **({"description": desc} if desc else {}),
        **({} if bulletin else {"auBulletin": False}),
    }
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Mathématique",
            "domaine": "Mathématique, science et technologie",
            "discipline": "Mathématique",
            "ordre": "primaire",
            "niveaux": NIVEAUX,
            "anneePublication": 2009,
            "sources": [
                {"fichier": SRC_PDA, "driveId": "10yrYrwWfdHIWXiUphzQp95f2OxujrRK2", "role": "progression"},
                {"fichier": SRC_CADRE, "driveId": "1mzdkDRwj7YWxprvJpnu6wDQfXZWYZ9ZO", "role": "cadre-evaluation"},
                {"fichier": "PFEQ-mathematique-primaire.pdf", "driveId": "1ov0zh-JHQbVKogwyZynBY9N3fWPmdfsR", "role": "programme"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1, "enonce": "Résoudre une situation-problème mathématique",
             "ponderation": {"prim1": 20, "prim2": 20, "prim3": 30, "prim4": 30, "prim5": 30, "prim6": 30},
             "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3, 4, 5)]},
            {"id": f"{PID}.comp2", "numero": 2, "enonce": "Raisonner à l’aide de concepts et de processus mathématiques",
             "ponderation": {"prim1": 80, "prim2": 80, "prim3": 70, "prim4": 70, "prim5": 70, "prim6": 70},
             "criteres": [f"{PID}.crit{i}" for i in (1, 6, 7, 8)]},
            {"id": f"{PID}.comp3", "numero": 3, "enonce": "Communiquer à l’aide du langage mathématique",
             "auBulletin": False, "criteres": [f"{PID}.crit{i}" for i in (1, 9, 10)]},
        ],
        "criteresEvaluation": [
            crit(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
                 desc="Prise en compte dans la compétence Raisonner"),
            crit(2, "Manifestation, oralement ou par écrit, de la compréhension de la situation-problème"),
            crit(3, "Mobilisation correcte des concepts et processus requis pour produire une solution appropriée"),
            crit(4, "Explicitation (orale ou écrite) des éléments pertinents de la solution"),
            crit(5, "Explicitation adéquate (orale ou écrite) de la validation de la solution", bulletin=False),
            crit(6, "Analyse adéquate de la situation d’application"),
            crit(7, "Application adéquate des processus requis"),
            crit(8, "Justification correcte d’actions ou d’énoncés à l’aide de concepts et de processus mathématiques"),
            crit(9, "Interprétation correcte d’un message (oral ou écrit) à l’aide du langage mathématique", bulletin=False),
            crit(10, "Production correcte d’un message (oral ou écrit) à l’aide du langage mathématique", bulletin=False),
        ],
        "typesNoeuds": [
            {"type": "champ", "etiquette": "Champ", "evaluable": True},
            {"type": "sous-champ", "etiquette": "Sous-champ", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
            {"type": "savoir", "etiquette": "Savoir", "evaluable": True},
            {"type": "sous-savoir", "etiquette": "Précision", "evaluable": True},
            {"type": "vocabulaire", "etiquette": "Vocabulaire et symboles", "evaluable": True},
        ],
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, alertes = construire(sys.argv[1])
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
