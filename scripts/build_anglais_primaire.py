"""Construit data/primaire/anglais/anglais.json à partir de la Progression des apprentissages d'anglais, langue seconde,
primaire (24 août 2009), complétée par les programmes du 1er cycle (2006) et des 2e et 3e cycles.

Usage : python3 scripts/build_anglais_primaire.py <pda.pdf> <sortie.json>

La PDA juxtapose deux tableaux :
- à gauche, le 1er cycle (langage contextuel, stratégies, repères culturels). La flèche y signifie que l'élève
  se familiarise avec la connaissance (sens propre au 1er cycle, précisé dans la présentation) et couvre souvent
  tout un bloc : chaque énoncé du 1er cycle est noté « amorce » en prim1 et prim2, avec familiarisation = true;
- à droite, les 2e et 3e cycles, avec une progression année par année (prim3 à prim6).
Les deux tableaux sont alignés par thème : un thème (ex. « Consignes ») réunit les énoncés des deux côtés;
attributs.cycle vaut 1 pour un énoncé du 1er cycle, 23 pour les 2e et 3e cycles.
"""
import collections
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

PID = "prim-anglais"
SRC = "PFEQ-progression-apprentissages-anglais-langue-seconde-primaire.pdf"
NIVEAUX = ["prim1", "prim2", "prim3", "prim4", "prim5", "prim6"]
CATEGORIES = [
    (range(4, 10), "langage", "Langage contextuel et langage fonctionnel"),
    (range(10, 14), "strategies", "Stratégies"),
    (range(14, 16), "conventions", "Conventions linguistiques"),
    (range(17, 19), "composantes-texte", "Les composantes d’un texte"),
    (range(19, 21), "reperes-culturels", "Repères culturels et produits culturels"),
]
EXCLUS = re.compile(r"^(L’élève |Primaire|Elementary|1er|2e|3e|12 ?3456|LANGAGE CONTEXTUEL|COMPOSANTES D’UN TEXTE$|"
                    r"Moyens de découverte|Moyens d’exploration|Langage en rapport avec les chansons, les comptines et les histoires$)")


def _proche(a, b, tol=3):
    return abs(a - b) <= tol


def geometrie_page(page):
    """Bords des zones : texte gauche (1er cycle), colonne du 1er cycle, texte droit, colonnes prim3 à prim6."""
    r = [x for x in page.rects if x["height"] > 8]
    gauche = collections.Counter(round(x["x1"]) for x in r if _proche(x["x0"], 50) and 170 < x["width"] < 195)
    droite = collections.Counter(round(x["x0"]) for x in r if 455 < x["x1"] < 466 and 170 < x["width"] < 200)
    x_g = gauche.most_common(1)[0][0] if gauche else 236
    x_d = droite.most_common(1)[0][0] if droite else 272
    x_annees = collections.Counter(round(x["x1"]) for x in r if _proche(x["x0"], x_d) and 170 < x["width"] < 200)
    x_a = x_annees.most_common(1)[0][0] if x_annees else 463
    pas = (536 - x_a) / 4
    return {"g": x_g, "d": x_d, "a": x_a, "annees": [(x_a + i * pas, x_a + (i + 1) * pas) for i in range(4)]}


