"""reduire-gestes-auteur-preuve-courte (design D4, D5) : la preuve lourde de la nuit, avant la passe portable : conteneur complet, passe Mac, preuve mécanique (passage M)
quand la plage touche la voie ; une ligne par lancement dans preuve-lourde.tsv ; Colima démarré par la tâche elle-même ; jamais à côté d'un train. Le vrai script, des doublures posées
dans un dossier temporaire (conteneur, Mac, preuve mécanique, Colima), un dépôt jetable."""
import os
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ENTETE_LOURDE, PREFIXE, SCRIPT, Laboratoire, ligne_durees  # noqa: E402

VERT = ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : verte · 5 s", "ci_passage : phase e2e : verte · 5 s · 3 tests"]
MAC_VERT = ["TOTAL : 3 tests dans 1 suites · tous réussis · durée totale 1,0 s"]


def vieille_ligne(sommet, verdict="vert"):
    return ["2026-01-01T03:00:00", "2026-01-01T03:40:00", "2400", sommet, sommet if verdict == "vert" else "", verdict, "", "", "", ""]


class AvecLourde(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)
        lab = self.lab
        lab.doublure("conteneur", [{"code": 0, "lignes": VERT}])
        lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
        lab.doublure("mecanique", [{"code": 0}, {"code": 0}])
        lab.doublure("colima", [{"code": 0}])
        self.ancien = lab.sommet()

    def commit(self, chemin, texte="x\n"):
        f = self.lab.espace / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")
        self.lab.git("add", "-A")
        self.lab.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", f"change {chemin}")

    def lancer(self, **supplement):
        lab = self.lab
        env = {"PORTABLES_MAC_SANS_LOURDE": None, "PORTABLES_MAC_CONTENEUR": str(lab.faux / "conteneur"), "PORTABLES_MAC_MAC": str(lab.faux / "mac"),
               "PORTABLES_MAC_MECANIQUE": str(lab.faux / "mecanique"), "PORTABLES_MAC_COLIMA": str(lab.faux / "colima")}
        env.update(supplement)
        return lab.lancer(**env)


