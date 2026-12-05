"""Construit data/secondaire/francais/francais.json à partir de la Progression des apprentissages
de Français, langue d'enseignement, secondaire (25 octobre 2011).

Usage : python3 scripts/build_francais_secondaire.py <pda.pdf> <sortie.json>

Particularités de cette PDA :
- Première partie : sept modes de discours; deuxième partie : quatre ressources de la langue.
  Une colonne « Primaire » (lettre P) précède les cinq années dans la deuxième partie.
- Chaque case porte, sous la flèche ou l'étoile, les modalités visées : L (lecture), É (écriture), O (oral).
- Une case peut porter deux symboles (ex. étoile pour L, flèche pour É) : progression garde « maitrise »
  et attributs.statutsParModalite détaille le statut de chaque modalité.
- Les items non étiquetés (tiret, puce, cercle) sont rangés selon leur retrait.
- Les renvois en petites capitales (NOMMER-CARACTÉRISER 4.1, MODALISER 2…) vont dans attributs.renvois,
  les références au programme « (P1 : …) (P2 : …) » dans attributs.pagesProgramme.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

PID = "sec-francais"
SRC = "PFEQ-progression-apprentissages-francais-langue-enseignement-secondaire.pdf"
DRIVE = "1iX1bojCoxoYb2RktMNphfmbRE08V1RDL"
CADRE = "PFEQ-cadre-evaluation-francais-langue-enseigement-secondaire.pdf"
N5 = ["sec1", "sec2", "sec3", "sec4", "sec5"]
N6 = ["primaire"] + N5

# (pages, code, libellé, type de racine, colonnes)
DECOUPAGE = [
    (range(7, 12), "description", "La description dans les textes écrits et oraux", "mode-discours", N5),
    (range(13, 17), "explication", "L’explication dans les textes écrits et oraux", "mode-discours", N5),
    (range(18, 22), "justification", "La justification dans les textes écrits et oraux", "mode-discours", N5),
    (range(23, 27), "argumentation", "L’argumentation dans les textes écrits et oraux", "mode-discours", N5),
    (range(28, 33), "narration", "La narration dans les textes littéraires", "mode-discours", N5),
    (range(35, 37), "theatre", "Le théâtre", "mode-discours", N5),
    (range(39, 43), "poesie", "La poésie", "mode-discours", N5),
    (range(45, 55), "nommer-caracteriser", "Les ressources de la langue pour nommer et caractériser", "ressource-langue", N6),
    (range(55, 62), "situer-temps", "Les ressources de la langue pour situer dans le temps", "ressource-langue", N6),
    (range(62, 66), "discours-rapportes", "Les ressources de la langue pour introduire des discours rapportés (DR)",
     "ressource-langue", N6),
    (range(66, 70), "modaliser", "Les ressources de la langue pour modaliser", "ressource-langue", N6),
]

ETIQ = re.compile(r"^(?:(?P<maj>[A-E])|(?P<sous>\d+\.\d+)|(?P<num>\d+)|(?P<rom>[ivx]+)|(?P<let>[a-z]))\.\s+(?P<txt>.*)$")
RENVOI = re.compile(r"(?:NOMMER\s*-\s*CARACTÉRISER|SITUER DANS LE TEMPS|INTRODUIRE DES DR|MODALISER)"
                    r"(?:\s*\d+(?:\.\d+)*(?:\s*[;,]\s*\d+(?:\.\d+)*)*)?")
PAGES = re.compile(r"\s*\((P[12])\s*:\s*([^)]*)\)")
ENTETE = re.compile(r"\s*(\d(re|e)\s*)+$")
ORDRE_MOD = "LÉO"


def joindre(lignes):
    t = ""
    for l in lignes:
        t = t + l if t.endswith("-") and not t.endswith(" -") else (t + " " + l if t else l)
    return re.sub(r"\s+", " ", t).strip()


def modalites(cases, prog):
    """Codes L / É / O de chaque année où un symbole est présent, remis dans l'ordre L, É, O."""
    sortie = {}
    for k, v in cases.items():
        if k == "primaire" or k not in prog:
            continue
        lettres = set(v.replace(" ", ""))
        if lettres and lettres <= set(ORDRE_MOD):
            sortie[k] = "".join(c for c in ORDRE_MOD if c in lettres)
    return sortie


def niveau_retrait(x0):
    """Items non étiquetés : tiret (~143), puce (~151), cercle (~159)."""
    return 5 + max(0, round((x0 - 143) / 8))


