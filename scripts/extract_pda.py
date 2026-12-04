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
SEUIL = 1.2  # rapport largeur/hauteur : étoile ~1,0, flèche ~1,4


def _proche(c, ref, tol=0.03):
    return isinstance(c, (tuple, list)) and len(c) == 3 and all(abs(a - b) < tol for a, b in zip(c, ref))


def _forme(img, im):
    """Rapport largeur/hauteur de l'encre du pictogramme, mesurée par contraste avec le fond de la case.
    Une flèche est couchée (~1,35 à 1,45); une étoile est à peu près aussi haute que large (~1,0).
    Ce critère ne dépend ni de la taille de l'image ni de son cadrage, qui varient d'un document à l'autre."""
    box = tuple(int(v * ECHELLE) for v in (im["x0"], im["top"], im["x1"], im["bottom"]))
    c = img.crop(box).convert("L")
    w, h = c.size
    px = c.load()
    valeurs = sorted(px[x, y] for x in range(w) for y in range(h))
    if not valeurs:
        return None
    fond = valeurs[len(valeurs) // 2]
    encre = [(x, y) for x in range(w) for y in range(h) if px[x, y] < fond - 80]
    if len(encre) < 8:
        return None
    xs = [x for x, _ in encre]
    ys = [y for _, y in encre]
    return (max(xs) - min(xs) + 1) / (max(ys) - min(ys) + 1)


def _fusionner(images):
    """Certains pictogrammes sont découpés en deux images superposées (ex. à une bordure de ligne) : on les réunit."""
    images = sorted(images, key=lambda i: (round(i["x0"]), i["top"]))
    sortie = []
    for im in images:
        d = {k: im[k] for k in ("x0", "x1", "top", "bottom")}
        p = sortie[-1] if sortie else None
        if p and abs(p["x0"] - d["x0"]) < 1.5 and -0.5 <= d["top"] - p["bottom"] < 1.5 and (d["bottom"] - p["top"]) < 16:
            p["bottom"] = max(p["bottom"], d["bottom"])
            p["x1"] = max(p["x1"], d["x1"])
        else:
            sortie.append(d)
    return sortie


def _cases_pixels(img, top, bot, colonnes):
    """Lecture des cases directement dans les pixels, pour les zones où le tableau a été collé comme une image
    (une seule grande image couvre alors texte et cases). Retourne {indice_colonne: statut}."""
    sortie = {}
    for i, (a, b) in enumerate(colonnes):
        box = (int((a + 2) * ECHELLE), int((top + 2) * ECHELLE), int((b - 2) * ECHELLE), int((bot - 2) * ECHELLE))
        c = img.crop(box).convert("RGB")
        w, h = c.size
        if w < 4 or h < 4:
            continue
        px = c.load()
        pixels = sorted((px[x, y] for x in range(w) for y in range(h)), key=sum)
        fond = pixels[len(pixels) // 2]
        gris = sum(fond) / 3
        encre = [(x, y) for x in range(w) for y in range(h) if sum(px[x, y]) / 3 < gris - 80]
        if len(encre) >= 8:
            xs = [x for x, _ in encre]
            ys = [y for _, y in encre]
            ratio = (max(xs) - min(xs) + 1) / (max(ys) - min(ys) + 1)
            sortie[i] = "amorce" if ratio > SEUIL else "maitrise"
        elif _proche(tuple(v / 255 for v in fond), BLEU, tol=0.05):
            sortie[i] = "reinvestissement"
    return sortie


def _rendre(pdf_path, page_no, dossier):
    prefixe = os.path.join(dossier, f"p{page_no}")
    subprocess.run(["pdftoppm", "-r", str(int(72 * ECHELLE)), "-png", "-f", str(page_no), "-l", str(page_no),
                    "-singlefile", pdf_path, prefixe], check=True)
    return Image.open(prefixe + ".png")


def _lignes_tableau(page, x_gauche, x_droite, x_fin):
    """Lignes du tableau : intervalles entre deux bordures horizontales consécutives.
    Les bordures viennent soit des filets (rectangles très minces), soit du haut et du bas des fonds de ligne :
    selon les documents, le MEQ utilise l'un ou l'autre. Retourne (haut, bas, pleine_largeur)."""
    bords = []
    for r in page.rects:
        if abs(r["x0"] - x_gauche) > 3 or r["x1"] < x_droite - 3:
            continue
        if r["height"] < 3:
            bords.append(((r["top"] + r["bottom"]) / 2, r["x1"] > x_droite + 50))
        elif 8 < r["height"] < 400:
            bords.append((r["top"], r["x1"] > x_droite + 50))
            bords.append((r["bottom"], r["x1"] > x_droite + 50))
    bords.sort()
    fusion = []
    for y, large in bords:
        if fusion and y - fusion[-1][0] < 3:
            fusion[-1] = (fusion[-1][0], fusion[-1][1] or large)
        else:
            fusion.append((y, large))
    # dernière ligne d'une page sans bordure du bas (le tableau continue à la page suivante)
    if fusion:
        bas = [w["bottom"] for w in page.extract_words()
               if x_gauche <= w["x0"] < x_droite and w["top"] > fusion[-1][0] + 2 and w["bottom"] < page.height - 25 and not w["text"].isdigit()]
        if bas and max(bas) - fusion[-1][0] > 8:
            fusion.append((max(bas) + 2, False))
    lignes = []
    for (y0, _), (y1, _) in zip(fusion, fusion[1:]):
        if y1 - y0 > 8:
            # pleine largeur : aucune case d'année dessinée dans l'intervalle
            cases = [r for r in page.rects if r["x0"] >= x_droite - 2 and r["width"] < 45
                     and r["top"] < y1 - 2 and r["bottom"] > y0 + 2]
            lignes.append((y0, y1, not cases))
    return lignes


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


def extraire(pdf_path, pages, niveaux, x_gauche=50, x_fin=536, geometrie=None):
    """niveaux : clés des cases, de gauche à droite (ex. prim1 à prim6, ou STE:sec4 pour un parcours).
    geometrie : (x_droite, [(x0, x1), ...]) si les cases n'ont pas toutes la même largeur;
    sinon elles sont déduites de chaque page."""
    sortie = []
    pdf = pdfplumber.open(pdf_path)
    with tempfile.TemporaryDirectory() as tmp:
        for no in pages:
            page = pdf.pages[no - 1]
            x_droite, colonnes = geometrie if geometrie else _geometrie(page, x_gauche, x_fin, len(niveaux))
            if not colonnes:
                continue
            rendu = _rendre(pdf_path, no, tmp)
            symboles, marques = [], []
            for im in _fusionner([i for i in page.images if x_gauche < i["x1"] < x_droite]):
                # pictogramme dans la colonne de texte : losange (~1,0) ou tiret de liste (très couché)
                r = _forme(rendu, im)
                if r is not None:
                    marques.append(((im["top"] + im["bottom"]) / 2, "tiret" if r > 2.5 else "losange"))
            for im in _fusionner([i for i in page.images if i["x0"] >= (x_droite or 0) - 2]):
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
            grandes = [im for im in page.images if im["x1"] - im["x0"] > 100 and im["x1"] > colonnes[0][0]]
            for top, bot, large in _lignes_tableau(page, x_gauche, x_droite, x_fin):
                prog = {}
                if not large and any(im["top"] < (top + bot) / 2 < im["bottom"] for im in grandes):
                    for col, statut in _cases_pixels(rendu, top, bot, colonnes).items():
                        prog[niveaux[col]] = statut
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
                               "marques": sorted({m for y, m in marques if top <= y <= bot}),
                               "progression": {n: prog[n] for n in niveaux if n in prog}})
    return sortie
