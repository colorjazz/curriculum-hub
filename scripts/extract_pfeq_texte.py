"""Lecteur des tableaux de progression intégrés aux programmes récents (ex. Français, langue d'enseignement,
primaire, 2026), où les symboles sont du texte et non des images :
  → (U+2192) appropriation, \\uf0ab (étoile Wingdings) consolidation, ҉ (U+0489) réutilisation.
Sous les symboles, les lettres O, L, É indiquent la ou les compétences visées.

extraire(pdf, pages) retourne une ligne par rangée de tableau :
  {page, top, bas, titre (en-tête du tableau), x0 (retrait de la première ligne), lignes [(x0, texte, gras)],
   cases {indice_annee: [(symbole, codes)]}, gras}
"""
import re

import pdfplumber

SYMBOLES = {"→": "appropriation", "": "consolidation", "҉": "reutilisation"}
CODES = set("OLÉ")


def _colonnes(page):
    """Colonnes des années, à partir de l'en-tête « 1re 2e … 6e » (chiffre suivi d'un exposant)."""
    mots = page.extract_words(extra_attrs=["size"])
    chiffres = [w for w in mots if w["text"] in "123456" and len(w["text"]) == 1 and w["size"] >= 11 and w["x0"] > 450
                and any(e["text"] in ("re", "e") and e["size"] < 9 and abs(e["x0"] - w["x1"]) < 2 for e in mots)]
    tableaux = []
    for w in sorted(chiffres, key=lambda w: (w["top"], w["x0"])):
        if tableaux and abs(tableaux[-1][0]["top"] - w["top"]) <= 3:
            tableaux[-1].append(w)
        else:
            tableaux.append([w])
    sortie = []
    for t in tableaux:
        t = sorted(t, key=lambda w: w["x0"])
        if len(t) < 4 or [w["text"] for w in t] != [str(i) for i in range(int(t[0]["text"]), int(t[0]["text"]) + len(t))]:
            continue
        centres = [(w["x0"] + w["x1"] + 6) / 2 for w in t]  # chiffre + exposant
        pas = (centres[-1] - centres[0]) / max(1, len(centres) - 1)
        bornes = [(c - pas / 2, c + pas / 2) for c in centres]
        sortie.append({"top": t[0]["top"], "annees": [int(w["text"]) for w in t], "colonnes": bornes})
    return sortie


ETIQ = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$")


def _lignes_texte(mots):
    # les exposants (1re, 2e) sont petits et surélevés : on les rattache à la ligne qui les entoure
    normaux = sorted((w for w in mots if w.get("size", 10) >= 9), key=lambda w: (round(w["bottom"]), w["x0"]))
    petits = [w for w in mots if w.get("size", 10) < 9]
    lignes = []
    for w in normaux:
        if lignes and abs(lignes[-1][-1]["bottom"] - w["bottom"]) <= 3:
            lignes[-1].append(w)
        else:
            lignes.append([w])
    for w in petits:
        c = (w["top"] + w["bottom"]) / 2
        hote = min(lignes, key=lambda l: abs((l[0]["top"] + l[0]["bottom"]) / 2 - c), default=None)
        if hote is not None and abs((hote[0]["top"] + hote[0]["bottom"]) / 2 - c) < 8:
            hote.append(w)
        else:
            lignes.append([w])
    sortie = []
    for l in lignes:
        l.sort(key=lambda w: w["x0"])
        texte = ""
        for i, w in enumerate(l):
            texte += ("" if i == 0 or w["x0"] - l[i - 1]["x1"] < 1 else " ") + w["text"]
        gras = sum("Bold" in w["fontname"] for w in l) > 0.5 * len(l)
        sortie.append({"x0": l[0]["x0"], "top": min(w["top"] for w in l), "texte": texte, "gras": gras})
    return sortie


def _separation(page, tab, x_texte):
    """Tableaux de savoir-faire à deux colonnes de texte (oral | lecture ou écriture) : abscisse du filet
    vertical qui les sépare dans l'en-tête, ou None."""
    xs = sorted(e["x0"] for e in page.vertical_edges
                if 200 < e["x0"] < x_texte - 20 and e["top"] < tab["top"] + 8 and e["bottom"] > tab["top"] - 12)
    return xs[0] if xs else None


def _couvert(page, x, haut, bas):
    """Part de la hauteur [haut, bas] couverte par un filet vertical à l'abscisse x."""
    tot = 0
    for e in page.vertical_edges:
        if abs(e["x0"] - x) < 7:
            tot += max(0, min(e["bottom"], bas) - max(e["top"], haut))
    return tot / max(1, bas - haut)


