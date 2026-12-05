"""Construit data/secondaire/science-technologie/science-technologie.json
(Science et technologie 1er et 2e cycle + Science et technologie de l'environnement)
à partir du PDF de la Progression des apprentissages (2011) et des cadres d'évaluation.

Usage : python3 scripts/build_science_technologie.py <pda.pdf> <sortie.json>
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

PID = "sec-science-technologie"
SRC_PDA = "PFEQ-progression-apprentissages-science-technologie-secondaire.pdf"
# Colonnes : ST 1re, 2e, 3e, 4e, puis STE 4e (un parcours optionnel)
CLES = ["sec1", "sec2", "sec3", "sec4", "STE:sec4"]
GEOMETRIE = (433, [(434, 452), (453, 471), (471, 489), (489, 507), (507, 537)])
DECOUPAGE = [  # (pages, code, libellé)
    (range(6, 18), "mat", "L’univers matériel"),
    (range(18, 28), "viv", "L’univers vivant"),
    (range(28, 35), "ter", "La Terre et l’espace"),
    (range(35, 44), "tec", "L’univers technologique"),
    (range(44, 48), "tech", "Techniques"),
    (range(48, 50), "strat", "Stratégies"),
]
ROMAINS = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv"]
ETIQ = re.compile(r"^(?:(?P<sec>[A-Z])|(?P<num>\d+)|(?P<let>[a-z]+))\.\s+(?P<txt>.*)$")


def joindre(lignes):
    t = ""
    for l in lignes:
        t = t + l if t.endswith("-") and not t.endswith(" -") else (t + " " + l if t else l)
    return re.sub(r"\s+", " ", t).strip()


def separer(prog):
    commun = {k: v for k, v in prog.items() if ":" not in k}
    parcours = {}
    for k, v in prog.items():
        if ":" in k:
            p, niv = k.split(":")
            parcours.setdefault(p, {})[niv] = v
    return commun, parcours


def _ligne_suivante_lettree(lignes, l):
    """Vrai si la ligne qui suit commence par une lettre de concept (j., k., …) : alors « i. » était un concept."""
    i = lignes.index(l)
    for x in lignes[i + 1:i + 6]:
        if x["texte"]:
            m = ETIQ.match(x["texte"][0])
            return bool(m and m["let"] and m["let"] not in ROMAINS)
    return False


CONFIG_ST = {
    "pid": PID, "src": SRC_PDA, "cles": CLES, "geometrie": GEOMETRIE, "decoupage": DECOUPAGE,
    "losange": "stSeulement",  # losange : énoncé propre au programme obligatoire de ce document
    "prealables": False,       # lignes sans étiquette = rappels d'autres programmes (chimie, physique)
}


def construire(pdf, cfg=None):
    cfg = cfg or CONFIG_ST
    PID, SRC_PDA = cfg["pid"], cfg["src"]  # noqa: N806
    pages_doc = sorted({p for pages, _, _ in cfg["decoupage"] for p in pages})
    # certaines pages (stratégies) ont une colonne de plus (primaire, 1er cycle) : géométrie propre
    speciales = cfg.get("pages_speciales", {})
    normales = [p for p in pages_doc if p not in speciales]
    lignes = extract_pda.extraire(pdf, normales, cfg["cles"], geometrie=cfg["geometrie"])
    for p, (geom, cles) in speciales.items():
        lignes += extract_pda.extraire(pdf, [p], cles, geometrie=geom)
    lignes.sort(key=lambda l: (l["page"], l["top"]))
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            return par_id[n["id"]]
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    def progression(n, prog, marque):
        # colonnes descriptives (ex. « primaire » des stratégies, lue comme texte) : pas une année
        prog = {k: v for k, v in prog.items() if ":" in k or k.startswith(("prim", "sec", "presco"))}
        commun, parcours = separer(prog)
        if commun:
            n["progression"] = commun
        if parcours:
            n["progressionParcours"] = parcours
        if marque:  # losange : énoncé propre au programme obligatoire ST
            n.setdefault("attributs", {})[cfg["losange"]] = True

    for u_idx, (pages, code, libelle) in enumerate(cfg["decoupage"], start=1):
        uid = f"{PID}.{code}"
        ajouter({"id": uid, "parent": None, "type": "univers", "libelle": libelle, "ordre": u_idx,
                 "source": {"fichier": SRC_PDA, "page": pages[0]}})
        univers = par_id[uid]
        section = groupe = sous = concept = sous_concept = dernier = None
        attendu_num, n_groupes = {}, 0

        def enfants(pid):
            return sum(1 for n in noeuds if n["parent"] == pid)

        for l in (x for x in lignes if x["page"] in pages):
            texte = list(l["texte"])
            premier = texte[0] if texte else ""
            m = ETIQ.match(premier)
            losange = "losange" in l["marques"]
            src = {"fichier": SRC_PDA, "page": l["page"]}
            # suite d'une ligne coupée par un saut de page (pas d'étiquette, pas de tiret, haut de page)
            titre_prealable = cfg["prealables"] and l["large"] and not l["progression"] and len(texte) <= 2
            if l["top"] < 20 and not m and dernier is not None and "tiret" not in l["marques"] \
                    and not premier.startswith(("Primaire", "Secondaire")) and not titre_prealable:
                if texte:
                    dernier["libelle"] = joindre([dernier["libelle"]] + texte)
                c, p = separer(l["progression"])
                for k, v in c.items():
                    dernier.setdefault("progression", {}).setdefault(k, v)
                for par, d in p.items():
                    for k, v in d.items():
                        dernier.setdefault("progressionParcours", {}).setdefault(par, {}).setdefault(k, v)
                continue
            if not texte or premier.startswith(("L’élève apprend", "Secondaire")):
                continue
            if cfg["prealables"] and premier.endswith("cycle du secondaire"):
                # bloc de rappel (« 1er cycle du secondaire » : concepts déjà vus) ou avertissement (« 2e cycle … »)
                cle = "rappelPremierCycle" if premier.startswith("1er") else "noteDeuxiemeCycle"
                univers.setdefault("attributs", {})[cle] = joindre(l["texteLarge"][1:])
                continue
            if premier.startswith("Primaire"):
                if section:
                    section.setdefault("attributs", {})["acquisPrimaire"] = joindre(l["texteLarge"][1:])
                continue
            if not m:
                if l["progression"]:  # énoncé sans numéro (sous un sous-concept, ou élément d'une liste à tirets)
                    parent = sous_concept or concept
                    if parent is None:
                        alertes.append(f"p.{l['page']} énoncé orphelin : {premier[:60]}")
                        continue
                    rang = enfants(parent["id"]) + 1
                    n = {"id": f"{parent['id']}.e{rang:02d}", "parent": parent["id"], "type": "enonce",
                         "libelle": joindre(texte), "ordre": rang, "source": src}
                    progression(n, l["progression"], losange)
                    dernier = ajouter(n)
                elif section is not None and len(texte) == 1 and l["large"]:
                    # intertitre centré (ex. « Fonction de nutrition ») : regroupe les sous-sections qui suivent
                    n_groupes += 1
                    groupe = ajouter({"id": f"{section['id']}.g{n_groupes}", "parent": section["id"], "type": "regroupement",
                                      "libelle": premier, "ordre": 50 + n_groupes, "source": src})
                    sous = concept = sous_concept = None
                elif cfg["prealables"] and l["large"] and len(texte) <= 2:
                    # concept préalable (vu dans un programme antérieur) : regroupe les énoncés sans numéro qui suivent
                    parent = (sous or section or univers)
                    rang = enfants(parent["id"]) + 1
                    sous_concept = dernier = ajouter({
                        "id": f"{parent['id']}.p{rang:02d}", "parent": parent["id"], "type": "prealable",
                        "libelle": joindre(texte), "ordre": 100 + rang, "source": src})
                else:
                    alertes.append(f"p.{l['page']} ligne ignorée : {premier[:70]}")
                continue
            if m["sec"]:
                section = ajouter({"id": f"{uid}.{m['sec'].lower()}", "parent": uid, "type": "section", "code": m["sec"],
                                   "libelle": joindre([m["txt"]] + texte[1:]), "ordre": ord(m["sec"]) - 64, "source": src})
                groupe = sous = concept = sous_concept = None
                n_groupes = 0
                continue
            if m["num"]:
                parent = (groupe or section or {"id": uid})["id"]
                num = int(m["num"])
                attendu = attendu_num.get(parent, 0) + 1
                if not l["progression"] and num != attendu:
                    continue  # note de bas de page
                if num != attendu:
                    alertes.append(f"p.{l['page']} numéro {num} au lieu de {attendu} sous {parent}")
                attendu_num[parent] = num
                txt = joindre([m["txt"]] + texte[1:])
                n = {"id": f"{parent}.{num:02d}", "parent": parent, "type": "sous-section", "code": m["num"],
                     "libelle": txt, "ordre": num, "source": src}
                if l["progression"]:  # stratégies : énoncé numéroté directement évaluable
                    n["type"] = "enonce"
                    if l.get("cases", {}).get("primaire") == "P":
                        n["attributs"] = {"acquisPrimaire": True}
                    if re.search(r"\sP$", txt):
                        n["libelle"] = txt[:-2]
                        n["attributs"] = {"acquisPrimaire": True}
                    progression(n, l["progression"], losange)
                sous = dernier = ajouter(n)
                concept = sous_concept = None
                continue
            lab = m["let"]
            txt = joindre([m["txt"]] + texte[1:])
            # « i. » : énoncé ou sous-concept en numérotation romaine sous un concept,
            # ou 9e lettre d'un concept (« i. Minéraux » après « h. »)
            # « i. », « v. », « x. » : numérotation romaine sous le concept courant si c'est le prochain rang attendu,
            # sinon lettre d'un nouveau concept (ex. « i. Minéraux » après « h. »)
            romain = (lab in ROMAINS and concept is not None
                      and ROMAINS.index(lab) + 1 == enfants(concept["id"]) + 1
                      and not (concept.get("type") == "enonce"))
            # « i. » directement sous une sous-section numérotée, sans concept (chimie, physique)
            if lab in ROMAINS and l["progression"] and concept is None and sous is not None \
                    and ROMAINS.index(lab) == sum(1 for n in noeuds if n["parent"] == sous["id"] and n.get("code") in ROMAINS):
                n = {"id": f"{sous['id']}.{lab}", "parent": sous["id"], "type": "enonce", "code": lab,
                     "libelle": txt, "ordre": ROMAINS.index(lab) + 1, "source": src, "_romain": True}
                progression(n, l["progression"], losange)
                dernier = ajouter(n)
                continue
            if romain:
                rang = ROMAINS.index(lab) + 1
                if l["progression"]:
                    parent = concept
                    n = {"id": f"{parent['id']}.{lab}", "parent": parent["id"], "type": "enonce", "code": lab,
                         "libelle": txt, "ordre": rang, "source": src}
                    progression(n, l["progression"], losange)
                    sous_concept = None
                else:
                    n = {"id": f"{concept['id']}.{lab}", "parent": concept["id"], "type": "sous-concept", "code": lab,
                         "libelle": txt, "ordre": rang, "source": src}
                if rang != enfants(concept["id"]) + 1:
                    alertes.append(f"p.{l['page']} {lab} inattendu sous {concept['id']}")
                dernier = ajouter(n)
                if not l["progression"]:
                    sous_concept = dernier
                continue
            if len(lab) != 1:
                alertes.append(f"p.{l['page']} étiquette inconnue : {premier[:60]}")
                continue
            parent = (sous or groupe or section or {"id": uid})["id"]
            rang = ord(lab) - 96
            if rang != sum(1 for n in noeuds if n["parent"] == parent and n["type"] in ("concept", "enonce")
                           and not n.get("_romain")) + 1:
                alertes.append(f"p.{l['page']} lettre {lab} inattendue sous {parent}")
            n = {"id": f"{parent}.{lab}", "parent": parent, "type": "concept", "code": lab,
                 "libelle": txt, "ordre": rang, "source": src}
            sous_concept = None
            if l["progression"]:  # concept sans sous-énoncés : directement évaluable
                n["type"] = "enonce"
                progression(n, l["progression"], losange)
                dernier = ajouter(n)
                concept = n
            else:
                concept = dernier = ajouter(n)

    for n in noeuds:
        n.pop("_romain", None)
    for n in noeuds:
        if n["type"] in ("concept", "sous-concept", "prealable") and not any(c["parent"] == n["id"] for c in noeuds):
            alertes.append(f"{n['id']} : concept sans énoncé")
        if n["type"] == "enonce" and not n.get("progression") and not n.get("progressionParcours"):
            alertes.append(f"{n['id']} : aucune progression lue")
    return noeuds, alertes


def document(noeuds):
    c = lambda i, lib, **kw: {"id": f"{PID}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Science et technologie (1er et 2e cycle) et Science et technologie de l’environnement",
            "domaine": "Mathématique, science et technologie",
            "discipline": "Science et technologie",
            "ordre": "secondaire",
            "niveaux": ["sec1", "sec2", "sec3", "sec4"],
            "parcours": ["STE"],
            "anneePublication": 2011,
            "sources": [
                {"fichier": SRC_PDA, "driveId": "1eT2_XUeYNxOUqFyjuWXUYBtefoE4l1qZ", "role": "progression"},
                {"fichier": "PFEQ-cadre-evaluation-science-technologie-premier-cycle-secondaire.pdf",
                 "driveId": "10vOftCncsySbQfrbcAVbRlJj8XJ3vZtI", "role": "cadre-evaluation"},
                {"fichier": "PFEQ-cadre-evaluation-science-technologie-deuxieme-cycle-secondaire.pdf",
                 "driveId": "1-7zPJ-hmb28-oHPFZ5GbwF_S_CV9OBcc", "role": "cadre-evaluation"},
                {"fichier": "PFEQ-cadre-evaluation-science-technologie-environnement-secondaire.pdf",
                 "driveId": "1axiSyzRWnY0kd_1LXjOZD4_hrUet79U1", "role": "cadre-evaluation"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1,
             "enonce": "Chercher des réponses ou des solutions à des problèmes d’ordre scientifique ou technologique",
             "composantes": ["Volet pratique"],
             "ponderation": {"sec1": 40, "sec2": 40, "sec3": 40, "sec4": 40},
             "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3, 4, 5)]},
            {"id": f"{PID}.comp2", "numero": 2, "enonce": "Mettre à profit ses connaissances scientifiques et technologiques",
             "composantes": ["Volet théorique, évalué avec la compétence 3"],
             "ponderation": {"sec1": 60, "sec2": 60, "sec3": 60, "sec4": 60},
             "criteres": [f"{PID}.crit{i}" for i in (6, 7, 8, 9)]},
            {"id": f"{PID}.comp3", "numero": 3, "enonce": "Communiquer à l’aide des langages utilisés en science et en technologie",
             "composantes": ["Volet théorique, évalué avec la compétence 2"],
             "criteres": [f"{PID}.crit{i}" for i in (6, 7, 8, 9)]},
        ],
        "criteresEvaluation": [
            c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages (volet pratique)",
              description="Techniques; les stratégies font l’objet d’une rétroaction seulement"),
            c(2, "Représentation adéquate de la situation"),
            c(3, "Élaboration d’un plan d’action pertinent", description="Au 1er cycle : élaboration d’une démarche pertinente"),
            c(4, "Mise en œuvre adéquate du plan d’action", description="Au 1er cycle : mise en œuvre adéquate de la démarche"),
            c(5, "Élaboration d’explications, de solutions ou de conclusions pertinentes"),
            c(6, "Maîtrise des connaissances ciblées par la progression des apprentissages (volet théorique)",
              description="Univers matériel, univers vivant, Terre et espace, univers technologique; les stratégies font l’objet d’une rétroaction seulement"),
            c(7, "Interprétation appropriée de la problématique"),
            c(8, "Utilisation pertinente des connaissances scientifiques et technologiques"),
            c(9, "Production adéquate d’explications ou de solutions"),
        ],
        "typesNoeuds": [
            {"type": "univers", "etiquette": "Univers", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
            {"type": "sous-section", "etiquette": "Sous-section", "evaluable": True},
            {"type": "regroupement", "etiquette": "Regroupement", "evaluable": False},
            {"type": "concept", "etiquette": "Concept", "evaluable": True},
            {"type": "sous-concept", "etiquette": "Sous-concept", "evaluable": True},
            {"type": "enonce", "etiquette": "Énoncé", "evaluable": True},
        ],
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, alertes = construire(sys.argv[1], CONFIG_ST)
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
