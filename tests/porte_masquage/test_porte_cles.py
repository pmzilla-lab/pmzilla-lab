"""
masking-cross-measure, tâche 1.3 (spec tooling-masking-gate ; design D3, D4, D5, D6) : la porte `porte(...)` et `porte_masquage.py verifier` avec le compte croisé par clé : invariant par défaut,
mode imprimé, vue nouvelle, prédiction absente aux deux bouts, au sommet seul, changée.

    bash tests/run_all.sh porte_masquage

Écrit depuis la spécification seule, avant le code. Le tools/ci_local.sh de chaque arbre exporté est le faux de aide_porte.py, qui imprime maintenant les lignes de compte (sans marque) et de clé
fixées par l'arbre (tools/fixe-mesure.txt). Formes supposées : voir tests/porte_masquage/aide_cles.py ; le contrat du sommet est lu à `contrats/vues.json` de l'arbre (`views[].name`).

Tests existants que ce code rend rouges (les lignes de mesure à trois nombres et la marque `-`) : `test_porte.py` et `test_comparer.py` sont adaptés dans ce change, chaque assertion changée est listée pour Argus (T4).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aide_cles import masquees, publiees, texte_arbre
from aide_porte import BRANCHE, CHANGE, FAUX_CI_LOCAL, PREDICTION, RACINE, AvecDepot, Depot, outil, prediction, texte

OUTIL = RACINE / "tools" / "porte_masquage.py"
CONTRAT = "contrats/vues.json"
# masking-gate-simple-flow, D4 : le résultat garde ses clés et en gagne deux (`changes`, `prediction_appliquee`) ; l'ensemble reste exact.
CLES_DU_RESULTAT = {"format", "branche", "sommet", "etat", "raisons", "impossible", "comparaison", "changes", "prediction_appliquee"}
ETAT_MAIN = {"v_demo": (100, masquees(1, 2, 3) + publiees(4, 5))}


def contrat(*noms):
    return json.dumps({"views": [{"name": n, "countColumns": ["tickets"], "plainColumns": ["team"]} for n in noms]}) + "\n"


class AvecDepotSansPrediction(AvecDepot):
    """Un dépôt dont main porte la mesure à clés et AUCUN fichier de prédiction : le mode par défaut."""

    def setUp(self):
        self.temp = Path(os.path.realpath(tempfile.mkdtemp(prefix="porte-masquage-cles-")))
        self.addCleanup(shutil.rmtree, self.temp, ignore_errors=True)
        self.depot = Depot(self.temp)
        self.depot.main({"README.md": "base\n", "tools/ci_local.sh": FAUX_CI_LOCAL, "tools/fixe-mesure.txt": texte_arbre(ETAT_MAIN), CONTRAT: contrat("v_demo")}, "main de départ")

    def branche_avec(self, etat, extra=None, nom=BRANCHE, revue=True):
        fichiers = {"tools/fixe-mesure.txt": texte_arbre(etat), **(extra or {})}
        sommet = self.depot.branche(nom, fichiers)
        return sommet, (self.depot.revue(sommet) if revue else self.depot.racine / "revues-vides")


class InvariantParDefaut(AvecDepotSansPrediction):
    def test_branche_neutre_conforme_sans_fichier_de_prediction(self):
        """Scénario « Neutral masking branch » : aucun fichier de prédiction, chaque clé masquée sur main reste masquée : `etat` conforme, mode `invariant`."""
        sommet, revues = self.branche_avec(ETAT_MAIN)
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"], r["impossible"]), ("conforme", [], None), r)
        self.assertEqual(r["comparaison"]["mode"], "invariant")

    def test_plus_de_masquage_est_conforme(self):
        sommet, revues = self.branche_avec({"v_demo": (100, masquees(1, 2, 3, 4) + publiees(5))})
        self.assertEqual(self.porte(sommet, dossier_revues=revues)["etat"], "conforme")

    def test_une_cellule_demasquee_est_refusee_avec_la_raison_de_l_ecart(self):
        """Scénario « Unmasked cell » : une clé masquée sur main publiée au sommet : `refuse`, raison `masquage-mesure-ecart`, cause de la vue `demasquees-interdites`."""
        sommet, revues = self.branche_avec({"v_demo": (100, masquees(1, 2) + publiees(3, 4, 5))})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)
        v = r["comparaison"]["vues"][0]
        self.assertEqual((v["vue"], v["cause"], v["demasquees"], v["inconnues"]), ("v_demo", "demasquees-interdites", 1, 0))

    def test_une_cellule_echangee_a_compte_egal_est_refusee(self):
        sommet, revues = self.branche_avec({"v_demo": (100, masquees(1, 2, 4) + publiees(3, 5))})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)

    def test_une_cle_absente_rend_l_etape_mesure_impossible(self):
        """Scénario « Key absent at the tip » : `impossible` nomme `mesure`, `etat` impossible, cause `demasquees-inconnues`."""
        sommet, revues = self.branche_avec({"v_demo": (100, masquees(1, 2) + publiees(4, 5))})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["impossible"], r["raisons"]), ("impossible", "mesure", []), r)
        self.assertEqual(r["comparaison"]["vues"][0]["cause"], "demasquees-inconnues")

    def test_une_vue_de_main_absente_du_sommet_est_impossible(self):
        sommet, revues = self.branche_avec({"v_autre": (10, masquees(9))})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"), r)

    def test_le_nombre_de_cles_masquees_different_du_compte_rend_la_mesure_impossible(self):
        """Scénario « Recalculation impossible » : un arbre dont le nombre de clés `masquee` diffère de son compte de masquées : l'étape `mesure` est impossible."""
        faux = "ci_passage : mesure masquage : v_demo : 100 3\n" + "".join(f"ci_passage : cle masquage : v_demo : tickets : {c[1]} : {c[2]}\n" for c in masquees(1, 2) + publiees(4, 5))
        sommet = self.depot.branche(BRANCHE, {"tools/fixe-mesure.txt": faux})
        r = self.porte(sommet, dossier_revues=self.depot.revue(sommet))
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"), r)

    def test_la_revue_reste_exigee_sans_prediction(self):
        sommet, revues = self.branche_avec(ETAT_MAIN, revue=False)
        r = self.porte(sommet, dossier_revues=revues)
        self.assertIn("masquage-revue-absente", r["raisons"])
        self.assertEqual(r["etat"], "refuse")

    def test_aucune_raison_de_prediction_absente_aux_deux_bouts(self):
        """Exigence modifiée « Prediction absent at both » : pas de `masquage-prediction-absente`, la porte applique l'invariant."""
        sommet, revues = self.branche_avec(ETAT_MAIN)
        self.assertNotIn("masquage-prediction-absente", self.porte(sommet, dossier_revues=revues)["raisons"])
        self.assertNotIn("masquage-prediction-absente", self.porte(sommet, mesure=False, dossier_revues=revues)["raisons"])

    def test_le_resultat_garde_ses_cles_pour_l_enregistrement(self):
        """Scénario « Record unchanged » : le résultat de la porte garde exactement ses clés (le journal de la preuve ne copie que `etat`, `sommet`, `raisons`)."""
        sommet, revues = self.branche_avec(ETAT_MAIN)
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual(set(r), CLES_DU_RESULTAT)

    def test_prediction_creee_par_la_branche_seule_reste_refusee(self):
        """Scénario « Prediction at the tip only » : le fichier absent à origin/main et présent au sommet : `masquage-prediction-absente`."""
        sommet, revues = self.branche_avec(ETAT_MAIN, {PREDICTION: texte(prediction())})
        self.assertIn("masquage-prediction-absente", self.porte(sommet, dossier_revues=revues)["raisons"])

    def test_la_mesure_est_sautee_avec_mesure_faux_comme_avant(self):
        sommet, revues = self.branche_avec({"v_demo": (100, masquees(1) + publiees(2, 3, 4, 5))})
        r = self.porte(sommet, mesure=False, dossier_revues=revues)
        self.assertIsNone(r["comparaison"])
        self.assertNotIn("masquage-mesure-ecart", r["raisons"])