def construire(pdf):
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

    for r_idx, (rng, code, libelle, typ, niveaux) in enumerate(DECOUPAGE, start=1):
        rid = f"{PID}.{code}"
        racine = ajouter({"id": rid, "parent": None, "type": typ, "libelle": libelle, "ordre": r_idx,
                          "source": {"fichier": SRC, "page": rng[0]}})
        lignes = extract_pda.extraire(pdf, list(rng), niveaux)
        lues = extract_pda.lire_cases(pdf, lignes, niveaux, ORDRE_MOD)
        pile = [(0, racine)]  # (rang, noeud)
        commence = False
        for l in lignes:
            if l["x0"] is None:
                continue
            brut = l["texteLarge"] if l["large"] and not l["progression"] else l["texte"]
            brut = [ENTETE.sub("", t) for t in brut]
            brut = [t for t in brut if t]
            if not brut:
                continue
            if len(brut) > 1 and re.fullmatch(r"(\d+(\.\d+)?|[A-Ea-z]|[ivx]+)\.", brut[0]):
                brut = [brut[0] + " " + brut[1]] + brut[2:]  # étiquette seule sur sa ligne (ex. « 4.2. »)
            m = ETIQ.match(brut[0])
            if l["x0"] < 60 or (not m and l["x0"] < 100) or brut[0] == "OU":
                continue  # notes de bas de page, légende, tableaux des genres, « OU » entre deux stratégies
            if m and (m["num"] or m["maj"]):
                commence = True
            if not commence:
                continue
            if not m:
                rang, etiq = niveau_retrait(l["x0"]), None
                texte = brut
            else:
                texte = [m["txt"]] + brut[1:]
                if m["maj"]:
                    rang, etiq = (0.5 if l["x0"] < 70 else 2.5), m["maj"]
                elif m["num"]:
                    rang, etiq = 1, m["num"]
                elif m["sous"]:
                    rang, etiq = 2, m["sous"]
                elif m["rom"] and l["x0"] >= 95:
                    rang, etiq = 4, m["rom"]
                else:
                    rang, etiq = 3, m["let"] or m["rom"]
            joint = joindre(texte)
            attributs = {}
            renvois = [re.sub(r"\s*-\s*", "-", re.sub(r"\s+", " ", r.group(0))).strip() for r in RENVOI.finditer(joint)]
            if renvois:
                attributs["renvois"] = renvois
                joint = RENVOI.sub("", joint)
            refs = PAGES.findall(joint)
            if refs:
                attributs["pagesProgramme"] = {p: v.strip() for p, v in refs}
                joint = PAGES.sub("", joint)
            joint = re.sub(r"\s*;\s*$", "", re.sub(r"\s+", " ", joint)).strip()
            if l["cases"].get("primaire", "").strip() == "P" or "primaire" in l["progression"]:
                attributs["acquisPrimaire"] = True
            # symboles relus case par case; le bleu (réinvestissement) vient de extract_pda
            prog = {k: v for k, v in l["progression"].items() if v == "reinvestissement" and k != "primaire"}
            mods = modalites(l["cases"], l["progression"])
            par_mod = {}
            for k, paires in lues.get((l["page"], l["top"]), {}).items():
                if k == "primaire":
                    continue
                statuts = {st for st, _ in paires}
                prog[k] = statuts.pop() if len(statuts) == 1 else "maitrise"
                codes = "".join(md or "" for _, md in paires)
                if codes:
                    mods[k] = "".join(c for c in ORDRE_MOD if c in codes)
                if len(paires) > 1 and len({st for st, _ in paires}) > 1:
                    par_mod[k] = {c: st for st, md in paires for c in (md or "")}
            mods = {k: v for k, v in mods.items() if k in prog and prog[k] != "reinvestissement"}
            if mods:
                attributs["modalites"] = dict(sorted(mods.items()))
            if par_mod:
                attributs["statutsParModalite"] = dict(sorted(par_mod.items()))

            while pile[-1][0] >= rang:
                pile.pop()
            parent = pile[-1][1]
            if etiq is None:
                k = enfants(parent["id"]) + 1
                nid, ordre, typ_n = f"{parent['id']}.e{k:02d}", k, "element"
            elif rang == 0.5 or rang == 2.5:
                nid, ordre, typ_n = f"{parent['id']}.s{etiq.lower()}", ord(etiq) - 64, "section"
            elif rang == 1:
                nid, ordre, typ_n = f"{parent['id']}.{int(etiq):02d}", int(etiq), "rubrique"
            elif rang == 2:
                k = int(etiq.split(".")[1])
                nid, ordre, typ_n = f"{parent['id']}.{k:02d}", k, "connaissance"
                if etiq.split(".")[0] != parent.get("code"):
                    alertes.append(f"p.{l['page']} {etiq} sous {parent.get('code')}")
            elif rang == 3:
                nid, ordre, typ_n = f"{parent['id']}.{etiq}", ord(etiq) - 96 if len(etiq) == 1 else 0, "precision"
            else:
                romains = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]
                ordre = romains.index(etiq) + 1 if etiq in romains else 0
                if ordre != enfants(parent["id"]) + 1:
                    alertes.append(f"p.{l['page']} romain {etiq} inattendu sous {parent['id']}")
                nid, typ_n = f"{parent['id']}.{etiq}", "sous-precision"
            n = {"id": nid, "parent": parent["id"], "type": typ_n}
            if etiq is not None:
                n["code"] = etiq
            n["libelle"] = joint
            n["ordre"] = ordre
            if prog:
                n["progression"] = dict(sorted(prog.items()))
            if attributs:
                n["attributs"] = attributs
            n["source"] = {"fichier": SRC, "page": l["page"]}
            n = ajouter(n)
            pile.append((rang, n))
    for n in noeuds:
        if n["type"] in ("precision", "sous-precision", "element", "connaissance") and "progression" not in n \
                and not any(c["parent"] == n["id"] for c in noeuds):
            alertes.append(f"{n['id']} : élément sans progression ni enfant")
    return noeuds, alertes


