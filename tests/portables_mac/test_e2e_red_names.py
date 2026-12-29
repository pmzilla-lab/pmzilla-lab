"""
test-strategy-mac-part, « The pass keeps the names of its red end-to-end tests » : la tâche copie au journal et dans e2e-red.tsv les noms imprimés par le conteneur (ou la cause de la phase
quand aucun test n'a tourné), sans toucher au verdict. Le vrai script, des doublures ; l'impression des noms par le conteneur est éprouvée par tests/ci_local/test_ci_local_e2e.sh.

    bash tests/run_all.sh portables_mac
"""
import os
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, sans_horodatage  # noqa: E402
from test_lourde import VERT, AvecLourde  # noqa: E402,F401

ENTETE_E2E = "debut\tsommet\ttest"
NOM = "[chromium] › sheet.spec.ts:12:3 › opens the sheet"
ROUGE_E2E = "ci_passage : phase e2e : rouge · 40 s : passe"
VERTES = ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : verte · 5 s"]


def ci(nom):
    return f"ci_passage : e2e en échec : {nom}"


class AvecE2e(AvecLourde):
    def setUp(self):
        super().setUp()
        self.fichier = self.lab.job / "e2e-red.tsv"

    def rouge(self, *noms, cause="passe"):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": [*VERTES, *map(ci, noms), f"ci_passage : phase e2e : rouge · 40 s : {cause}"]}])

    def lignes(self):
        texte = self.fichier.read_text(encoding="utf-8").split("\n")
        self.assertEqual(texte[0], ENTETE_E2E)
        return [ligne.split("\t") for ligne in texte[1:] if ligne]

    def journal_e2e(self, sortie):
        debut = PREFIXE + "e2e en échec : "
        return [ligne[len(debut):] for ligne in sans_horodatage(sortie).splitlines() if ligne.startswith(debut)]


class Noms(AvecE2e):
    def test_un_nom_au_journal_et_dans_le_fichier(self):                             # « Red test named in the log and in the file »
        self.rouge(NOM)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal_e2e(sortie), [NOM])
        lourde = self.lab.lignes_lourde()[-1]
        (ligne,) = self.lignes()
        self.assertEqual(ligne, [lourde[0], self.lab.sommet(), NOM])
        self.assertEqual((lourde[5], lourde[7]), ("rouge", "e2e"))
        self.assertNotIn("sheet.spec", "\t".join(lourde))
        self.assertEqual(stat.S_IMODE(os.stat(self.fichier).st_mode), 0o600)

    def test_plusieurs_noms_copies_tels_quels(self):
        noms = [NOM, "[empreinte] › sheet.empreinte.spec.ts:8:3 › shows no name", "[chromium] › a.spec.ts:1:1 › group › l'état é & 100 %"]
        self.rouge(*noms)
        _, sortie, _ = self.lancer()
        self.assertEqual(self.journal_e2e(sortie), noms)
        self.assertEqual([ligne[2] for ligne in self.lignes()], noms)

    def test_tabulation_dans_un_titre_devient_une_espace(self):
        self.rouge("[chromium] › a.spec.ts:1:1 › before\tafter")
        self.lancer()
        self.assertEqual(self.lignes()[0][2:], ["[chromium] › a.spec.ts:1:1 › before after"])

    def test_nom_illisible_copie(self):
        self.rouge("nom illisible")
        _, sortie, _ = self.lancer()
        self.assertEqual(self.journal_e2e(sortie), ["nom illisible"])
        self.assertEqual([ligne[2] for ligne in self.lignes()], ["nom illisible"])

    def test_rouge_avant_tout_test_nomme_la_cause(self):                             # « Red before any test »
        self.rouge(cause="serveur")
        _, sortie, _ = self.lancer()
        attendu = "aucun test nommé (cause : serveur)"
        self.assertEqual(self.journal_e2e(sortie), [attendu])
        self.assertEqual([ligne[2] for ligne in self.lignes()], [attendu])

    def test_conteneur_arrete_avant_la_phase_aucune_ligne(self):                     # « Container stopped before the phase »
        self.lab.doublure("conteneur", [{"code": 137, "lignes": VERTES}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal_e2e(sortie), [])
        self.assertFalse(self.fichier.exists())

    def test_e2e_vert_aucun_fichier(self):
        _, sortie, _ = self.lancer()
        self.assertEqual(self.journal_e2e(sortie), [])
        self.assertFalse(self.fichier.exists())

    def test_le_fichier_n_est_jamais_elague_et_l_en_tete_est_ecrit_une_fois(self):
        self.lab.job.mkdir(parents=True, exist_ok=True)
        anciennes = [f"2026-01-01T03:00:00\t{'a' * 40}\told {n}" for n in range(200)]
        self.fichier.write_text("\n".join([ENTETE_E2E, *anciennes]) + "\n", encoding="utf-8")
        self.rouge(NOM)
        self.lancer()
        texte = self.fichier.read_text(encoding="utf-8").splitlines()
        self.assertEqual(texte[:-1], [ENTETE_E2E, *anciennes])
        self.assertTrue(texte[-1].endswith("\t" + NOM), texte[-1])

    def test_fichier_non_inscriptible_verdict_et_code_inchanges(self):               # « File not writable »
        self.fichier.mkdir(parents=True)
        self.rouge(NOM)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal_e2e(sortie), [NOM])
        self.assertIn(PREFIXE + "nom des tests e2e rouges non inscrit", sans_horodatage(sortie).splitlines())
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "rouge")


class TentativeEcrite(AvecE2e):
    def test_seuls_les_noms_de_la_tentative_ecrite_jamais_ceux_du_rejeu(self):       # « Names of the written attempt only »
        lab = self.lab
        # le lecteur dit « train » une fois, dès que le premier conteneur a imprimé son nom
        lab._ecrire_script("lecteur", 'd="$(dirname "$0")"\nif [ -f "$d/conteneur.pret" ] && [ ! -f "$d/train.dit" ]; then : > "$d/train.dit"; exit 2; fi\nexit 0\n')
        a, b, c = (f"[chromium] › {x}.spec.ts:1:1 › t" for x in "abc")
        lab._ecrire_script("conteneur", f'''d="$(dirname "$0")"
n=$(cat "$d/conteneur.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/conteneur.n"
case "$n" in
  1) echo "{ci(a)}"; echo "{ROUGE_E2E}"; : > "$d/conteneur.pret"; trap 'kill $(jobs -p) 2>/dev/null; exit 143' TERM; sleep 30 & wait; exit 1 ;;
  2) echo "ci_passage : phase portable : rouge · 12 s : alpha"; echo "{ci(b)}"; echo "{ROUGE_E2E}"; exit 1 ;;
  *) echo "{ci(c)}"; echo "ci_passage : phase portable : verte · 3 s"; exit 0 ;;
esac
''')
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("conteneur"), 3, sortie)
        self.assertEqual(self.journal_e2e(sortie), [b])
        self.assertEqual([ligne[2] for ligne in self.lignes()], [b])


if __name__ == "__main__":
    unittest.main()