def elements(page, geo, liste=False):
    """liste : chaque ligne commençant par une majuscule est un nouvel énoncé (listes dont les puces sont
    dessinées dans une seule image, ex. repères culturels).
    Lignes de texte des deux zones (gauche : 1er cycle; droite : 2e-3e cycles), regroupées en éléments :
    titre (lignes en gras), énoncé (ligne précédée d'une puce, avec ses lignes de suite) ou section (A—…)."""
    mots = page.extract_words(extra_attrs=["fontname", "size"])
    # phrase de bas de page (« Au premier cycle, l’élève découvre… ») : on coupe la page avant elle
    pied = [w["top"] for i, w in enumerate(mots) if w["text"] == "Au" and i + 2 < len(mots)
            and mots[i + 1]["text"] == "premier" and "découvre" in " ".join(x["text"] for x in mots[i:i + 8])]
    if pied:
        mots = [w for w in mots if w["top"] < min(pied) - 1]
    entete = [w["bottom"] for w in mots if w["text"] in ("3456", "Elementary", "Primaire")]
    debut = max(entete) + 3 if entete else 0
    puces = [i for i in page.images if i["x1"] - i["x0"] < 8 and 3 < i["bottom"] - i["top"] < 8]
    # renvoi « 1 » près des flèches du 1er cycle (dans la colonne de symbole)
    mots = [w for w in mots if not (w["text"].isdigit() and (w["size"] < 7 or geo["g"] - 2 <= w["x0"] < geo["d"]))]
    sortie = []
    # les titres débordent sur les colonnes de symboles, qui ne contiennent que des images
    for cote, (a, b) in (("gauche", (50, geo["d"] - 2)), ("droite", (geo["d"] - 2, 540))):
        zone = [w for w in mots if a <= w["x0"] and w["x1"] <= b + 2 and w["top"] > debut and w["top"] < page.height - 25
                and not (w["top"] > page.height - 45 and w["text"].isdigit())]  # numéro de page
        zone.sort(key=lambda w: (round(w["bottom"]), w["x0"]))
        lignes = []
        for w in zone:
            if lignes and abs(lignes[-1][-1]["bottom"] - w["bottom"]) <= 3:
                lignes[-1].append(w)
            else:
                lignes.append([w])
        for l in lignes:
            l.sort(key=lambda w: w["x0"])
            texte = re.sub(r"\s+", " ", " ".join(w["text"] for w in l)).strip()
            # titre en gras, parfois suivi d'un exemple en italique : « Marqueurs de relation (ex. : … ) »
            gras = all("Bold" in w["fontname"] for w in l[:2])
            haut, bas = min(w["top"] for w in l), max(w["bottom"] for w in l)
            puce = any(p["x1"] <= l[0]["x0"] + 1 and l[0]["x0"] - p["x1"] < 15 and haut - 4 <= (p["top"] + p["bottom"]) / 2 <= bas + 4
                       for p in puces)
            m = re.match(r"^([A-E])\s*[–—-]+\s*(.*)$", texte)
            if m:
                genre = "section"
            elif re.fullmatch(r"((e|er|re)\s*)+", texte):
                continue  # exposants de l'en-tête « 1er cycle, 2e cycle »
            elif EXCLUS.match(texte) or texte.isupper() or re.fullmatch(r"[\d\s]+|.*\bcycle\b.*", texte) and len(texte) < 30:
                continue
            elif gras:
                genre = "titre"
            elif puce:
                genre = "enonce"
            else:
                genre = "suite"
            prec = sortie[-1] if sortie and sortie[-1]["cote"] == cote else None
            if liste and genre == "suite" and prec and prec["genre"] == "enonce" and texte[:1].isupper():
                genre = "enonce"
            if genre == "suite" and prec and prec["genre"] == "titre" and l[0]["x0"] > prec["x0"] + 10:
                genre = "enonce"  # puce manquante : le retrait distingue l'énoncé du titre
            if prec and ((genre == "suite" and prec["genre"] in ("enonce", "titre"))
                         or (genre == "titre" and prec["genre"] == "titre" and haut - prec["bas"] < 6
                             and not prec["texte"].endswith(")"))):
                prec["texte"] += " " + texte
                prec["bas"] = bas
                continue
            # suite d'un énoncé commencé à la page précédente (minuscule initiale)
            premier = not any(x["cote"] == cote for x in sortie)
            suite_page = premier and (genre == "suite" or (genre == "enonce" and texte[:1].islower()))
            if genre == "suite":
                genre = "enonce"  # énoncé sans puce visible
            sortie.append({"cote": cote, "genre": genre, "texte": texte, "top": haut, "bas": bas, "page": page.page_number,
                           "x0": l[0]["x0"], "suitePage": suite_page})
    return sortie


