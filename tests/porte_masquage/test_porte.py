"""
trains-sans-auteur, tranche 2 (tâche 7.2 ; spec tooling-masking-gate ; design D8, D9, D11, D14) : la prédiction, la revue, la mesure recalculée, `porte(...)` et `porte_masquage.py verifier`.

    bash tests/run_all.sh porte_masquage

Écrit depuis la spécification seule, avant le code. Dépôt jetable avec un distant (aide_porte.py) ; le tools/ci_local.sh de chaque arbre exporté est un faux qui imprime les lignes de mesure fixées par cet arbre.

Formes supposées (à confirmer par la revue) :
  - `porte(repo, branche, sommet, mesure=True, dossier_revues=None) -> dict` avec `repo` un `pathlib.Path` ; le résultat a les clés `format`, `branche`, `sommet`, `etat`, `raisons`, `impossible`, `comparaison` ;
  - `raisons` est une liste de chaînes, chacune le code de la spec (`masquage-prediction-absente`, `masquage-prediction-modifiee`, `masquage-revue-absente`, `masquage-mesure-ecart`) ; `comparaison` est
    le résultat de `comparer` (D10) quand la mesure a tourné ;
  - `mesurer` est une fonction du module (D9) que `porte` appelle par son nom de module : les tests la remplacent par `mock.patch.object` quand ils ne veulent pas de lancement de sous-processus ;
  - le fichier de prédiction invalide se détecte au travers de la porte (D8 : « absent or invalid at origin/main » donne `masquage-prediction-absente`), le nom de la fonction de lecture n'est pas supposé ;
    un champ de compte absolu est une clé de plus dans une entrée de `vues` (ici `cellules`) ; un identifiant du registre est `R-AAAAMMJJ-nn` ;
  - la ligne de commande se lance depuis la racine du dépôt (répertoire courant), `verifier <branche> [--json]`.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aide_porte import AvecDepot, BRANCHE, CHANGE, PREDICTION, RACINE, lignes_de_mesure, mesure, outil, prediction, texte

OUTIL = RACINE / "tools" / "porte_masquage.py"
BRANCHE_AUTRE = "feat/autre-change-t2"


class Prediction(AvecDepot):
    """D8 : la prédiction du change propre de la branche, lue à origin/main puis au sommet."""

    def sommet(self, nom=BRANCHE, fichiers=None):
        return self.depot.branche(nom, fichiers or {"tools/x.txt": "x\n"})

    def sommet_archivant(self, nom):
        """Une branche qui archive demo-change : le change propre est lu dans la plage (D1), la prédiction courante de main s'applique (montage de la tâche 1.7)."""
        return self.depot.branche(nom, dict({"tools/x.txt": "x\n"}, **self.depot.archiver_le_change()))

    def raisons(self, sommet, branche=BRANCHE):
        return self.porte(sommet, branche=branche, mesure=False, dossier_revues=self.depot.revue(sommet))["raisons"]

    def test_une_prediction_valide_a_origin_main_n_est_pas_refusee(self):
        """Scénario « Valid prediction » : deux vues distinctes, `min` pas au-dessus de `max`, `demasquees` `aucune` : la porte la lit comme valide."""
        self.depot.main({PREDICTION: texte(prediction([
            {"vue": "v_a", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"},
            {"vue": "v_b", "masquees_ecart_pct": {"min": -5, "max": 5}, "demasquees": "aucune"}]))})
        self.assertNotIn("masquage-prediction-absente", self.raisons(self.sommet_archivant(BRANCHE)))

    def test_une_prediction_absente_aux_deux_bouts_applique_l_invariant_par_defaut(self):
        """Scénario « Prediction absent at both » (masking-cross-measure, N7) : le change propre n'a de fichier de prédiction ni à origin/main ni au sommet : pas de `masquage-prediction-absente`,
        la porte applique l'invariant par défaut (`comparaison.mode` `invariant`). Remplace l'ancien « Prediction absent » qui refusait (le change propre est le dernier segment du nom sans `-t<n>`)."""
        sommet = self.sommet(BRANCHE_AUTRE)
        self.assertNotIn("masquage-prediction-absente", self.raisons(sommet, BRANCHE_AUTRE))
        with mock.patch.object(outil(), "mesurer", return_value=mesure(main=27, branche=30)):
            r = self.porte(sommet, branche=BRANCHE_AUTRE, dossier_revues=self.depot.revue(sommet))
        self.assertEqual((r["comparaison"]["mode"], r["raisons"]), ("invariant", []))

    def test_une_prediction_ajoutee_par_la_branche_seule_est_refusee(self):
        """Exigence « read at origin/main … SHALL NOT read the prediction from the tip alone » : un fichier que seule la branche porte reste absent à origin/main."""
        sommet = self.sommet(BRANCHE_AUTRE, {"openspec/changes/autre-change/prediction-masquage.json": texte(prediction())})
        self.assertIn("masquage-prediction-absente", self.raisons(sommet, BRANCHE_AUTRE))

    def test_une_prediction_invalide_a_origin_main_compte_pour_absente(self):
        """D8 : « absent or invalid at origin/main » donne `masquage-prediction-absente`. Invalides : `permises` sans décision, décision qui n'est pas un identifiant du registre, vue nommée deux fois,
        champ de compte absolu, `min` au-dessus de `max`, format autre que 1, JSON illisible."""
        vue = {"vue": "v_a", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}
        permises = dict(vue, demasquees="permises")
        invalides = {
            "permises-sans-decision": texte(prediction([permises], decision=None)),
            "decision-mal-formee": texte(prediction([permises], decision="pas-un-identifiant")),
            "vue-en-double": texte(prediction([vue, dict(vue)])),
            "compte-absolu": texte(prediction([dict(vue, cellules=120)])),
            "min-au-dessus-de-max": texte(prediction([dict(vue, masquees_ecart_pct={"min": 20, "max": 5})])),
            "format-2": texte(dict(prediction([vue]), format=2)),
            "json-illisible": "{ pas du json\n",
        }
        for rang, (nom, contenu) in enumerate(invalides.items()):
            with self.subTest(nom):
                self.depot.main({PREDICTION: contenu})
                self.assertIn("masquage-prediction-absente", self.raisons(self.sommet_archivant(f"feat/demo-change-t{rang + 3}")), nom)

    def test_permises_avec_un_identifiant_du_registre_est_valide(self):
        """D8 : `permises` « requires `decision` to be a register identifier of the author (`R-AAAAMMJJ-nn`) »."""
        self.depot.main({PREDICTION: texte(prediction([{"vue": "v_a", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "permises"}], decision="R-20261130-12"))})
        self.assertNotIn("masquage-prediction-absente", self.raisons(self.sommet_archivant(BRANCHE)))

    def test_une_prediction_modifiee_au_sommet_est_refusee(self):
        """Scénario « Prediction changed by the branch » : le fichier au sommet diffère de celui d'origin/main : `masquage-prediction-modifiee`."""
        sommet = self.sommet(fichiers={PREDICTION: texte(prediction([{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 60}, "demasquees": "aucune"}]))})
        raisons = self.raisons(sommet)
        self.assertIn("masquage-prediction-modifiee", raisons)
        self.assertNotIn("masquage-prediction-absente", raisons)

    def test_une_prediction_inchangee_n_est_pas_modifiee(self):
        """Scénario « Prediction changed by the branch » (contre-épreuve) : un sommet qui laisse le fichier intact ne le modifie pas."""
        sommet = self.sommet(fichiers={f"openspec/changes/{CHANGE}/spec.md": "spec\n"})   # le change est touche : sa prediction est lue (D3), laissee intacte
        self.assertNotIn("masquage-prediction-modifiee", self.raisons(sommet))