class VueNouvelleDansLaPorte(AvecDepotSansPrediction):
    NEUVE = {"v_demo": ETAT_MAIN["v_demo"], "v_neuve": (5, masquees(11, 12) + publiees(13))}

    def test_vue_nouvelle_du_contrat_avec_ses_cles_est_conforme(self):
        """Scénario « New view in the contract »."""
        sommet, revues = self.branche_avec(self.NEUVE, {CONTRAT: contrat("v_demo", "v_neuve")})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("conforme", []), r)
        self.assertEqual({v["vue"]: v["cause"] for v in r["comparaison"]["vues"]}["v_neuve"], "vue-nouvelle")

    def test_vue_nouvelle_hors_du_contrat_est_refusee(self):
        """Scénario « New view outside the contract »."""
        sommet, revues = self.branche_avec(self.NEUVE, {CONTRAT: contrat("v_demo")})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)
        self.assertEqual({v["vue"]: v["cause"] for v in r["comparaison"]["vues"]}["v_neuve"], "vue-non-predite")

    def test_contrat_absent_au_sommet_la_vue_nouvelle_est_refusee(self):
        sommet, revues = self.branche_avec(self.NEUVE, {CONTRAT: None})
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)

    def test_vue_nouvelle_sans_toutes_ses_cles_est_impossible(self):
        """Scénario « New view without keys » : le compte de masquées de la vue nouvelle dépasse ses clés `masquee` : étape `mesure` impossible."""
        faux = texte_arbre(ETAT_MAIN) + "ci_passage : mesure masquage : v_neuve : 5 3\n" + "".join(
            f"ci_passage : cle masquage : v_neuve : tickets : {c[1]} : {c[2]}\n" for c in masquees(11, 12) + publiees(13))
        sommet = self.depot.branche(BRANCHE, {"tools/fixe-mesure.txt": faux, CONTRAT: contrat("v_demo", "v_neuve")})
        r = self.porte(sommet, dossier_revues=self.depot.revue(sommet))
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"), r)


