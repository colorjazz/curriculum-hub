"""Construit ressources/primaire/francais/liste-orthographique.json à partir de la Liste orthographique,
document de référence (MEES, 2019), section 2.3.2 « Liste orthographique pour les six années du primaire ».

Usage : python3 scripts/build_liste_orthographique.py <liste.pdf> <sortie.json>

Chaque case de la colonne Mot donne une entrée :
  mot (première ligne), formes (lignes suivantes : formes conjuguées, féminin, pluriel, variantes),
  classe (ex. « n. m. », « v. »; entre parenthèses : classe pas à l'étude cette année-là), annee (prim1 à prim6).
Une forme entre parenthèses (ex. « (ces) ») est à observer, mais sa maîtrise n'est pas attendue au terme de l'année :
elle est marquée attendue: false. « OR » signale l'orthographe rectifiée.

Attention : le Programme de français du primaire de 2026 précise que plusieurs mots de cette liste
(parue en 2014) ont été redistribués entre les années. Cette répartition est celle du document de 2019.
"""
import json
import os
import re
import sys

import pdfplumber

ANNEES = {"1re": "prim1", "2e": "prim2", "3e": "prim3", "4e": "prim4", "5e": "prim5", "6e": "prim6"}
SRC = "Liste-orthographique-document-reference.pdf"


def lignes(mots):
    mots = sorted(mots, key=lambda w: (round(w["top"]), w["x0"]))
    sortie = []
    for w in mots:
        if sortie and abs(sortie[-1][-1]["top"] - w["top"]) <= 3:
            sortie[-1].append(w)
        else:
            sortie.append([w])
    res = []
    for l in sortie:
        l.sort(key=lambda w: w["x0"])
        t = ""
        for i, w in enumerate(l):
            colle = i and w.get("size", 10) < l[0].get("size", 10) - 1.5 and w["x0"] - l[i - 1]["x1"] < 1.5
            t += ("" if i == 0 or colle else " ") + w["text"]  # exposant collé (ex. « no », « 1er »)
        res.append((l[0]["x0"], t))
    return res


def extraire(pdf_path, pages):
    pdf = pdfplumber.open(pdf_path)
    entrees, alertes = [], []
    for no in pages:
        page = pdf.pages[no - 1]
        mots = page.extract_words(extra_attrs=["size"])
        classes = [w for w in mots if w["text"] == "Classe"]
        annees = [w for w in mots if w["text"] == "Année"]
        for c in classes:
            a = min((w for w in annees if w["x0"] > c["x0"]), key=lambda w: w["x0"] - c["x0"], default=None)
            if a is None:
                continue
            x_mot0 = c["x0"] - 115
            x_classe, x_annee, x_fin = c["x0"] - 9, a["x0"] - 3, a["x1"] + 12
            haut_tableau = a["bottom"] + 4
            ys = sorted({round(e["top"], 1) for e in page.horizontal_edges
                         if e["x1"] - e["x0"] > 30 and e["x0"] < x_classe - 5 and e["x1"] > x_mot0 + 30
                         and e["top"] > haut_tableau - 6})
            for haut, bas in zip(ys, ys[1:]):
                if bas - haut < 5:
                    continue
                dans = [w for w in mots if haut <= (w["top"] + w["bottom"]) / 2 < bas]
                col_mot = [w for w in dans if x_mot0 <= w["x0"] < x_classe]
                col_classe = [w for w in dans if x_classe <= w["x0"] < x_annee]
                col_annee = [w for w in dans if x_annee <= w["x0"] < x_fin]
                if not col_mot:
                    continue
                lm = lignes(col_mot)
                annee = "".join(w["text"] for w in sorted(col_annee, key=lambda w: w["x0"]))
                annee = re.sub(r"\s", "", annee)
                if annee not in ANNEES:
                    alertes.append(f"p.{no} année illisible « {annee} » pour {lm[0][1]}")
                    continue
                classe = " / ".join(t for _, t in lignes(col_classe)).replace(" / /", " /")
                classe = re.sub(r"\s*/\s*/\s*", " / ", classe)
                x_base = lm[0][0]
                formes = []
                for x, t in lm[1:]:
                    attendue = not (t.startswith("(") and t.endswith(")"))
                    formes.append({"forme": t.strip("()"), "attendue": attendue, "retrait": x > x_base + 4})
                mot = lm[0][1]
                e = {"mot": re.sub(r"\s*OR$", "", mot).rstrip(" /").strip(), "classe": classe, "annee": ANNEES[annee],
                     "page": no}
                if mot.endswith("OR") or any(f["forme"].endswith("OR") for f in formes):
                    e["orthographeRectifiee"] = True
                for f in formes:
                    f["forme"] = re.sub(r"\s*OR$", "", f["forme"]).strip()
                if formes:
                    e["formes"] = [{k: v for k, v in f.items() if k != "retrait" and (k != "attendue" or not v)}
                                   for f in formes]
                entrees.append(e)
    return entrees, alertes


if __name__ == "__main__":
    pdf = sys.argv[1]
    n = len(pdfplumber.open(pdf).pages)
    # section 2.3.2 : du titre jusqu'à « 2.3.3 Mots à travailler en 1re année »
    debut = fin = None
    with pdfplumber.open(pdf) as d:
        for i, p in enumerate(d.pages, start=1):
            t = p.extract_text() or ""
            if debut is None and "2.3.2" in t and "six années" in t and i > 10:
                debut = i
            if debut and i > debut and "2.3.3" in t:
                fin = i - 1
                break
    entrees, alertes = extraire(pdf, range(debut, fin + 1))
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    compte = {}
    for e in entrees:
        compte[e["annee"]] = compte.get(e["annee"], 0) + 1
    doc = {
        "titre": "Liste orthographique – Français, langue d’enseignement, primaire",
        "source": {"fichier": SRC, "annee": 2019, "pages": [debut, fin]},
        "note": "Répartition par année du document de référence de 2019 (liste parue en 2014). Le Programme de "
                "français du primaire de 2026 indique que plusieurs mots ont été redistribués entre les années; "
                "il prescrit 2 700 mots (160, 260, 400, 500, 690 et 690 de la 1re à la 6e année).",
        "legende": {
            "classe": "Entre parenthèses : classe de mot pas à l’étude cette année-là",
            "formes.attendue": "false : forme à observer, dont la maîtrise n’est pas attendue au terme de l’année",
            "orthographeRectifiee": "Le mot a aussi une graphie rectifiée (OR)",
        },
        "parAnnee": dict(sorted(compte.items())),
        "mots": entrees,
    }
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"pages {debut}-{fin} : {len(entrees)} entrées, {len(alertes)} alertes, {compte}")
