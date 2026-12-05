"""Construit les programmes de sciences du 2e cycle autres que ST/STE, avec le même lecteur que
build_science_technologie.py :
- applications-technologiques-scientifiques.json : ATS (sec3, sec4) et SE (sec4), avec le rappel ST 1er cycle
- chimie.json et physique.json : programmes optionnels de 5e secondaire, avec les préalables
  vus en ATS, ATS-SE, ST et ST-STE

Usage : python3 scripts/build_sciences_optionnelles.py <ats|chimie|physique> <pda.pdf> <sortie.json>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build_science_technologie as st  # noqa: E402

COL_ST = (433, [(434, 452), (453, 471), (471, 489), (489, 507), (507, 537)])

CONFIGS = {
    "ats": {
        "pid": "sec-ats-se",
        "src": "PFEQ-progression-apprentissages-applications-technologiques-scientifiques-secondaire.pdf",
        "drive": "1S9ZDxB4ScWFeGNO9AVTZns-GCvFm7jeK",
        "titre": "Applications technologiques et scientifiques (ATS) et Science et environnement (SE)",
        "discipline": "Science et technologie, parcours de formation générale appliquée",
        "niveaux": ["sec1", "sec2", "sec3", "sec4"],
        "parcours": ["ATS", "SE"],
        # colonnes : ST 1re et 2e (1er cycle, commun), ATS 3e et 4e, SE 4e
        "cles": ["sec1", "sec2", "ATS:sec3", "ATS:sec4", "SE:sec4"],
        "geometrie": COL_ST,
        "decoupage": [
            (range(6, 17), "mat", "L’univers matériel"),
            (range(17, 26), "viv", "L’univers vivant"),
            (range(26, 31), "ter", "La Terre et l’espace"),
            (range(31, 40), "tec", "L’univers technologique"),
            (range(40, 44), "tech", "Techniques"),
            (range(44, 46), "strat", "Stratégies"),
        ],
        # stratégies : colonne « Primaire » (lettre P) avant les années
        "pages_speciales": {p: ((414, [(414, 433)] + COL_ST[1]),
                                ["primaire", "sec1", "sec2", "ATS:sec3", "ATS:sec4", "SE:sec4"]) for p in (44, 45)},
        "losange": "atsSeulement",
        "prealables": False,
        "cadres": [("PFEQ-cadre-evaluation-applications-technologiques-scientifiques-secondaire.pdf", "1JzhyJqHr3mEnRA8hh-EcHAv1RtoUvXCE"),
                   ("PFEQ-cadre-evaluation-science-environnement-secondaire.pdf", "1kaVUgDjVgBh0_tAL5P_BVnSWUlJjlTas")],
        "comp": ("Chercher des réponses ou des solutions à des problèmes d’ordre scientifique ou technologique",
                 "Mettre à profit ses connaissances scientifiques et technologiques",
                 "Communiquer à l’aide des langages utilisés en science et en technologie"),
        "ponderation": ["sec3", "sec4"],
        "note_comp": "En SE : « … d’ordre scientifique », « Mettre à profit ses connaissances scientifiques », « Communiquer à l’aide du langage scientifique ».",
    },
    "chimie": {
        "pid": "sec-chimie",
        "src": "PFEQ-progression-apprentissages-chimie-secondaire.pdf",
        "drive": "1LkClJ_AtNf1z_2og8a9uK7ok4MocachX",
        "titre": "Chimie (programme optionnel de 5e secondaire)",
        "discipline": "Chimie",
        "niveaux": ["sec5"],
        "parcours": ["ATS", "ATS-SE", "ST", "ST-STE"],
        # colonnes : préalables ATS 3e, ATS-SE 4e, ST 3e, ST-STE 4e, puis chimie 5e
        "cles": ["ATS:sec3", "ATS-SE:sec4", "ST:sec3", "ST-STE:sec4", "sec5"],
        "geometrie": (424, [(425, 449), (449, 472), (472, 494), (494, 515), (515, 537)]),
        "decoupage": [
            (range(6, 8), "gaz", "Gaz"),
            (range(8, 10), "ene", "Aspect énergétique des transformations"),
            (range(10, 12), "vit", "Vitesse de réaction"),
            (range(12, 15), "equ", "Équilibre chimique"),
            (range(15, 17), "tech", "Techniques"),
            (range(17, 19), "strat", "Stratégies"),
        ],
        "pages_speciales": {p: ((406, [(406, 425), (425, 449), (449, 472), (472, 494), (494, 515), (515, 537)]),
                                ["sec2", "ATS:sec3", "ATS-SE:sec4", "ST:sec3", "ST-STE:sec4", "sec5"]) for p in (17, 18)},
        "losange": "propreAuProgramme",
        "prealables": True,
        "cadres": [("PFEQ-cadre-evaluation-chimie-secondaire.pdf", "1pTid7Ms_tu14BRvzCJRAb08-wqMYz6g-")],
        "comp": ("Chercher des réponses ou des solutions à des problèmes relevant de la chimie",
                 "Mettre à profit ses connaissances en chimie",
                 "Communiquer sur des questions de chimie à l’aide des langages utilisés en science et en technologie"),
        "ponderation": ["sec5"],
    },
    "physique": {
        "pid": "sec-physique",
        "src": "PFEQ-progression-apprentissages-physique-secondaire.pdf",
        "drive": "1sqb1-UiNJPEmXYzY13y2gq4j6vMPqCx4",
        "titre": "Physique (programme optionnel de 5e secondaire)",
        "discipline": "Physique",
        "niveaux": ["sec5"],
        "parcours": ["ATS", "ATS-SE", "ST", "ST-STE"],
        "cles": ["ATS:sec3", "ATS-SE:sec4", "ST:sec3", "ST-STE:sec4", "sec5"],
        "geometrie": (421, [(422, 446), (446, 469), (469, 490), (490, 511), (511, 537)]),
        "decoupage": [
            (range(6, 8), "cin", "Cinématique"),
            (range(8, 10), "dyn", "Dynamique"),
            (range(10, 12), "ene", "Transformation de l’énergie"),
            (range(12, 14), "opt", "Optique géométrique"),
            (range(14, 15), "tech", "Techniques"),
            (range(15, 17), "strat", "Stratégies"),
        ],
        "pages_speciales": {p: ((402, [(402, 421), (421, 446), (446, 469), (469, 490), (490, 511), (511, 537)]),
                                ["sec2", "ATS:sec3", "ATS-SE:sec4", "ST:sec3", "ST-STE:sec4", "sec5"]) for p in (15, 16)},
        "losange": "propreAuProgramme",
        "prealables": True,
        "cadres": [("PFEQ-cadre-evaluation-physique-secondaire.pdf", "1PVjfCXDHCTIWL_zozb0YVltEwOcM-WvV")],
        "comp": ("Chercher des réponses ou des solutions à des problèmes relevant de la physique",
                 "Mettre à profit ses connaissances en physique",
                 "Communiquer sur des questions de physique à l’aide des langages utilisés en science et en technologie"),
        "ponderation": ["sec5"],
    },
}


def document(noeuds, cfg):
    pid = cfg["pid"]
    c = lambda i, lib, **kw: {"id": f"{pid}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    comp1, comp2, comp3 = cfg["comp"]
    pond = cfg["ponderation"]
    compet = [
        {"id": f"{pid}.comp1", "numero": 1, "enonce": comp1, "composantes": ["Volet pratique, évalué avec la compétence 3"],
         "ponderation": {n: 40 for n in pond}, "criteres": [f"{pid}.crit{i}" for i in (1, 2, 3, 4, 5)]},
        {"id": f"{pid}.comp2", "numero": 2, "enonce": comp2, "composantes": ["Volet théorique, évalué avec la compétence 3"],
         "ponderation": {n: 60 for n in pond}, "criteres": [f"{pid}.crit{i}" for i in (6, 7, 8, 9)]},
        {"id": f"{pid}.comp3", "numero": 3, "enonce": comp3,
         "composantes": ["Évaluée avec les compétences 1 et 2"] + ([cfg["note_comp"]] if cfg.get("note_comp") else []),
         "criteres": [f"{pid}.crit{i}" for i in (2, 3, 4, 5, 6, 7, 8, 9)]},
    ]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": pid, "titre": cfg["titre"], "domaine": "Mathématique, science et technologie",
            "discipline": cfg["discipline"], "ordre": "secondaire", "niveaux": cfg["niveaux"],
            "parcours": cfg["parcours"], "anneePublication": 2011,
            "sources": [{"fichier": cfg["src"], "driveId": cfg["drive"], "role": "progression"}]
                       + [{"fichier": f, "driveId": d, "role": "cadre-evaluation"} for f, d in cfg["cadres"]],
        },
        "competences": compet,
        "criteresEvaluation": [
            c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages (volet pratique)",
              description="Techniques; les stratégies font l’objet d’une rétroaction seulement"),
            c(2, "Représentation adéquate de la situation"),
            c(3, "Élaboration d’un plan d’action pertinent"),
            c(4, "Mise en œuvre adéquate du plan d’action"),
            c(5, "Élaboration d’explications, de solutions ou de conclusions pertinentes"),
            c(6, "Maîtrise des connaissances ciblées par la progression des apprentissages (volet théorique)",
              description="Les stratégies font l’objet d’une rétroaction seulement"),
            c(7, "Interprétation appropriée de la problématique"),
            c(8, "Utilisation pertinente des connaissances" + (" scientifiques et technologiques" if pid == "sec-ats-se"
                                                              else " en " + cfg["discipline"].lower())),
            c(9, "Production adéquate d’explications ou de solutions" if pid == "sec-ats-se" else "Production adéquate d’explications"),
        ],
        "typesNoeuds": [
            {"type": "univers", "etiquette": "Univers" if pid == "sec-ats-se" else "Thème", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
            {"type": "regroupement", "etiquette": "Regroupement", "evaluable": False},
            {"type": "sous-section", "etiquette": "Sous-section", "evaluable": True},
            {"type": "concept", "etiquette": "Concept", "evaluable": True},
            {"type": "sous-concept", "etiquette": "Sous-concept", "evaluable": True},
            {"type": "prealable", "etiquette": "Concept préalable (programme antérieur)", "evaluable": True},
            {"type": "enonce", "etiquette": "Énoncé", "evaluable": True},
        ],
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    cfg = CONFIGS[sys.argv[1]]
    noeuds, alertes = st.construire(sys.argv[2], cfg)
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(document(noeuds, cfg), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