def construire(pdf_path):
    pdf = pdfplumber.open(pdf_path)
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            n["id"] += "-bis"
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    def enfants(i):
        return sum(1 for n in noeuds if n["parent"] == i)

    for o, (rng, code, libelle) in enumerate(CATEGORIES, start=1):
        racine = ajouter({"id": f"{PID}.{code}", "parent": None, "type": "categorie", "libelle": libelle, "ordre": o,
                          "source": {"fichier": SRC, "page": rng[0]}})
        tous = []
        for no in rng:
            page = pdf.pages[no - 1]
            geo = geometrie_page(page)
            els = elements(page, geo, liste=code == "reperes-culturels")
            # bande verticale de chaque énoncé : jusqu'au prochain élément du même côté
            for cote in ("gauche", "droite"):
                c_els = [e for e in els if e["cote"] == cote]
                for k, e in enumerate(c_els):
                    e["fin"] = c_els[k + 1]["top"] - 3 if k + 1 < len(c_els) else e["bas"] + 12
            bandes_d = [{"page": no, "top": e["top"] - 4, "bas": e["fin"]} for e in els if e["cote"] == "droite" and e["genre"] in ("enonce", "titre")]
            lus = extract_pda.lire_cases(pdf_path, bandes_d, NIVEAUX[2:], geometrie=lambda p, g=geo: (g["a"], g["annees"]))
            for e in els:
                if e["genre"] in ("enonce", "titre"):
                    e["lu"] = lus.get((no, e["top"] - 4), {}) if e["cote"] == "droite" else {}
            tous += els
        section, theme = racine, None
        dernier, dernier_genre, page_vue = {}, {}, {}
        for e in sorted(tous, key=lambda e: (e["page"], round(e["top"] / 4), e["cote"] != "gauche")):
            t, s = e["texte"], {"fichier": SRC, "page": e["page"]}
            if e["genre"] == "section":
                m = re.match(r"^([A-E])\s*[–—-]+\s*(.*)$", t)
                if f"{racine['id']}.s{m.group(1).lower()}" in par_id:
                    continue  # même section répétée de l'autre côté
                lib = re.split(r"\s+[A-E]\s*[–—-]+", m.group(2))[0].strip()
                lib = lib[:1] + lib[1:].lower() if lib.isupper() else lib
                section = ajouter({"id": f"{racine['id']}.s{m.group(1).lower()}", "parent": racine["id"], "type": "section",
                                   "code": m.group(1), "libelle": lib, "ordre": ord(m.group(1)) - 64, "source": s})
                theme = None
                continue
            if e["genre"] == "titre" and code == "reperes-culturels" and e["cote"] == "droite":
                e["genre"] = "enonce"  # produits culturels : chaque ligne en gras est un énoncé avec sa progression
            if e["genre"] == "titre":
                dernier_genre[e["cote"]] = "titre"
                meme = theme is not None and theme["_rangee"][0] == e["page"] and abs(theme["_rangee"][1] - e["top"]) < 6 \
                    and theme["_cotes"].isdisjoint({e["cote"]})
                if not meme:
                    theme = ajouter({"id": f"{section['id']}.t{enfants(section['id']) + 1:02d}", "parent": section["id"],
                                     "type": "theme", "libelle": t, "ordre": enfants(section["id"]) + 1,
                                     "source": s, "_rangee": (e["page"], e["top"]), "_cotes": set()})
                theme["_cotes"].add(e["cote"])
                if e["cote"] == "gauche":
                    theme.setdefault("attributs", {})["libellePremierCycle"] = t
                else:
                    theme["libelle"] = t
                continue
            prec = dernier.get(e["cote"])
            ouvert = prec is not None and prec["libelle"].count("(") > prec["libelle"].count(")")
            nouvelle_page = prec is not None and prec["source"]["page"] < e["page"] and page_vue.get(e["cote"]) != e["page"]
            page_vue[e["cote"]] = e["page"]
            if e["genre"] == "enonce" and prec is not None and dernier_genre.get(e["cote"]) == "enonce" \
                    and (e.get("suitePage") or (nouvelle_page and ouvert)):
                prec["libelle"] += " " + t
                continue
            parent = theme or section
            n = {"id": f"{parent['id']}.e{enfants(parent['id']) + 1:02d}", "parent": parent["id"], "type": "enonce",
                 "libelle": t, "ordre": enfants(parent["id"]) + 1}
            attributs = {"cycle": 1 if e["cote"] == "gauche" else 23}
            if e["cote"] == "gauche":
                # 1er cycle : tout le contenu est en familiarisation (une flèche couvre souvent un bloc entier)
                n["progression"] = {"prim1": "amorce", "prim2": "amorce"}
                attributs["familiarisation"] = True
            else:
                prog = {k: v[0][0] for k, v in e.get("lu", {}).items()}
                if prog:
                    n["progression"] = dict(sorted(prog.items()))
            n["attributs"] = attributs
            n["source"] = s
            dernier[e["cote"]] = ajouter(n)
            dernier_genre[e["cote"]] = "enonce"
    for n in noeuds:
        n.pop("_rangee", None)
        n.pop("_cotes", None)
    return noeuds, alertes