class ModePrediction(AvecDepot):
    """Prédiction présente à origin/main : les règles existantes, plus la décision par clé de `aucune`. Le dépôt de départ est celui d'AvecDepot (prédiction `aucune`, bande 0 à 15 %) ;
    sa mesure fixe est réécrite en lignes à clés."""

    def setUp(self):
        super().setUp()
        self.depot.main({"tools/fixe-mesure.txt": texte_arbre({"v_demo": (100, masquees(*range(1, 28)) + publiees(*range(100, 170)))})})

    def branche_mesuree(self, masquees_ids, publiees_ids, extra=None):
        sommet = self.depot.branche(BRANCHE, {"tools/fixe-mesure.txt": texte_arbre({"v_demo": (100, masquees(*masquees_ids) + publiees(*publiees_ids))}), **(extra or {})})
        return sommet, self.depot.revue(sommet)

    def test_aucune_decidee_par_les_cles_dans_la_bande_est_conforme(self):
        """Scénario « Predicted aucune now decided » : dans la bande, aucune clé publiée ni inconnue : `etat` conforme (plus `impossible`), mode `prediction`."""
        sommet, revues = self.branche_mesuree(range(1, 31), range(100, 170), self.depot.archiver_le_change())   # le change propre est lu dans la plage (D1)
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["impossible"], r["raisons"]), ("conforme", None, []), r)
        self.assertEqual(r["comparaison"]["mode"], "prediction")

    def test_aucune_avec_une_cle_publiee_est_refusee(self):
        sommet, revues = self.branche_mesuree(range(2, 31), [1, *range(100, 170)], self.depot.archiver_le_change())   # le change propre est lu dans la plage (D1)
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)
        self.assertEqual(r["comparaison"]["mode"], "prediction")

    def test_prediction_modifiee_par_la_branche_reste_refusee(self):
        """Scénario « Prediction changed by the branch »."""
        autre = texte(prediction([{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 60}, "demasquees": "aucune"}]))
        sommet, revues = self.branche_mesuree(range(1, 31), range(100, 170), {PREDICTION: autre})
        self.assertIn("masquage-prediction-modifiee", self.porte(sommet, dossier_revues=revues)["raisons"])


