// API du curriculum (fonction Netlify). Toutes les routes sont sous /api/ et exigent la clé
// CURRICULUM_API_KEY (en-tête « x-api-key » ou « Authorization: Bearer … »), sauf /api/sante.
// Documentation : docs/API.md
import { timingSafeEqual } from "node:crypto";
import { programmes, ressources } from "../lib/donnees.generated.mjs";
import * as C from "../lib/curriculum.mjs";

const idx = C.indexer(programmes, ressources);

const ENTETES = {
  "content-type": "application/json; charset=utf-8",
  "access-control-allow-origin": "*",
  "access-control-allow-headers": "x-api-key, authorization, content-type",
  "access-control-allow-methods": "GET, OPTIONS",
};

function json(corps, statut = 200, extra = {}) {
  return new Response(JSON.stringify(corps), { status: statut, headers: { ...ENTETES, ...extra } });
}

function erreur(statut, message) {
  return json({ erreur: message }, statut);
}

function cleValide(req) {
  const attendue = process.env.CURRICULUM_API_KEY || globalThis.Netlify?.env?.get("CURRICULUM_API_KEY");
  if (!attendue) return null; // clé non configurée
  const auth = req.headers.get("authorization") || "";
  const fournie = req.headers.get("x-api-key") || (auth.startsWith("Bearer ") ? auth.slice(7) : "");
  const a = Buffer.from(fournie);
  const b = Buffer.from(attendue);
  return a.length === b.length && timingSafeEqual(a, b);
}

function exiger(params, ...noms) {
  const manquants = noms.filter((n) => !params[n]);
  return manquants.length ? erreur(400, `Paramètre manquant : ${manquants.join(", ")}`) : null;
}

function pagine(liste, params) {
  const limite = Math.min(Number(params.limite) || 100, 1000);
  const decalage = Number(params.decalage) || 0;
  return { total: liste.length, limite, decalage, donnees: liste.slice(decalage, decalage + limite) };
}

export async function traiter(req) {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: ENTETES });
  if (req.method !== "GET") return erreur(405, "Seule la méthode GET est acceptée");
  const url = new URL(req.url);
  const morceaux = url.pathname.replace(/^\/api\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  const params = Object.fromEntries(url.searchParams);
  const [route, id] = morceaux;

  if (route === "sante") return json({ ok: true, programmes: idx.parProgramme.size, noeuds: idx.noeuds.size });

  const cle = cleValide(req);
  if (cle === null) return erreur(500, "Clé d'API non configurée sur le serveur (CURRICULUM_API_KEY)");
  if (!cle) return erreur(401, "Clé d'API absente ou invalide");

  switch (route) {
    case undefined:
      return json({
        routes: ["/api/programmes", "/api/programmes/{id}", "/api/noeuds", "/api/noeuds/{id}", "/api/annee",
          "/api/criteres", "/api/contexte", "/api/mots", "/api/sante"],
        documentation: "https://github.com/colorjazz/curriculum-hub/blob/main/docs/API.md",
      });

    case "programmes": {
      if (!id) {
        let liste = [...idx.parProgramme.values()].map((p) => C.resumeProgramme(p.doc));
        if (params.ordre) liste = liste.filter((p) => p.ordre === params.ordre);
        if (params.niveau) liste = liste.filter((p) => p.niveaux.includes(params.niveau));
        return json({ total: liste.length, donnees: liste });
      }
      const p = idx.parProgramme.get(id);
      if (!p) return erreur(404, `Programme inconnu : ${id}`);
      return json(params.complet ? p.doc : { ...C.resumeProgramme(p.doc), racines: p.enfants.get(null) || [] });
    }

    case "noeuds": {
      if (id) {
        const e = idx.noeuds.get(id);
        if (!e) return erreur(404, `Noeud inconnu : ${id}`);
        const { enfants } = idx.parProgramme.get(e.programme);
        return json({
          ...C.fiche(idx, e.noeud, params),
          ancetres: C.ancetres(idx, id),
          enfants: enfants.get(id) || [],
          ...(params.descendants ? { descendants: C.sousArbre(idx, id).slice(1) } : {}),
        });
      }
      if (params.programme && !idx.parProgramme.has(params.programme)) return erreur(404, `Programme inconnu : ${params.programme}`);
      const liste = C.filtrer(idx, { ...params, evaluables: params.evaluables === "true" || params.evaluables === "1" });
      return json(pagine(liste.map((n) => C.fiche(idx, n, params)), params));
    }

    case "annee": {
      const manque = exiger(params, "programme", "niveau");
      if (manque) return manque;
      if (!idx.parProgramme.has(params.programme)) return erreur(404, `Programme inconnu : ${params.programme}`);
      const groupes = C.contenuAnnee(idx, params);
      return json({ programme: params.programme, niveau: params.niveau, parcours: params.parcours || null,
        totaux: Object.fromEntries(Object.entries(groupes).map(([k, v]) => [k, v.length])), ...groupes });
    }

    case "criteres": {
      const manque = exiger(params, "programme");
      if (manque) return manque;
      const r = C.criteres(idx, params);
      if (!r) return erreur(404, `Programme inconnu : ${params.programme}`);
      return json({ programme: params.programme, niveau: params.niveau || null, competences: r });
    }

    case "contexte": {
      const manque = exiger(params, "programme", "niveau");
      if (manque) return manque;
      const r = C.contexte(idx, { ...params, max: Math.min(Number(params.max) || 200, 1000) });
      if (!r) return erreur(404, `Programme inconnu : ${params.programme}`);
      if (params.format === "texte") {
        return new Response(r.texte, { headers: { ...ENTETES, "content-type": "text/plain; charset=utf-8" } });
      }
      return json(r);
    }

    case "mots": {
      const r = C.mots(idx, params);
      if (!r) return erreur(404, "Liste orthographique absente");
      return json(pagine(r, { ...params, limite: params.n || params.limite }));
    }

    default:
      return erreur(404, `Route inconnue : /api/${route}`);
  }
}

export default async (req) => {
  try {
    return await traiter(req);
  } catch (e) {
    console.error(e);
    return erreur(500, "Erreur interne");
  }
};

export const config = { path: ["/api", "/api/*"] };