class Revue(AvecDepot):
    """D11 point 2 : une revue `forme=complete`, `modele=opus`, `verdict=passe`, `bloquants=0`, `sommet` d'au moins 12 caractères préfixe du sommet exact."""

    def setUp(self):
        super().setUp()
        self.sommet = self.depot.branche(BRANCHE, {"tools/x.txt": "x\n"})

    def raisons(self, dossier):
        return self.porte(self.sommet, mesure=False, dossier_revues=dossier)["raisons"]

    def test_aucune_revue_est_refusee(self):
        """Scénario « No review » : aucun en-tête de revue ne nomme le sommet : `masquage-revue-absente`."""
        vide = Path(tempfile.mkdtemp(prefix="revues-vides-"))
        self.addCleanup(vide.rmdir)
        self.assertIn("masquage-revue-absente", self.raisons(vide))

    def test_une_revue_complete_opus_passe_au_sommet_est_acceptee(self):
        """Scénario « Folder injected in a test » : un dossier qui tient l'en-tête d'une revue Opus complète du sommet : la porte ne refuse pas avec `masquage-revue-absente`."""
        self.assertNotIn("masquage-revue-absente", self.raisons(self.depot.revue(self.sommet)))

    def test_le_sommet_complet_de_40_caracteres_est_accepte(self):
        """D11 : un `sommet` « of at least 12 characters that is a prefix of the exact tip » : 40 caractères en sont un."""
        self.assertNotIn("masquage-revue-absente", self.raisons(self.depot.revue(self.sommet, court=40)))

    def test_une_revue_a_un_sommet_anterieur_est_refusee(self):
        """Scénario « Review at an earlier tip » : le seul en-tête Opus complet nomme le sommet précédent de la branche : `masquage-revue-absente`."""
        ancien = self.sommet
        self.sommet = self.depot.suite(BRANCHE, {"tools/y.txt": "y\n"})
        self.assertNotEqual(ancien, self.sommet)
        self.assertIn("masquage-revue-absente", self.raisons(self.depot.revue(ancien)))

    def test_un_sommet_de_11_caracteres_est_refuse(self):
        """D11 : le `sommet` doit avoir « at least 12 characters » : 11 caractères, même préfixe exact, ne comptent pas."""
        self.assertIn("masquage-revue-absente", self.raisons(self.depot.revue(self.sommet, court=11)))

    def test_un_sommet_qui_n_est_pas_un_prefixe_est_refuse(self):
        """D11 : « nor accept another tip » : 12 caractères hexadécimaux qui ne préfixent pas le sommet."""
        autre = ("f" if self.sommet[0] != "f" else "e") * 12
        self.assertIn("masquage-revue-absente", self.raisons(self.depot.revue(autre + "0" * 28)))

    def test_une_revue_qui_n_est_pas_complete_opus_passe_est_refusee(self):
        """D11 : « nor accept another tip, form, model or verdict » : forme autre que `complete`, modèle autre qu'`opus`, verdict `a-corriger` (avec ses bloquants)."""
        autres = {"forme": dict(forme="ordinaire"), "modele": dict(modele="sonnet"), "verdict": dict(verdict="a-corriger", bloquants="2")}
        for nom, options in autres.items():
            with self.subTest(nom):
                dossier = self.depot.revue(self.sommet, nom=f"revue-{nom}.md", dossier=self.depot.racine / f"revues-{nom}", **options)
                self.assertIn("masquage-revue-absente", self.raisons(dossier))

    def test_une_revue_valide_parmi_d_autres_refusees_suffit(self):
        """D11 : « one with forme=complete, … » : une seule revue conforme au sommet suffit, quel que soit le nombre des autres."""
        dossier = self.depot.revue(self.sommet, nom="a-corriger.md", verdict="a-corriger", bloquants="1")
        self.depot.revue(self.sommet, nom="bonne.md", dossier=dossier)
        self.assertNotIn("masquage-revue-absente", self.raisons(dossier))