class Etapes(AvecLourde):
    def test_main_inchange_une_ligne_inchange_et_aucun_conteneur(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(lab.sommet())])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("conteneur"), 0)
        lignes = lab.lignes_lourde()
        self.assertEqual(len(lignes), 2)
        self.assertEqual((lignes[-1][3], lignes[-1][4], lignes[-1][5]), (lab.sommet(), lab.sommet(), "inchangé"))
        self.assertIn(PREFIXE + "preuve lourde inchangé", sortie)

    def test_les_trois_etapes_dans_l_ordre_quand_la_plage_touche_le_runner(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tests/run_all.sh", "#!/bin/bash\n")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ordre = [ligne.split()[0] + " " + ligne.split()[1:2][0] if ligne.startswith("mecanique") else ligne.split()[0] for ligne in lab.ordre()]
        self.assertEqual([o.split()[0] for o in lab.ordre()], ["colima", "conteneur", "mac", "mecanique", "mecanique"], lab.ordre())
        self.assertEqual(ordre[:3], ["colima", "conteneur", "mac"])
        (ligne,) = lab.lignes_lourde()[-1:]
        self.assertEqual((ligne[3], ligne[4], ligne[5], ligne[6]), (lab.sommet(), self.ancien, "vert", "manuelle-F"))
        self.assertIn(PREFIXE + "preuve lourde vert", sortie)

    def test_la_preuve_mecanique_juge_main_contre_le_dernier_vert_et_passe_les_sorties(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tests/run_all.sh", "#!/bin/bash\n")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        temoins = (lab.faux / "mecanique.args.1").read_text(encoding="utf-8").split()
        compte = (lab.faux / "mecanique.args.2").read_text(encoding="utf-8").split()
        self.assertEqual(temoins[:1], ["run"])
        for args, etape in ((temoins, "temoins"), (compte, "compte")):
            self.assertEqual(args[args.index("--etape") + 1], etape)
            self.assertEqual(args[args.index("--sommet-train") + 1], lab.sommet())
            self.assertEqual(args[args.index("--sommet-branche") + 1], lab.sommet())
            self.assertEqual(args[args.index("--base") + 1], self.ancien)
        self.assertIn("--sortie-gate", compte)
        self.assertIn("--sortie-gate-mac", compte)
        self.assertEqual(compte[compte.index("--code-gate") + 1], "0")

    def test_la_preuve_mecanique_seulement_quand_la_voie_est_touchee(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tools/autre.py")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([o.split()[0] for o in lab.ordre()], ["colima", "conteneur", "mac"])
        self.assertEqual(lab.lignes_lourde()[-1][5], "vert")

    def verifie_chemin_du_runner(self, chemin):
        # PM_CHEMINS_RUNNER (tools/portables_mac.sh) donne les chemins du runner (l'ancienne liste est retirée avec le train)
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit(chemin)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([o.split()[0] for o in lab.ordre()], ["colima", "conteneur", "mac", "mecanique", "mecanique"], lab.ordre())

    def test_liste_vivante_du_runner_ci_passage_declenche_la_preuve_mecanique(self):
        self.verifie_chemin_du_runner("ci/passage.sh")

    def test_liste_vivante_du_runner_preuve_arbre_declenche_la_preuve_mecanique(self):
        self.verifie_chemin_du_runner("tools/preuve_arbre.py")

    def test_liste_vivante_du_runner_e2e_steps_declenche_la_preuve_mecanique(self):
        self.verifie_chemin_du_runner("tools/e2e_steps.sh")

    def test_liste_vivante_du_runner_famille_outillage_declenche_la_preuve_mecanique(self):
        self.verifie_chemin_du_runner("tools/famille_outillage.py")

    def test_liste_vivante_du_runner_preuve_mecanique_declenche_la_preuve_mecanique(self):
        self.verifie_chemin_du_runner("tools/preuve_mecanique.py")

    def test_sans_dernier_vert_pas_de_preuve_mecanique(self):
        lab = self.lab
        self.commit("tests/run_all.sh", "#!/bin/bash\n")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([o.split()[0] for o in lab.ordre()], ["colima", "conteneur", "mac"])
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[4], ligne[5]), ("", "vert"))

    def test_une_baisse_de_tests_non_declaree_donne_rouge_a_l_etape_mecanique(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tests/run_all.sh", "#!/bin/bash\n")
        lab.doublure("mecanique", [{"code": 0}, {"code": 86, "lignes": ["preuve_mecanique : baisse non déclarée : 3 tests en moins"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("rouge", "mecanique"))
        self.assertIn(PREFIXE + "preuve lourde rouge : mecanique", sortie)

    def test_une_ligne_par_lancement_mode_600_en_tete_une_fois(self):
        lab = self.lab
        self.lancer()
        self.lancer()
        chemin = lab.job / "preuve-lourde.tsv"
        self.assertEqual(stat.S_IMODE(os.stat(chemin).st_mode), 0o600)
        lignes = chemin.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lignes[0], ENTETE_LOURDE)
        self.assertEqual(sum(1 for ligne in lignes if ligne == ENTETE_LOURDE), 1)
        self.assertEqual(len(lignes), 3)
        self.assertEqual([ligne.split("\t")[5] for ligne in lignes[1:]], ["vert", "inchangé"])
        self.assertEqual(len(lignes[1].split("\t")), 11)


class Environnement(AvecLourde):
    def test_les_etapes_du_conteneur_et_du_mac_tournent_sous_un_environnement_ferme(self):
        lab = self.lab
        self.lancer(**{"PMZILLA_LAB_DB_" + "PASSWORD": "valeur"}, CI_LOCAL_FAUX="x", FINISH_TRAIN_CI="y", PMZILLA_SKIP_GREEN_CHECK="1")
        for nom in ("conteneur", "mac"):
            env = lab.env_de(nom, 1)
            for cle in ("PMZILLA_LAB_DB_PASSWORD", "CI_LOCAL_FAUX", "FINISH_TRAIN_CI", "PMZILLA_SKIP_GREEN_CHECK"):
                self.assertNotIn(cle, env, f"{nom} : {cle}")
        self.assertEqual((lab.faux / "conteneur.args.1").read_text(encoding="utf-8").split(), ["run"])
        self.assertEqual((lab.faux / "mac.args.1").read_text(encoding="utf-8").split(), ["--mac"])
        self.assertEqual((lab.faux / "conteneur.cwd.1").read_text(encoding="utf-8").strip(), str(lab.job / "lab" / "arbre"))


class Verdicts(AvecLourde):
    def test_un_conteneur_rouge_nomme_les_suites_et_arrete_les_etapes(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha beta"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7]), ("rouge", "conteneur", "alpha,beta"))
        self.assertEqual(lab.appels("mac"), 0)
        self.assertIn(PREFIXE + "preuve lourde rouge : conteneur · alpha,beta", sortie)

    def test_une_phase_base_rouge_est_nommee_par_sa_phase(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : rouge · 9 s : flow_store"]}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7]), ("rouge", "conteneur", "base"))

    def test_un_conteneur_sans_les_trois_phases_vertes_n_est_pas_vert(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 0, "lignes": VERT[:2]}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "conteneur"))

    def test_un_conteneur_indisponible_est_impossible(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 2}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "conteneur"))
        self.assertEqual(lab.appels("mac"), 0)

    def test_une_passe_mac_rouge_nomme_ses_suites(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": ["TOTAL : 6 tests dans 2 suites · 2 suite(s) en échec : hooks, forme_p_mac · durée totale 3,0 s"]}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7]), ("rouge", "mac", "hooks,forme_p_mac"))

    def test_la_passe_portable_suit_toujours_la_preuve_lourde(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        self.assertEqual(lab.lignes_resultats()[-1][4], "vert")


class Colima(AvecLourde):
    def test_colima_arrete_est_demarre_par_la_tache(self):
        lab = self.lab
        lab.doublure("colima", [{"code": 1}, {"code": 0}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        args = [(lab.faux / f"colima.args.{n}").read_text(encoding="utf-8").split() for n in (1, 2)]
        self.assertEqual(args, [["status"], ["start"]])
        self.assertEqual(lab.lignes_lourde()[-1][5], "vert")

    def test_colima_qui_ne_demarre_pas_donne_impossible_sans_conteneur(self):
        lab = self.lab
        lab.doublure("colima", [{"code": 1}, {"code": 1}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "colima"))
        self.assertEqual(lab.appels("conteneur"), 0)

    def test_colima_deja_demarre_n_est_pas_relance(self):
        lab = self.lab
        self.lancer()
        self.assertEqual((lab.faux / "colima.args.1").read_text(encoding="utf-8").split(), ["status"])
        self.assertEqual(lab.appels("colima"), 1)


class Train(AvecLourde):
    def test_un_train_pendant_le_conteneur_interrompt_et_le_plafond_donne_impossible(self):
        lab = self.lab
        lab.lecteur([0, 2])   # libre à la préparation, puis un train
        lab.doublure("conteneur", [{"code": 0, "lignes": VERT, "dormir": 20}])
        code, sortie, _ = self.lancer(PORTABLES_MAC_PLAFOND="4")
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual(ligne[5], "impossible")
        self.assertIn(ligne[6], ("attente", "train"))


class Refus(AvecLourde):
    def test_les_variables_de_test_de_la_preuve_lourde_sont_refusees_sous_launchd(self):
        for variable in ("PORTABLES_MAC_CONTENEUR", "PORTABLES_MAC_MAC", "PORTABLES_MAC_MECANIQUE", "PORTABLES_MAC_COLIMA", "PORTABLES_MAC_SANS_LOURDE"):
            with self.subTest(variable):
                lab = Laboratoire(self)
                env = {"PORTABLES_MAC_SANS_LOURDE": None, variable: "x", "XPC_SERVICE_NAME": "com.pmzilla.portables-mac"}
                code, sortie, _ = lab.lancer(**env)
                self.assertEqual(code, 6, sortie)
                self.assertEqual(lab.lignes_resultats() if lab.resultats.exists() else [], [])


if __name__ == "__main__":
    unittest.main()
