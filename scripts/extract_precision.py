"""Lecteur générique des listes « Précision des apprentissages » du secondaire
(univers social : Monde contemporain, Éducation financière, etc.).

Format lu (texte de pdftotext, sans -layout) :
    1. Titre de section
    1.1. Titre de sous-section        (facultatif)
    a. Énoncé, parfois sur plusieurs lignes
Les numéros de page sont ceux du PDF (saut de page \f).
"""
import re
import subprocess

SECTION = re.compile(r"^(\d+)\.\s+(.+)$")
SOUS = re.compile(r"^(\d+)\.(\d+)\.\s+(.+)$")
ITEM = re.compile(r"^([a-z])\.\s*(.*)$")


def texte_pdf(pdf):
    """Liste de (page, ligne) à partir du PDF."""
    brut = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True, check=True).stdout
    sortie = []
    for no, page in enumerate(brut.split("\f"), start=1):
        for ligne in page.splitlines():
            sortie.append((no, ligne.strip()))
    return sortie


def bruit(ligne, bruits):
    return not ligne or ligne.isdigit() or ligne in bruits or ligne in (".",)


def lire_liste(lignes, bruits=()):
    """Transforme une suite de (page, ligne) en arbre de sections.
    Retourne [ {num, titre, page, sous:[{num, titre, page, items}], items:[(lettre, texte, page)]} ]."""
    sections, cible_items = [], None
    en_attente = None  # lettre seule sur sa ligne (« c. » puis le texte plus bas)
    courant = None     # dernier énoncé, pour les lignes de suite
    for page, l in lignes:
        if bruit(l, bruits):
            continue
        m = SOUS.match(l)
        if m and sections:
            sous = {"num": f"{m[1]}.{m[2]}", "titre": m[3], "page": page, "items": []}
            sections[-1]["sous"].append(sous)
            cible_items, courant = sous["items"], None
            continue
        m = SECTION.match(l)
        if m and not ITEM.match(l):
            sec = {"num": m[1], "titre": m[2], "page": page, "sous": [], "items": []}
            sections.append(sec)
            cible_items, courant = sec["items"], None
            continue
        m = ITEM.match(l)
        if m and cible_items is not None:
            if m[2]:
                courant = [m[1], m[2], page]
                cible_items.append(courant)
            else:
                en_attente = (m[1], page)
            continue
        if en_attente and cible_items is not None:
            courant = [en_attente[0], l, en_attente[1]]
            cible_items.append(courant)
            en_attente = None
            continue
        if courant is not None:
            sep = "" if courant[1].endswith("-") and not courant[1].endswith(" -") else " "
            courant[1] = courant[1] + sep + l
        elif sections and cible_items is not None and not cible_items:
            # titre de section coupé sur deux lignes
            cible = sections[-1]["sous"][-1] if sections[-1]["sous"] and cible_items is sections[-1]["sous"][-1]["items"] else sections[-1]
            cible["titre"] += " " + l
    return sections


def verifier(sections):
    """Séquences 1, 2, 3 / 1.1, 1.2 / a, b, c continues. Retourne la liste des problèmes."""
    pb = []
    for i, s in enumerate(sections, start=1):
        if s["num"] != str(i):
            pb.append(f"section {s['num']} au lieu de {i}")
        for j, ss in enumerate(s["sous"], start=1):
            if ss["num"] != f"{s['num']}.{j}":
                pb.append(f"sous-section {ss['num']} au lieu de {s['num']}.{j}")
        for bloc in [s] + s["sous"]:
            lettres = "".join(it[0] for it in bloc["items"])
            if lettres != "abcdefghijklmnopqrstuvwxyz"[: len(lettres)]:
                pb.append(f"{bloc['num']} : lettres {lettres}")
        if s["items"] and s["sous"]:
            pb.append(f"{s['num']} a des énoncés et des sous-sections")
        if not s["items"] and not s["sous"]:
            pb.append(f"{s['num']} est vide")
    return pb