class Mesure(AvecDepot):
    """D11 points 3 et 4, avec `mesurer` remplacée : la comparaison, l'état et l'ordre des raisons."""

    def setUp(self):
        super().setUp()
        self.sommet = self.depot.branche(BRANCHE, dict({"tools/x.txt": "x\n"}, **self.depot.archiver_le_change()))   # le change propre est lu dans la plage (D1)
        self.revues = self.depot.revue(self.sommet)

    def avec(self, **options):
        return mock.patch.object(outil(), "mesurer", **options)

    def test_le_resultat_a_les_cles_de_d11(self):
        """D11 : « Result: {"format": 1, "branche", "sommet", "etat", "raisons", "impossible", "comparaison"} »."""
        with self.avec(return_value=mesure(main=27, branche=30)):
            r = self.porte(self.sommet, dossier_revues=self.revues)
        for cle in ("format", "branche", "sommet", "etat", "raisons", "impossible", "comparaison"):
            self.assertIn(cle, r)
        self.assertEqual((r["format"], r["branche"], r["sommet"]), (1, BRANCHE, self.sommet))

    def test_tout_tient_la_porte_est_conforme(self):
        """Scénario « Conforming » : la prédiction, la revue et la mesure tiennent : `etat` `conforme`, aucune raison, aucune étape impossible."""
        with self.avec(return_value=mesure(main=27, branche=30)):
            r = self.porte(self.sommet, dossier_revues=self.revues)
        self.assertEqual((r["etat"], r["raisons"], r["impossible"]), ("conforme", [], None))

    def test_une_mesure_hors_bande_est_refusee(self):
        """Scénario « Measure departs from its prediction » : la revue et la prédiction tiennent, la mesure donne `hors-bande` : `masquage-mesure-ecart`."""
        with self.avec(return_value=mesure(main=27, branche=36)):
            r = self.porte(self.sommet, dossier_revues=self.revues)
        self.assertEqual(r["etat"], "refuse")
        self.assertEqual(r["raisons"], ["masquage-mesure-ecart"])
        self.assertEqual([v["cause"] for v in r["comparaison"]["vues"] if v["vue"] == "v_demo"], ["hors-bande"])

    def test_sans_mesure_la_porte_ne_recalcule_pas(self):
        """D11 : « `mesure=False` skips step 3 (no recalculation, no reason of the measure) » : `mesurer` n'est pas appelée même si elle sortirait de la bande."""
        with self.avec(return_value=mesure(main=27, branche=99)) as faux:
            r = self.porte(self.sommet, mesure=False, dossier_revues=self.revues)
        faux.assert_not_called()
        self.assertEqual((r["etat"], r["raisons"]), ("conforme", []))

    def test_les_deux_raisons_sont_listees_la_revue_d_abord(self):
        """Scénario « Two reasons » : la revue manque et la mesure est hors de sa prédiction : les deux raisons, « review first » (D11 : « every reason is listed, in this order »)."""
        vide = self.depot.racine / "revues-vides"
        vide.mkdir()
        with self.avec(return_value=mesure(main=27, branche=36)):
            r = self.porte(self.sommet, dossier_revues=vide)
        self.assertEqual(r["etat"], "refuse")
        self.assertEqual(r["raisons"], ["masquage-revue-absente", "masquage-mesure-ecart"])

    def test_la_prediction_absente_et_la_revue_absente_sont_listees_dans_l_ordre_de_d11(self):
        """D11 : les étapes dans l'ordre prédiction, revue, mesure ; chaque raison est listée : prédiction absente puis revue absente."""
        # La prédiction « absente » au sens de N7 : créée par la branche seule (absente à origin/main) ; absente aux deux bouts vaut l'invariant par défaut.
        sommet = self.depot.branche(BRANCHE_AUTRE, {"tools/z.txt": "z\n", "openspec/changes/autre-change/prediction-masquage.json": texte(prediction())})
        vide = self.depot.racine / "revues-vides"
        vide.mkdir()
        r = self.porte(sommet, branche=BRANCHE_AUTRE, mesure=False, dossier_revues=vide)
        self.assertEqual(r["raisons"][:2], ["masquage-prediction-absente", "masquage-revue-absente"])

    def test_un_recalcul_impossible_garde_les_autres_refus(self):
        """Scénario « Review missing and measure impossible » : aucun en-tête ne nomme le sommet et le recalcul échoue : `masquage-revue-absente` reste, `impossible` nomme `mesure`, `etat` est `impossible`."""
        vide = self.depot.racine / "revues-vides"
        vide.mkdir()
        with self.avec(side_effect=RuntimeError("chargeur en échec")):
            r = self.porte(self.sommet, dossier_revues=vide)
        self.assertEqual(r["etat"], "impossible")
        self.assertEqual(r["impossible"], "mesure")
        self.assertIn("masquage-revue-absente", r["raisons"])

    def test_un_recalcul_impossible_seul_n_ajoute_aucune_raison_de_refus(self):
        """D11 : un échec de la mesure donne `impossible` ; sans autre refus, `raisons` ne contient pas `masquage-mesure-ecart`."""
        with self.avec(side_effect=RuntimeError("lecteur en échec")):
            r = self.porte(self.sommet, dossier_revues=self.revues)
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"))
        self.assertNotIn("masquage-mesure-ecart", r["raisons"])

    def test_la_mesure_est_recalculee_a_chaque_appel(self):
        """Scénario « Main moved » et exigence « SHALL NOT keep a measure from an earlier call » : deux appels consécutifs recalculent chacun."""
        with self.avec(return_value=mesure(main=27, branche=30)) as faux:
            self.porte(self.sommet, dossier_revues=self.revues)
            self.porte(self.sommet, dossier_revues=self.revues)
        self.assertEqual(faux.call_count, 2)

    def test_un_depot_illisible_donne_impossible_sans_exception(self):
        """D11 : « A failure of Git, an unreadable file or an exception gives `impossible` » : un dépôt qui n'existe pas."""
        r = outil().porte(self.depot.racine / "n-existe-pas", BRANCHE, self.sommet, mesure=False, dossier_revues=self.revues)
        self.assertEqual(r["etat"], "impossible")


