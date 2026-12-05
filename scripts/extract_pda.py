"""Extraction générique d'un tableau de Progression des apprentissages (PDA) du MEQ.

Les PDA présentent chaque savoir sur une ligne de tableau, suivie d'une case par année.
Les symboles sont des images (flèche = amorce, étoile = maîtrise) et la zone bleue
(réinvestissement) est un rectangle de couleur. Le texte seul ne suffit donc pas :
on lit la géométrie du PDF.

Usage (module) : lignes = extraire(pdf_path, pages, colonnes, niveaux)
Chaque ligne : {"page", "texte", "progression": {niveau: statut}}
"""
import pdfplumber
import re
from PIL import Image
import subprocess
import tempfile
import os

BLEU = (0.715, 0.77, 0.887)  # couleur du réinvestissement dans la légende
ECHELLE = 2.0  # rendu à 144 ppp
RATIOS = []
BLEU_RENDU = (183, 195, 226)  # le même bleu, une fois la page rendue (sa couleur PDF varie : RVB ou CMJN)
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
    """Réunit les images qui forment un même pictogramme :
    - copies superposées et légèrement décalées (certains PDF empilent plusieurs fois la même étoile);
    - morceaux découpés à une bordure de ligne (un au-dessus de l'autre)."""
    boites = [{k: im[k] for k in ("x0", "x1", "top", "bottom")} for im in images]
    change = True
    while change:
        change = False
        for i in range(len(boites)):
            for j in range(i + 1, len(boites)):
                a, b = boites[i], boites[j]
                ca = ((a["x0"] + a["x1"]) / 2, (a["top"] + a["bottom"]) / 2)
                cb = ((b["x0"] + b["x1"]) / 2, (b["top"] + b["bottom"]) / 2)
                superposees = abs(ca[0] - cb[0]) < 4 and abs(ca[1] - cb[1]) < 4
                empilees = (abs(a["x0"] - b["x0"]) < 1.5 and -0.5 <= b["top"] - a["bottom"] < 1.5
                            and (b["bottom"] - a["top"]) < 16)
                empilees = empilees or (abs(a["x0"] - b["x0"]) < 1.5 and -0.5 <= a["top"] - b["bottom"] < 1.5
                                        and (a["bottom"] - b["top"]) < 16)
                if superposees or empilees:
                    boites[i] = {"x0": min(a["x0"], b["x0"]), "x1": max(a["x1"], b["x1"]),
                                 "top": min(a["top"], b["top"]), "bottom": max(a["bottom"], b["bottom"])}
                    del boites[j]
                    change = True
                    break
            if change:
                break
    return boites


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
            # garder le premier amas vertical : le symbole, sans les codes (L, É, O…) imprimés sous lui
            rangs = sorted({y for _, y in encre})
            fin = rangs[0]
            for y in rangs[1:]:
                if y - fin > 2:
                    break
                fin = y
            encre = [(x, y) for x, y in encre if y <= fin]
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


