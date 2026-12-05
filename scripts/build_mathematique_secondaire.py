"""Construit data/secondaire/mathematique/mathematique.json
à partir du PDF de la Progression des apprentissages au secondaire (août 2016, mise à jour CST 5e)
et du cadre d'évaluation.

Particularités du document :
- une colonne « 6e » (primaire) précède les 5 années du secondaire : elle est gardée (prim6);
- en 4e et 5e secondaire, une ligne peut être subdivisée par séquence (CST, TS, SN) :
  la progression de chaque séquence va dans progressionParcours;
- des notes (« Note : … ») et remarques accompagnent certains énoncés : elles vont dans attributs.

Usage : python3 scripts/build_mathematique_secondaire.py <pda.pdf> <sortie.json>
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import extract_pda  # noqa: E402

PID = "sec-mathematique"
SRC_PDA = "PFEQ-progression-apprentissages-mathematique-secondaire.pdf"
CLES = ["prim6", "sec1", "sec2", "sec3", "sec4", "sec5"]
GEOMETRIE = (402, [(404, 422), (422, 441), (441, 459), (459, 477), (477, 495), (495, 513)])
SEQUENCES = (513, 537, {4, 5}, {"C": "CST", "T": "TS", "S": "SN"})
# (pages, domaine, code domaine, sous-domaine, code sous-domaine) — chaque tableau commence en haut de page
DECOUPAGE = [
    (range(7, 9), "Arithmétique", "ari", "Sens du nombre réel", "snr"),
    (range(9, 10), "Arithmétique", "ari", "Sens des opérations sur des nombres réels", "sop"),
    (range(10, 12), "Arithmétique", "ari", "Opérations sur des nombres réels", "ope"),
    (range(12, 14), "Arithmétique", "ari", "Sens et analyse de situations de proportionnalité", "pro"),
    (range(14, 18), "Algèbre", "alg", "Sens et manipulation des expressions algébriques", "exp"),
    (range(18, 21), "Algèbre", "alg", "Sens des liens de dépendance", "dep"),
    (range(21, 24), "Probabilités", "prob", "Sens des données issues d’expériences aléatoires", "don"),
    (range(24, 28), "Statistique", "stat",
     "Analyse et prise de décisions impliquant des distributions à un ou deux caractères à l’aide d’outils statistiques", "ana"),
    (range(28, 30), "Géométrie", "geo", "Sens spatial et analyse de situations faisant appel à des figures géométriques", "spa"),
    (range(30, 35), "Géométrie", "geo", "Analyse de situations faisant appel à des mesures", "mes"),
    (range(35, 38), "Géométrie analytique", "gan", "Analyse de situations à l’aide de la géométrie analytique", "ana"),
    (range(39, 41), "Mathématiques discrètes", "dis", "Introduction à la théorie des graphes", "gra"),
    (range(41, 42), "Mathématiques discrètes", "dis", "Introduction à la théorie du choix social", "cho"),
    (range(42, 43), "Mathématiques discrètes", "dis", "Initiation aux matrices", "mat"),
    (range(43, 44), "Mathématiques discrètes", "dis", "Initiation aux mathématiques financières", "fin"),
]
# Libellés absents de la couche texte du PDF (dessinés en image) : saisis à partir du rendu de la page
CORRECTIONS = {
    "sec-mathematique.alg.dep.b.01.g": "Fonctions définies par parties",
}
ROMAINS = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]
ETIQ = re.compile(r"^(?:(?P<sec>[A-Z])\s?|(?P<num>\d+)|(?P<let>[a-z]+))\.\s*(?P<txt>.*)$")
SEULE = re.compile(r"^(?:[A-Z]|\d+|[a-z]+)\.$")
ENTETE = re.compile(r"^(6e|1re|2e|3e|4e|5e|\s)+$")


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
    return commun, {p: parcours[p] for p in ("CST", "TS", "SN") if p in parcours}


def decouper_notes(lignes):
    """Sépare le libellé des notes : tout ce qui suit une ligne commençant par « Note » ou « Remarque »."""
    for i, l in enumerate(lignes):
        if re.match(r"^(Note|Remarque)\s?:", l):
            return lignes[:i], joindre(lignes[i:])
    return lignes, None


def preparer(texte):
    """Remet l'étiquette (« 8. ») en tête quand la mise en page la place ailleurs (étiquette centrée verticalement
    sur sa propre ligne, ou formule sur plusieurs lignes au-dessus) et retire les étiquettes de séquence."""
    lignes = [l for l in texte if l not in ("CST", "TS", "SN")]
    if not lignes or ETIQ.match(lignes[0]):
        return lignes
    seules = [l for l in lignes if SEULE.match(l)]
    if seules:
        lab = seules[0]
        reste = [l for l in lignes if l is not lab]
        return [lab + " " + reste[0]] + reste[1:] if reste else [lab]
    for i, l in enumerate(lignes[1:], start=1):
        if ETIQ.match(l):
            return [l] + lignes[:i] + lignes[i + 1:]
    return lignes


def formule_douteuse(lignes):
    """Vrai si une ligne est surtout faite de symboles : formule typographiée (fraction, racine) mal extraite."""
    for l in lignes:
        l2 = l.replace(" ", "")
        if len(l2) >= 3 and sum(c.isalpha() for c in l2) / len(l2) < 0.45:
            return True
    return False


def scinder(l, suivante):
    """Une ligne de tableau peut contenir deux énoncés quand un filet manque (ex. « 13. … / 14. … »).
    On la coupe à chaque étiquette; les symboles vont au dernier énoncé, sauf si celui-ci est un titre
    (numéro suivi d'une lettre « a. » à la ligne suivante) : ils vont alors à l'avant-dernier."""
    texte = l["texteLarge"] if l["large"] else l["texte"]
    texte = [t for t in texte if not ENTETE.match(t)]
    coupes = []
    for i, t in enumerate(texte):
        if re.match(r"^(Note|Remarque)\s?:", t):
            break  # le texte d'une note peut commencer une ligne par « 10. » : ce n'est pas un énoncé
        if i > 0 and re.match(r"^(\d+|[a-z])\.\s+\S", t) and not re.match(r"^p\.\s*\d", t):
            coupes.append(i)
    if not coupes or not ETIQ.match(texte[0]):
        return [dict(l, texte=texte)]
    morceaux, debut = [], 0
    for c in coupes + [len(texte)]:
        morceaux.append(texte[debut:c])
        debut = c
    cible = len(morceaux) - 1
    dernier = ETIQ.match(morceaux[-1][0])
    if dernier and dernier["num"] and suivante and suivante["texte"] and re.match(r"^a\.\s", suivante["texte"][0]):
        cible -= 1
    return [dict(l, texte=m, large=False, progression=(l["progression"] if i == cible else {}))
            for i, m in enumerate(morceaux)]


def construire(pdf):
    lignes = extract_pda.extraire(pdf, range(7, 44), CLES, x_gauche=50, x_fin=537, geometrie=GEOMETRIE,
                                  sequences=SEQUENCES, filets_seulement=True)
    noeuds, alertes, par_id = [], [], {}

    def ajouter(n):
        if n["id"] in par_id:
            alertes.append(f"id en double : {n['id']}")
            return par_id[n["id"]]
        noeuds.append(n)
        par_id[n["id"]] = n
        return n

    def enfants(pid):
        return sum(1 for n in noeuds if n["parent"] == pid)

    def completer(n, l, notes):
        commun, parcours = separer(l["progression"])
        if commun:
            n["progression"] = commun
        if parcours:
            n["progressionParcours"] = parcours
        if notes:
            n.setdefault("attributs", {})["note"] = notes
        if l.get("_douteux"):
            n["aVerifier"] = "Formule mathématique mal extraite du PDF : vérifier le libellé."

    ordre_dom = {}
    for pages, dom, dcode, sous, scode in DECOUPAGE:
        did = f"{PID}.{dcode}"
        if did not in par_id:
            ordre_dom[did] = len(ordre_dom) + 1
            ajouter({"id": did, "parent": None, "type": "domaine", "libelle": dom, "ordre": ordre_dom[did],
                     "source": {"fichier": SRC_PDA, "page": pages[0]}})
        sid = f"{did}.{scode}"
        racine = ajouter({"id": sid, "parent": did, "type": "sous-domaine", "libelle": sous, "ordre": enfants(did) + 1,
                          "source": {"fichier": SRC_PDA, "page": pages[0]}})
        section = savoir = lettre = dernier = None
        compteur = {}
        dans = [x for x in lignes if x["page"] in pages]
        eclatees = []
        for i, x in enumerate(dans):
            eclatees += scinder(x, dans[i + 1] if i + 1 < len(dans) else None)
        for l in eclatees:
            brut = l["texte"]
            douteux = formule_douteuse(brut)
            texte = preparer(brut)
            if not texte:
                continue
            premier = texte[0]
            l = dict(l, _douteux=douteux)
            src = {"fichier": SRC_PDA, "page": l["page"]}
            if premier.startswith(("L’élève apprend", "L’élève le fait", "L’élève réutilise")):
                continue
            if premier.startswith("Remarque"):
                rem, texte = texte[:1], texte[1:]
                while texte and not ETIQ.match(texte[0]):
                    rem.append(texte.pop(0))
                (section or racine).setdefault("attributs", {})["remarque"] = joindre(rem)
                if not texte:
                    continue
                premier = texte[0]
            m = ETIQ.match(premier)
            if not m:
                if l["top"] < 20 and dernier is not None:  # suite d'une ligne coupée par un saut de page
                    corps, notes = decouper_notes(texte)
                    if corps:
                        dernier["libelle"] = joindre([dernier["libelle"]] + corps)
                    if notes:
                        dernier.setdefault("attributs", {})["note"] = notes
                    c, p = separer(l["progression"])
                    for k, v in c.items():
                        dernier.setdefault("progression", {}).setdefault(k, v)
                    for par, d in p.items():
                        for k, v in d.items():
                            dernier.setdefault("progressionParcours", {}).setdefault(par, {}).setdefault(k, v)
                else:
                    alertes.append(f"p.{l['page']} ligne ignorée : {premier[:70]}")
                continue
            corps, notes = decouper_notes([m["txt"]] + texte[1:])
            txt = joindre(corps)
            if m["sec"]:
                section = ajouter({"id": f"{sid}.{m['sec'].lower()}", "parent": sid, "type": "section", "code": m["sec"],
                                   "libelle": txt, "ordre": ord(m["sec"]) - 64, "source": src})
                savoir = lettre = None
                continue
            if m["num"]:
                parent = (section or racine)["id"]
                num = int(m["num"])
                attendu = compteur.get(parent, 0) + 1
                if not l["progression"] and num != attendu:
                    continue  # note de bas de page
                if num != attendu:
                    alertes.append(f"p.{l['page']} numéro {num} au lieu de {attendu} sous {parent}")
                compteur[parent] = num
                n = {"id": f"{parent}.{num:02d}", "parent": parent, "type": "savoir", "code": m["num"],
                     "libelle": txt, "ordre": num, "source": src}
                completer(n, l, notes)
                savoir = dernier = ajouter(n)
                lettre = None
                continue
            lab = m["let"]
            # « i. » est une sous-précision seulement sous une lettre-titre (sans symboles) dont c'est le rang attendu;
            # sinon c'est la lettre i (ex. « i. Fonctions en escalier » après « h. »)
            if lab in ROMAINS and lettre is not None and not lettre.get("progression") \
                    and not lettre.get("progressionParcours") and ROMAINS.index(lab) == enfants(lettre["id"]):
                n = {"id": f"{lettre['id']}.{lab}", "parent": lettre["id"], "type": "precision", "code": lab,
                     "libelle": txt, "ordre": ROMAINS.index(lab) + 1, "source": src}
                completer(n, l, notes)
                dernier = ajouter(n)
                continue
            if len(lab) != 1 or savoir is None:
                alertes.append(f"p.{l['page']} étiquette inattendue : {premier[:60]}")
                continue
            rang = ord(lab) - 96
            if rang != enfants(savoir["id"]) + 1:
                alertes.append(f"p.{l['page']} lettre {lab} inattendue sous {savoir['id']}")
            n = {"id": f"{savoir['id']}.{lab}", "parent": savoir["id"], "type": "sous-savoir", "code": lab,
                 "libelle": txt, "ordre": rang, "source": src}
            completer(n, l, notes)
            lettre = dernier = ajouter(n)

    for n in noeuds:
        if n["id"] in CORRECTIONS:
            n["libelle"] = CORRECTIONS[n["id"]]
            n["aVerifier"] = "Libellé saisi à la main : le texte est absent de la couche texte du PDF."
        elif re.search(r"[=√∈∑]|f\(x\)", n["libelle"]) and "aVerifier" not in n:
            n["aVerifier"] = "Contient une formule : exposants, indices ou fractions peuvent être mal extraits du PDF."
        if not n["libelle"]:
            alertes.append(f"{n['id']} : libellé vide")
    for n in noeuds:
        a_enfants = any(c["parent"] == n["id"] for c in noeuds)
        if n["type"] in ("savoir", "sous-savoir", "precision") and not a_enfants \
                and not n.get("progression") and not n.get("progressionParcours"):
            alertes.append(f"{n['id']} : aucune progression lue")
    return noeuds, alertes


def document(noeuds):
    c = lambda i, lib, **kw: {"id": f"{PID}.crit{i}", "libelle": lib, **kw}  # noqa: E731
    return {
        "schemaVersion": "1.0",
        "programme": {
            "id": PID,
            "titre": "Mathématique",
            "domaine": "Mathématique, science et technologie",
            "discipline": "Mathématique",
            "ordre": "secondaire",
            "niveaux": ["sec1", "sec2", "sec3", "sec4", "sec5"],
            "parcours": ["CST", "TS", "SN"],
            "anneePublication": 2016,
            "sources": [
                {"fichier": SRC_PDA, "driveId": "1lggm0kSr53pyEQYjdeXQmUEQtmeqaAoQ", "role": "progression"},
                {"fichier": "PFEQ-cadre-evaluation-mathematique-secondaire.pdf",
                 "driveId": "1GC05HHuckSKvF8Dr5tnru24nHELzPOMR", "role": "cadre-evaluation"},
            ],
        },
        "competences": [
            {"id": f"{PID}.comp1", "numero": 1, "enonce": "Résoudre une situation-problème",
             "ponderation": {n: 30 for n in ["sec1", "sec2", "sec3", "sec4", "sec5"]},
             "criteres": [f"{PID}.crit{i}" for i in (1, 2, 3, 4, 5)]},
            {"id": f"{PID}.comp2", "numero": 2, "enonce": "Déployer un raisonnement mathématique",
             "ponderation": {n: 70 for n in ["sec1", "sec2", "sec3", "sec4", "sec5"]},
             "criteres": [f"{PID}.crit{i}" for i in (1, 6, 7, 8, 9, 10)]},
            {"id": f"{PID}.comp3", "numero": 3, "enonce": "Communiquer à l’aide du langage mathématique", "auBulletin": False,
             "criteres": [f"{PID}.crit{i}" for i in (1, 11, 12)]},
        ],
        "criteresEvaluation": [
            c(1, "Maîtrise des connaissances ciblées par la progression des apprentissages",
              description="Prise en compte dans la compétence Déployer un raisonnement mathématique"),
            c(2, "Manifestation, oralement ou par écrit, de sa compréhension de la situation-problème"),
            c(3, "Mobilisation des savoirs mathématiques appropriés"),
            c(4, "Élaboration d’une solution appropriée"),
            c(5, "Validation appropriée des étapes de la solution élaborée", auBulletin=False),
            c(6, "Formulation d’une conjecture appropriée à la situation"),
            c(7, "Utilisation correcte des concepts et des processus mathématiques appropriés"),
            c(8, "Mise en œuvre convenable d’un raisonnement mathématique adapté à la situation"),
            c(9, "Structuration adéquate des étapes d’une démarche pertinente"),
            c(10, "Justification congruente des étapes d’une démarche pertinente"),
            c(11, "Interprétation juste d’un message à caractère mathématique", auBulletin=False),
            c(12, "Production d’un message conforme à la terminologie, aux règles et aux conventions propres à la mathématique et en fonction du contexte", auBulletin=False),
        ],
        "typesNoeuds": [
            {"type": "domaine", "etiquette": "Domaine", "evaluable": True},
            {"type": "sous-domaine", "etiquette": "Sous-domaine", "evaluable": True},
            {"type": "section", "etiquette": "Section", "evaluable": True},
            {"type": "savoir", "etiquette": "Savoir", "evaluable": True},
            {"type": "sous-savoir", "etiquette": "Précision", "evaluable": True},
            {"type": "precision", "etiquette": "Sous-précision", "evaluable": True},
        ],
        "noeuds": noeuds,
    }


if __name__ == "__main__":
    noeuds, alertes = construire(sys.argv[1])
    for a in alertes:
        print("ALERTE", a, file=sys.stderr)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(document(noeuds), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(noeuds)} noeuds, {len(alertes)} alertes")
