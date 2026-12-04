"""Construit data/secondaire/univers-social/histoire-quebec-canada.json
à partir du texte extrait du PDF du programme (PFEQ, 2017) et du cadre d'évaluation.

Usage : python3 scripts/build_histoire.py <texte_programme.txt> <sortie.json>
"""
import json
import re
import sys

SRC_PROG = "PFEQ-histoire-quebec-canada-secondaire.pdf"
SRC_CADRE = "PFEQ-cadre-evaluation-histoire-quebec-canada-secondaire.pdf"
PID = "sec-hqc"
# Les pages sont celles du PDF (pour ouvrir le fichier à la bonne page), pas les numéros imprimés :
# dans ce programme, page PDF = page imprimée + 4.
DECALAGE = 4

# Les 8 périodes, dans l'ordre du programme (schémas « Structure du programme »).
# Les concepts particuliers viennent des schémas des pages 20 et 41 (3 par période).
PERIODES = [
    ("sec3", "Des origines à 1608", None, 1608, "L’expérience des Autochtones et le projet de colonie", ["Alliance", "Échange", "Environnement"]),
    ("sec3", "1608-1760", 1608, 1760, "L’évolution de la société coloniale sous l’autorité de la métropole française", ["Adaptation", "Évangélisation", "Mercantilisme"]),
    ("sec3", "1760-1791", 1760, 1791, "La Conquête et le changement d’empire", ["Allégeance", "Assimilation", "Constitution"]),
    ("sec3", "1791-1840", 1791, 1840, "Les revendications et les luttes nationales", ["Bourgeoisie", "Nationalisme", "Parlementarisme"]),
    ("sec4", "1840-1896", 1840, 1896, "La formation du régime fédéral canadien", ["Fédéralisme", "Industrialisation", "Migration"]),
    ("sec4", "1896-1945", 1896, 1945, "Les nationalismes et l’autonomie du Canada", ["Impérialisme", "Libéralisme", "Urbanisation"]),
    ("sec4", "1945-1980", 1945, 1980, "La modernisation du Québec et la Révolution tranquille", ["État-providence", "Féminisme", "Laïcisation"]),
    ("sec4", "De 1980 à nos jours", 1980, None, "Les choix de société dans le Québec contemporain", ["Néolibéralisme", "Société civile", "Souverainisme"]),
]

ITEM_RE = re.compile(r"(?:^|(?<=\s))([a-z])\.\s")
HEADER = "Programme de formation de l’école québécoise"


def blocs_section(texte, debut):
    """Blocs (séparés par des lignes vides) d'une section « Précision des connaissances »."""
    fin_candidats = [texte.find(m, debut + 30) for m in ("Période Réalité sociale", "Structure du programme", "Annexe 1")]
    fin = min(f for f in fin_candidats if f > 0)
    return [b.strip() for b in texte[debut:fin].split("\n\n") if b.strip()]


def parse_section(blocs):
    """Retourne [(theme, page, [libellés])]. Les numéros de page isolés marquent la fin d'une page."""
    blocs = [b for b in blocs if not b.startswith(HEADER)]
    blocs = blocs[2:]  # « Précision des connaissances » + ligne d'en-tête de la période
    themes, en_attente = [], []
    courant = None
    for i, b in enumerate(blocs):
        if b.isdigit():
            for t in en_attente:
                t[1] = int(b) + DECALAGE
            en_attente = []
            continue
        suivant = next((x for x in blocs[i + 1:] if not x.isdigit() and not x.startswith(HEADER)), "")
        est_theme = (not b[0].islower()) and not ITEM_RE.search(b) and suivant.startswith("a. ")
        if est_theme:
            courant = [b, None, ""]
            themes.append(courant)
            en_attente.append(courant)
        else:
            # bloc d'éléments ou suite d'un bloc coupé par la mise en page
            sep = "" if courant[2].endswith("-") else " "
            courant[2] = (courant[2] + sep + b).strip()
    sortie = []
    for titre, page, brut in themes:
        brut = re.sub(r"\s+", " ", brut)
        morceaux = ITEM_RE.split(brut)[1:]  # [lettre, texte, lettre, texte, ...]
        items = [(morceaux[k], morceaux[k + 1].strip()) for k in range(0, len(morceaux), 2)]
        lettres = "".join(l for l, _ in items)
        attendu = "abcdefghijklmnopqrstuvwxyz"[: len(items)]
        if lettres != attendu:
            raise ValueError(f"Séquence brisée dans « {titre} » : {lettres}")
        sortie.append((titre, page, items))
    return sortie


