"""Construit les programmes du primaire dont la PDA suit le format A. / 1. / 1.1. / a. :
- science-technologie.json (Science et technologie, 2009)
- univers-social.json (Géographie, histoire et éducation à la citoyenneté, 2009)

Usage : python3 scripts/build_pda_primaire.py <science|univers-social> <pda.pdf> <sortie.json>
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

NIVEAUX = ["prim1", "prim2", "prim3", "prim4", "prim5", "prim6"]
ETIQ = re.compile(r"^(?:(?P<sec>[A-Z])|(?P<sous>\d+\.\d+)|(?P<num>\d+)|(?P<let>[a-z]))\.\s+(?P<txt>.*)$")

CONFIGS = {
    "science": {
        "pid": "prim-science-technologie",
        "src": "PFEQ-progression-apprentissages-science-technologie-primaire.pdf",
        "drive": "17aEhviReXvL_RAvNpd-pK_NZpPY3xgi9",
        "titre": "Science et technologie",
        "domaine": "Mathématique, science et technologie",
        "niveaux": NIVEAUX,
        "annee": 2009,
        "racine": ("univers", "Univers"),
        "decoupage": [
            (range(4, 8), "mat", "L’univers matériel"),
            (range(8, 11), "ter", "La Terre et l’espace"),
            (range(11, 14), "viv", "L’univers vivant"),
        ],
        "strategies": 14,  # page de stratégies en liste à puces, sans progression
        "accent": "Énoncé en gras : connaissance sur laquelle il est souhaitable de mettre l’accent.",
        "cadre": ("PFEQ-cadre-evaluation-science-technologie-primaire.pdf", "1dkWmJlRBxl2R124PrpkoFFMkVj0K5ft7"),
    },
    "univers-social": {
        "pid": "prim-univers-social",
        "src": "PFEQ-progression-apprentissages-univers-social-primaire.pdf",
        "drive": "1jJUM0Hhj6w75I-7t2HggixCGUJqSYM6p",
        "titre": "Géographie, histoire et éducation à la citoyenneté",
        "domaine": "Univers social",
        "niveaux": NIVEAUX,
        "annee": 2009,
        "racine": ("volet", "Volet"),
        "decoupage": [
            (range(4, 12), "org", "Connaissances liées à l’organisation d’une société sur son territoire"),
            (range(12, 14), "chg", "Connaissances liées au changement dans une société sur son territoire"),
            (range(14, 16), "div", "Connaissances liées à la diversité des sociétés et de leur territoire"),
            (range(16, 18), "dem", "Démarche de recherche et de traitement de l’information en géographie et en histoire"),
            (range(18, 20), "tech", "Techniques particulières à la géographie et à l’histoire"),
        ],
        "strategies": None,
        "accent": None,
        "cadre": ("PFEQ-cadre-evaluation-univers-social-primaire.pdf", "1SidbNxTFqOMdfAvW_kAq0EciJjyIFgM4"),
    },
}


def joindre(lignes):
    t = ""
    for l in lignes:
        t = t + l if t.endswith("-") and not t.endswith(" -") else (t + " " + l if t else l)
    return re.sub(r"\s+", " ", t).strip()


def strategies(pdf, page, pid, src):
    """Page de stratégies : trois listes à puces sans progression (« Stratégies d’exploration », etc.)."""
    texte = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), pdf, "-"],
                           capture_output=True, text=True, check=True).stdout
    noeuds, groupe, item, n_g = [], None, None, 0
    rid = f"{pid}.strat"
    noeuds.append({"id": rid, "parent": None, "type": "strategies", "libelle": "Stratégies", "ordre": 90,
                   "source": {"fichier": src, "page": page}})
    for l in (x.strip() for x in texte.splitlines()):
        if not l or l.isdigit():
            continue
        if re.match(r"^Stratégies d.(exploration|instrumentation)$|^Stratégies de communication$", l):
            n_g += 1
            groupe = {"id": f"{rid}.g{n_g}", "parent": rid, "type": "groupe", "libelle": l, "ordre": n_g,
                      "source": {"fichier": src, "page": page}}
            noeuds.append(groupe)
            item = None
            continue
        if groupe is None:
            continue  # texte d'introduction
        if item is not None and not item["libelle"].endswith("."):
            item["libelle"] = joindre([item["libelle"], l])
            continue
        rang = sum(1 for n in noeuds if n["parent"] == groupe["id"]) + 1
        item = {"id": f"{groupe['id']}.{rang:02d}", "parent": groupe["id"], "type": "strategie", "libelle": l,
                "ordre": rang, "source": {"fichier": src, "page": page}}
        noeuds.append(item)
    for n in noeuds:
        if n["type"] == "strategie":
            n["libelle"] = n["libelle"].rstrip(".")
    return noeuds


def construire(pdf, cfg):
    pid, src = cfg["pid"], cfg["src"]
    pages = sorted({p for r, _, _ in cfg["decoupage"] for p in r})
    lignes = extract_pda.extraire(pdf, pages, NIVEAUX)
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            return par_id[n["id"]]
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    def enfants(i):
        return sum(1 for n in noeuds if n["parent"] == i)

    for r_idx, (rng, code, libelle) in enumerate(cfg["decoupage"], start=1):
        rid = f"{pid}.{code}"
        racine = ajouter({"id": rid, "parent": None, "type": cfg["racine"][0], "libelle": libelle, "ordre": r_idx,
                          "source": {"fichier": src, "page": rng[0]}})
        section = num = sous = dernier = None
        compteur = {}
        dans = [x for x in lignes if x["page"] in rng]
        for i_l, l in enumerate(dans):
            texte = [t for t in (l["texteLarge"] if l["large"] else l["texte"]) if not re.fullmatch(r"(\d(re|e)\s*)+", t)]
            if not texte:
                continue
            premier = texte[0]
            m = ETIQ.match(premier)
            s = {"fichier": src, "page": l["page"]}
            if not m:
                if l["top"] < 20 and dernier is not None:  # suite d'une ligne coupée par un saut de page
                    dernier["libelle"] = joindre([dernier["libelle"]] + texte)
                    for k, v in l["progression"].items():
                        dernier.setdefault("progression", {}).setdefault(k, v)
                elif premier.startswith(("L’élève", "Les énoncés écrits", "Primaire", "Légende")) or "cycle" in premier \
                        or (premier.isdigit() and len(texte) > 1 and texte[1].startswith("Légende")):
                    pass
                elif l["progression"] and dernier is not None:
                    parent = par_id[dernier["parent"]] if dernier.get("progression") else dernier
                    rang = enfants(parent["id"]) + 1
                    dernier = ajouter({"id": f"{parent['id']}.e{rang:02d}", "parent": parent["id"], "type": "enonce",
                                       "libelle": joindre(texte), "ordre": rang, "progression": l["progression"], "source": s})
                else:
                    alertes.append(f"p.{l['page']} ligne ignorée : {premier[:70]}")
                continue
            txt = joindre([m["txt"]] + texte[1:])
            if m["sec"] and len(texte) > 1 and texte[1][:1].isupper():
                # sous-titre de section (ex. « Première représentation d’une société (1er cycle) »)
                txt = joindre([m["txt"]]) + " — " + joindre(texte[1:])

            def feuille(n):
                if l["progression"]:
                    n["type"] = "enonce"
                    n["progression"] = l["progression"]
                    if cfg["accent"] and l["gras"]:
                        n["attributs"] = {"accent": True}
                return n

            if m["sec"]:
                section = ajouter({"id": f"{rid}.{m['sec'].lower()}", "parent": rid, "type": "section", "code": m["sec"],
                                   "libelle": re.sub(r"\s+(\d(re|e)\s*)+$", "", txt), "ordre": ord(m["sec"]) - 64, "source": s})
                num = sous = None
                continue
            if m["sous"]:
                if num is None:
                    alertes.append(f"p.{l['page']} sous-section sans section : {premier[:50]}")
                    continue
                k = int(m["sous"].split(".")[1])
                if k != enfants(num["id"]) + 1 and not any(c["type"] == "enonce" for c in noeuds if c["parent"] == num["id"]):
                    alertes.append(f"p.{l['page']} {m['sous']} inattendu sous {num['id']}")
                sous = dernier = ajouter(feuille({"id": f"{num['id']}.{k:02d}", "parent": num["id"], "type": "sous-section",
                                                  "code": m["sous"], "libelle": txt, "ordre": k, "source": s}))
                continue
            if m["num"]:
                parent = (section or racine)["id"]
                k = int(m["num"])
                attendu = compteur.get(parent, 0) + 1
                suivante = next((x for x in dans[i_l + 1:] if x["texte"]), None)
                enfant = suivante is not None and re.match(r"^([a-z]|\d+\.\d+)\.\s", suivante["texte"][0])
                if not l["progression"] and (k != attendu or not enfant):
                    continue  # note de bas de page (numérotée, sans symboles ni sous-éléments)
                if k != attendu:
                    alertes.append(f"p.{l['page']} numéro {k} au lieu de {attendu} sous {parent}")
                compteur[parent] = k
                num = dernier = ajouter(feuille({"id": f"{parent}.{k:02d}", "parent": parent, "type": "savoir",
                                                 "code": m["num"], "libelle": txt, "ordre": k, "source": s}))
                sous = None
                continue
            parent = sous or num or section or racine
            rang = ord(m["let"]) - 96
            if rang != enfants(parent["id"]) + 1:
                alertes.append(f"p.{l['page']} lettre {m['let']} inattendue sous {parent['id']}")
            dernier = ajouter(feuille({"id": f"{parent['id']}.{m['let']}", "parent": parent["id"], "type": "sous-savoir",
                                       "code": m["let"], "libelle": txt, "ordre": rang, "source": s}))

    if cfg["strategies"]:
        noeuds += strategies(pdf, cfg["strategies"], pid, src)
    for n in noeuds:
        if n["type"] in ("savoir", "sous-section", "sous-savoir") and not any(c["parent"] == n["id"] for c in noeuds):
            alertes.append(f"{n['id']} : élément sans progression ni enfant")
    return noeuds, alertes


def document(noeuds, cfg, nom):
    pid = cfg["pid"]
    c = lambda i, lib, **kw: {"id": f"{pid}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    pond = "Les trois compétences sont évaluées ensemble : 100 % du résultat disciplinaire aux 2e et 3e cycles."
    if nom == "science":
        compet = [
            {"id": f"{pid}.comp1", "numero": 1,
             "enonce": "Proposer des explications ou des solutions à des problèmes d’ordre scientifique ou technologique",
             "composantes": [pond], "criteres": [f"{pid}.crit{i}" for i in (1, 2, 3, 4, 5)]},
            {"id": f"{pid}.comp2", "numero": 2,
             "enonce": "Mettre à profit les outils, objets et procédés de la science et de la technologie",
             "composantes": [pond], "criteres": [f"{pid}.crit{i}" for i in (1, 2, 3, 4, 5)]},
            {"id": f"{pid}.comp3", "numero": 3, "enonce": "Communiquer à l’aide des langages utilisés en science et en technologie",
             "composantes": [pond], "criteres": [f"{pid}.crit{i}" for i in (1, 2, 3, 4, 5)]},
        ]
        criteres = [
            c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
              description="Univers matériel, Terre et espace, univers vivant; les stratégies font l’objet d’une rétroaction seulement"),
            c(2, "Description adéquate du problème"),
            c(3, "Mise en œuvre d’une démarche appropriée"),
            c(4, "Utilisation appropriée d’instruments, d’outils ou de techniques"),
            c(5, "Utilisation appropriée des connaissances scientifiques et technologiques"),
        ]
    else:
        compet = [
            {"id": f"{pid}.comp1", "numero": 1, "enonce": "Lire l’organisation d’une société sur son territoire",
             "composantes": [pond], "criteres": [f"{pid}.crit1", f"{pid}.crit2"]},
            {"id": f"{pid}.comp2", "numero": 2, "enonce": "Interpréter le changement dans une société et sur son territoire",
             "composantes": [pond], "criteres": [f"{pid}.crit1", f"{pid}.crit2"]},
            {"id": f"{pid}.comp3", "numero": 3, "enonce": "S’ouvrir à la diversité des sociétés et de leur territoire",
             "composantes": [pond], "criteres": [f"{pid}.crit1", f"{pid}.crit2"]},
        ]
        criteres = [
            c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
              description="La démarche de recherche et les techniques font l’objet d’une rétroaction seulement"),
            c(2, "Utilisation appropriée de connaissances"),
        ]
    types = [
        {"type": cfg["racine"][0], "etiquette": cfg["racine"][1], "evaluable": True},
        {"type": "section", "etiquette": "Section", "evaluable": True},
        {"type": "savoir", "etiquette": "Savoir", "evaluable": True},
        {"type": "sous-section", "etiquette": "Sous-section", "evaluable": True},
        {"type": "sous-savoir", "etiquette": "Précision", "evaluable": True},
        {"type": "enonce", "etiquette": "Énoncé", "evaluable": True},
    ]
    if cfg["strategies"]:
        types += [{"type": "strategies", "etiquette": "Stratégies", "evaluable": False},
                  {"type": "groupe", "etiquette": "Groupe de stratégies", "evaluable": False},
                  {"type": "strategie", "etiquette": "Stratégie", "evaluable": True}]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": pid, "titre": cfg["titre"], "domaine": cfg["domaine"], "discipline": cfg["titre"],
            "ordre": "primaire", "niveaux": cfg["niveaux"], "anneePublication": cfg["annee"],
            "sources": [{"fichier": src, "driveId": d, "role": r} for src, d, r in
                        [(cfg["src"], cfg["drive"], "progression"), (cfg["cadre"][0], cfg["cadre"][1], "cadre-evaluation")]],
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
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(document(noeuds, cfg, nom), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
