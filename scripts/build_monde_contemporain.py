"""Construit data/secondaire/univers-social/monde-contemporain.json (programme à 2 unités)
à partir du PDF « Précision des apprentissages – Monde contemporain – 2 unités » (2017).

Usage : python3 scripts/build_monde_contemporain.py <precision.pdf> <sortie.json>
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from extract_precision import texte_pdf, lire_liste, verifier  # noqa: E402

PID = "sec-monde-contemporain"
SRC_PREC = "PFEQ-precision-apprentissages-monde-contemporain-2-unites-secondaire.pdf"
SRC_PROG = "PFEQ-monde-contemporain-2-unites-secondaire.pdf"
SRC_CADRE = "PFEQ-cadre-evaluation-monde-contemporain-secondaire.pdf"
THEMES = ["Population", "Richesse", "Tensions et conflits"]
BRUITS = {"Monde contemporain, 5e secondaire", "2 unités"}


def joindre(t):
    return re.sub(r"\s+", " ", t).strip()


def construire(pdf):
    lignes = texte_pdf(pdf)
    debuts = []
    for t in THEMES:
        # le titre du thème est seul sur sa ligne, après la table des matières (qui a des points de conduite)
        debuts.append(next(i for i, (_, l) in enumerate(lignes) if l == t and i > 60))
    debuts.append(len(lignes))

    noeuds, problemes = [], []
    for t_idx, titre in enumerate(THEMES, start=1):
        bloc = lignes[debuts[t_idx - 1]:debuts[t_idx]]
        intro = joindre(" ".join(l for _, l in bloc[:40]))
        m_enjeu = re.search(r"L’enjeu à l’étude est (.+?) ou (.+?)\. C’est sous l’angle d’entrée (.+?) que", intro)
        m_conc = re.search(r"concepts suivants : (.+?)\.", intro)
        tid = f"{PID}.t{t_idx}"
        noeuds.append({
            "id": tid, "parent": None, "type": "theme", "libelle": titre, "ordre": t_idx,
            "progression": {"sec5": "prescrit"},
            "attributs": {"angleEntree": m_enjeu[3], "enjeux": [m_enjeu[1], m_enjeu[2]]},
            "source": {"fichier": SRC_PREC, "page": bloc[0][0]},
        })
        for c_idx, c in enumerate(m_conc[1].split(", "), start=1):
            noeuds.append({"id": f"{tid}.c{c_idx}", "parent": tid, "type": "concept", "libelle": c,
                           "ordre": 900 + c_idx, "source": {"fichier": SRC_PREC, "page": bloc[0][0]}})

        sections = lire_liste(bloc, BRUITS)
        problemes += [f"{titre} : {p}" for p in verifier(sections)]
        for s in sections:
            sid = f"{tid}.s{int(s['num']):02d}"
            noeuds.append({"id": sid, "parent": tid, "type": "section", "code": s["num"],
                           "libelle": joindre(s["titre"]), "ordre": int(s["num"]),
                           "source": {"fichier": SRC_PREC, "page": s["page"]}})
            for ss in s["sous"]:
                ssid = f"{sid}.{int(ss['num'].split('.')[1]):02d}"
                noeuds.append({"id": ssid, "parent": sid, "type": "sous-section", "code": ss["num"],
                               "libelle": joindre(ss["titre"]), "ordre": int(ss["num"].split(".")[1]),
                               "source": {"fichier": SRC_PREC, "page": ss["page"]}})
                for k, (lettre, txt, page) in enumerate(ss["items"], start=1):
                    noeuds.append({"id": f"{ssid}.{lettre}", "parent": ssid, "type": "connaissance", "code": lettre,
                                   "libelle": joindre(txt), "ordre": k, "source": {"fichier": SRC_PREC, "page": page}})
            for k, (lettre, txt, page) in enumerate(s["items"], start=1):
                noeuds.append({"id": f"{sid}.{lettre}", "parent": sid, "type": "connaissance", "code": lettre,
                               "libelle": joindre(txt), "ordre": k, "source": {"fichier": SRC_PREC, "page": page}})
    return noeuds, problemes


def document(noeuds):
    ops = [
        "Situer dans le temps et dans l’espace",
        "Établir des faits",
        "Caractériser une réalité liée à un problème mondial",
        "Établir des comparaisons",
        "Déterminer des facteurs explicatifs et des conséquences",
        "Mettre en relation des faits",
        "Établir des liens de causalité",
    ]
    sf = [{"id": f"{PID}.op{i}", "libelle": l} for i, l in enumerate(ops, start=1)]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Monde contemporain (2 unités)",
            "domaine": "Univers social",
            "discipline": "Monde contemporain",
            "ordre": "secondaire",
            "cycle": 2,
            "niveaux": ["sec5"],
            "anneePublication": 2017,
            "sources": [
                {"fichier": SRC_PREC, "driveId": "1TuBIHxvJSvKYXLLRVYJSiLaTJtJ7b9hk", "role": "precision"},
                {"fichier": SRC_PROG, "driveId": "1HIuZmj79gAKkMfcrevvLz5WJdIdd75x3", "role": "programme"},
                {"fichier": SRC_CADRE, "driveId": "1h327ef_UPEmwMVIFiVj7wjwkFH7x5dLo", "role": "cadre-evaluation"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1, "enonce": "Interpréter un problème du monde contemporain",
             "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3)]},
            {"id": f"{PID}.comp2", "numero": 2, "enonce": "Prendre position sur un enjeu du monde contemporain",
             "criteres": [f"{PID}.crit{i}" for i in (1, 2, 4)]},
        ],
        "criteresEvaluation": [
            {"id": f"{PID}.crit1", "libelle": "Maîtrise des connaissances ciblées à l’intérieur du contenu de formation du programme"},
            {"id": f"{PID}.crit2", "libelle": "Utilisation appropriée de connaissances",
             "description": "Réalisation des opérations intellectuelles", "savoirFaire": [s["id"] for s in sf]},
            {"id": f"{PID}.crit3", "libelle": "Rigueur du raisonnement",
             "description": "Explication d’un problème du monde contemporain"},
            {"id": f"{PID}.crit4", "libelle": "Expression d’une opinion fondée",
             "description": "Argumentation permettant de défendre une position sur un enjeu du monde contemporain"},
            {"id": f"{PID}.crit5", "libelle": "Techniques utilisées en monde contemporain", "auBulletin": False},
        ],
        "savoirFaire": sf,
        "typesNoeuds": [
            {"type": "theme", "etiquette": "Thème", "evaluable": True},
            {"type": "concept", "etiquette": "Concept prescrit", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
            {"type": "sous-section", "etiquette": "Sous-section", "evaluable": True},
            {"type": "connaissance", "etiquette": "Connaissance", "evaluable": True},
        ],
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, problemes = construire(sys.argv[1])
    for p in problemes:
        print("ALERTE", p, file=sys.stderr)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(problemes)} alertes")
