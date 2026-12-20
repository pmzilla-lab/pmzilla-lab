// Task 3.1 of mothra-bigroom-release-calendar (task 3.8; requirement "Load logic lives in pure functions of the contract package", scenario "Static
// check"; BR3, question Q3): written first by the tester agent, without reading the code. Level U, static, over the routes and the pages of the big room
// module; it reads every file of `server/src/routes/` and `front/src/` that belongs to the module, so that each later change of the module is covered by
// the same test. The test of the test first (fake files), then the real tree. Module file: a path holding "big-room" or "bigroom", or a source that names
// `/api/big-room` or a `bigRoom.` catalogue key. Offence: a calendar check, a date or a calendar computed in the file instead of the contract's function
// (arithmetic on days: getUTCDay, getDay, setUTCDate, setDate, getTime, a number of milliseconds in a day, Date.UTC). The routes must call
// `verifierCalendrier` of the contract; the module must name `proposerIterations`, so that neither is rewritten in a route or a page.
import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { collecterFichiers } from "./frontieres.ts";
import type { Fichier } from "./frontieres.ts";

const racine = fileURLToPath(new URL("..", import.meta.url));
const DOSSIERS = ["server/src/routes/", "front/src/"];
const CALCUL_DE_JOURS = /\b(?:getUTCDay|getDay|setUTCDate|setDate|getTime)\s*\(|\bDate\.UTC\b|\b86400000\b|\b864e5\b|24\s*\*\s*60\s*\*\s*60\s*\*\s*1000/;

function sansCommentaires(contenu: string): string {
  return contenu.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "").replace(/\s\/\/.*$/gm, "");
}
function sansChaines(contenu: string): string {
  return sansCommentaires(contenu).replace(/"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`/g, '""');
}

export function fichiersDuModule(fichiers: Fichier[]): Fichier[] {
  return fichiers.filter(
    (f) => DOSSIERS.some((d) => f.chemin.startsWith(d)) && (/big-?room/i.test(f.chemin) || /\/api\/big-room|["'`]bigRoom\./.test(sansCommentaires(f.contenu))),
  );
}

export function verifierModule(fichiers: Fichier[]): string[] {
  const ecarts: string[] = [];
  for (const f of fichiersDuModule(fichiers)) {
    if (CALCUL_DE_JOURS.test(sansChaines(f.contenu))) ecarts.push(`${f.chemin} : calcul de jours dans une route ou une page`);
  }
  return ecarts;
}

test("a route or a page of the module that does arithmetic on days fails, naming the file", () => {
  for (const chemin of ["server/src/routes/big-room.ts", "front/src/pages/PageBigRoom.ts", "front/src/composants/Calendrier.ts"]) {
    for (const code of ["const j = d.getUTCDay();", "d.setUTCDate(d.getUTCDate() + 3);", "const n = (b - a) / 86400000;", "const t = Date.UTC(2027, 0, 4);"]) {
      const ecarts = verifierModule([{ chemin, contenu: `import "/api/big-room";\n${code}\n` }]);
      assert.equal(ecarts.length, 1, `${chemin} ${code}`);
      assert.match(ecarts[0], new RegExp(chemin.replace(/\./g, "\\.")));
    }
  }
});

test("the contract, the tests, a comment, a string, a file outside the module and a call to the contract are not offences", () => {
  const ecarts = verifierModule([
    { chemin: "contract/src/big-room/pur.ts", contenu: "const j = d.getUTCDay();\n" },
    { chemin: "server/test/big-room.test.ts", contenu: "const j = d.getUTCDay();\n" },
    { chemin: "server/src/routes/fiches.ts", contenu: "const j = d.getUTCDay();\n" },
    { chemin: "server/src/routes/big-room.ts", contenu: '// d.getUTCDay() is in the contract\n/* 86400000 */\nconst t = "getUTCDay()";\nconst r = verifierCalendrier(corps);\n' },
  ]);
  assert.deepEqual(ecarts, []);
});

test("the real module exists: a route file and a page file hold the big room planning", () => {
  const duModule = fichiersDuModule(collecterFichiers(racine));
  assert.ok(duModule.some((f) => f.chemin.startsWith("server/src/routes/")), "aucune route du module big room");
  assert.ok(duModule.some((f) => f.chemin.startsWith("front/src/")), "aucune page du module big room");
});

test("the real routes call verifierCalendrier and the module names proposerIterations: the calendar logic is the contract's", () => {
  const duModule = fichiersDuModule(collecterFichiers(racine));
  const routes = duModule.filter((f) => f.chemin.startsWith("server/src/routes/"));
  assert.ok(routes.some((f) => /\bverifierCalendrier\s*\(/.test(sansChaines(f.contenu))), "aucune route n'appelle verifierCalendrier");
  assert.ok(duModule.some((f) => /\bproposerIterations\b/.test(sansChaines(f.contenu))), "proposerIterations n'est nommée par aucun fichier du module");
});

test("the real routes and pages of the module compute no calendar, date arithmetic or check themselves", () => {
  assert.deepEqual(verifierModule(collecterFichiers(racine)), []);
});
