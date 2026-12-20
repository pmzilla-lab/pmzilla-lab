"""Retrait du tableau de bord (R-147), tâche 3.3, design D6 : `composants.py status` imprime l'état enregistré par `check`, hors réseau, sans rien lancer
et sans rien écrire. Les lignes viennent d'une fonction pure (l'état et le jour rendent un dictionnaire) ; l'impression ne fait que les mettre en forme.
Remplace : la section des composants de la page retirée, seul lecteur du fichier d'état. Retrait : avec la veille des composants.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_composants import SansReseau, composants, lancer  # noqa: E402

JOUR = "2026-10-14"
ABSENT = "État des composants absent : lancer uv run tools/composants.py check"
ILLISIBLE = "État des composants illisible"


def composant(nouveautes=(), drapeaux=(), epingle=True, incomplet=None, procedure="Update a Python package of the scripts"):
    return {"kind": "python-package", "used": "1.0.0", "pinned": epingle, "flags": list(drapeaux), "procedure": procedure,
            "incomplete": incomplet, "follows": None, "novelties": list(nouveautes)}


def nouveaute(nature, utilisee, disponible, nom):
    return {"nature": nature, "used": utilisee, "available": disponible, "job": f"Mettre à jour {nom} {utilisee} → {disponible}"}


def etat(**surcharges):
    base = {"version": 1, "first_attempt": "2026-09-01", "last_attempt": JOUR, "last_complete": "2026-10-13", "complete": True,
            "unreachable": 0, "stale_weeks": 3, "stale_alert": None,
            "components": {
                "numpy": composant([nouveaute("update", "2.1.0", "2.1.1", "numpy")], ["requires-reindex"]),
                "pyyaml": composant([nouveaute("major", "6.0.2", "7.0.0", "pyyaml")], ["major-watch-only"]),
                "psycopg": composant(),
                "uv": composant(epingle=False, procedure=""),
            },
            "scripts": {}, "notified": [["numpy", "2.1.1"]], "notified_dates": [["numpy", "2.1.1", "2026-10-12"]]}
    base.update(surcharges)
    return base


class Status(SansReseau):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.chemin = self.tmp / "composants-etat.json"

    def poser(self, contenu):
        if isinstance(contenu, (bytes, bytearray)):
            self.chemin.write_bytes(contenu)
        elif isinstance(contenu, str):
            self.chemin.write_text(contenu, encoding="utf-8")
        else:
            self.chemin.write_text(json.dumps(contenu), encoding="utf-8")

    def status(self, jour=JOUR):
        return lancer(["status"], {"PMZILLA_LAB_DATA": str(self.tmp), "PMZILLA_LAB_TODAY": jour})

    def test_nouveaute_deja_notifiee_et_version_majeure_sont_toutes_les_deux_imprimees(self):
        self.poser(etat())
        code, sortie, erreur = self.status()
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.splitlines(), [
            "Dernière vérification complète : 2026-10-13",
            f"Dernière tentative : {JOUR}",
            "Composants à jour : 2",
            "numpy · 2.1.0 → 2.1.1 · mise à jour · réindexation nécessaire · Mettre à jour numpy 2.1.0 → 2.1.1 (Update a Python package of the scripts)",
            "pyyaml · 6.0.2 → 7.0.0 · version majeure · veille seule : migration nécessaire · Mettre à jour pyyaml 6.0.2 → 7.0.0 "
            "(Update a Python package of the scripts)",
        ])

    def test_un_correctif_de_la_meme_ligne_n_affiche_pas_le_drapeau_veille_seule(self):
        composants_ = {"pyyaml": composant([nouveaute("update", "6.0.2", "6.0.3", "pyyaml")], ["major-watch-only"])}
        self.poser(etat(components=composants_))
        _, sortie, _ = self.status()
        ligne = [l for l in sortie.splitlines() if l.startswith("pyyaml")][0]
        self.assertNotIn("veille seule", ligne)

    def test_composant_non_epingle_porte_le_drapeau_et_aucune_procedure(self):
        composants_ = {"uv": composant([nouveaute("update", "0.12.0", "0.13.0", "uv")], epingle=False, procedure="")}
        self.poser(etat(components=composants_))
        _, sortie, _ = self.status()
        self.assertIn("uv · 0.12.0 → 0.13.0 · mise à jour · non épinglé · Mettre à jour uv 0.12.0 → 0.13.0", sortie.splitlines())

    def test_aucune_nouveaute(self):
        self.poser(etat(components={"numpy": composant(), "pyyaml": composant()}))
        code, sortie, _ = self.status()
        self.assertEqual(code, 0)
        self.assertEqual(sortie.splitlines()[-2:], ["Composants à jour : 2", "Aucune nouveauté"])

    def test_verification_complete_perimee_et_incomplete(self):
        self.poser(etat(last_complete="2026-09-01", complete=False, unreachable=2))
        _, sortie, _ = self.status()
        lignes = sortie.splitlines()
        self.assertEqual(lignes[0], "Dernière vérification complète : 2026-09-01 (périmée)")
        self.assertIn("Vérification incomplète : 2 source(s) injoignable(s)", lignes)

    def test_la_limite_est_celle_de_l_etat_en_semaines(self):
        self.poser(etat(last_complete="2026-09-23", stale_weeks=3))       # 21 jours : pas encore périmée
        self.assertEqual(self.status()[1].splitlines()[0], "Dernière vérification complète : 2026-09-23")
        self.poser(etat(last_complete="2026-09-22", stale_weeks=3))       # 22 jours : périmée
        self.assertEqual(self.status()[1].splitlines()[0], "Dernière vérification complète : 2026-09-22 (périmée)")

    def test_jamais_de_verification_complete(self):
        self.poser(etat(last_complete=None, last_attempt=None))
        _, sortie, _ = self.status()
        lignes = sortie.splitlines()
        self.assertEqual(lignes[0], "Dernière vérification complète : jamais (périmée)")
        self.assertFalse([l for l in lignes if l.startswith("Dernière tentative")])

    def test_un_composant_incomplet_n_est_pas_compte_a_jour(self):
        self.poser(etat(components={"numpy": composant(), "pyyaml": composant(incomplet="Unreachable")}))
        self.assertIn("Composants à jour : 1", self.status()[1].splitlines())

    def test_etat_absent_code_2_et_phrase_sur_la_sortie_d_erreur(self):
        code, sortie, erreur = self.status()
        self.assertEqual(code, 2)
        self.assertEqual(sortie, "")
        self.assertEqual(erreur.strip(), ABSENT)
        self.assertFalse(self.chemin.exists())

    def test_etat_illisible_ou_d_une_autre_version_code_2(self):
        for nom, contenu in (("json cassé", "{pas du json"), ("octets", b"\xff\xfe\x00"), ("liste", "[1, 2]"),
                             ("version 2", etat(version=2)), ("sans version", {"components": {}})):
            with self.subTest(nom):
                self.poser(contenu)
                code, sortie, erreur = self.status()
                self.assertEqual(code, 2)
                self.assertEqual(sortie, "")
                self.assertEqual(erreur.strip(), ILLISIBLE)

    def test_dossier_a_la_place_du_fichier_est_illisible(self):
        self.chemin.mkdir()
        code, _, erreur = self.status()
        self.assertEqual((code, erreur.strip()), (2, ILLISIBLE))

    def test_hors_reseau_sans_commande_et_sans_ecriture(self):
        self.poser(etat())
        avant = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.tmp.iterdir()}
        with mock.patch.object(socket.socket, "connect", side_effect=AssertionError("connexion")), \
                mock.patch.object(socket, "create_connection", side_effect=AssertionError("connexion")), \
                mock.patch.object(subprocess, "run", side_effect=AssertionError("commande")), \
                mock.patch.object(subprocess, "Popen", side_effect=AssertionError("commande")), \
                mock.patch.object(os, "system", side_effect=AssertionError("commande")):
            code, sortie, erreur = self.status()
        self.assertEqual(code, 0, erreur)
        apres = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.tmp.iterdir()}
        self.assertEqual(apres, avant)
        self.assertNotIn("http", sortie)

    def test_aucune_ecriture_meme_sans_etat(self):
        self.status()
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_la_fonction_pure_rend_un_dictionnaire(self):
        import datetime as dt
        resume = composants.resume_etat(etat(), dt.date.fromisoformat(JOUR))
        self.assertEqual(resume["last_complete"], "2026-10-13")
        self.assertIs(resume["stale"], False)
        self.assertEqual(resume["last_attempt"], JOUR)
        self.assertIs(resume["incomplete"], False)
        self.assertEqual(resume["up_to_date"], 2)
        self.assertEqual([n["name"] for n in resume["novelties"]], ["numpy", "pyyaml"])
        self.assertEqual(resume["novelties"][0]["nature"], "mise à jour")

    def test_le_docstring_donne_la_commande_et_ne_nomme_plus_la_page(self):
        doc = composants.__doc__
        self.assertIn("composants.py status", doc)
        self.assertNotIn("tableau de bord", doc.lower())
        self.assertIn("Remplace", doc)
        self.assertIn("Retrait", doc)

    def test_la_sortie_d_aide_donne_la_sous_commande(self):
        self.assertIn("status", composants.analyseur().format_help())


if __name__ == "__main__":
    unittest.main()