class MesureParArbre(AvecDepot):
    """D9 : chaque arbre (origin/main et le sommet exact) lance son propre code ; le faux tools/ci_local.sh de chaque arbre imprime la mesure que cet arbre fixe (tools/fixe-mesure.txt)."""

    def branche_avec(self, lignes, nom=BRANCHE, **fichiers):
        sommet = self.depot.branche(nom, dict({"tools/fixe-mesure.txt": lignes}, **self.depot.archiver_le_change(), **fichiers))   # le change propre est lu dans la plage (D1)
        return sommet, self.depot.revue(sommet)

    def test_chaque_arbre_lance_son_propre_code(self):
        """D9 et scénario « Each tree's own code » : la branche change sa mesure (27 puis 30) ; la porte mesure main à 27 et la branche à 30, conforme dans la bande 0 à 15. Deux fois le même arbre
        donnerait 27 et 27 : le test voit alors la comparaison passer à côté de la branche (rouge sur l'assertion `comparaison`)."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=30))
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual(r["etat"], "conforme", r)
        v = [v for v in r["comparaison"]["vues"] if v["vue"] == "v_demo"][0]
        self.assertAlmostEqual(v["ecart_pct"], (30 - 27) / 27 * 100)

    def test_une_branche_dont_le_code_depasse_la_bande_est_refusee_par_la_porte(self):
        """Scénario « Measure departs from its prediction » sur un dépôt réel : le code de la branche masque 36 cellules contre 27 sur main : `masquage-mesure-ecart`, cause `hors-bande`."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=36))
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]))
        self.assertEqual([v["cause"] for v in r["comparaison"]["vues"] if v["vue"] == "v_demo"], ["hors-bande"])

    def test_apres_une_fusion_sur_main_la_mesure_est_recalculee_contre_le_nouveau_main(self):
        """Scénario « Main moved » : le premier appel est conforme (27 contre 30) ; une fusion sur main porte sa mesure à 40 ; l'appel suivant compare 30 à 40 (-25 %) et refuse."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=30))
        self.assertEqual(self.porte(sommet, dossier_revues=revues)["etat"], "conforme")
        self.depot.main({"tools/fixe-mesure.txt": lignes_de_mesure(masquees=40)}, "main bouge")
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]))

    def test_une_etape_de_l_arbre_de_la_branche_qui_echoue_est_impossible(self):
        """Exigence « Recalculation impossible » : le chargeur ou le lecteur d'un arbre échoue : l'étape `mesure` est impossible, avec les autres refus conservés (ici la revue absente)."""
        sommet, _ = self.branche_avec(lignes_de_mesure(masquees=30), **{"tools/fixe-code.txt": "1\n"})
        vide = self.depot.racine / "revues-vides"
        vide.mkdir()
        r = self.porte(sommet, dossier_revues=vide)
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"))
        self.assertIn("masquage-revue-absente", r["raisons"])

    def test_une_vue_que_la_mesure_ne_sert_pas_n_est_jamais_devinee(self):
        """D9 : « A predicted view the reader does not serve gives `vue-absente-de-la-mesure` (refused, never guessed) » : la branche imprime une autre vue que la vue prédite."""
        sommet, revues = self.branche_avec(lignes_de_mesure(vue="v_autre", masquees=30))
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual(r["etat"], "refuse")
        self.assertIn("masquage-mesure-ecart", r["raisons"])
        causes = {v["vue"]: v["cause"] for v in r["comparaison"]["vues"]}
        self.assertEqual(causes.get("v_demo"), "vue-absente-de-la-mesure")

    def test_une_vue_servie_par_le_sommet_seul_est_refusee_non_predite(self):
        """B1 de la revue : une vue en plus au sommet, absente de main et non prédite, n'est jamais écartée de la mesure : la porte refuse `masquage-mesure-ecart` avec la cause `vue-non-predite`."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=30) + lignes_de_mesure(vue="v_nouvelle", masquees=5))   # la vue nouvelle n'est pas au contrat du dépôt jetable
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)
        causes = {v["vue"]: v["cause"] for v in r["comparaison"]["vues"]}
        self.assertEqual(causes.get("v_nouvelle"), "vue-non-predite")

    def test_un_compte_croise_inconnu_avec_aucune_est_impossible_jamais_conforme(self):
        """B2 de la revue (tour 2) : la mesure imprime la marque « - » au troisième nombre (le compte croisé n'est pas cadré) ; la prédiction dit `aucune` : la porte ne rend jamais
        `conforme` ; l'étape `mesure` est impossible (84 au train), la cause de la vue est `demasquees-inconnues`. Au format par clé : la clé 1 de main n'a pas de ligne au sommet."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=30, absentes=1))
        r = self.porte(sommet, dossier_revues=revues)
        self.assertIsNotNone(r["comparaison"], r)
        self.assertEqual((r["etat"], r["impossible"]), ("impossible", "mesure"), r)
        causes = {v["vue"]: v["cause"] for v in r["comparaison"]["vues"]}
        self.assertEqual(causes.get("v_demo"), "demasquees-inconnues")

    def test_un_compte_inconnu_n_efface_pas_un_ecart_de_bande(self):
        """B2 : une vue hors bande garde son refus `masquage-mesure-ecart` et sa cause `hors-bande` ; le compte inconnu ne la remplace pas."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=36, absentes=1))
        r = self.porte(sommet, dossier_revues=revues)
        self.assertEqual((r["etat"], r["raisons"]), ("refuse", ["masquage-mesure-ecart"]), r)
        self.assertEqual([v["cause"] for v in r["comparaison"]["vues"]], ["hors-bande"])

    def test_rien_n_est_ecrit_hors_du_dossier_temporaire_et_le_depot_reste_propre(self):
        """D9 : « Two trees … exported into a throwaway folder of the system's temporary folder, removed at every exit; nothing runs in the workspace » ; exigence « SHALL NOT … touch » : le dossier
        temporaire donné est vide à la fin et le dépôt n'a aucun changement."""
        sommet, revues = self.branche_avec(lignes_de_mesure(masquees=30))
        etat_avant = self.depot.git("status", "--porcelain", "--ignored")
        temporaire = self.depot.racine / "tmp-porte"
        temporaire.mkdir()
        with mock.patch.dict(os.environ, {"TMPDIR": str(temporaire)}):
            with mock.patch.object(tempfile, "tempdir", None):
                self.porte(sommet, dossier_revues=revues)
        self.assertEqual(sorted(p.name for p in temporaire.iterdir()), [], "des restes dans le dossier temporaire")
        self.assertEqual(self.depot.git("status", "--porcelain", "--ignored"), etat_avant)