def extraire(pdf_path, pages):
    """Une entrée par rangée : {page, top, bas, titre, segments: [{cote, lignes}], cases}.
    cote : None (rangée sur toute la largeur), "gauche" (colonne oral) ou "droite" (lecture ou écriture)."""
    pdf = pdfplumber.open(pdf_path)
    sortie = []
    for no in pages:
        page = pdf.pages[no - 1]
        tabs = _colonnes(page)
        if not tabs:
            continue
        mots = page.extract_words(extra_attrs=["size", "fontname"])
        mots = [w for w in mots if not (w["size"] < 8 and w["text"].isdigit())]  # appels de note
        for k, tab in enumerate(tabs):
            x_texte = tab["colonnes"][0][0]
            x_fin = tab["colonnes"][-1][1]
            suivant = tabs[k + 1]["top"] - 60 if k + 1 < len(tabs) else page.height
            # filets horizontaux du tableau (les cases des années ont souvent leurs propres segments)
            bords = sorted({round(e["top"], 1) for e in page.horizontal_edges
                            if e["x1"] - e["x0"] > 20 and e["x0"] >= 30 and e["x1"] <= x_fin + 5
                            and tab["top"] < e["top"] < suivant})
            # le texte hors tableau (titres, paragraphes, notes) commence à la marge (x < 46) : le tableau finit avant
            hors = [w["top"] for w in mots if w["x0"] < 46 and tab["top"] < w["top"] < suivant]
            if hors:
                suivant = min(hors) - 2
                bords = [e for e in bords if e < suivant]
            # le tableau s'arrête au dernier filet d'une suite continue (un titre souligné plus bas n'en fait pas partie)
            suite = []
            for e in bords:
                if suite and e - suite[-1] > 120:
                    break
                suite.append(e)
            bords = suite
            fin = max(bords) if bords else min(suivant, page.height - 50)
            cycle = [w for w in mots if w["text"] == "cycle" and 0 < tab["top"] - w["top"] < 35 and w["x0"] > x_texte - 5]
            y_cycle = max((w["top"] for w in cycle), default=tab["top"] - 21)
            entete = [w for w in mots if y_cycle - 9 <= w["top"] <= tab["top"] + 2 and w["x1"] < x_texte - 2]
            titre = " ".join(w["text"] for w in sorted(entete, key=lambda w: (round(w["top"]), w["x0"])))
            corps = [w for w in mots if tab["top"] + 8 < w["top"] and w["bottom"] < fin + 1
                     and w["top"] < page.height - 50]
            texte = [w for w in corps if w["x1"] <= x_texte + 1]
            sep = _separation(page, tab, x_texte)
            parts = [texte] if sep is None else [[w for w in texte if w["x1"] < sep], [w for w in texte if w["x0"] >= sep]]
            if sep is None:
                debuts = sorted(l["top"] for l in _lignes_texte(texte) if ETIQ.match(l["texte"]))
            else:
                # deux colonnes : les étiquettes gauche et droite d'une même rangée ne sont pas à la même hauteur
                # (texte centré verticalement); une rangée commence au filet au-dessus d'une étiquette
                ba = sorted({round(e["top"], 1) for e in page.horizontal_edges
                             if e["x0"] >= x_texte - 3 and tab["top"] < e["top"] <= fin + 1}) or bords
                debuts = sorted({max((e for e in ba if e <= l["top"] + 1), default=l["top"] - 2) + 2
                                 for part in parts for l in _lignes_texte(part) if ETIQ.match(l["texte"])})
            groupes = []
            for y in debuts:
                if groupes and y - groupes[-1] < 6:
                    continue
                groupes.append(y)
            if not groupes and texte:
                groupes = [min(w["top"] for w in texte)]

            # limites de rangée : filets des cases des années (une case couvre toute la hauteur de sa rangée,
            # alors que la zone de texte a parfois des filets partiels)
            bords_annees = sorted({round(e["top"], 1) for e in page.horizontal_edges
                                   if e["x0"] >= x_texte - 3 and tab["top"] < e["top"] <= fin + 1}) or bords

            def filet(y):
                return max((e for e in bords_annees if e <= y + 1), default=y - 6)
            for i_r, y in enumerate(groupes):
                y_suiv = groupes[i_r + 1] if i_r + 1 < len(groupes) else fin + 1
                haut, bas = filet(y), (filet(y_suiv) if i_r + 1 < len(groupes) else fin)
                dans = [w for w in texte if y - 2 <= w["top"] < y_suiv - 2]
                if sep is not None and _couvert(page, sep, max(haut, y - 2), min(bas, y_suiv - 2)) > 0.5:
                    segments = [{"cote": c, "lignes": _lignes_texte(ws)} for c, ws in
                                (("gauche", [w for w in dans if w["x1"] < sep]), ("droite", [w for w in dans if w["x0"] >= sep]))
                                if ws]
                else:
                    segments = [{"cote": None, "lignes": _lignes_texte(dans)}] if dans else []
                cases = {}
                for i, (a, b) in enumerate(tab["colonnes"]):
                    cel = sorted((w for w in corps if a <= (w["x0"] + w["x1"]) / 2 < b
                                  and haut <= (w["top"] + w["bottom"]) / 2 < bas), key=lambda w: (w["top"], w["x0"]))
                    syms = [SYMBOLES[ch] for w in cel for ch in w["text"] if ch in SYMBOLES]
                    codes = "".join(w["text"] for w in cel if set(w["text"]) <= CODES)
                    if syms:
                        cases[tab["annees"][i]] = (syms, codes or None)
                if segments:
                    sortie.append({"page": no, "top": haut, "bas": bas, "titre": titre, "deuxColonnes": sep is not None,
                                   "segments": segments, "cases": cases})
    return sortie