def _lignes_tableau(page, x_gauche, x_droite, x_fin, filets_seulement=False):
    """Lignes du tableau : intervalles entre deux bordures horizontales consécutives.
    Les bordures viennent soit des filets (rectangles très minces), soit du haut et du bas des fonds de ligne :
    selon les documents, le MEQ utilise l'un ou l'autre. Retourne (haut, bas, pleine_largeur)."""
    filets, fonds = [], []
    for r in page.rects:
        if abs(r["x0"] - x_gauche) > 3 or r["x1"] < x_droite - 3:
            continue
        if r["height"] < 3:
            filets.append(((r["top"] + r["bottom"]) / 2, r["x1"] > x_droite + 50))
        elif 8 < r["height"] < 400:
            fonds.append((r["top"], r["x1"] > x_droite + 50))
            fonds.append((r["bottom"], r["x1"] > x_droite + 50))
    # filets_seulement : dans certains documents (ex. mathématique au secondaire), les fonds de ligne sont découpés
    # ligne de texte par ligne de texte et créeraient de fausses lignes; seuls les filets séparent alors les lignes.
    bords = filets if filets_seulement else filets + fonds
    for l in page.lines:
        if abs(l["top"] - l["bottom"]) < 1 and abs(l["x0"] - x_gauche) <= 3 and l["x1"] >= x_droite - 3:
            bords.append((l["top"], l["x1"] > x_droite + 50))
    bords.sort()
    fusion = []
    for y, large in bords:
        if fusion and y - fusion[-1][0] < 3:
            fusion[-1] = (fusion[-1][0], fusion[-1][1] or large)
        else:
            fusion.append((y, large))
    # première ligne d'une page sans bordure du haut (le tableau commençait à la page précédente) :
    # texte du tableau (petits caractères) au-dessus du premier filet
    if fusion:
        haut = [w["top"] for w in page.extract_words(extra_attrs=["size"])
                if x_gauche + 4 <= w["x0"] < x_droite and w["bottom"] < fusion[0][0] - 0.5 and w["size"] < 10.5
                and w["top"] > 8]
        cases = haut and any(r["x0"] >= x_droite - 2 and r["width"] < 45 and r["top"] >= min(haut) - 4
                             and r["bottom"] <= fusion[0][0] + 2 for r in page.rects)
        if haut and not cases:  # ligne de titre (ex. « k. Fonctions ») : commence par une étiquette
            premiers = sorted((w for w in page.extract_words() if x_gauche + 4 <= w["x0"] < x_droite
                               and min(haut) - 1 <= w["top"] < fusion[0][0] - 0.5), key=lambda w: (round(w["top"]), w["x0"]))
            cases = bool(premiers) and re.match(r"^([a-z]{1,4}|\d{1,2}|[A-Z])\.$", premiers[0]["text"]) is not None
        if haut and cases and fusion[0][0] - min(haut) > 8:
            fusion.insert(0, (min(haut) - 2, False))
    # dernière ligne d'une page sans bordure du bas (le tableau continue à la page suivante)
    if fusion:
        bas = [w["bottom"] for w in page.extract_words()
               if x_gauche <= w["x0"] < x_droite and w["top"] > fusion[-1][0] + 2 and w["bottom"] < page.height - 15]
        if bas:
            # inclure les pictogrammes et étiquettes de séquence de cette dernière ligne
            bas += [im["bottom"] for im in page.images if im["x0"] >= x_droite - 2 and im["top"] > fusion[-1][0]
                    and im["bottom"] < page.height - 15 and im["top"] < max(bas) + 25]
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
    """Mots d'une zone. Les exposants et indices (petits caractères collés à un mot plus grand, surélevés ou abaissés :
    1er, m2, mv2, N2, Fg) restent dans le flux, ramenés sur la ligne de leur mot hôte.
    Un chiffre en exposant après un mot ordinaire, en fin de ligne ou avant un autre mot, est un appel de note : retiré.
    Les petits caractères au même niveau que le texte (ex. « Note : … ») restent des mots ordinaires."""
    mots = [dict(w) for w in page.extract_words(extra_attrs=["size"])
            if w["x0"] >= x0 - 1 and w["x1"] <= x1 + 1 and w["top"] >= top - 1 and w["bottom"] <= bot + 1]
    sortie = []
    for w in mots:
        hote = None
        if w["size"] < 8.5:
            hote = min((m for m in mots if m is not w and m["size"] >= w["size"] + 0.8 and abs(m["x1"] - w["x0"]) < 2.5
                        and abs(m["bottom"] - w["bottom"]) < 8
                        and (m["bottom"] - w["bottom"] > 1.5 or w["top"] - m["top"] > 1.5)),
                       key=lambda m: abs(m["x1"] - w["x0"]), default=None)
        if hote is not None:
            exposant = hote["bottom"] - w["bottom"] > 1.5
            coeur = hote["text"].strip(",;.()")
            suivant = any(abs(m["x0"] - w["x1"]) < 1.5 and abs(m["bottom"] - hote["bottom"]) < 2 for m in mots)
            if exposant and w["text"].isdigit() and coeur not in UNITES and not any(c.isdigit() for c in coeur) \
                    and (len(coeur) > 3 or not suivant):
                continue  # appel de note de bas de page
            w["bottom"] = hote["bottom"]  # même ligne que l'hôte
            w["script"] = True
        sortie.append(w)
    return sortie


def _texte(page, top, bot, x_gauche, x_droite):
    mots = _mots(page, top, bot, x_gauche, x_droite)
    # regrouper par ligne (bas des caractères), puis joindre en tenant compte des écarts :
    # un exposant ou un indice collé à son voisin ne reçoit pas d'espace
    mots.sort(key=lambda w: w["bottom"])
    lignes, courante, y = [], [], None
    for w in mots:
        if y is not None and abs(w["bottom"] - y) > 3:
            lignes.append(courante)
            courante = []
        courante.append(w)
        y = w["bottom"] if y is None or not courante[:-1] else y
    if courante:
        lignes.append(courante)
    sortie = []
    for ligne in lignes:
        ligne.sort(key=lambda w: w["x0"])
        txt, prec = "", None
        for w in ligne:
            colle = prec is not None and (w.get("script") or prec.get("script")) and w["x0"] - prec["x1"] < 1.0
            txt += ("" if prec is None or colle else " ") + w["text"]
            prec = w
        sortie.append(txt)
    return sortie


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


