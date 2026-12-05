// Génère netlify/lib/donnees.generated.mjs : tous les programmes de data/ et les ressources de ressources/,
// écrits comme objets JavaScript pour que le paquet de la fonction les contienne (aucune lecture de fichier
// à l'exécution, aucune dépendance aux attributs d'import JSON).
// Exécuté par la commande de build de Netlify (netlify.toml) et avant les tests.
import { readdirSync, readFileSync, existsSync, writeFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const racine = new URL("..", import.meta.url).pathname;
const sortie = join(racine, "netlify/lib/donnees.generated.mjs");

function fichiers(dossier) {
  if (!existsSync(dossier)) return [];
  return readdirSync(dossier).flatMap((f) => {
    const p = join(dossier, f);
    return statSync(p).isDirectory() ? fichiers(p) : f.endsWith(".json") ? [p] : [];
  });
}

const programmes = fichiers(join(racine, "data")).sort();
const liste = join(racine, "ressources/primaire/francais/liste-orthographique.json");
let code = "// Fichier généré par scripts/generer-donnees-api.mjs : ne pas modifier.\n";
const lire = (p) => JSON.stringify(JSON.parse(readFileSync(p, "utf-8")));
code += `export const programmes = [\n${programmes.map(lire).join(",\n")}\n];\n`;
code += `export const ressources = { listeOrthographique: ${existsSync(liste) ? lire(liste) : "null"} };\n`;
writeFileSync(sortie, code);
console.log(`${programmes.length} programmes${existsSync(liste) ? " et la liste orthographique" : ""} → ${relative(racine, sortie)}`);
