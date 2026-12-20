"""
masking-cross-measure, tâche 1.4 (spec tooling-masking-gate, exigences « The gate recomputes the measure at the exact tip » et « The session's complete proof warns early on a measure gap » ;
design D3, D6) : le texte intérieur de la mesure de tools/ci_local.sh (les fonctions `ms_*`), exécuté pour de vrai avec un faux `uv` : lignes de clés par arbre, aucune marque `-`, compte
de clés incohérent impossible, alerte précoce sans prédiction.

    bash tests/run_all.sh porte_masquage

Écrit depuis la spécification seule, avant le code. Faux déclarés : `uv` (la base, le chargeur et le lecteur : couverts par la mesure du premier train de ce change) et `ms_arbre` pour l'alerte.
Forme supposée : `ms_arbre` imprime sur la sortie standard `ci_passage : mesure masquage : <vue> : <cellules> <masquees>` puis, par clé, `ci_passage : cle masquage : <vue> : <colonne> : <empreinte> : masquee|publiee`,
à partir de `uv run tools/flow_views.py masked-cells` et de `masked-cell-keys` ; la commande des clés tourne dans l'arbre lui-même (son propre lecteur).
Le fichier `tests/ci_local/test_mesure_masquage.sh` est adapté dans ce change au format par clé (lignes de mesure à deux nombres et lignes de clés).
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aide_cles import empreinte, masquees, publiees, texte_arbre

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = RACINE / "tools" / "ci_local.sh"
TEXTE = SCRIPT.read_text(encoding="utf-8")
DEBUT = re.compile(r"^read -r -d '' MESURE_SH <<'FIN_MESURE' \|\| true\n", re.M)

FAUX_UV = """#!/bin/bash
# faux déclaré : le lecteur des vues et le reste de la chaîne de l'arbre
case "$*" in
  *masked-cell-keys*) cat "$FX/cles.txt" ;;
  *masked-cells*) cat "$FX/comptes.txt" ;;
  *) cat > /dev/null ;;
esac
exit 0
"""


def bloc():
    debut = DEBUT.search(TEXTE)
    assert debut, "le texte intérieur MESURE_SH est introuvable"
    fin = TEXTE.index("\nFIN_MESURE\n", debut.end())
    return TEXTE[debut.end():fin]


def lignes_de_cles(vue, cles):
    return "".join(f"cle {vue} {c[0]} {c[1]} {c[2]}\n" for c in cles)


class AvecBloc(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="mesure-cles-")))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "bin").mkdir()
        uv = self.tmp / "bin" / "uv"
        uv.write_text(FAUX_UV, encoding="utf-8")
        uv.chmod(0o755)
        (self.tmp / "mesure.sh").write_text(bloc(), encoding="utf-8")
        self.fx = self.tmp / "fx"
        self.fx.mkdir()
        self.arbre = self.tmp / "arbre"
        self.arbre.mkdir()
        self.env = {"PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin:/usr/local/bin", "HOME": str(self.tmp), "FX": str(self.fx), "MA": str(self.tmp / "ma")}

    def bash(self, script, cwd=None):
        fait = subprocess.run(["bash", "-c", script], cwd=str(cwd or self.arbre), env=self.env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        return fait.returncode, fait.stdout, fait.stderr


class TexteDeLaMesure(unittest.TestCase):
    def test_le_commentaire_de_la_limite_n7_et_la_marque_sont_retires(self):
        """Design D3 et D7 : « The mark `-` and the comment of the limit N7 are removed » dans le même commit."""
        self.assertNotIn("N7", TEXTE)
        self.assertNotIn("\\3 \\2 -", bloc())
        self.assertNotIn("publiees-sur-main", TEXTE)

    def test_le_texte_lit_les_cles_du_lecteur_de_l_arbre(self):
        self.assertIn("masked-cell-keys", bloc())
        self.assertIn("ci_passage : cle masquage : ", bloc())


class ClesParArbre(AvecBloc):
    def mesurer(self, comptes, cles_texte):
        (self.fx / "comptes.txt").write_text(comptes, encoding="utf-8")
        (self.fx / "cles.txt").write_text(cles_texte, encoding="utf-8")
        return self.bash(f'source "{self.tmp / "mesure.sh"}"; ms_arbre "{self.arbre}"')

    COMPTES = "view v_demo, column tickets: 2 masked cells out of 5\nview v_demo: 2 masked cells out of 5, 0 of them one unit wide\n"

    def test_une_ligne_de_compte_sans_marque_et_une_ligne_par_cle(self):
        """Scénarios « Keys printed per tree » et « No unknown mark » : la ligne de compte est `<vue> : <cellules> <masquees>`, jamais terminée par `-`, suivie d'une ligne par clé."""
        cles = masquees(1, 2) + publiees(3, 4, 5)
        code, sortie, erreur = self.mesurer(self.COMPTES, lignes_de_cles("v_demo", cles))
        self.assertEqual(code, 0, erreur)
        lignes = sortie.splitlines()
        self.assertIn("ci_passage : mesure masquage : v_demo : 5 2", lignes)
        for c in cles:
            self.assertIn(f"ci_passage : cle masquage : v_demo : {c[0]} : {c[1]} : {c[2]}", lignes)
        self.assertFalse([l for l in lignes if l.startswith("ci_passage : mesure masquage : ") and l.rstrip().endswith(" -")])
        self.assertEqual(len([l for l in lignes if l.startswith("ci_passage : cle masquage : ")]), 5)

    def test_aucune_ligne_de_cle_hors_de_la_sortie_standard_des_clefs(self):
        """Sortie standard seulement : le bruit des étapes reste sur l'erreur standard."""
        _, sortie, _ = self.mesurer(self.COMPTES, lignes_de_cles("v_demo", masquees(1, 2) + publiees(3, 4, 5)))
        for ligne in sortie.splitlines():
            self.assertTrue(ligne.startswith("ci_passage : "), ligne)

    def test_un_nombre_de_cles_masquees_different_du_compte_est_impossible(self):
        """Exigence « inconsistent key count impossible » : 2 cellules masquées comptées, 1 clé `masquee` : le mode ne rend aucune ligne de mesure et sort en échec."""
        code, sortie, _ = self.mesurer(self.COMPTES, lignes_de_cles("v_demo", masquees(1) + publiees(3, 4, 5, 6)))
        self.assertNotEqual(code, 0)
        self.assertNotIn("ci_passage : mesure masquage : ", sortie)

    def test_un_compte_de_cles_total_different_des_cellules_est_impossible(self):
        code, sortie, _ = self.mesurer(self.COMPTES, lignes_de_cles("v_demo", masquees(1, 2) + publiees(3)))
        self.assertNotEqual(code, 0)

    def test_sans_aucune_cle_la_mesure_est_impossible(self):
        code, _, _ = self.mesurer(self.COMPTES, "")
        self.assertNotEqual(code, 0)