def extraire(pdf_path, pages, niveaux, x_gauche=50, x_fin=536, geometrie=None, sequences=None, filets_seulement=False):
    """niveaux : clés des cases, de gauche à droite (ex. prim1 à prim6, ou STE:sec4 pour un parcours).
    geometrie : (x_droite, [(x0, x1), ...]) si les cases n'ont pas toutes la même largeur;
    sinon elles sont déduites de chaque page.
    sequences : (x0, x1, {indices de colonnes}, {initiale: nom}) quand certaines lignes sont subdivisées par séquence
    (ex. CST / TS / SN en 4e et 5e secondaire) : la clé devient « CST:sec4 »."""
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
                if r["x0"] >= colonnes[0][0] - 4 and _proche(r.get("non_stroking_color"), BLEU):
                    for i, (a, b) in enumerate(colonnes):
                        if r["x0"] <= (a + b) / 2 <= r["x1"]:
                            bleus.append((r["top"], r["bottom"], i))
            grandes = [im for im in page.images if im["x1"] - im["x0"] > 100 and im["x1"] > colonnes[0][0]]
            for top, bot, large in _lignes_tableau(page, x_gauche, x_droite, x_fin, filets_seulement):
                prog = {}
                etiquettes = []
                if sequences:
                    etiquettes = [((w["top"] + w["bottom"]) / 2, w["text"]) for w in page.extract_words()
                                  if sequences[0] - 2 <= w["x0"] and w["x1"] <= sequences[1] + 2
                                  and top - 1 <= (w["top"] + w["bottom"]) / 2 <= bot + 1 and w["text"].isalpha()]

                def cle(col, y):
                    if etiquettes and col in sequences[2]:
                        lettre = min(etiquettes, key=lambda e: abs(e[0] - y))[1][0]
                        return sequences[3].get(lettre, lettre) + ":" + niveaux[col]
                    return niveaux[col]
                if not large and any(im["top"] < (top + bot) / 2 < im["bottom"] for im in grandes):
                    for col, statut in _cases_pixels(rendu, top, bot, colonnes).items():
                        prog[niveaux[col]] = statut
                for y, col, statut in symboles:
                    if top <= y <= bot:
                        prog[cle(col, y)] = statut
                for t, b, col in bleus:
                    recouvre = min(b, bot) - max(t, top)
                    if etiquettes and col in sequences[2]:
                        if top - 1 <= (t + b) / 2 <= bot + 1 and recouvre > 0:
                            prog.setdefault(cle(col, (t + b) / 2), "reinvestissement")
                    elif recouvre > 0.6 * (bot - top) and niveaux[col] not in prog:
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
                # énoncé en caractères gras (ex. « connaissances sur lesquelles mettre l'accent ») :
                # on regarde les premières lettres après l'étiquette
                lettres = sorted((c for c in page.chars if x_gauche <= c["x0"] < x_droite and top <= c["top"] <= bot
                                  and c["text"].isalpha()), key=lambda c: (round(c["top"] / 3), c["x0"]))[2:24]
                gras = bool(lettres) and sum("Bold" in c["fontname"] for c in lettres) > 0.6 * len(lettres)
                # retrait de la première ligne : sert à situer les items non étiquetés (tirets, puces)
                mt = _mots(page, top, bot, x_gauche, x_droite)
                b0 = min((w["bottom"] for w in mt), default=None)
                x0 = min((w["x0"] for w in mt if abs(w["bottom"] - b0) <= 3), default=None)
                sortie.append({"page": no, "top": top, "bas": bot, "x0": x0, "large": large, "gras": gras,
                               "texte": _texte(page, top, bot, x_gauche, x_droite),
                               "texteLarge": _texte(page, top, bot, x_gauche, x_fin),
                               "cases": {niveaux[c]: " ".join(v) for c, v in sorted(cases.items())},
                               "marques": sorted({m for y, m in marques if top <= y <= bot}),
                               "sequences": [e[1] for e in etiquettes],
                               "progression": dict(sorted(prog.items()))})
    return sortie


