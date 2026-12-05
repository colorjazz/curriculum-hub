"""Construit les programmes d'anglais, langue seconde, du secondaire à partir des Progressions des apprentissages :
- data/secondaire/anglais/anglais-base.json (programme de base, 20 août 2010)
- data/secondaire/anglais/anglais-enrichi.json (programme enrichi)

Usage : python3 scripts/build_anglais_secondaire.py <base|enrichi> <pda.pdf> <sortie.json>

Particularités :
- Cinq volets : Culture, Répertoire linguistique, Stratégies, Démarches, Textes.
- Une colonne « Primaire » (lettre P = notions vues au primaire) précède les cinq années.
- Les stratégies « 1.1. Faire des gestes » portent leur définition sur une ligne « a. … » : elle va dans
  attributs.description, et la progression reste sur la stratégie.
- Les listes à puces dans une case (ex. domaines généraux de formation) deviennent des noeuds « element ».
- Le cadre d'évaluation précise que Culture et Stratégies font l'objet d'une rétroaction seulement :
  attributs.auBulletin = false sur ces deux volets (s'applique à tout leur sous-arbre).
"""
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

N5 = ["sec1", "sec2", "sec3", "sec4", "sec5"]
N6 = ["primaire"] + N5
CADRE = ("PFEQ-cadre-evaluation-anglais-langue-seconde-secondaire.pdf", "1tKzSMLONY68yQOvTgh6TLGVE9AgkhPkI")

CONFIGS = {
    "base": {
        "pid": "sec-anglais-base", "titre": "Anglais, langue seconde (programme de base)", "annee": 2010,
        "src": "PFEQ-progression-apprentissages-anglais-langue-seconde-base-secondaire.pdf",
        "drive": "19iBDyAC7cz3d4rP0qP74fRAzoGCSlu9t",
        "programmes": [("PFEQ-anglais-langue-seconde-premier-cycle-secondaire.pdf", "18DOXRtT3b6NsIaUptipjjcOk4zMDZv0I"),
                       ("PFEQ-anglais-langue-seconde-base-deuxieme-cycle-secondaire.pdf", "1R7ric1oes5rVGzq9FCoQpOueLTVR2XnX")],
        "volets": [(range(6, 7), "culture"), (range(7, 13), "repertoire"), (range(13, 16), "strategies"),
                   (range(16, 20), "demarches"), (range(20, 21), "textes")],
    },
    "enrichi": {
        "pid": "sec-anglais-enrichi", "titre": "Anglais, langue seconde (programme enrichi)", "annee": 2010,
        "src": "PFEQ-progression-apprentissages-anglais-langue-seconde-enrichi-secondaire.pdf",
        "drive": "1q8xP0TJdsr5EdovVf3bqrvNED2tEPz-f",
        "programmes": [("PFEQ-anglais-langue-seconde-premier-cycle-secondaire.pdf", "18DOXRtT3b6NsIaUptipjjcOk4zMDZv0I"),
                       ("PFEQ-anglais-langue-seconde-enrichi-deuxieme-cycle-secondaire.pdf", "1V5_Lo9NCBglyN8aLYCeEBi7f_1oancQQ")],
        "volets": [(range(6, 8), "culture"), (range(8, 14), "repertoire"), (range(14, 17), "strategies"),
                   (range(17, 22), "demarches"), (range(22, 24), "textes")],
    },
}
VOLETS = {
    "culture": ("Culture", False),
    "repertoire": ("Répertoire linguistique", True),
    "strategies": ("Stratégies", False),
    "demarches": ("Démarches", True),
    "textes": ("Textes", True),
}

ETIQ = re.compile(r"^(?:(?P<maj>[A-E])(?:\.\s*(?P<sub>\d)\s*-)?|(?P<sous>\d+\.\d+)|(?P<num>\d+)|(?P<let>[a-z]))\.?\s+(?P<txt>.*)$")


def joindre(lignes):
    t = ""
    for l in lignes:
        t = t + l if t.endswith("-") and not t.endswith(" -") else (t + " " + l if t else l)
    return re.sub(r"\s+", " ", t).strip()


