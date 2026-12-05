// Logique de l'API du curriculum : recherche dans les programmes convertis (data/) et les ressources (ressources/).
// Aucune dépendance : fonctions pures sur les objets JSON, testées dans tests/api.test.mjs.

export const STATUTS = ["amorce", "maitrise", "reinvestissement", "prescrit"];
const ETIQUETTE_STATUT = {
  amorce: "amorce (avec l'intervention de l'enseignant)",
  maitrise: "maîtrise attendue à la fin de l'année",
  reinvestissement: "réinvestissement",
  prescrit: "prescrit",
};

/** Construit les index une seule fois : programmes par id, noeuds par id, enfants par parent. */
export function indexer(programmes, ressources = {}) {
  const parProgramme = new Map();
  const noeuds = new Map();
  for (const doc of programmes) {
    const pid = doc.programme.id;
    const enfants = new Map();
    for (const n of doc.noeuds) {
      noeuds.set(n.id, { noeud: n, programme: pid });
      const cle = n.parent ?? null;
      if (!enfants.has(cle)) enfants.set(cle, []);
      enfants.get(cle).push(n);
    }
    for (const liste of enfants.values()) liste.sort((a, b) => a.ordre - b.ordre);
    parProgramme.set(pid, { doc, enfants });
  }
  return { parProgramme, noeuds, ressources };
}

/** Résumé d'un programme, sans ses noeuds. */
export function resumeProgramme(doc) {
  const { programme, competences = [], criteresEvaluation = [], typesNoeuds = [] } = doc;
  return {
    ...programme,
    nombreNoeuds: doc.noeuds.length,
    competences: competences.map((c) => ({ id: c.id, numero: c.numero, enonce: c.enonce, ponderation: c.ponderation })),
    nombreCriteres: criteresEvaluation.length,
    typesNoeuds,
  };
}

/** Ancêtres d'un noeud, de la racine au parent. */
export function ancetres(idx, id) {
  const chaine = [];
  let courant = idx.noeuds.get(id)?.noeud;
  while (courant && courant.parent) {
    const p = idx.noeuds.get(courant.parent)?.noeud;
    if (!p) break;
    chaine.unshift(p);
    courant = p;
  }
  return chaine;
}

export function chemin(idx, id) {
  return ancetres(idx, id).map((n) => (n.code ? `${n.code}. ${n.libelle}` : n.libelle));
}

/** Progression propre d'un noeud, avec celle d'un parcours (ex. CST, STE) qui la complète ou la remplace. */
function progressionPropre(n, parcours) {
  const base = n.progression ? { ...n.progression } : null;
  const p = parcours && n.progressionParcours ? n.progressionParcours[parcours] : null;
  if (!base && !p) return null;
  return { ...(base || {}), ...(p || {}) };
}

/**
 * Progression effective : la sienne, sinon celle de l'ancêtre le plus proche qui en a une
 * (règle du schéma : un élément sans progression suit son parent).
 * Retourne { progression, heritee } ou null.
 */
export function progressionEffective(idx, n, parcours) {
  const propre = progressionPropre(n, parcours);
  if (propre) return { progression: propre, heritee: false };
  for (const a of ancetres(idx, n.id).reverse()) {
    const pa = progressionPropre(a, parcours);
    if (pa) return { progression: pa, heritee: true };
  }
  return null;
}

function aDesEnfants(idx, n) {
  const p = idx.parProgramme.get(idx.noeuds.get(n.id).programme);
  return (p.enfants.get(n.id) || []).length > 0;
}

/** Fiche d'un noeud pour les réponses : le noeud, son programme et son chemin. */
export function fiche(idx, n, { parcours } = {}) {
  const pe = progressionEffective(idx, n, parcours);
  return {
    ...n,
    programme: idx.noeuds.get(n.id).programme,
    chemin: chemin(idx, n.id),
    ...(pe && pe.heritee ? { progressionHeritee: pe.progression } : {}),
  };
}