def document(noeuds):
    c = lambda i, lib, **kw: {"id": f"{PID}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    pond = {"sec1": 40, "sec2": 40, "sec3": 40, "sec4": 40, "sec5": 40}
    criteres = [
        c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
          description="Modes de discours et ressources de la langue (noeuds de ce fichier)"),
        c(2, "Compréhension juste d’un ou de plusieurs textes"),
        c(3, "Interprétation fondée d’un ou de plusieurs textes"),
        c(4, "Réaction fondée à un ou plusieurs textes"),
        c(5, "Jugement critique et fondé sur un ou plusieurs textes"),
        c(6, "Recours à une démarche et à des stratégies appropriées", auBulletin=False,
          description="Fait l’objet d’une rétroaction, mais n’entre pas dans le résultat au bulletin"),
        c(7, "Adaptation à la situation de communication"),
        c(8, "Cohérence du texte"),
        c(9, "Utilisation d’un vocabulaire approprié"),
        c(10, "Construction des phrases et ponctuation appropriées"),
        c(11, "Respect des normes relatives à l’orthographe d’usage et à l’orthographe grammaticale"),
        c(12, "Compréhension juste et interprétation fondée d’une production orale"),
        c(13, "Réaction fondée à une production orale"),
        c(14, "Jugement critique et fondé sur une production orale"),
        c(15, "Cohérence des propos"),
        c(16, "Utilisation d’éléments verbaux appropriés"),
    ]
    compet = [
        {"id": f"{PID}.comp1", "numero": 1, "enonce": "Lire et apprécier des textes variés",
         "ponderation": pond, "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3, 4, 5, 6)]},
        {"id": f"{PID}.comp2", "numero": 2, "enonce": "Écrire des textes variés",
         "ponderation": {**pond, "sec5": 50}, "criteres": [f"{PID}.crit{i}" for i in (1, 7, 8, 9, 10, 11, 6)]},
        {"id": f"{PID}.comp3", "numero": 3, "enonce": "Communiquer oralement selon des modalités variées",
         "ponderation": {**{k: 20 for k in pond}, "sec5": 10},
         "criteres": [f"{PID}.crit{i}" for i in (1, 12, 13, 14, 7, 15, 16, 6)]},
    ]
    types = [
        {"type": "mode-discours", "etiquette": "Mode de discours", "evaluable": True},
        {"type": "ressource-langue", "etiquette": "Ressources de la langue", "evaluable": True},
        {"type": "section", "etiquette": "Section", "evaluable": True},
        {"type": "rubrique", "etiquette": "Rubrique", "evaluable": True},
        {"type": "connaissance", "etiquette": "Connaissance", "evaluable": True},
        {"type": "precision", "etiquette": "Précision", "evaluable": True},
        {"type": "sous-precision", "etiquette": "Sous-précision", "evaluable": True},
        {"type": "element", "etiquette": "Élément (tiret, puce)", "evaluable": True},
    ]
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID, "titre": "Français, langue d’enseignement", "domaine": "Langues",
            "discipline": "Français, langue d’enseignement", "ordre": "secondaire", "niveaux": N5,
            "anneePublication": 2011,
            "sources": [{"fichier": SRC, "driveId": DRIVE, "role": "progression"},
                        {"fichier": "PFEQ-Programme-francais-langue-enseignement-secondaire.pdf",
                         "driveId": "1V3gclvZfc908hpiRZY8sQllb3GfgpfIG", "role": "programme"},
                        {"fichier": CADRE, "role": "cadre-evaluation"}],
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