def lignes_texte(page, top, bot, x_droite):
    """Lignes de la colonne de texte avec leur retrait et la présence d'une puce (petite image) devant elles."""
    mots = extract_pda._mots(page, top, bot, 50, x_droite)
    mots.sort(key=lambda w: w["bottom"])
    groupes, y = [], None
    for w in mots:
        if y is None or abs(w["bottom"] - y) > 3:
            groupes.append([])
            y = w["bottom"]
        groupes[-1].append(w)
    puces = [i for i in page.images if i["x1"] < x_droite and i["x1"] - i["x0"] < 12 and top <= i["top"] <= bot]
    sortie = []
    for g in groupes:
        g.sort(key=lambda w: w["x0"])
        haut, bas = min(w["top"] for w in g), max(w["bottom"] for w in g)
        puce = any(i["x1"] <= g[0]["x0"] + 1 and haut - 3 <= (i["top"] + i["bottom"]) / 2 <= bas + 3 for i in puces)
        sortie.append({"x0": g[0]["x0"], "texte": " ".join(w["text"] for w in g), "puce": puce})
    return sortie


def construire(pdf, cfg):
    pid, src = cfg["pid"], cfg["src"]
    doc = pdfplumber.open(pdf)
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            n["id"] += "-bis"
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    for r_idx, (rng, code) in enumerate(cfg["volets"], start=1):
        libelle, au_bulletin = VOLETS[code]
        rid = f"{pid}.{code}"
        racine = {"id": rid, "parent": None, "type": "volet", "libelle": libelle, "ordre": r_idx}
        if not au_bulletin:
            racine["attributs"] = {"auBulletin": False}
        racine["source"] = {"fichier": src, "page": rng[0]}
        ajouter(racine)
        lignes = extract_pda.extraire(pdf, list(rng), N6)
        lues = extract_pda.lire_cases(pdf, lignes, N6)
        pile = [(0, racine)]
        for l in lignes:
            page = doc.pages[l["page"] - 1]
            x_droite, _ = extract_pda._geometrie(page, 50, 536, 6)
            lt = lignes_texte(page, l["top"], l["bas"], x_droite)
            if not lt or lt[0]["x0"] < 55 or lt[0]["x0"] > 95:
                continue  # paragraphes d'introduction, titres de tableau, légende
            m = ETIQ.match(lt[0]["texte"])
            if not m:
                if lt[0]["x0"] < 80:
                    alertes.append(f"p.{l['page']} ligne non étiquetée : {lt[0]['texte'][:60]}")
                continue
            principal, description, elements = [m["txt"]], [], []
            for x in lt[1:]:
                # puce : image (parfois absente, dessinée en vecteurs) ou retrait de liste avec majuscule initiale
                if x["puce"] or (x["x0"] > 115 and not (elements and re.match(r"^[(a-zà-ÿ]", x["texte"]))):
                    elements.append([x["texte"]])
                elif elements and x["x0"] > 110:
                    elements[-1].append(x["texte"])
                elif m["sous"] and (description or re.match(r"^a\.\s", x["texte"])):
                    description.append(re.sub(r"^a\.\s+", "", x["texte"]))
                elif m["maj"]:
                    description.append(x["texte"])
                else:
                    principal.append(x["texte"])
            if m["maj"]:
                rang, etiq = 0.5, m["maj"] + (f".{m['sub']}" if m["sub"] else "")
                nid, ordre, typ = f"{pile[0][1]['id']}.s{etiq.lower().replace('.', '')}", ord(m["maj"]) - 64, "section"
            elif m["num"]:
                rang, etiq, typ = 1, m["num"], "rubrique"
            elif m["sous"]:
                rang, etiq, typ = 2, m["sous"], "sous-rubrique"
            else:
                rang, etiq, typ = 3, m["let"], "precision"
            while pile[-1][0] >= rang:
                pile.pop()
            parent = pile[-1][1]
            if rang == 1:
                nid, ordre = f"{parent['id']}.{int(etiq):02d}", int(etiq)
            elif rang == 2:
                k = int(etiq.split(".")[1])
                nid, ordre = f"{parent['id']}.{k:02d}", k
                if parent.get("code") != etiq.split(".")[0]:
                    alertes.append(f"p.{l['page']} {etiq} sous {parent.get('code')}")
            elif rang == 3:
                nid, ordre = f"{parent['id']}.{etiq}", ord(etiq) - 96
                if ordre != sum(1 for n in noeuds if n["parent"] == parent["id"] and n["type"] == "precision") + 1:
                    alertes.append(f"p.{l['page']} lettre {etiq} inattendue sous {parent['id']}")
            elif m["sub"]:
                ordre = ordre * 10 + int(m["sub"])
            n = {"id": nid, "parent": parent["id"], "type": typ, "code": etiq, "libelle": joindre(principal), "ordre": ordre}
            prog, attributs = {}, {}
            for k, paires in lues.get((l["page"], l["top"]), {}).items():
                if k == "primaire":
                    continue
                statuts = [st for st, _ in paires]
                if len(set(statuts)) > 1:
                    alertes.append(f"{nid} : plusieurs symboles en {k}")
                prog[k] = statuts[0]
            if l["cases"].get("primaire", "").strip() == "P" or "primaire" in lues.get((l["page"], l["top"]), {}):
                attributs["acquisPrimaire"] = True
            if description:
                attributs["description"] = joindre(description)
            if prog:
                n["progression"] = dict(sorted(prog.items()))
            if attributs:
                n["attributs"] = attributs
            n["source"] = {"fichier": src, "page": l["page"]}
            n = ajouter(n)
            pile.append((rang, n))
            for i, el in enumerate(elements, start=1):
                ajouter({"id": f"{n['id']}.e{i:02d}", "parent": n["id"], "type": "element", "libelle": joindre(el),
                         "ordre": i, "source": {"fichier": src, "page": l["page"]}})
    for n in noeuds:
        if n["type"] in ("precision", "sous-rubrique") and "progression" not in n \
                and not any(c["parent"] == n["id"] for c in noeuds):
            alertes.append(f"{n['id']} : élément sans progression ni enfant")
    return noeuds, alertes