/** Descendants d'un noeud (lui compris), dans l'ordre du programme. */
export function sousArbre(idx, id) {
  const entree = idx.noeuds.get(id);
  if (!entree) return [];
  const { enfants } = idx.parProgramme.get(entree.programme);
  const sortie = [];
  const visiter = (n) => {
    sortie.push(n);
    for (const e of enfants.get(n.id) || []) visiter(e);
  };
  visiter(entree.noeud);
  return sortie;
}

function normaliser(t) {
  return t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * Filtre les noeuds. Critères (tous facultatifs) :
 *   programme, niveau, statut (un ou plusieurs, séparés par des virgules), parcours, type, sous (id d'un noeud :
 *   ses descendants seulement), q (texte, sans tenir compte des accents), evaluables (true : avec progression
 *   propre ou feuilles qui en héritent; exclut les titres).
 */
export function filtrer(idx, c = {}) {
  const statuts = c.statut ? String(c.statut).split(",") : null;
  const q = c.q ? normaliser(String(c.q)) : null;
  let candidats;
  if (c.sous) {
    candidats = sousArbre(idx, c.sous);
  } else if (c.programme) {
    const p = idx.parProgramme.get(c.programme);
    candidats = p ? p.doc.noeuds : [];
  } else {
    candidats = [...idx.noeuds.values()].map((e) => e.noeud);
  }
  const sortie = [];
  for (const n of candidats) {
    if (c.programme && idx.noeuds.get(n.id).programme !== c.programme) continue;
    if (c.type && n.type !== c.type) continue;
    if (q && !normaliser(n.libelle).includes(q) && !(n.code && normaliser(n.code) === q)) continue;
    if (c.niveau || statuts || c.evaluables) {
      const propre = progressionPropre(n, c.parcours);
      const pe = propre ? { progression: propre } : aDesEnfants(idx, n) ? null : progressionEffective(idx, n, c.parcours);
      if (!pe) continue;
      if (c.niveau) {
        const s = pe.progression[c.niveau];
        if (!s || (statuts && !statuts.includes(s))) continue;
      } else if (statuts && !Object.values(pe.progression).some((s) => statuts.includes(s))) {
        continue;
      }
    }
    sortie.push(n);
  }
  return sortie;
}

/** Contenu d'une année : les éléments évaluables regroupés par statut. */
export function contenuAnnee(idx, { programme, niveau, parcours, sous }) {
  const groupes = Object.fromEntries(STATUTS.map((s) => [s, []]));
  for (const n of filtrer(idx, { programme, niveau, parcours, sous, evaluables: true })) {
    const pe = progressionEffective(idx, n, parcours);
    groupes[pe.progression[niveau]]?.push(fiche(idx, n, { parcours }));
  }
  return groupes;
}

/** Compétences et critères d'un programme, avec la pondération de l'année demandée. */
export function criteres(idx, { programme, niveau }) {
  const p = idx.parProgramme.get(programme);
  if (!p) return null;
  const parId = new Map((p.doc.criteresEvaluation || []).map((c) => [c.id, c]));
  return (p.doc.competences || []).map((comp) => ({
    id: comp.id,
    numero: comp.numero,
    enonce: comp.enonce,
    ponderation: niveau ? comp.ponderation?.[niveau] ?? null : comp.ponderation ?? null,
    composantes: comp.composantes,
    criteres: (comp.criteres || []).map((id) => parId.get(id)).filter(Boolean).map((c) => ({
      ...c,
      auBulletin: c.auBulletin !== false,
    })),
  }));
}

/**
 * Contexte prêt pour un modèle de langue : texte court et structuré décrivant ce qui est au programme
 * pour une année (ou un sous-arbre), avec les statuts, les modalités et les critères.
 */
export function contexte(idx, { programme, niveau, parcours, sous, statut, max = 200 }) {
  const p = idx.parProgramme.get(programme);
  if (!p) return null;
  const statuts = statut ? String(statut).split(",") : ["amorce", "maitrise", "reinvestissement", "prescrit"];
  const prog = p.doc.programme;
  const lignes = [];
  lignes.push(`Programme : ${prog.titre} (${prog.ordre}${prog.anneePublication ? `, ${prog.anneePublication}` : ""})`);
  lignes.push(`Année : ${niveau}${parcours ? ` — parcours ${parcours}` : ""}`);
  if (sous) {
    const s = idx.noeuds.get(sous)?.noeud;
    if (s) lignes.push(`Partie du programme : ${[...chemin(idx, sous), s.libelle].join(" > ")}`);
  }
  const groupes = contenuAnnee(idx, { programme, niveau, parcours, sous });
  let compte = 0;
  let tronque = false;
  for (const s of statuts) {
    const liste = groupes[s] || [];
    if (!liste.length) continue;
    lignes.push("");
    lignes.push(`## ${ETIQUETTE_STATUT[s]} (${liste.length})`);
    // arbre indenté : chaque titre n'est écrit qu'une fois; la partie demandée (« sous ») n'est pas répétée
    const base = sous ? chemin(idx, sous).length + 1 : 0;
    let precedent = [];
    for (const n of liste) {
      if (compte >= max) {
        tronque = true;
        break;
      }
      const ch = n.chemin.slice(base);
      let k = 0;
      while (k < ch.length && k < precedent.length && ch[k] === precedent[k]) k++;
      for (let d = k; d < ch.length; d++) lignes.push(`${"  ".repeat(d)}- ${ch[d]}`);
      // l'élément lui-même devient un titre déjà écrit pour ses descendants éventuels
      precedent = [...ch, n.code ? `${n.code}. ${n.libelle}` : n.libelle];
      const a = n.attributs || {};
      const extra = [];
      if (a.modalites?.[niveau]) extra.push(`modalités ${a.modalites[niveau]}`);
      if (a.competences) extra.push(`compétence ${a.competences}`);
      lignes.push(`${"  ".repeat(ch.length)}- [${n.id}] ${n.code ? `${n.code}. ` : ""}${n.libelle}${extra.length ? ` (${extra.join("; ")})` : ""}`);
      compte++;
    }
    if (tronque) break;
  }
  const comps = criteres(idx, { programme, niveau }) || [];
  if (comps.length) {
    lignes.push("");
    lignes.push("## Évaluation");
    for (const c of comps) {
      lignes.push(`- ${c.enonce}${c.ponderation != null ? ` (${c.ponderation} %)` : ""}`);
      for (const cr of c.criteres) lignes.push(`  - ${cr.libelle}${cr.auBulletin ? "" : " (rétroaction seulement)"}`);
    }
  }
  if (tronque) lignes.push("", `(Liste tronquée à ${max} éléments : préciser « sous » ou « statut ».)`);
  lignes.push("", "Modalités : L = lecture, É = écriture, O = communication orale.");
  lignes.push("Les codes entre crochets sont les identifiants stables du programme : les reprendre pour relier un exercice à l'élément visé.");
  return { texte: lignes.join("\n"), nombreElements: compte, tronque };
}

/** Liste orthographique : filtres annee, classe, q; tirage aléatoire de n mots si aleatoire=1. */
export function mots(idx, { annee, classe, q, n, aleatoire, graine } = {}) {
  const liste = idx.ressources.listeOrthographique?.mots;
  if (!liste) return null;
  const qq = q ? normaliser(String(q)) : null;
  let r = liste.filter(
    (m) =>
      (!annee || String(annee).split(",").includes(m.annee)) &&
      (!classe || m.classe.replace(/[()]/g, "").split(" / ").some((c) => c.trim() === classe)) &&
      (!qq || normaliser(m.mot).includes(qq) || (m.formes || []).some((f) => normaliser(f.forme).includes(qq))),
  );
  if (aleatoire) {
    // tirage reproductible si une graine est fournie (même dictée pour tout un groupe)
    let s = graine ? [...String(graine)].reduce((a, ch) => (a * 31 + ch.charCodeAt(0)) >>> 0, 7) : Math.floor(Math.random() * 2 ** 32);
    const alea = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32);
    r = [...r];
    for (let i = r.length - 1; i > 0; i--) {
      const j = Math.floor(alea() * (i + 1));
      [r[i], r[j]] = [r[j], r[i]];
    }
  }
  return n ? r.slice(0, Number(n)) : r;
}
