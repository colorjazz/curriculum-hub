"""Construit data/secondaire/univers-social/education-financiere.json
à partir du PDF du programme Éducation financière (sections « Précision des apprentissages »)
et du cadre d'évaluation.

Usage : python3 scripts/build_education_financiere.py <programme.pdf> <sortie.json>
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from extract_precision import texte_pdf, lire_liste, verifier  # noqa: E402

PID = "sec-education-financiere"
SRC_PROG = "PFEQ-education-financiere-secondaire.pdf"
SRC_CADRE = "PFEQ-cadre-evaluation-education-financiere.pdf"
ENJEUX = ["Consommer des biens et des services", "Intégrer le monde du travail", "Poursuivre des études"]
BRUITS = {"Éducation financière", "Programme de formation de l’école québécoise", "Domaine de l’univers social",
          "Enjeu financier", "Précision des apprentissages", "Précision des apprentissages des apprentissages"} | set(ENJEUX)


def joindre(t):
    return re.sub(r"\s+", " ", t).strip()


def construire(pdf):
    lignes = texte_pdf(pdf)
    texte = [l for _, l in lignes]
    noeuds, problemes = [], []
    for e_idx, enjeu in enumerate(ENJEUX, start=1):
        # page de présentation : « Enjeu financier / <titre> / Concepts : … »
        i_conc = next(i for i, l in enumerate(texte) if l.startswith("Concepts :") and enjeu in texte[i - 3:i])
        concepts = texte[i_conc].split(":", 1)[1].strip().split(", ")
        # liste : de l'en-tête « Précision des apprentissages » suivant jusqu'au prochain enjeu ou aux références
        debut = next(i for i in range(i_conc, len(texte)) if texte[i].startswith("Précision des apprentissages"))
        fin = next((i for i in range(debut + 1, len(texte)) if texte[i].startswith("Concepts :") or texte[i] == "Références"),
                   len(texte))
        eid = f"{PID}.e{e_idx}"
        noeuds.append({"id": eid, "parent": None, "type": "enjeu", "libelle": enjeu, "ordre": e_idx,
                       "progression": {"sec5": "prescrit"}, "source": {"fichier": SRC_PROG, "page": lignes[i_conc][0]}})
        for c_idx, c in enumerate(concepts, start=1):
            noeuds.append({"id": f"{eid}.c{c_idx}", "parent": eid, "type": "concept", "libelle": c,
                           "ordre": 900 + c_idx, "source": {"fichier": SRC_PROG, "page": lignes[i_conc][0]}})
        sections = lire_liste(lignes[debut:fin], BRUITS)
        problemes += [f"{enjeu} : {p}" for p in verifier(sections)]
        for s in sections:
            sid = f"{eid}.s{int(s['num']):02d}"
            noeuds.append({"id": sid, "parent": eid, "type": "section", "code": s["num"], "libelle": joindre(s["titre"]),
                           "ordre": int(s["num"]), "source": {"fichier": SRC_PROG, "page": s["page"]}})
            for k, (lettre, txt, page) in enumerate(s["items"], start=1):
                noeuds.append({"id": f"{sid}.{lettre}", "parent": sid, "type": "connaissance", "code": lettre,
                               "libelle": joindre(txt), "ordre": k, "source": {"fichier": SRC_PROG, "page": page}})
    return noeuds, problemes


def document(noeuds):
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Éducation financière",
            "domaine": "Univers social",
            "discipline": "Éducation financière",
            "ordre": "secondaire",
            "cycle": 2,
            "niveaux": ["sec5"],
            "sources": [
                {"fichier": SRC_PROG, "driveId": "1IWZ_qZ1sv3cY7kyE0RFIQaim_gVoMAew", "role": "programme"},
                {"fichier": SRC_CADRE, "driveId": "1wJ3XMxTo1J4KubM3288wcUpL8gslbwWQ", "role": "cadre-evaluation"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1, "enonce": "Prendre position sur un enjeu financier",
             "ponderation": {"sec5": 100}, "criteres": [f"{PID}.crit1", f"{PID}.crit2"]},
        ],
        "criteresEvaluation": [
            {"id": f"{PID}.crit1", "libelle": "Maîtrise des connaissances",
             "description": "Connaissances présentées dans les sections Précision des apprentissages"},
            {"id": f"{PID}.crit2", "libelle": "Justification appropriée du choix",
             "description": "Explication qui présente des avantages de l’option choisie et des inconvénients des autres options associées à la situation."},
        ],
        "typesNoeuds": [
            {"type": "enjeu", "etiquette": "Enjeu financier", "evaluable": True},
            {"type": "concept", "etiquette": "Concept", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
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