class LigneDeCommande(AvecDepot):
    """D11 et D14 : `porte_masquage.py verifier <branche> [--json]` ; 0 conforme, 1 refusée, 2 usage, 4 calcul impossible. Lancé depuis la racine du dépôt jetable, dossier des revues par défaut = brouillons/ du lab."""

    def setUp(self):
        super().setUp()
        self.env = dict(self.depot.env, PMZILLA_LAB_WORKSPACE=str(self.depot.contenu))

    def lancer(self, *args):
        fait = subprocess.run([sys.executable, "-I", str(OUTIL), *args], cwd=self.depot.contenu, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertNotIn("No such file or directory", fait.stderr, "l'outil n'existe pas : un code de sortie ne prouve rien")
        return fait.returncode, fait.stdout, fait.stderr

    def branche(self, masquees, revue=True):
        sommet = self.depot.branche(BRANCHE, dict({"tools/fixe-mesure.txt": lignes_de_mesure(masquees=masquees)}, **self.depot.archiver_le_change()))   # le change propre est lu dans la plage (D1)
        if revue:
            self.depot.revue(sommet, dossier=self.depot.lab / "brouillons")
        return sommet

    def test_conforme_sort_en_0_avec_sa_ligne(self):
        """Scénario « Conforming » : `verifier` sort en 0 avec `porte_masquage : conforme : <branche> (sommet <sha12>)`."""
        sommet = self.branche(30)
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 0, sortie + erreur)
        self.assertIn(f"porte_masquage : conforme : {BRANCHE} (sommet {sommet[:12]})", sortie)

    def test_la_ligne_du_change_lu_est_imprimee(self):
        """Scénario « Change read » : pour une branche `feat/<change>-t2`, `verifier` imprime `porte_masquage : change lu : <change>`."""
        self.branche(30)
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertIn(f"porte_masquage : change lu : {CHANGE}", sortie)

    def test_deux_raisons_sortent_en_1_avec_les_deux_lignes_la_revue_d_abord(self):
        """Scénario « Two reasons » : la revue manque et la mesure sort de sa prédiction : `verifier` sort en 1 et imprime les deux lignes de refus, la revue d'abord."""
        self.branche(36, revue=False)
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 1, sortie + erreur)
        revue = f"porte_masquage : refusée : {BRANCHE} : masquage : revue Opus complète absente au sommet"
        ecart = f"porte_masquage : refusée : {BRANCHE} : masquage : mesure recalculée hors de la prédiction"
        self.assertIn(revue, sortie)
        self.assertIn(ecart, sortie)
        self.assertLess(sortie.index(revue), sortie.index(ecart))

    def test_une_vue_hors_bande_imprime_sa_ligne_d_ecart(self):
        """D14 : `porte_masquage : vue <vue> : écart <x> % (bande <min> à <max>) : <cause>`."""
        self.branche(36)
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 1, sortie + erreur)
        self.assertRegex(sortie, r"porte_masquage : vue v_demo : écart 33[.,]3\d* % \(bande 0 à 15\) : hors-bande")

    def test_un_recalcul_impossible_sort_en_4_et_garde_les_refus(self):
        """Scénario « Review missing and measure impossible » : `verifier` sort en 4, imprime les lignes de refus puis `porte_masquage : recalcul impossible (mesure)`."""
        sommet = self.depot.branche(BRANCHE, {"tools/fixe-mesure.txt": lignes_de_mesure(masquees=30), "tools/fixe-code.txt": "1\n"})
        code, sortie, erreur = self.lancer("verifier", BRANCHE)
        self.assertEqual(code, 4, sortie + erreur)
        self.assertIn(f"porte_masquage : refusée : {BRANCHE} : masquage : revue Opus complète absente au sommet", sortie)
        self.assertIn("porte_masquage : recalcul impossible (mesure)", sortie)

    def test_la_sortie_json_porte_l_etat(self):
        """D11 : `verifier <branche> [--json]` imprime le résultat de la porte, avec `etat`, `raisons` et `impossible`."""
        self.branche(30)
        code, sortie, erreur = self.lancer("verifier", BRANCHE, "--json")
        self.assertEqual(code, 0, sortie + erreur)
        r = json.loads(sortie)
        self.assertEqual((r["etat"], r["raisons"], r["impossible"]), ("conforme", [], None))

    def test_une_autre_commande_sort_en_2(self):
        """Scénario « No record command » : `porte_masquage.py` appelé avec une commande autre que `verifier` sort en 2."""
        self.assertEqual(self.lancer("enregistrer", BRANCHE)[0], 2)

    def test_sans_branche_ni_commande_c_est_un_usage_faux(self):
        """D14 : « 2 usage » : `verifier` sans branche, et aucun argument."""
        self.assertEqual(self.lancer("verifier")[0], 2)
        self.assertEqual(self.lancer()[0], 2)

    def test_la_ligne_de_commande_n_accepte_aucun_dossier_de_revues(self):
        """Exigence « The review folder is injected only through the function » : `--dossier` n'est pas une option de `verifier` : usage faux, code 2."""
        self.branche(30)
        code, sortie, erreur = self.lancer("verifier", BRANCHE, "--dossier", str(self.depot.racine / "revues"))
        self.assertEqual(code, 2, sortie + erreur)

    def test_la_commande_n_ecrit_aucun_fichier(self):
        """Exigence « The system SHALL NOT write any file » : l'arbre du dépôt jetable (fichiers suivis et non suivis) est identique avant et après."""
        self.branche(30)
        avant = self.depot.git("status", "--porcelain", "--ignored")
        self.lancer("verifier", BRANCHE)
        self.assertEqual(self.depot.git("status", "--porcelain", "--ignored"), avant)


if __name__ == "__main__":
    unittest.main()