def lire_cases(pdf_path, lignes, niveaux, codes="", x_gauche=50, x_fin=536, geometrie=None):
    """Relit chaque case dans le rendu de la page. Une case peut porter plusieurs symboles empilés, chacun suivi
    de ses modalités (ex. étoile + « L », puis flèche + « É ») : extract_pda les fusionnerait en un seul symbole.
    Dans le rendu, les symboles sont gris (~100) et les lettres noires (~50), ce qui permet de les séparer.
    Une case sans symbole dont le fond est bleu donne [("reinvestissement", None)].
    codes : lettres des modalités imprimées sous les symboles (ex. « LÉO » en français), ou "" s'il n'y en a pas.
    geometrie : fonction page → (x_droite, [(x0, x1), ...]) quand les colonnes ne se déduisent pas de la page.
    Retourne {(page, top): {niveau: [(statut, modalites ou None), ...]}}."""
    sortie = {}
    pdf = pdfplumber.open(pdf_path)
    E = ECHELLE
    with tempfile.TemporaryDirectory() as tmp:
        for no in sorted({l["page"] for l in lignes}):
            page = pdf.pages[no - 1]
            x_droite, colonnes = geometrie(page) if geometrie else _geometrie(page, x_gauche, x_fin, len(niveaux))
            im = _rendre(pdf_path, no, tmp).convert("RGB")
            mots = [w for w in page.extract_words() if set(w["text"]) <= set(codes or "\0")]
            for l in lignes:
                if l["page"] != no:
                    continue
                res = {}
                for i, (a, b) in enumerate(colonnes):
                    box = (int((a + 1.5) * E), int((l["top"] + 1.5) * E), int((b - 1.5) * E), int((l["bas"] - 1.5) * E))
                    c = im.crop(box)
                    w, h = c.size
                    if w < 4 or h < 4:
                        continue
                    px = c.load()
                    pixels = sorted((sum(px[x, y]) / 3 for x in range(w) for y in range(h)))
                    fond = pixels[len(pixels) // 2]
                    encre = {(x, y): sum(px[x, y]) / 3 for x in range(w) for y in range(h) if sum(px[x, y]) / 3 < fond - 60}
                    # retirer les filets du tableau (colonnes ou lignes de pixels presque entièrement encrées)
                    import collections
                    par_x = collections.Counter(x for x, _ in encre)
                    par_y = collections.Counter(y for _, y in encre)
                    # (y compris un filet vertical partiel collé au bord, sous la fin du tableau)
                    # (y compris un filet vertical partiel, sous la fin du tableau : une colonne de pixels encrée
                    # sans interruption sur plus de 22 px, ce qu'aucun symbole ni aucune lettre n'atteint)
                    filets_x = {x for x, n in par_x.items() if n > 0.7 * h}
                    for x in par_x:
                        run = 0
                        for y in range(h):
                            run = run + 1 if (x, y) in encre else 0
                            if run > 22:
                                filets_x.add(x)
                                break
                    filets_y = set()
                    for y in par_y:  # filet horizontal : un trait continu sur presque toute la largeur
                        run = best = 0
                        for x in range(w):
                            run = run + 1 if (x, y) in encre else 0
                            best = max(best, run)
                        if best > 0.85 * w:
                            filets_y.add(y)
                    encre = {p: v for p, v in encre.items() if p[0] not in filets_x and p[1] not in filets_y}
                    rangs = sorted({y for _, y in encre})
                    if not rangs:
                        rgb = sorted((px[x, y] for x in range(w) for y in range(h)), key=sum)[len(pixels) // 2]
                        if all(abs(a_ - b_) <= 14 for a_, b_ in zip(rgb, BLEU_RENDU)):
                            res[niveaux[i]] = [("reinvestissement", None)]
                        continue
                    amas, debut, prec = [], None, None
                    for y in rangs + [None]:
                        if y is None or (prec is not None and y - prec > 1):
                            pts = [(x, yy) for (x, yy) in encre if debut <= yy <= prec]
                            xs = [x for x, _ in pts]
                            amas.append((debut, prec, min(xs), max(xs), min(encre[p] for p in pts), len(pts)))
                            debut = y
                        if debut is None:
                            debut = y
                        prec = y
                    symboles = []
                    for y0, y1, x0, x1, sombre, n in amas:
                        hauteur, largeur = y1 - y0 + 1, x1 - x0 + 1
                        if hauteur <= 3 or largeur <= 3 or n < 30 or sombre > 150:
                            continue  # filets, poussière
                        if 75 < sombre <= 150 and hauteur >= 8:
                            statut = "amorce" if largeur / hauteur > 1.15 else "maitrise"  # étoile ~1,07; flèche ~1,2-1,3
                            symboles.append([(y0 + y1) / 2 / E + l["top"] + 1.5, statut, None])
                    if not symboles:
                        rgb = sorted((px[x, y] for x in range(w) for y in range(h)), key=sum)[len(pixels) // 2]
                        if all(abs(a_ - b_) <= 14 for a_, b_ in zip(rgb, BLEU_RENDU)):
                            res[niveaux[i]] = [("reinvestissement", None)]
                        continue
                    for m in mots:
                        cx = (m["x0"] + m["x1"]) / 2
                        if a <= cx <= b and l["top"] - 1 <= m["top"] and m["bottom"] <= l["bas"] + 1:
                            dessus = [s for s in symboles if s[0] < m["top"] + 2]
                            if dessus:
                                cible = max(dessus, key=lambda s: s[0])
                                cible[2] = (cible[2] or "") + m["text"]
                    res[niveaux[i]] = [(st, "".join(c for c in codes if c in (md or "")) or None)
                                       for _, st, md in sorted(symboles)]
                sortie[(no, l["top"])] = res
    return sortie

