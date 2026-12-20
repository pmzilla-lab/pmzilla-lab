"""Retrait du tableau de bord (R-147), tâche 3.1, design D4 et D5 : les trois rappels de cadence et la ligne des sources en erreur du résumé du matin.

Les rappels lisent des noms de fichiers et des dates de modification, jamais un contenu ; ils ne s'impriment que lorsqu'ils sont dus, après la
ligne du doctor et avant la ligne des copies figées, dans l'ordre veille, flux, miroir. La ligne des sources en erreur ne vient que du fichier de
compte du jour.
Remplace : le bloc « À faire : cadence » et le tableau des sources en erreur de la page retirée. Retrait : avec le résumé du matin.

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/morning_summary -v
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Labo, JOUR, HIER, SENTINELLE, ms  # noqa: E402

LUNDI = "2026-10-12"          # un lundi
DEBUT_DE_MOIS = "2026-10-05"  # un des sept premiers jours du mois

SYNTHESE_FR = "Synthèse de veille à faire (dernière : {date})"
SYNTHESE_AUCUNE_FR = "Synthèse de veille à faire (aucune encore)"
FLUX_FR = "Suivi des flux à faire (dernier rapport : {date})"
MIROIR_FR = "Miroir de Critic à faire (dernier : {date})"
MIROIR_AUCUN_FR = "Miroir de Critic à faire (aucun encore)"


class Rappels(Labo):
    def lignes(self, *argv, **options):
        code, sortie, erreur = self.lancer(*argv, **options)
        self.assertEqual(code, 0)
        self.assertNotIn("Traceback", sortie + erreur)
        return sortie.splitlines()

    def rappels(self, *argv, **options):
        """Les lignes de rappel (ni veille, ni bilans, ni file, ni doctor, ni copies figées)."""
        return [ligne for ligne in self.lignes(*argv, **options) if "à faire" in ligne or "due (" in ligne]

    # -- synthèse de veille ------------------------------------------------------------------------------------------
    def test_aucune_synthese_la_ligne_est_due(self):
        self.vider(self.dossier_synthese())
        self.assertEqual(self.rappels(), [SYNTHESE_AUCUNE_FR])

    def test_synthese_du_jour_rien(self):
        self.assertEqual(self.rappels(), [])

    def test_le_lundi_avec_une_synthese_plus_ancienne_la_ligne_est_due(self):
        self.vider(self.dossier_synthese())
        self.synthese("2026-10-08")
        self.assertEqual(self.rappels(PMZILLA_LAB_TODAY=LUNDI), [SYNTHESE_FR.format(date="2026-10-08")])

    def test_le_lundi_avec_la_synthese_du_jour_rien(self):
        self.vider(self.dossier_synthese())
        self.synthese(LUNDI)
        self.assertEqual(self.rappels(PMZILLA_LAB_TODAY=LUNDI), [])

    def test_hors_lundi_la_veille_est_due_au_dela_de_sept_jours(self):
        self.vider(self.dossier_synthese())
        self.synthese("2026-10-07")        # sept jours avant le mercredi 14 : pas encore due
        self.assertEqual(self.rappels(), [])
        self.vider(self.dossier_synthese())
        self.synthese("2026-10-06")        # huit jours : due
        self.assertEqual(self.rappels(), [SYNTHESE_FR.format(date="2026-10-06")])

    def test_la_plus_recente_des_syntheses_compte(self):
        self.synthese("2026-09-01")
        self.assertEqual(self.rappels(), [])

    # -- suivi des flux ----------------------------------------------------------------------------------------------
    def test_aucun_rapport_de_flux_rien(self):
        self.assertEqual(self.rappels(), [])

    def test_rapport_de_flux_de_31_jours_pas_du_et_de_32_jours_du(self):
        self.rapport_flux("2026-09-13")     # 31 jours avant le 14 octobre
        self.assertEqual(self.rappels(), [])
        self.rapport_flux("2026-09-12", prefixe="evolution", serie="serie-b")   # le plus récent des deux reste celui du 13
        self.assertEqual(self.rappels(), [])
        self.vider(self.dossier_rapports())
        self.rapport_flux("2026-09-12")     # 32 jours
        self.assertEqual(self.rappels(), [FLUX_FR.format(date="2026-09-12")])

    def test_les_rapports_d_evolution_comptent_comme_les_rapports_de_flux(self):
        self.rapport_flux("2026-08-01", prefixe="evolution")
        self.assertEqual(self.rappels(), [FLUX_FR.format(date="2026-08-01")])
        self.rapport_flux("2026-10-10")
        self.assertEqual(self.rappels(), [])

    # -- miroir de Critic --------------------------------------------------------------------------------------------
    def test_aucun_miroir_la_ligne_est_due(self):
        self.vider(self.dossier_miroir())
        self.assertEqual(self.rappels(), [MIROIR_AUCUN_FR])

    def test_miroir_ancien_du_dans_les_sept_premiers_jours_du_mois(self):
        self.vider(self.dossier_miroir())
        self.miroir("2026-08-20")
        self.assertEqual(self.rappels(PMZILLA_LAB_TODAY=DEBUT_DE_MOIS), [MIROIR_FR.format(date="2026-08-20")])

    def test_miroir_ancien_pas_du_hors_des_sept_premiers_jours(self):
        self.vider(self.dossier_miroir())
        self.miroir("2026-08-20")
        self.assertEqual(self.rappels(), [])       # le 14 : hors des sept premiers jours

    def test_miroir_de_31_jours_pas_du_dans_les_sept_premiers_jours(self):
        self.vider(self.dossier_miroir())
        self.miroir("2026-09-04")                  # 31 jours avant le 5 octobre
        self.assertEqual(self.rappels(PMZILLA_LAB_TODAY=DEBUT_DE_MOIS), [])

    # -- ordre, langue, notification, JSON ---------------------------------------------------------------------------
    def tout_du(self):
        self.tout_connu()
        self.vider(self.dossier_synthese())
        self.vider(self.dossier_miroir())
        self.rapport_flux("2026-08-01")
        (self.donnees / "outils-figes-en-retard").write_text("a" * 40 + " cd /x\n", encoding="utf-8")

    def test_ordre_apres_le_doctor_avant_les_copies_figees(self):
        self.tout_du()
        lignes = self.lignes()
        self.assertEqual(lignes[4], f"Doctor du {HIER} : 2 problème(s)")
        self.assertEqual(lignes[8:11], [SYNTHESE_AUCUNE_FR, FLUX_FR.format(date="2026-08-01"), MIROIR_AUCUN_FR])       # reduire-gestes-auteur-mesure : les trois parties de mesure sont les lignes 5 à 7
        self.assertIn("Copies figées en retard sur main", lignes[11])
        self.assertEqual(len(lignes), 12)

    def test_ordre_apres_la_ligne_des_sources_en_erreur(self):
        self.tout_du()
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 3})
        lignes = self.lignes()
        self.assertEqual(lignes[4], f"Doctor du {HIER} : 2 problème(s)")
        self.assertEqual(lignes[8], "Sources de veille en erreur : 3")       # reduire-gestes-auteur-mesure : les trois parties de mesure sont les lignes 5 à 7
        self.assertEqual(lignes[9], SYNTHESE_AUCUNE_FR)

    def test_phrases_en_anglais(self):
        self.vider(self.dossier_synthese())
        self.vider(self.dossier_miroir())
        self.rapport_flux("2026-08-01")
        self.assertEqual(self.rappels("--language", "en"), ["Watch digest due (none yet)", "Flow follow-up due (last report: 2026-08-01)",
                                                             "Critic mirror due (none yet)"])
        self.vider(self.dossier_synthese())
        self.synthese("2026-10-08")
        self.miroir(JOUR)
        self.assertEqual(self.rappels("--language", "en", PMZILLA_LAB_TODAY=LUNDI),
                         ["Watch digest due (last: 2026-10-08)", "Flow follow-up due (last report: 2026-08-01)"])
        self.vider(self.dossier_miroir())
        self.miroir("2026-08-20")
        self.assertIn("Critic mirror due (last: 2026-08-20)", self.rappels("--language", "en", PMZILLA_LAB_TODAY=DEBUT_DE_MOIS))

    def test_la_notification_porte_les_lignes_dues_dans_l_ordre(self):
        self.tout_connu()
        self.vider(self.dossier_synthese())
        self.rapport_flux("2026-08-01")
        code, _, _ = self.lancer_planifie()
        self.assertEqual(code, 0)
        [appel] = self.notifications()
        corps = appel[-1]
        self.assertIn(" ; ".join([SYNTHESE_AUCUNE_FR, FLUX_FR.format(date="2026-08-01")]), corps)
        self.assertLess(corps.index("Doctor du"), corps.index(SYNTHESE_AUCUNE_FR))

    def test_la_notification_ne_porte_aucune_ligne_de_rappel_quand_rien_n_est_du(self):
        self.tout_connu()
        code, _, _ = self.lancer_planifie()
        self.assertEqual(code, 0)
        [appel] = self.notifications()
        self.assertNotIn("à faire", appel[-1])

    def test_json_la_cle_reminders_n_existe_que_si_un_rappel_est_du(self):
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 0)
        self.assertNotIn("reminders", json.loads(sortie))
        self.vider(self.dossier_synthese())
        self.vider(self.dossier_miroir())
        self.rapport_flux("2026-08-01")
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(json.loads(sortie)["reminders"], [{"kind": "digest", "last": None}, {"kind": "flow", "last": "2026-08-01"},
                                                            {"kind": "mirror", "last": None}])
        self.synthese("2026-10-06")
        self.miroir("2026-08-20")
        code, sortie, _ = self.lancer("--json", PMZILLA_LAB_TODAY=DEBUT_DE_MOIS)
        self.assertEqual(json.loads(sortie)["reminders"], [{"kind": "flow", "last": "2026-08-01"}, {"kind": "mirror", "last": "2026-08-20"}])

    def test_aucun_contenu_ni_nom_de_serie_n_est_lu_ni_imprime(self):
        self.vider(self.dossier_synthese())
        self.vider(self.dossier_miroir())
        self.synthese("2026-10-01", contenu=SENTINELLE)
        self.miroir("2026-08-20", contenu=SENTINELLE)
        self.rapport_flux("2026-08-01", serie="SERIE-" + SENTINELLE, contenu=SENTINELLE)
        toute_la_sortie = ""
        for argv in ((), ("--json",), ("--language", "en"), ("--notify",)):
            code, sortie, erreur = self.lancer(*argv, PMZILLA_SUMMARY_NOTIFY="1", PMZILLA_LAB_TODAY=DEBUT_DE_MOIS)
            self.assertEqual(code, 0, argv)
            toute_la_sortie += sortie + erreur
        toute_la_sortie += self.appels.read_text(encoding="utf-8") if self.appels.exists() else ""
        self.assertIn("Synthèse de veille à faire", toute_la_sortie)
        self.assertNotIn(SENTINELLE, toute_la_sortie)

    def test_sans_dossier_de_contenu_aucune_ligne_de_rappel_et_le_code_ne_change_pas(self):
        self.vider(self.dossier_synthese())
        with mock.patch.object(ms, "dossier_contenu", return_value=None):
            code, sortie, _ = self.lancer()
            self.assertEqual(code, 0)
            self.assertFalse([l for l in sortie.splitlines() if "à faire" in l])
            self.assertIn("Bilans : dossier de contenu introuvable", sortie)
            code, sortie, _ = self.lancer("--json")
            self.assertEqual(code, 0)
            self.assertNotIn("reminders", json.loads(sortie))


class SourcesEnErreur(Labo):
    def setUp(self):
        super().setUp()
        self.repere()      # D5 : le compte ne se lit qu'avec le repère du passage du jour

    def test_sans_repere_du_jour_aucune_ligne_ni_cle_meme_avec_un_compte_du_jour(self):
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 2})
        for nom, pose in (("repère absent", lambda: (self.donnees / "veille-du-jour.json").unlink()),
                          ("repère d'un autre jour", lambda: self.repere(date=HIER))):
            with self.subTest(nom):
                pose()
                self.assertFalse([l for l in self.lignes() if "Sources de veille" in l])
                code, sortie, _ = self.lancer("--json")
                self.assertNotIn("source_errors", json.loads(sortie))

    def lignes(self, *argv, **options):
        code, sortie, _ = self.lancer(*argv, **options)
        self.assertEqual(code, 0)
        return sortie.splitlines()

    def test_le_fichier_du_jour_donne_la_ligne_apres_le_doctor(self):
        self.tout_connu()
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 2})
        lignes = self.lignes()
        self.assertEqual(lignes[4], f"Doctor du {HIER} : 2 problème(s)")
        self.assertEqual(lignes[8], "Sources de veille en erreur : 2")       # reduire-gestes-auteur-mesure : les trois parties de mesure sont les lignes 5 à 7
        self.assertEqual(len(lignes), 9)
        self.assertEqual(self.lignes("--language", "en")[8], "Watch sources in error: 2")

    def test_aucune_ligne_ni_cle_hors_du_fichier_du_jour_a_un_ou_plus(self):
        for nom, contenu in (("autre date", {"date": HIER, "count": 2}), ("zéro", {"date": JOUR, "count": 0}),
                             ("négatif", {"date": JOUR, "count": -1}), ("booléen", {"date": JOUR, "count": True}),
                             ("texte", {"date": JOUR, "count": "2"}), ("sans compte", {"date": JOUR})):
            with self.subTest(nom):
                self.json("veille-sources-en-erreur.json", contenu)
                self.assertFalse([l for l in self.lignes() if "erreur" in l and "Sources" in l])
                code, sortie, _ = self.lancer("--json")
                self.assertNotIn("source_errors", json.loads(sortie))

    def test_fichier_absent_ou_illisible_aucune_ligne_ni_cle(self):
        for contenu in (None, "pas du json", "[1, 2]", b"\xff\xfe"):
            with self.subTest(contenu=contenu):
                chemin = self.donnees / "veille-sources-en-erreur.json"
                chemin.unlink(missing_ok=True)
                if isinstance(contenu, bytes):
                    chemin.write_bytes(contenu)
                elif contenu is not None:
                    chemin.write_text(contenu, encoding="utf-8")
                self.assertFalse([l for l in self.lignes() if "Sources de veille" in l])
                code, sortie, erreur = self.lancer("--json")
                self.assertEqual(code, 0)
                self.assertNotIn("source_errors", json.loads(sortie))
                self.assertNotIn("Traceback", erreur)

    def test_json_la_cle_porte_le_compte(self):
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 4})
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(json.loads(sortie)["source_errors"], {"count": 4})

    def test_la_notification_porte_la_ligne(self):
        self.tout_connu()
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 2})
        code, _, _ = self.lancer_planifie()
        self.assertEqual(code, 0)
        [appel] = self.notifications()
        self.assertIn("Sources de veille en erreur : 2", appel[-1])

    def test_un_nom_de_source_dans_le_fichier_n_est_jamais_imprime(self):
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 1, "sources": [SENTINELLE], "error": SENTINELLE})
        code, sortie, erreur = self.lancer("--json")
        self.assertNotIn(SENTINELLE, sortie + erreur)
        self.assertNotIn(SENTINELLE, "\n".join(self.lignes()))


if __name__ == "__main__":
    unittest.main()