def construire(texte):
    debuts = [m.start() for m in re.finditer("Précision des connaissances\n", texte)]
    assert len(debuts) == len(PERIODES), f"{len(debuts)} sections trouvées, 8 attendues"

    noeuds = []
    for p_idx, ((niv, libelle, debut, fin, realite, concepts), pos) in enumerate(zip(PERIODES, debuts), start=1):
        pid = f"{PID}.p{p_idx}"
        attributs = {"realiteSociale": realite}
        if debut is not None:
            attributs["debut"] = debut
        if fin is not None:
            attributs["fin"] = fin
        noeuds.append({
            "id": pid, "parent": None, "type": "periode", "libelle": libelle, "ordre": p_idx,
            "progression": {niv: "prescrit"}, "attributs": attributs,
            "source": {"fichier": SRC_PROG, "page": (20 if niv == "sec3" else 41) + DECALAGE},
        })
        for c_idx, c in enumerate(concepts, start=1):
            noeuds.append({
                "id": f"{pid}.c{c_idx}", "parent": pid, "type": "concept", "libelle": c, "ordre": c_idx,
                "source": {"fichier": SRC_PROG, "page": (20 if niv == "sec3" else 41) + DECALAGE},
            })
        for t_idx, (titre, page, items) in enumerate(parse_section(blocs_section(texte, pos)), start=1):
            tid = f"{pid}.t{t_idx:02d}"
            noeuds.append({
                "id": tid, "parent": pid, "type": "theme", "libelle": titre, "ordre": t_idx,
                "source": {"fichier": SRC_PROG, "page": page},
            })
            for i_idx, (lettre, lib) in enumerate(items, start=1):
                noeuds.append({
                    "id": f"{tid}.{lettre}", "parent": tid, "type": "connaissance", "code": lettre,
                    "libelle": lib, "ordre": i_idx, "source": {"fichier": SRC_PROG, "page": page},
                })

    sf = [
        "Situer dans le temps et dans l’espace",
        "Établir des faits",
        "Dégager des différences et des similitudes",
        "Déterminer des causes et des conséquences",
        "Déterminer des changements et des continuités",
        "Mettre en relation des faits",
        "Établir des liens de causalité",
    ]
    savoir_faire = [{"id": f"{PID}.op{i}", "libelle": l} for i, l in enumerate(sf, start=1)]

    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Histoire du Québec et du Canada",
            "domaine": "Univers social",
            "discipline": "Histoire",
            "ordre": "secondaire",
            "cycle": 2,
            "niveaux": ["sec3", "sec4"],
            "heuresParAnnee": 100,
            "anneePublication": 2017,
            "sources": [
                {"fichier": SRC_PROG, "driveId": "181S3Zl00999NjK5qdu_Lvb6-qyEmid6f", "role": "programme"},
                {"fichier": SRC_CADRE, "driveId": "1jDG-a5DbcihZQUnSpqPw-RC8qGl91ICM", "role": "cadre-evaluation"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1, "enonce": "Caractériser une période de l’histoire du Québec et du Canada",
             "criteres": [f"{PID}.crit1", f"{PID}.crit2", f"{PID}.crit3"]},
            {"id": f"{PID}.comp2", "numero": 2, "enonce": "Interpréter une réalité sociale",
             "criteres": [f"{PID}.crit1", f"{PID}.crit2", f"{PID}.crit4"]},
        ],
        "criteresEvaluation": [
            {"id": f"{PID}.crit1", "libelle": "Maîtrise des connaissances",
             "description": "Acquisition des connaissances présentées dans la section intitulée Contenu de formation"},
            {"id": f"{PID}.crit2", "libelle": "Utilisation appropriée de connaissances",
             "description": "Réalisation des opérations intellectuelles",
             "savoirFaire": [s["id"] for s in savoir_faire]},
            {"id": f"{PID}.crit3", "libelle": "Représentation cohérente d’une période de l’histoire du Québec et du Canada",
             "description": "Description mettant en évidence des éléments culturels, économiques, politiques, sociaux et territoriaux d’une partie ou de l’ensemble d’une période de l’histoire du Québec et du Canada"},
            {"id": f"{PID}.crit4", "libelle": "Rigueur de l'interprétation",
             "description": "Explication mettant en évidence des transformations culturelles, économiques, politiques, sociales et territoriales d’une réalité sociale"},
        ],
        "savoirFaire": savoir_faire,
        "typesNoeuds": [
            {"type": "periode", "etiquette": "Période", "evaluable": True},
            {"type": "concept", "etiquette": "Concept particulier", "evaluable": True},
            {"type": "theme", "etiquette": "Thème", "evaluable": True},
            {"type": "connaissance", "etiquette": "Connaissance", "evaluable": True},
            {"type": "concept-commun", "etiquette": "Concept commun", "evaluable": True},
        ],
        "noeuds": noeuds + concepts_communs(),
    }


def concepts_communs():
    """Concepts communs à tout l'univers social, valables pour les deux années."""
    return [{
        "id": f"{PID}.cc{i}", "parent": None, "type": "concept-commun", "libelle": c, "ordre": 100 + i,
        "progression": {"sec3": "prescrit", "sec4": "prescrit"},
        "source": {"fichier": SRC_PROG, "page": 20 + DECALAGE},
    } for i, c in enumerate(["culture", "économie", "pouvoir", "société", "territoire"], start=1)]


if __name__ == "__main__":
    texte = open(sys.argv[1], encoding="utf-8").read()
    doc = construire(texte)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