def document(noeuds):
    c = lambda i, lib, **kw: {"id": f"{PID}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    criteres = [
        # 1er cycle (programme de 2006)
        c(1, "Démonstration de sa compréhension des textes", description="1er cycle, Mobiliser sa compréhension de textes entendus"),
        c(2, "Utilisation de mots et d’expressions tirés des textes", description="1er cycle"),
        c(3, "Utilisation de stratégies d’apprentissage", description="1er cycle"),
        c(4, "Démonstration de sa compréhension de messages oraux", description="1er cycle, Communiquer oralement en anglais"),
        c(5, "Utilisation de mots, de groupes de mots et de courtes expressions", description="1er cycle"),
        c(6, "Utilisation de stratégies de dépannage et d’apprentissage", description="1er cycle"),
        # 2e et 3e cycles
        c(7, "Utilisation d’un langage fonctionnel"),
        c(8, "Utilisation de stratégies"),
        c(9, "Participation aux échanges"),
        c(10, "Prononciation"),
        c(11, "Démonstration de la compréhension des éléments essentiels et du sens global"),
        c(12, "Exécution de tâches"),
        c(13, "Respect des consignes"),
        c(14, "Respect des conventions linguistiques visées par la tâche"),
        c(15, "Caractéristiques du produit final"),
    ]
    compet = [
        {"id": f"{PID}.comp1a", "numero": 1, "enonce": "Mobiliser sa compréhension de textes entendus (1er cycle)",
         "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3)]},
        {"id": f"{PID}.comp2a", "numero": 2, "enonce": "Communiquer oralement en anglais (1er cycle)",
         "criteres": [f"{PID}.crit{i}" for i in (4, 5, 6)]},
        {"id": f"{PID}.comp1", "numero": 1, "enonce": "Interagir oralement en anglais (2e et 3e cycles)",
         "criteres": [f"{PID}.crit{i}" for i in (7, 8, 9, 10)]},
        {"id": f"{PID}.comp2", "numero": 2, "enonce": "Réinvestir sa compréhension de textes lus et entendus (2e et 3e cycles)",
         "criteres": [f"{PID}.crit{i}" for i in (8, 11, 12)]},
        {"id": f"{PID}.comp3", "numero": 3, "enonce": "Écrire des textes (2e et 3e cycles)",
         "criteres": [f"{PID}.crit{i}" for i in (8, 13, 14, 15)]},
    ]
    types = [
        {"type": "categorie", "etiquette": "Catégorie de savoirs essentiels", "evaluable": True},
        {"type": "section", "etiquette": "Section", "evaluable": True},
        {"type": "theme", "etiquette": "Thème", "evaluable": True},
        {"type": "enonce", "etiquette": "Énoncé", "evaluable": True},
    ]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID, "titre": "Anglais, langue seconde", "domaine": "Langues", "discipline": "Anglais, langue seconde",
            "ordre": "primaire", "niveaux": NIVEAUX, "anneePublication": 2009,
            "sources": [{"fichier": SRC, "role": "progression"},
                        {"fichier": "PFEQ-anglais-langue-seconde-1er-cycle-primaire.pdf", "role": "programme"},
                        {"fichier": "PFEQ-anglais-langue-seconde-2e-3e-cycles-primaire.pdf", "role": "programme"}],
        },
        "competences": compet,
        "criteresEvaluation": criteres,
        "typesNoeuds": types,
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, alertes = construire(sys.argv[1])
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