class AlertePrecoce(AvecBloc):
    """ms_alerte (D6) : la comparaison de la porte, lue dans l'arbre de travail (tools/porte_masquage.py) ; seul ms_arbre est remplacé."""

    PREDIT = '{"format": 1, "vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}], "decision": null}'

    def pose(self, main, sommet, prediction=None, change="demo"):
        ma = self.tmp / "ma"
        shutil.rmtree(ma, ignore_errors=True)
        (ma / "main-tree" / "openspec" / "changes" / change).mkdir(parents=True)
        if prediction:
            (ma / "main-tree" / "openspec" / "changes" / change / "prediction-masquage.json").write_text(prediction + "\n", encoding="utf-8")
        (ma / "main.txt").write_text(texte_arbre({"v_demo": (100, main)}), encoding="utf-8")
        (ma / "sommet.txt").write_text(texte_arbre({"v_demo": (100, sommet)}), encoding="utf-8")

    def alerte(self, change="demo"):
        script = (f'source "{self.tmp / "mesure.sh"}"; ms_arbre() {{ case "$1" in */main-tree) cat "$MA/main.txt" ;; *) cat "$MA/sommet.txt" ;; esac; }}; ms_alerte')
        return self.bash(script, cwd=RACINE)

    def lancer(self, change="demo"):
        env = dict(self.env, CI_MASQUAGE_CHANGE=change, HOME=str(self.tmp / "ma"))
        self.env = env
        return self.alerte(change)

    COMMUN = publiees(*range(100, 173))

    def test_sans_prediction_une_branche_neutre_ne_dit_rien(self):
        """Scénario de la spec (sans prédiction à origin/main) : l'invariant est appliqué à la place de la ligne `alerte précoce du masquage non lancée : prédiction absente à origin/main` : code 0, aucune sortie."""
        self.pose(masquees(1, 2, 3) + self.COMMUN, masquees(1, 2, 3, 4) + self.COMMUN)
        code, sortie, erreur = self.lancer()
        self.assertEqual((code, sortie.strip()), (0, ""), erreur)

    def test_sans_prediction_une_cle_publiee_rend_la_phase_rouge(self):
        """Scénario « Early warning without prediction » : une clé masquée sur main publiée au sommet : code 1 et `mesure du masquage hors de la prédiction (v_demo : demasquees-interdites)`."""
        self.pose(masquees(1, 2, 3) + self.COMMUN, masquees(1, 2) + publiees(3) + self.COMMUN)
        code, sortie, erreur = self.lancer()
        self.assertEqual(code, 1, erreur)
        self.assertEqual(sortie.strip(), "mesure du masquage hors de la prédiction (v_demo : demasquees-interdites)")

    def test_sans_prediction_une_cle_absente_reste_une_ligne_d_information(self):
        """Scénario « Early warning on an unknown » : code 0 (la phase garde sa couleur) et une seule ligne qui nomme la vue et l'inconnu."""
        self.pose(masquees(1, 2, 3) + self.COMMUN, masquees(1, 2) + self.COMMUN)
        code, sortie, erreur = self.lancer()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(len(sortie.strip().splitlines()), 1, sortie)
        self.assertIn("inconnu", sortie)
        self.assertIn("v_demo", sortie)
        self.assertNotIn("prédiction absente", sortie)

    def test_avec_prediction_aucune_decidee_par_les_cles(self):
        """Avec la prédiction `aucune` à origin/main, la comparaison de la porte décide : clés neutres dans la bande : code 0 et aucune ligne (plus la ligne « inconnu » d'avant)."""
        self.pose(masquees(*range(1, 28)) + publiees(*range(200, 270)), masquees(*range(1, 31)) + publiees(*range(200, 267)), prediction=self.PREDIT)
        code, sortie, erreur = self.lancer()
        self.assertEqual((code, sortie.strip()), (0, ""), erreur)

    def test_avec_prediction_hors_bande_la_cause_est_relayee(self):
        self.pose(masquees(*range(1, 28)), masquees(*range(1, 28)) + masquees(*range(300, 320)), prediction=self.PREDIT)
        code, sortie, _ = self.lancer()
        self.assertEqual((code, sortie.strip()), (1, "mesure du masquage hors de la prédiction (v_demo : hors-bande)"))

    def test_un_change_illisible_dit_toujours_non_lancee(self):
        self.pose(masquees(1), masquees(1))
        code, sortie, _ = self.lancer(change="a b")
        self.assertEqual(code, 0)
        self.assertIn("alerte précoce du masquage non lancée", sortie)


if __name__ == "__main__":
    unittest.main()
