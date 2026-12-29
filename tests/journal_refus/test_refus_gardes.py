"""Lecteur des refus des gardes (change delivery-refusal-logs, design D5 et D9) : tools/refus_gardes.py compte les lignes du journal par garde,
décision et cause sur une plage en heure de Paris, nomme les lignes illisibles par fichier et numéro (jamais leur contenu) et n'écrit rien.

    bash tests/run_all.sh journal_refus

Tout se passe sur un dossier de données jetable (--dossier ou compter_refus) : aucun test ne lit ni n'écrit dans le vrai dossier de données.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "refus_gardes.py"
sys.path.insert(0, str(RACINE / "tools"))
import refus_gardes  # noqa: E402


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


class Base(unittest.TestCase):
    def setUp(self):
        self.donnees = Path(os.path.realpath(tempfile.mkdtemp(prefix="refus-gardes-")))
        self.addCleanup(shutil.rmtree, self.donnees, ignore_errors=True)

    def ecrire(self, mois, lignes, brut=None):
        dossier = self.donnees / "journaux-gardes"
        dossier.mkdir(exist_ok=True)
        fichier = dossier / f"refus-gardes-{mois}.tsv"
        if brut is not None:
            fichier.write_bytes(brut)
        else:
            fichier.write_text("".join(ligne + "\n" for ligne in lignes), encoding="utf-8")
        return fichier

    def lancer(self, *args):
        """main en processus : (code, sortie standard, sortie d'erreur)."""
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            try:
                code = refus_gardes.main(["--dossier", str(self.donnees), *args])
            except SystemExit as sortie_argparse:
                code = sortie_argparse.code
        return code, sortie.getvalue(), erreur.getvalue()


NUIT = [
    "2026-11-26T22:30:00Z\tsession\trefus\tA6-saute",
    "2026-11-26T23:10:00Z\tsession\trefus\tA6-saute",
    "2026-11-27T01:00:00Z\tsession\trefus\tA6-saute",
    "2026-11-27T02:00:00Z\ttubes\tsignalement\tpython",
]


class Comptes(Base):
    def test_comptes_par_garde_decision_et_cause(self):
        self.ecrire("2026-11", NUIT + ["2026-11-27T03:00:00Z\tnpm\trefus\tnpx", "2026-11-27T03:01:00Z\tnpm\trefus\tnpx",
                                      "2026-11-27T03:02:00Z\tnpm\trefus\tnode-eval"])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual(r["format"], 1)
        self.assertEqual(r["total"], 7)
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(r["comptes"], [
            {"garde": "npm", "decision": "refus", "cause": "npx", "n": 2},
            {"garde": "npm", "decision": "refus", "cause": "node-eval", "n": 1},
            {"garde": "session", "decision": "refus", "cause": "A6-saute", "n": 3},
            {"garde": "tubes", "decision": "signalement", "cause": "python", "n": 1},
        ])

    def test_plusieurs_fichiers_de_mois(self):
        self.ecrire("2026-10", ["2026-10-31T10:00:00Z\tsession\trefus\tA1"])
        self.ecrire("2026-11", ["2026-11-01T10:00:00Z\tsession\trefus\tA1"])
        self.assertEqual(refus_gardes.compter_refus(self.donnees, None)["comptes"],
                         [{"garde": "session", "decision": "refus", "cause": "A1", "n": 2}])

    def test_les_lignes_de_commentaire_sont_ignorees(self):
        self.ecrire("2026-11", ["# note", "2026-11-27T01:00:00Z\tsession\trefus\tA1"])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual((r["total"], r["illisibles"]), (1, []))

    def test_les_autres_fichiers_du_dossier_sont_ignores(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tA1"])
        (self.donnees / "journaux-gardes" / "notes.tsv").write_text("n'importe quoi\n", encoding="utf-8")
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual((r["total"], r["illisibles"]), (1, []))


class Plage(Base):
    def test_depuis_inclus_jusqu_a_exclu_en_heure_de_paris(self):
        self.ecrire("2026-11", NUIT)
        # 27/11 00:00 Paris = 26/11 23:00 UTC (hiver) ; 27/11 03:00 Paris = 27/11 02:00 UTC
        plage = (utc(2026, 11, 26, 23, 0, 0), utc(2026, 11, 27, 2, 0, 0))
        r = refus_gardes.compter_refus(self.donnees, plage)
        self.assertEqual(r["total"], 2)   # 23:10 et 01:00 UTC ; 22:30 avant, 02:00 pile exclu
        self.assertEqual(r["comptes"], [{"garde": "session", "decision": "refus", "cause": "A6-saute", "n": 2}])
        self.assertEqual(r["plage"], ["2026-11-27 00:00", "2026-11-27 03:00"])

    def test_la_ligne_pile_au_debut_est_comptee(self):
        self.ecrire("2026-11", ["2026-11-26T23:00:00Z\tsession\trefus\tA1"])
        self.assertEqual(refus_gardes.compter_refus(self.donnees, (utc(2026, 11, 26, 23, 0, 0), None))["total"], 1)

    def test_la_ligne_pile_a_la_fin_n_est_pas_comptee(self):
        self.ecrire("2026-11", ["2026-11-26T23:00:00Z\tsession\trefus\tA1"])
        self.assertEqual(refus_gardes.compter_refus(self.donnees, (None, utc(2026, 11, 26, 23, 0, 0)))["total"], 0)

    def test_sans_bornes_la_plage_est_vide_de_bornes(self):
        self.ecrire("2026-11", NUIT)
        self.assertEqual(refus_gardes.compter_refus(self.donnees, None)["plage"], [None, None])

    def test_l_option_depuis_est_lue_en_heure_de_paris(self):
        self.ecrire("2026-11", NUIT)
        code, sortie, _ = self.lancer("--json", "--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 03:00")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(sortie)["total"], 2)

    def test_changement_d_heure_d_ete(self):
        self.ecrire("2026-07", ["2026-07-01T21:59:00Z\tsession\trefus\tA1", "2026-07-01T22:00:00Z\tsession\trefus\tA1"])
        code, sortie, _ = self.lancer("--json", "--depuis", "2026-07-02 00:00")   # 00:00 Paris été = 22:00 UTC
        self.assertEqual((code, json.loads(sortie)["total"]), (0, 1))


class LignesIllisibles(Base):
    MAUVAISES = [
        "2026-11-27T01:00:00Z\tsession\trefus",                       # trois champs
        "2026-11-27T01:00:00Z\tsession\trefus\tA1\tcmd\textra",       # six champs (le format 2 en a cinq : D10)
        "hier\tsession\trefus\tA1",                                   # heure
        "2026-11-27 01:00:00\tsession\trefus\tA1",                    # heure sans T ni Z
        "2026-13-27T01:00:00Z\tsession\trefus\tA1",                   # mois 13
        "2026-11-27T01:00:00Z\tautre\trefus\tA1",                     # garde hors liste
        "2026-11-27T01:00:00Z\tsession\tblocage\tA1",                 # décision hors liste
        "2026-11-27T01:00:00Z\tsession\trefus\tA 1",                  # cause hors motif
        "2026-11-27T01:00:00Z\tsession\trefus\t" + "a" * 41,          # cause trop longue
        "",                                                           # ligne vide
    ]

    def test_chaque_ligne_cassee_est_nommee_et_non_comptee(self):
        self.ecrire("2026-11", ["2026-11-27T00:00:00Z\tsession\trefus\tA1", *self.MAUVAISES])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["illisibles"], [{"fichier": "refus-gardes-2026-11.tsv", "ligne": n} for n in range(2, 2 + len(self.MAUVAISES))])

    def test_une_ligne_a_cinq_champs_format_2_est_comptee(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tA1\tgit push ~"])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual((r["total"], r["illisibles"]), (1, []))

    def test_le_contenu_d_une_ligne_cassee_n_est_jamais_imprime(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tSECRET-CONTENU mot", "A\tB\tC"])
        code, sortie, erreur = self.lancer()
        self.assertEqual(code, 1)
        for flux in (sortie, erreur):
            self.assertNotIn("SECRET-CONTENU", flux)
        self.assertIn("ligne illisible : refus-gardes-2026-11.tsv ligne 1", sortie)
        self.assertIn("ligne illisible : refus-gardes-2026-11.tsv ligne 2", sortie)
        code, sortie, _ = self.lancer("--json")
        self.assertNotIn("SECRET-CONTENU", sortie)

    def test_un_fichier_illisible_est_nomme_et_le_code_est_1(self):
        self.ecrire("2026-11", [], brut=b"\xff\xfe\x80\n")
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual(r["total"], 0)
        self.assertEqual([i["fichier"] for i in r["illisibles"]], ["refus-gardes-2026-11.tsv"])
        self.assertEqual(self.lancer()[0], 1)

    def test_les_autres_lignes_sont_comptees_malgre_une_ligne_cassee(self):
        self.ecrire("2026-11", ["trois\tchamps\tseulement", "2026-11-27T01:00:00Z\tsession\trefus\tA1"])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 1)
        self.assertIn("session | refus | A1 | 1", sortie)


class Sorties(Base):
    def test_texte_en_francais(self):
        self.ecrire("2026-11", NUIT)
        code, sortie, erreur = self.lancer("--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 03:00")
        self.assertEqual((code, erreur), (0, ""))
        lignes = sortie.splitlines()
        self.assertEqual(lignes[0], "Refus et signalements des gardes du 2026-11-27 00:00 au 2026-11-27 03:00")
        self.assertIn("session | refus | A6-saute | 2", lignes)
        self.assertEqual(lignes[-1], "total : 2")

    def test_deux_lignes_de_comptes_et_le_total(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tA6-saute"] * 3 + ["2026-11-27T01:00:00Z\ttubes\tsignalement\tpython"])
        code, sortie, _ = self.lancer("--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 12:00")
        self.assertEqual(code, 0)
        lignes = sortie.splitlines()
        self.assertEqual(lignes[1:], ["session | refus | A6-saute | 3", "tubes | signalement | python | 1", "total : 4"])

    def test_texte_en_anglais(self):
        self.ecrire("2026-11", NUIT)
        code, sortie, _ = self.lancer("--language", "en", "--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 03:00")
        self.assertEqual(code, 0)
        lignes = sortie.splitlines()
        self.assertEqual(lignes[0], "Guard refusals and flags from 2026-11-27 00:00 to 2026-11-27 03:00")
        self.assertEqual(lignes[-1], "total: 2")

    def test_le_json_est_le_dictionnaire_du_service(self):
        self.ecrire("2026-11", NUIT)
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 0)
        donnees = json.loads(sortie)
        self.assertEqual(donnees, json.loads(json.dumps(refus_gardes.compter_refus(self.donnees, None))))
        self.assertEqual(set(donnees), {"format", "plage", "comptes", "total", "illisibles"})
        self.assertEqual(set(donnees["comptes"][0]), {"garde", "decision", "cause", "n"})

    def test_dossier_absent_est_aucune_donnee_code_0(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("aucune donnée : journal des refus absent ou vide sur la plage", sortie)
        self.assertEqual(self.lancer("--language", "en")[1].count("no data: refusal log absent or empty over the range"), 1)

    def test_plage_sans_ligne_est_aucune_donnee_code_0(self):
        self.ecrire("2026-11", NUIT)
        code, sortie, _ = self.lancer("--depuis", "2027-01-01 00:00")
        self.assertEqual(code, 0)
        self.assertIn("aucune donnée", sortie)
        self.assertNotIn("total", sortie)

    def test_dossier_vide_en_json_a_un_total_nul(self):
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(sortie)["total"], 0)


class CodesDeSortie(Base):
    def test_code_2_date_invalide(self):
        for mauvaise in ("hier", "2026-11-27", "2026-13-01 00:00", "2026-11-27T00:00"):
            with self.subTest(mauvaise=mauvaise):
                self.assertEqual(self.lancer("--depuis", mauvaise)[0], 2)
                self.assertEqual(self.lancer("--jusqu-a", mauvaise)[0], 2)

    def test_code_2_plage_vide(self):
        self.assertEqual(self.lancer("--depuis", "2026-11-27 03:00", "--jusqu-a", "2026-11-27 03:00")[0], 2)
        self.assertEqual(self.lancer("--depuis", "2026-11-27 04:00", "--jusqu-a", "2026-11-27 03:00")[0], 2)

    def test_code_2_option_inconnue_ou_langue_inconnue(self):
        self.assertEqual(self.lancer("--inconnue")[0], 2)
        self.assertEqual(self.lancer("--language", "de")[0], 2)

    def test_jamais_le_code_4_ni_un_autre(self):
        for args in ([], ["--json"], ["--depuis", "2026-11-27 00:00"]):
            self.assertIn(self.lancer(*args)[0], (0, 1, 2))


class SansEcriture(Base):
    def test_le_lecteur_n_ecrit_rien(self):
        self.ecrire("2026-11", NUIT)
        avant = sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in (self.donnees / "journaux-gardes").iterdir())
        self.lancer()
        self.lancer("--json")
        apres = sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in (self.donnees / "journaux-gardes").iterdir())
        self.assertEqual(avant, apres)
        self.assertEqual(sorted(p.name for p in self.donnees.iterdir()), ["journaux-gardes"])

    def test_la_source_n_ecrit_ni_ne_lance_rien(self):
        source = OUTIL.read_text(encoding="utf-8")
        for interdit in ("subprocess", "os.system", "write_text", "write_bytes", "socket", "urllib", "requests", "unlink", "remove(", "mkdir"):
            with self.subTest(interdit=interdit):
                self.assertNotIn(interdit, source)
        self.assertNotIn("open(", source.replace('"""', ""))   # aucune ouverture en écriture ; la lecture passe par read_bytes

    def test_lancement_en_processus_isole(self):
        self.ecrire("2026-11", NUIT)
        r = subprocess.run([sys.executable, "-I", str(OUTIL), "--dossier", str(self.donnees), "--json"], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(json.loads(r.stdout)["total"], 4)
        r = subprocess.run([sys.executable, "-I", str(OUTIL), "--help"], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