def document(noeuds, cfg, nom):
    pid = cfg["pid"]
    c = lambda i, lib, **kw: {"id": f"{pid}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    retro = "Fait l’objet d’une rétroaction, mais n’entre pas dans le résultat au bulletin"
    criteres = [
        c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
          description="Culture et Stratégies : rétroaction seulement (voir attributs.auBulletin des volets)"),
        c(2, "Participation aux interactions orales"),
        c(3, "Contenu du message"),
        c(4, "Articulation du message"),
        c(5, "Utilisation de stratégies et de ressources (1er cycle)", auBulletin=False, description=retro),
        c(6, "Gestion des stratégies et des ressources (2e cycle)", auBulletin=False, description=retro),
        c(7, "Signes manifestes de la compréhension des textes au moyen de la démarche de réponse"),
        c(8, "Utilisation des connaissances tirées des textes dans une tâche de réinvestissement"),
        c(9, "Participation aux démarches d’écriture et de production", auBulletin=False, description=retro),
        c(10, "Formulation du message"),
    ]
    if nom == "base":
        p1, p23 = {k: 40 for k in N5}, {k: 30 for k in N5}
    else:
        p1 = {"sec1": 40, "sec2": 40, "sec3": 40, "sec4": 34, "sec5": 34}
        p23 = {"sec1": 30, "sec2": 30, "sec3": 30, "sec4": 33, "sec5": 33}
    compet = [
        {"id": f"{pid}.comp1", "numero": 1, "enonce": "Interagir oralement en anglais", "ponderation": p1,
         "criteres": [f"{pid}.crit{i}" for i in (1, 2, 3, 4, 5, 6)]},
        {"id": f"{pid}.comp2", "numero": 2, "enonce": "Réinvestir sa compréhension des textes", "ponderation": p23,
         "criteres": [f"{pid}.crit{i}" for i in (1, 7, 8, 5, 6)]},
        {"id": f"{pid}.comp3", "numero": 3, "enonce": "Écrire et produire des textes", "ponderation": dict(p23),
         "criteres": [f"{pid}.crit{i}" for i in (1, 9, 3, 10, 5, 6)]},
    ]
    types = [
        {"type": "volet", "etiquette": "Volet", "evaluable": True},
        {"type": "section", "etiquette": "Section", "evaluable": True},
        {"type": "rubrique", "etiquette": "Rubrique", "evaluable": True},
        {"type": "sous-rubrique", "etiquette": "Stratégie ou sous-rubrique", "evaluable": True},
        {"type": "precision", "etiquette": "Précision", "evaluable": True},
        {"type": "element", "etiquette": "Élément d’une liste", "evaluable": True},
    ]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": pid, "titre": cfg["titre"], "domaine": "Langues", "discipline": "Anglais, langue seconde",
            "ordre": "secondaire", "niveaux": N5, "anneePublication": cfg["annee"],
            "sources": [{"fichier": cfg["src"], "driveId": cfg["drive"], "role": "progression"}]
                       + [{"fichier": f, "driveId": d, "role": "programme"} for f, d in cfg["programmes"]]
                       + [{"fichier": CADRE[0], "driveId": CADRE[1], "role": "cadre-evaluation"}],
        },
        "competences": compet,
        "criteresEvaluation": criteres,
        "typesNoeuds": types,
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    nom = sys.argv[1]
    cfg = CONFIGS[nom]
    noeuds, alertes = construire(sys.argv[2], cfg)
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    os.makedirs(os.path.dirname(sys.argv[3]), exist_ok=True)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(document(noeuds, cfg, nom), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
