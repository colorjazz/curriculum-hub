"""Extraction générique d'un tableau de Progression des apprentissages (PDA) du MEQ.

Les PDA présentent chaque savoir sur une ligne de tableau, suivie d'une case par année.
Les symboles sont des images (flèche = amorce, étoile = maîtrise) et la zone bleue
(réinvestissement) est un rectangle de couleur. Le texte seul ne suffit donc pas :
on lit la géométrie du PDF.

Usage (module) : lignes = extraire(pdf_path, pages, colonnes, niveaux)
Chaque ligne : {"page", "texte", "progression": {niveau: statut}}
"""
import pdfplumber
from PIL import Image
import subprocess
import tempfile
import os

BLEU = (0.715, 0.77, 0.887)  # couleur du réinvestissement dans la légende
ECHELLE = 2.0  # rendu à 144 ppp
RATIOS = []
SEUIL = 0.75  # entre étoile (~0,63) et flèche (~0,85)


def _proche(c, ref, tol=0.03):
    return isinstance(c, (tuple, list)) and len(c) == 3 and all(abs(a - b) < tol for a, b in zip(c, ref))


def _forme(img, im):
    """Largeur de l'encre / largeur de l'image, l'encre étant mesurée par contraste avec le fond
    de la case (les cases n'ont pas toutes la même couleur). ~0,85 pour une flèche, ~0,63 pour une étoile."""
    box = tuple(int(v * ECHELLE) for v in (im["x0"], im["top"], im["x1"], im["bottom"]))
    c = img.crop(box).convert("L")
    w, h = c.size
    px = c.load()
    valeurs = sorted(px[x, y] for x in range(w) for y in range(h))
    fond = valeurs[len(valeurs) // 2]
    xs = [x for x in range(w) for y in range(h) if px[x, y] < fond - 80]
    if not xs:
        return None
    return (max(xs) - min(xs) + 1) / w


def _rendre(pdf_path, page_no, dossier):
    prefixe = os.path.join(dossier, f"p{page_no}")
    subprocess.run(["pdftoppm", "-r", str(int(72 * ECHELLE)), "-png", "-f", str(page_no), "-l", str(page_no),
                    "-singlefile", pdf_path, prefixe], check=True)
    return Image.open(prefixe + ".png")


def _lignes_tableau(page, x_gauche, x_droite, x_fin):
    """Rectangles de fond des lignes, dédoublonnés : (haut, bas, pleine_largeur).
    Une ligne pleine largeur (titre de section, savoir qui a des sous-éléments) n'a pas de cases :
    son texte peut déborder sur la zone des années."""
    cand = sorted(
        (r["top"], r["bottom"], r["x1"] > x_droite + 50) for r in page.rects
        if abs(r["x0"] - x_gauche) < 3 and (abs(r["x1"] - x_droite) < 3 or abs(r["x1"] - x_fin) < 3)
        and 8 < r["height"] < 400
    )
    lignes = []
    for top, bot, large in cand:
        if lignes and abs(top - lignes[-1][0]) < 3 and abs(bot - lignes[-1][1]) < 3:
            lignes[-1] = (lignes[-1][0], lignes[-1][1], lignes[-1][2] or large)
            continue
        lignes.append((top, bot, large))
    # retirer les cadres qui englobent d'autres lignes
    return [l for l in lignes if not any(o is not l and o[0] >= l[0] - 1 and o[1] <= l[1] + 1
                                         and (o[1] - o[0]) < (l[1] - l[0]) - 3 for o in lignes)]


UNITES = {"m", "dm", "cm", "mm", "km"}


def _mots(page, top, bot, x0, x1):
    """Mots d'une zone, avec les exposants recollés au mot qui les précède.
    Exposant lettre (1er, 2e) : recollé. Exposant chiffre : recollé après une unité (m2, cm3),
    sinon c'est un appel de note de bas de page et on le retire."""
    mots = [w for w in page.extract_words(extra_attrs=["size"])
            if w["x0"] >= x0 - 1 and w["x1"] <= x1 + 1 and w["top"] >= top - 1 and w["bottom"] <= bot + 1]
    normaux = [w for w in mots if w["size"] >= 8.5]
    taille = max((w["size"] for w in mots), default=0)
    if not normaux:  # zone entièrement en petits caractères (ex. balises « centièmes »)
        return [dict(w) for w in mots]
    sortie = [dict(w) for w in normaux]
    for w in mots:
        if w["size"] >= 8.5:
            continue
        hote = min((m for m in sortie if abs(m["x1"] - w["x0"]) < 2.5 and abs(m["top"] - w["top"]) < 6),
                   key=lambda m: abs(m["x1"] - w["x0"]), default=None)
        if hote is None:
            continue
        if w["text"].isdigit() and hote["text"].strip(",;.") not in UNITES:
            continue  # appel de note
        hote["text"] += w["text"]
        hote["x1"] = w["x1"]
    return sortie


def _texte(page, top, bot, x_gauche, x_droite):
    mots = _mots(page, top, bot, x_gauche, x_droite)
    mots.sort(key=lambda w: (round(w["bottom"] / 3), w["x0"]))
    lignes, courante, y = [], [], None
    for w in mots:
        if y is not None and abs(w["bottom"] - y) > 3:
            lignes.append(" ".join(courante))
            courante = []
        courante.append(w["text"])
        y = w["bottom"]
    if courante:
        lignes.append(" ".join(courante))
    return lignes


def _geometrie(page, x_gauche, x_fin, n):
    """Bord droit de la colonne de texte (varie d'une page à l'autre) et cases des années."""
    import collections
    bords = collections.Counter(round(r["x1"]) for r in page.rects
                                if abs(r["x0"] - x_gauche) < 3 and 200 < r["width"] < (x_fin - x_gauche) - 40)
    x_droite = bords.most_common(1)[0][0] if bords else None
    if x_droite is None:
        return None, []
    pas = (x_fin - x_droite) / n
    return x_droite, [(x_droite + i * pas, x_droite + (i + 1) * pas) for i in range(n)]


def extraire(pdf_path, pages, niveaux, x_gauche=50, x_fin=536):
    """niveaux : années des cases, de gauche à droite (ex. prim1 à prim6)."""
    sortie = []
    pdf = pdfplumber.open(pdf_path)
    with tempfile.TemporaryDirectory() as tmp:
        for no in pages:
            page = pdf.pages[no - 1]
            x_droite, colonnes = _geometrie(page, x_gauche, x_fin, len(niveaux))
            if not colonnes:
                continue
            rendu = _rendre(pdf_path, no, tmp)
            symboles = []
            for im in page.images:
                cx = (im["x0"] + im["x1"]) / 2
                if cx < colonnes[0][0]:
                    continue
                col = next((i for i, (a, b) in enumerate(colonnes) if a <= cx <= b), None)
                if col is None:
                    continue
                ratio = _forme(rendu, im)
                if ratio is None:
                    continue
                RATIOS.append(ratio)
                symboles.append(((im["top"] + im["bottom"]) / 2, col, "amorce" if ratio > SEUIL else "maitrise"))
            bleus = []
            for r in page.rects:
                if r["x0"] >= colonnes[0][0] - 2 and _proche(r.get("non_stroking_color"), BLEU):
                    for i, (a, b) in enumerate(colonnes):
                        if r["x0"] <= (a + b) / 2 <= r["x1"]:
                            bleus.append((r["top"], r["bottom"], i))
            for top, bot, large in _lignes_tableau(page, x_gauche, x_droite, x_fin):
                prog = {}
                for y, col, statut in symboles:
                    if top <= y <= bot:
                        prog[niveaux[col]] = statut
                for t, b, col in bleus:
                    recouvre = min(b, bot) - max(t, top)
                    if recouvre > 0.6 * (bot - top) and niveaux[col] not in prog:
                        prog[niveaux[col]] = "reinvestissement"
                bruts = [w for w in page.extract_words(extra_attrs=["size"])
                         if w["x0"] >= x_droite - 1 and w["x1"] <= x_fin + 1 and w["top"] >= top - 1 and w["bottom"] <= bot + 1]
                # retirer l'en-tête « 1re 2e 3e… » : chiffre suivi d'un exposant re/e
                exp = [w for w in bruts if w["text"] in ("re", "e") and w["size"] < 8.5]
                bruts = [w for w in bruts if w not in exp and not (
                    w["text"].isdigit() and len(w["text"]) == 1 and any(abs(e["x0"] - w["x1"]) < 2 for e in exp))]
                balises = [((w["x0"] + w["x1"]) / 2, w["text"]) for w in bruts]
                cases = {}
                for x, t in sorted(balises):
                    col = next((i for i, (a, b) in enumerate(colonnes) if a <= x <= b), None)
                    if col is not None:
                        cases.setdefault(col, []).append(t)
                sortie.append({"page": no, "top": top, "large": large,
                               "texte": _texte(page, top, bot, x_gauche, x_droite),
                               "texteLarge": _texte(page, top, bot, x_gauche, x_fin),
                               "cases": {niveaux[c]: " ".join(v) for c, v in sorted(cases.items())},
                               "progression": {n: prog[n] for n in niveaux if n in prog}})
    return sortie