class LigneDeCommandeCles(AvecDepotSansPrediction):
    """`verifier` imprime le mode après la ligne du change, la ligne de vue nouvelle ; la sortie JSON porte `comparaison.mode` et, par vue, `demasquees` et `inconnues`."""

    def setUp(self):
        super().setUp()
        self.env = dict(self.depot.env, PMZILLA_LAB_WORKSPACE=str(self.depot.contenu))

    def lancer(self, *args):
        fait = subprocess.run([sys.executable, "-I", str(OUTIL), *args], cwd=self.depot.contenu, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertNotIn("No such file or directory", fait.stderr)
        return fait.returncode, fait.stdout, fait.stderr

    def branche(self, etat, extra=None, revue=True):
        sommet = self.depot.branche(BRANCHE, {"tools/fixe-mesure.txt": texte_arbre(etat), **(extra or {})})
        if revue:
            self.depot.revue(sommet, dossier=self.depot.lab / "brouillons")
        return sommet

    def test_branche_neutre_sort_en_0_avec_le_mode_apres_le_change(self):
        """Scénario « Neutral masking branch » (ligne) : sortie 0, `porte_masquage : conforme : <branche> (sommet <sha12>)`, et la ligne du mode venue après la ligne du change."""
        sommet = self.branche(ETAT_MAIN, {f"openspec/changes/{CHANGE}/spec.md": "spec\n"})   # le change est lu dans la plage (D1) : la branche l'ajoute, sans prédiction
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 0, sortie + erreur)
        self.assertIn(f"porte_masquage : conforme : {BRANCHE} (sommet {sommet[:12]})", sortie)
        mode = "porte_masquage : mode : invariant par défaut (aucune prédiction dans le change)"
        self.assertIn(mode, sortie)
        self.assertLess(sortie.index(f"porte_masquage : change lu : {CHANGE}"), sortie.index(mode))

    def test_le_mode_s_imprime_en_anglais(self):
        self.branche(ETAT_MAIN)
        code, sortie, erreur = self.lancer("--language", "en", "verifier", BRANCHE)
        self.assertEqual(code, 0, sortie + erreur)
        self.assertIn("masking_gate: mode: default invariant (no prediction in the change)", sortie)

    def test_cellule_demasquee_sort_en_1_avec_la_ligne_de_l_ecart(self):
        """Scénario « Unmasked cell » (ligne) : sortie 1, la ligne de `masquage-mesure-ecart` et la cause de la vue."""
        self.branche({"v_demo": (100, masquees(1, 2) + publiees(3, 4, 5))})
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 1, sortie + erreur)
        self.assertIn(f"porte_masquage : refusée : {BRANCHE} : masquage : mesure recalculée hors de la prédiction", sortie)
        self.assertIn("demasquees-interdites", sortie)

    def test_cle_absente_sort_en_4(self):
        self.branche({"v_demo": (100, masquees(1, 2) + publiees(4, 5))})
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 4, sortie + erreur)
        self.assertIn("porte_masquage : recalcul impossible (mesure)", sortie)

    def test_json_porte_le_mode_et_les_entiers(self):
        """Scénario « Mode printed » : `comparaison.mode` est `invariant` et chaque vue porte les entiers `demasquees` et `inconnues`."""
        self.branche(ETAT_MAIN)
        code, sortie, erreur = self.lancer("verifier", BRANCHE, "--json")
        self.assertEqual(code, 0, sortie + erreur)
        r = json.loads(sortie)
        self.assertEqual(r["comparaison"]["mode"], "invariant")
        for v in r["comparaison"]["vues"]:
            self.assertIs(type(v["demasquees"]), int)
            self.assertIs(type(v["inconnues"]), int)
        self.assertEqual(set(r), CLES_DU_RESULTAT)

    def test_la_vue_nouvelle_s_imprime_sans_bloquer(self):
        """D5 : `porte_masquage : vue nouvelle <vue> : <masquees> cellules masquées sur <cellules>` (en : `masking_gate: new view <view>: <masked> masked cells out of <cells>`)."""
        self.branche({"v_demo": ETAT_MAIN["v_demo"], "v_neuve": (5, masquees(11, 12) + publiees(13))}, {CONTRAT: contrat("v_demo", "v_neuve")})
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 0, sortie + erreur)
        self.assertIn("porte_masquage : vue nouvelle v_neuve : 2 cellules masquées sur 5", sortie)
        code, sortie, erreur = self.lancer("--language", "en", "verifier", BRANCHE)
        self.assertIn("masking_gate: new view v_neuve: 2 masked cells out of 5", sortie)


class ModePredictionImprime(AvecDepot):
    def test_avec_une_prediction_le_mode_est_celui_du_change(self):
        """D4 : `porte_masquage : mode : prédiction du change` / `masking_gate: mode: change prediction`."""
        self.depot.main({"tools/fixe-mesure.txt": texte_arbre({"v_demo": (100, masquees(1, 2) + publiees(3))})})
        sommet = self.depot.branche(BRANCHE, dict({"tools/fixe-mesure.txt": texte_arbre({"v_demo": (100, masquees(1, 2) + publiees(3))})}, **self.depot.archiver_le_change()))   # le change propre est lu dans la plage (D1)
        self.depot.revue(sommet, dossier=self.depot.lab / "brouillons")
        env = dict(self.depot.env, PMZILLA_LAB_WORKSPACE=str(self.depot.contenu))
        for langue, ligne in (("fr", "porte_masquage : mode : prédiction du change"), ("en", "masking_gate: mode: change prediction")):
            fait = subprocess.run([sys.executable, "-I", str(OUTIL), "--language", langue, "verifier", BRANCHE], cwd=self.depot.contenu, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
            self.assertIn(ligne, fait.stdout, fait.stdout + fait.stderr)


if __name__ == "__main__":
    unittest.main()
