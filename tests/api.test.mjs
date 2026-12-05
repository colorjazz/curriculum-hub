// Tests de l'API sur les vraies données. Lancer : npm test
// (génère d'abord netlify/lib/donnees.generated.mjs à partir de data/ et ressources/)
import { test } from "node:test";
import assert from "node:assert/strict";

process.env.CURRICULUM_API_KEY = "cle-de-test";
const { traiter } = await import("../netlify/functions/api.mjs");

async function appel(chemin, cle = "cle-de-test") {
  const entetes = cle ? { "x-api-key": cle } : {};
  const r = await traiter(new Request(`https://exemple.test${chemin}`, { headers: entetes }));
  const type = r.headers.get("content-type") || "";
  return { statut: r.status, corps: type.includes("json") ? await r.json() : await r.text() };
}

test("santé sans clé", async () => {
  const r = await appel("/api/sante", null);
  assert.equal(r.statut, 200);
  assert.ok(r.corps.programmes >= 15);
});

test("clé absente ou fausse : 401", async () => {
  assert.equal((await appel("/api/programmes", null)).statut, 401);
  assert.equal((await appel("/api/programmes", "mauvaise")).statut, 401);
  const r = await traiter(new Request("https://exemple.test/api/programmes", { headers: { authorization: "Bearer cle-de-test" } }));
  assert.equal(r.status, 200);
});

test("liste des programmes, filtrée par ordre", async () => {
  const r = await appel("/api/programmes?ordre=primaire");
  assert.equal(r.statut, 200);
  assert.ok(r.corps.donnees.every((p) => p.ordre === "primaire"));
  assert.ok(r.corps.donnees.some((p) => p.id === "prim-francais"));
});

test("programme inconnu : 404", async () => {
  assert.equal((await appel("/api/programmes/inexistant")).statut, 404);
});

test("noeud avec chemin, ancêtres et enfants", async () => {
  const r = await appel("/api/noeuds/sec-francais.discours-rapportes.sa.04.01");
  assert.equal(r.statut, 200);
  assert.equal(r.corps.programme, "sec-francais");
  assert.ok(r.corps.ancetres.length >= 2);
  assert.ok(r.corps.enfants.length >= 3);
});

test("filtre niveau + statut : chaque résultat a ce statut, propre ou hérité", async () => {
  const r = await appel("/api/noeuds?programme=prim-francais&niveau=prim4&statut=maitrise&limite=1000");
  assert.ok(r.corps.total > 50);
  for (const n of r.corps.donnees) {
    const p = n.progression || n.progressionHeritee;
    assert.equal(p.prim4, "maitrise", n.id);
  }
});

test("histoire : le contenu hérite du « prescrit » de sa période", async () => {
  const r = await appel("/api/annee?programme=sec-hqc&niveau=sec3");
  assert.ok(r.corps.totaux.prescrit > 50);
  assert.equal(r.corps.totaux.maitrise, 0);
  const r4 = await appel("/api/annee?programme=sec-hqc&niveau=sec4");
  const periodes = (c) => new Set(c.prescrit.filter((n) => n.type === "periode").map((n) => n.id));
  const p3 = periodes(r.corps);
  assert.equal(p3.size, 4);
  assert.ok([...periodes(r4.corps)].every((id) => !p3.has(id)), "les périodes de 3e et de 4e ne se recoupent pas");
});

test("parcours : la progression CST complète la progression commune en mathématique", async () => {
  const sans = await appel("/api/annee?programme=sec-mathematique&niveau=sec4");
  const cst = await appel("/api/annee?programme=sec-mathematique&niveau=sec4&parcours=CST");
  const total = (c) => Object.values(c.totaux).reduce((a, b) => a + b, 0);
  assert.ok(total(cst.corps) > total(sans.corps));
});

test("recherche plein texte sans accents", async () => {
  const r = await appel("/api/noeuds?q=subordonnee&programme=sec-francais");
  assert.ok(r.corps.total > 5);
  assert.ok(r.corps.donnees.every((n) => n.libelle.toLowerCase().includes("subordonnée")));
});

test("critères avec pondération de l'année", async () => {
  const r = await appel("/api/criteres?programme=sec-francais&niveau=sec5");
  const ecrire = r.corps.competences.find((c) => c.enonce.startsWith("Écrire"));
  assert.equal(ecrire.ponderation, 50);
  assert.ok(ecrire.criteres.some((c) => c.auBulletin === false));
});

test("contexte pour l'IA : texte avec identifiants et évaluation", async () => {
  const r = await appel("/api/contexte?programme=sec-francais&niveau=sec2&sous=sec-francais.discours-rapportes&statut=maitrise");
  assert.equal(r.statut, 200);
  assert.match(r.corps.texte, /\[sec-francais\.discours-rapportes\./);
  assert.match(r.corps.texte, /## Évaluation/);
  const t = await appel("/api/contexte?programme=prim-mathematique&niveau=prim3&format=texte");
  assert.equal(typeof t.corps, "string");
});

test("paramètre manquant : 400", async () => {
  assert.equal((await appel("/api/annee?programme=sec-francais")).statut, 400);
});

test("liste orthographique (si présente) : tirage reproductible avec une graine", async () => {
  const r1 = await appel("/api/mots?annee=prim3&aleatoire=1&n=10&graine=groupe-301");
  if (r1.statut === 404) return; // ressource pas encore fusionnée
  const r2 = await appel("/api/mots?annee=prim3&aleatoire=1&n=10&graine=groupe-301");
  assert.equal(r1.corps.donnees.length, 10);
  assert.deepEqual(r1.corps.donnees, r2.corps.donnees);
  assert.ok(r1.corps.donnees.every((m) => m.annee === "prim3"));
});
