"""Lecteur d'en-tête des revues (change delivery-refusal-logs, design D6 et D7) : tools/revues_entetes.py parcourt récursivement le dossier des brouillons,
lit la première ligne de chaque fichier Markdown, compte les en-têtes valides par forme et modèle, compte les fichiers de revue sans en-tête, nomme les
en-têtes mal formés par chemin relatif et champ, et n'écrit rien.

    bash tests/run_all.sh revues_entetes

Tout se passe sur un dossier jetable (--dossier ou compter_revues) : aucun test ne lit ni n'écrit dans le vrai dossier des brouillons.
Le module est importé à l'intérieur de chaque test (importlib) : tant que tools/revues_entetes.py n'existe pas, chaque test échoue seul, sans arrêter les autres.
"""
import contextlib
import importlib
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
OUTIL = RACINE / "tools" / "revues_entetes.py"
sys.path.insert(0, str(RACINE / "tools"))

FORMES = ("complete", "ordinaire", "sommet", "spec", "contre-relecture", "tests", "second-regard", "ombre-masquage", "ux")
MODELES = ("opus", "sonnet", "haiku")


def outil():
    return importlib.import_module("revues_entetes")


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def entete(forme="complete", modele="opus", sommet="1a2b3c4d5e6f", verdict="a-corriger", bloquants="2"):
    return f"revue : forme={forme} ; modele={modele} ; sommet={sommet} ; verdict={verdict} ; bloquants={bloquants}"


class Base(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(os.path.realpath(tempfile.mkdtemp(prefix="revues-entetes-")))
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)

    def fichier(self, relatif, premiere, suite="", mtime=None):
        chemin = self.dossier / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(premiere + "\n" + suite, encoding="utf-8")
        if mtime is not None:
            os.utime(chemin, (mtime.timestamp(), mtime.timestamp()))
        return chemin

    def compter(self, plage=None, dossier=None):
        return outil().compter_revues(dossier or self.dossier, plage)

    def lancer(self, *args, dossier=None):
        """main en processus : (code, sortie standard, sortie d'erreur)."""
        sortie, erreur = io.StringIO(), io.StringIO()
        cible = self.dossier if dossier is None else dossier
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            try:
                code = outil().main(["--dossier", str(cible), *args])
            except SystemExit as sortie_argparse:
                code = sortie_argparse.code
        return code, sortie.getvalue(), erreur.getvalue()

    def assertMalForme(self, premiere, champ=None, nom="revue-x.md"):
        self.fichier(nom, premiere)
        r = self.compter()
        self.assertEqual(r["comptes"], [], f"un en-tête mal formé est compté : {premiere!r}")
        self.assertEqual(len(r["illisibles"]), 1, f"en-tête mal formé non nommé : {premiere!r}")
        self.assertEqual(r["illisibles"][0]["chemin"], nom)
        if champ is not None:
            self.assertEqual(r["illisibles"][0]["champ"], champ, f"mauvais champ pour {premiere!r}")
        self.assertEqual(self.lancer()[0], 1)


class EnteteValide(Base):
    """« The first line of every review file [...] exactly: revue : forme=<forme> ; modele=<modele> ; sommet=<sommet> ; verdict=<verdict> ; bloquants=<n> » (D6)."""

    def test_exemple_de_la_spec(self):
        """Scenario « Valid header » : forme=complete ; modele=opus ; sommet=1a2b3c4d5e6f ; verdict=a-corriger ; bloquants=2."""
        self.fichier("a/revue-x.md", "revue : forme=complete ; modele=opus ; sommet=1a2b3c4d5e6f ; verdict=a-corriger ; bloquants=2")
        r = self.compter()
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(r["comptes"], [{"forme": "complete", "modele": "opus", "revues": 1, "passe": 0, "a_corriger": 1, "bloquants": 2}])

    def test_chaque_forme_de_la_liste_fermee(self):
        """D6 : forme parmi complete, ordinaire, sommet, spec, contre-relecture, tests, second-regard, ombre-masquage, ux."""
        for forme in FORMES:
            with self.subTest(forme=forme):
                self.setUp()
                self.fichier("a/revue-x.md", entete(forme=forme))
                r = self.compter()
                self.assertEqual(r["illisibles"], [])
                self.assertEqual([(c["forme"], c["revues"]) for c in r["comptes"]], [(forme, 1)])

    def test_chaque_modele_de_la_liste_fermee(self):
        """D6 : modele parmi opus, sonnet, haiku."""
        for modele in MODELES:
            with self.subTest(modele=modele):
                self.setUp()
                self.fichier("a/revue-x.md", entete(modele=modele))
                r = self.compter()
                self.assertEqual(r["illisibles"], [])
                self.assertEqual([(c["modele"], c["revues"]) for c in r["comptes"]], [(modele, 1)])

    def test_chaque_verdict_avec_son_compte(self):
        """D6 : verdict passe ou a-corriger ; « passe requires 0, a-corriger requires at least 1 »."""
        self.fichier("a/revue-p.md", entete(verdict="passe", bloquants="0"))
        self.fichier("a/revue-c.md", entete(verdict="a-corriger", bloquants="1"))
        self.fichier("a/revue-d.md", entete(verdict="a-corriger", bloquants="12"))
        r = self.compter()
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(r["comptes"], [{"forme": "complete", "modele": "opus", "revues": 3, "passe": 1, "a_corriger": 2, "bloquants": 13}])

    def test_sommet_aucun(self):
        """D6 : sommet « 7 to 40 lowercase hexadecimal characters, or aucun »."""
        self.fichier("a/revue-x.md", entete(forme="second-regard", sommet="aucun", verdict="passe", bloquants="0"))
        self.assertEqual(self.compter()["illisibles"], [])
        self.assertEqual(len(self.compter()["comptes"]), 1)

    def test_sommet_de_7_et_de_40_caracteres(self):
        """D6 : bornes 7 et 40 caractères hexadécimaux minuscules."""
        self.fichier("a/revue-7.md", entete(sommet="abcdef0"))
        self.fichier("a/revue-40.md", entete(sommet="0123456789abcdef0123456789abcdef01234567"))
        r = self.compter()
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(r["comptes"][0]["revues"], 2)

    def test_seule_la_premiere_ligne_est_lue_pour_un_en_tete_valide(self):
        """« It SHALL NOT read beyond a first line » : un en-tête valide suivi de lignes quelconques, octets invalides compris, reste valide."""
        chemin = self.dossier / "a" / "revue-x.md"
        chemin.parent.mkdir()
        chemin.write_bytes((entete() + "\n").encode("utf-8") + b"\xff\xfe\x00 revue : forme=inconnue\n")
        r = self.compter()
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(r["comptes"][0]["revues"], 1)
        self.assertEqual(self.lancer()[0], 0)


class EnteteMalForme(Base):
    """« malformed: a field out of order, an unknown value, a top that is neither aucun nor 7 to 40 lowercase hexadecimal characters, or a verdict that contradicts its count » (spec)."""

    def test_forme_inconnue(self):
        """Scenario « Unknown form » : forme=revue-rapide => malformé sur le champ forme."""
        self.assertMalForme(entete(forme="revue-rapide"), "forme")

    def test_forme_en_majuscules_ou_accentuee(self):
        """D6 : « lowercase ASCII values »."""
        self.assertMalForme(entete(forme="Complete"), "forme")

    def test_forme_vide(self):
        """D6 : valeur hors liste fermée."""
        self.assertMalForme(entete(forme=""), "forme")

    def test_modele_inconnu(self):
        """D6 : modele parmi opus, sonnet, haiku."""
        self.assertMalForme(entete(modele="gpt"), "modele")

    def test_modele_en_majuscules(self):
        """D6 : « lowercase ASCII values »."""
        self.assertMalForme(entete(modele="Opus"), "modele")

    def test_sommet_trop_court(self):
        """D6 : 6 caractères hexadécimaux, sous le minimum de 7."""
        self.assertMalForme(entete(sommet="abcdef"), "sommet")

    def test_sommet_trop_long(self):
        """D6 : 41 caractères hexadécimaux, au-dessus du maximum de 40."""
        self.assertMalForme(entete(sommet="a" * 41), "sommet")

    def test_sommet_en_majuscules(self):
        """D6 : « lowercase hexadecimal characters »."""
        self.assertMalForme(entete(sommet="ABCDEF0123"), "sommet")

    def test_sommet_non_hexadecimal(self):
        """D6 : caractères hors 0-9a-f."""
        self.assertMalForme(entete(sommet="abcdefg"), "sommet")

    def test_sommet_vide(self):
        """D6 : ni aucun ni 7 à 40 caractères."""
        self.assertMalForme(entete(sommet=""), "sommet")

    def test_verdict_inconnu(self):
        """D6 : verdict passe ou a-corriger."""
        self.assertMalForme(entete(verdict="ok", bloquants="0"), "verdict")

    def test_passe_avec_des_bloquants(self):
        """Scenario « Verdict against its count » : verdict=passe ; bloquants=1 => malformé sur le champ verdict."""
        self.assertMalForme(entete(verdict="passe", bloquants="1"), "verdict")

    def test_a_corriger_sans_bloquant(self):
        """D6 : « a-corriger requires at least 1 »."""
        self.assertMalForme(entete(verdict="a-corriger", bloquants="0"), "verdict")

    def test_bloquants_non_entier(self):
        """D6 : bloquants « a whole number » : mot, négatif, décimal, vide."""
        for valeur in ("deux", "-1", "1.5", "", "1e1"):
            with self.subTest(bloquants=valeur):
                self.setUp()
                self.assertMalForme(entete(verdict="a-corriger", bloquants=valeur), "bloquants")

    def test_champs_dans_le_desordre(self):
        """« fields in this order » : modele avant forme => malformé (le champ fautif n'est pas fixé par la spec)."""
        self.assertMalForme("revue : modele=opus ; forme=complete ; sommet=1a2b3c4d5e6f ; verdict=a-corriger ; bloquants=2")

    def test_verdict_et_bloquants_permutes(self):
        """« fields in this order » : bloquants avant verdict."""
        self.assertMalForme("revue : forme=complete ; modele=opus ; sommet=1a2b3c4d5e6f ; bloquants=2 ; verdict=a-corriger")

    def test_separateur_sans_espaces(self):
        """« separated by ' ; ' » : le point-virgule seul ne suffit pas."""
        self.assertMalForme("revue : forme=complete;modele=opus;sommet=1a2b3c4d5e6f;verdict=a-corriger;bloquants=2")

    def test_separateur_virgule(self):
        """« separated by ' ; ' » : une virgule ne convient pas."""
        self.assertMalForme("revue : forme=complete , modele=opus , sommet=1a2b3c4d5e6f , verdict=a-corriger , bloquants=2")

    def test_champ_manquant(self):
        """« exactly » : quatre champs sur cinq."""
        self.assertMalForme("revue : forme=complete ; modele=opus ; sommet=1a2b3c4d5e6f ; verdict=a-corriger")

    def test_champ_supplementaire(self):
        """« exactly » : un sixième champ."""
        self.assertMalForme(entete() + " ; auteur=x")

    def test_champ_sans_signe_egal(self):
        """« exactly » : forme complete sans le signe égal."""
        self.assertMalForme("revue : forme complete ; modele=opus ; sommet=1a2b3c4d5e6f ; verdict=a-corriger ; bloquants=2")

    def test_prefixe_seul(self):
        """Un fichier dont la première ligne commence par « revue : » est une revue : sans champ, elle est mal formée."""
        self.assertMalForme("revue :")

    def test_un_en_tete_mal_forme_n_est_pas_compte_dans_sans_en_tete(self):
        """« A file whose first line starts with revue : is a review: counted when valid; named as malformed otherwise » : jamais sans en-tête."""
        self.fichier("a/revue-x.md", entete(forme="revue-rapide"))
        self.assertEqual(self.compter()["sans_entete"], 0)

    def test_le_premier_champ_fautif_est_nomme(self):
        """« named as malformed otherwise, with the first field at fault » : forme et modele fautifs => forme."""
        self.fichier("a/revue-x.md", entete(forme="zzz", modele="zzz"))
        self.assertEqual(self.compter()["illisibles"], [{"chemin": "a/revue-x.md", "champ": "forme"}])

    def test_deux_fichiers_mal_formes_sont_nommes_chacun(self):
        """« names each malformed header by relative path and field »."""
        self.fichier("a/revue-1.md", entete(forme="zzz"))
        self.fichier("b/c/revue-2.md", entete(modele="zzz"))
        r = self.compter()
        self.assertEqual(sorted((i["chemin"], i["champ"]) for i in r["illisibles"]), [("a/revue-1.md", "forme"), ("b/c/revue-2.md", "modele")])


class Parcours(Base):
    def test_revues_dans_des_sous_dossiers_seulement(self):
        """Scenario « Reviews in subfolders » : fichiers à en-tête valide seulement dans des sous-dossiers imbriqués => tous comptés."""
        self.fichier("a/revue-1.md", entete())
        self.fichier("a/b/revue-2.md", entete())
        self.fichier("c/d/e/f/revue-3.md", entete(forme="spec", modele="sonnet", verdict="passe", bloquants="0"))
        r = self.compter()
        self.assertEqual(r["illisibles"], [])
        self.assertEqual(sorted((c["forme"], c["modele"], c["revues"]) for c in r["comptes"]), [("complete", "opus", 2), ("spec", "sonnet", 1)])

    def test_un_en_tete_valide_dans_n_importe_quel_nom_markdown_est_une_revue(self):
        """« A file whose first line starts with revue : is a review » : même nom hors des trois motifs, du moment que c'est un fichier Markdown."""
        self.fichier("a/notes.md", entete())
        self.assertEqual(self.compter()["comptes"][0]["revues"], 1)

    def test_comptes_par_forme_et_modele_bloquants_additionnes(self):
        """« counts valid headers by form and model »; D7 : revues, passe, a_corriger, bloquants par couple."""
        self.fichier("a/revue-1.md", entete(forme="complete", modele="opus", verdict="a-corriger", bloquants="3"))
        self.fichier("a/revue-2.md", entete(forme="complete", modele="opus", verdict="a-corriger", bloquants="4"))
        self.fichier("b/revue-3.md", entete(forme="complete", modele="opus", verdict="passe", bloquants="0"))
        self.fichier("b/revue-4.md", entete(forme="complete", modele="sonnet", verdict="passe", bloquants="0"))
        self.fichier("b/revue-5.md", entete(forme="ux", modele="opus", verdict="a-corriger", bloquants="1"))
        r = self.compter()
        attendu = [
            {"forme": "complete", "modele": "opus", "revues": 3, "passe": 1, "a_corriger": 2, "bloquants": 7},
            {"forme": "complete", "modele": "sonnet", "revues": 1, "passe": 1, "a_corriger": 0, "bloquants": 0},
            {"forme": "ux", "modele": "opus", "revues": 1, "passe": 0, "a_corriger": 1, "bloquants": 1},
        ]
        self.assertEqual(sorted(r["comptes"], key=lambda c: (c["forme"], c["modele"])), attendu)

    def test_forme_du_dictionnaire(self):
        """D7 : {"format": 1, "comptes": [...], "sans_entete": n, "illisibles": [...]}."""
        self.fichier("a/revue-1.md", entete())
        r = self.compter()
        self.assertEqual(set(r), {"format", "comptes", "sans_entete", "illisibles"})
        self.assertEqual(r["format"], 1)

    def test_dossier_vide(self):
        """Dossier présent sans fichier : rien à compter, code 0 (« 0 counted »)."""
        r = self.compter()
        self.assertEqual((r["comptes"], r["sans_entete"], r["illisibles"]), ([], 0, []))
        self.assertEqual(self.lancer()[0], 0)

    def test_les_liens_vers_un_dossier_ne_sont_pas_suivis(self):
        """D7 : « links not followed » : un lien symbolique vers un dossier de revues extérieur n'ajoute rien."""
        dehors = Path(os.path.realpath(tempfile.mkdtemp(prefix="revues-dehors-")))
        self.addCleanup(shutil.rmtree, dehors, ignore_errors=True)
        (dehors / "revue-d.md").write_text(entete() + "\n", encoding="utf-8")
        self.fichier("a/revue-1.md", entete())
        os.symlink(dehors, self.dossier / "lien")
        r = self.compter()
        self.assertEqual(r["comptes"][0]["revues"], 1)
        self.assertEqual(r["sans_entete"], 0)

    def test_un_lien_vers_le_dossier_parent_ne_boucle_pas(self):
        """D7 : « links not followed » : un lien vers un ancêtre ne fait pas tourner le parcours (limite de temps de 30 s)."""
        self.fichier("a/revue-1.md", entete())
        os.symlink(self.dossier, self.dossier / "a" / "boucle")
        termine = subprocess.run([sys.executable, "-I", str(OUTIL), "--dossier", str(self.dossier), "--json"], capture_output=True, text=True, timeout=30)
        self.assertEqual(termine.returncode, 0, termine.stderr)
        self.assertEqual(json.loads(termine.stdout)["comptes"][0]["revues"], 1)

    def test_n_ecrit_rien(self):
        """« It SHALL NOT [...] write a file » : le dossier est identique (noms, contenus, dates) avant et après un passage, texte et JSON."""
        self.fichier("a/revue-1.md", entete(), "ligne\n", mtime=utc(2026, 11, 20, 10, 0, 0))
        self.fichier("a/revue-2.md", "# titre", "suite\n", mtime=utc(2026, 11, 21, 10, 0, 0))
        self.fichier("b/revue-3.md", entete(forme="zzz"), mtime=utc(2026, 11, 22, 10, 0, 0))

        def instantane():
            return sorted((str(p.relative_to(self.dossier)), p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None) for p in self.dossier.rglob("*"))

        avant = instantane()
        self.lancer()
        self.lancer("--json")
        self.assertEqual(instantane(), avant)


class SansEntete(Base):
    def test_exemple_de_la_spec(self):
        """Scenario « File without a header » : revue-x.md commence par un titre => compté sans en-tête, autres lignes non lues, code 0."""
        self.fichier("a/revue-x.md", "# Revue de la tranche", entete() + "\n")
        r = self.compter()
        self.assertEqual(r["sans_entete"], 1)
        self.assertEqual(r["comptes"], [], "les lignes suivantes ont été lues : un en-tête valide en deuxième ligne a été compté")
        self.assertEqual(r["illisibles"], [])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("revues sans en-tête : 1", sortie)

    def test_les_trois_motifs_de_nom(self):
        """D7 : fichiers « revue-*.md, contre-revue-*.md or relecture-*.md » sans cette première ligne => sans en-tête."""
        self.fichier("a/revue-1.md", "# t")
        self.fichier("a/contre-revue-2.md", "# t")
        self.fichier("b/relecture-3.md", "# t")
        self.assertEqual(self.compter()["sans_entete"], 3)

    def test_les_autres_fichiers_markdown_sont_ignores(self):
        """D7 : « Other Markdown files are ignored »; les fichiers non Markdown aussi."""
        self.fichier("a/notes.md", "# t")
        self.fichier("a/ma-revue-x.md", "# t")
        self.fichier("a/revues.md", "# t")
        self.fichier("a/revue-x.txt", "# t")
        self.fichier("a/revue-y.md.bak", "# t")
        r = self.compter()
        self.assertEqual((r["sans_entete"], r["comptes"], r["illisibles"]), (0, [], []))

    def test_fichier_vide(self):
        """D7 : un fichier de revue vide n'a pas de première ligne « revue : » => sans en-tête, sans erreur."""
        chemin = self.dossier / "a" / "revue-vide.md"
        chemin.parent.mkdir()
        chemin.write_bytes(b"")
        r = self.compter()
        self.assertEqual((r["sans_entete"], r["illisibles"]), (1, []))

    def test_le_contenu_n_est_jamais_lu_au_dela_de_la_premiere_ligne(self):
        """« Its content is never read, classified or guessed » : octets invalides en deuxième ligne => aucune erreur, compté sans en-tête."""
        chemin = self.dossier / "a" / "revue-x.md"
        chemin.parent.mkdir()
        chemin.write_bytes(b"# titre\n\xff\xfe\x00\xc3\x28 verdict=passe\n")
        r = self.compter()
        self.assertEqual((r["sans_entete"], r["illisibles"], r["comptes"]), (1, [], []))
        self.assertEqual(self.lancer()[0], 0)

    def test_prefixe_proche_mais_different(self):
        """D7 : seule une première ligne commençant par « revue : » est une en-tête : « revue: », « Revue : » et « revue  : » ne le sont pas => sans en-tête."""
        for premiere in ("revue: forme=complete", "Revue : forme=complete", "revue  : forme=complete", " revue : forme=complete"):
            with self.subTest(premiere=premiere):
                self.setUp()
                self.fichier("a/revue-x.md", premiere)
                r = self.compter()
                self.assertEqual((r["sans_entete"], r["illisibles"], r["comptes"]), (1, [], []), premiere)

    def test_non_nomme_jamais_en_liste(self):
        """D7 : « Files without a header are counted, never listed »."""
        self.fichier("a/revue-secret-x.md", "# t")
        self.assertNotIn("revue-secret-x", json.dumps(self.compter()))
        code, sortie, erreur = self.lancer()
        self.assertNotIn("revue-secret-x", sortie + erreur)


class Chemins(Base):
    def test_chemins_relatifs_au_dossier_lu(self):
        """D7 : « Paths are relative to the folder read »."""
        self.fichier("a/b/revue-x.md", entete(forme="zzz"))
        chemin = self.compter()["illisibles"][0]["chemin"]
        self.assertEqual(chemin, "a/b/revue-x.md")
        self.assertNotIn(str(self.dossier), chemin)

    def test_cles_de_ticket_masquees(self):
        """D7 : « ticket keys replaced by [clé] (le masque des clés de ticket) » dans le chemin nommé d'un en-tête illisible."""
        self.fichier("ABCD-1234/revue-ABCD-1234-x.md", entete(forme="zzz"))
        chemin = self.compter()["illisibles"][0]["chemin"]
        self.assertNotIn("ABCD-1234", chemin)
        self.assertIn("[clé]", chemin)
        code, sortie, erreur = self.lancer()
        self.assertNotIn("ABCD-1234", sortie + erreur)
        self.assertIn("[clé]", sortie)


class Plage(Base):
    """D7 : « Range: modification time of the file, Paris time; without bounds, every file »; depuis inclus, jusqu-a exclu comme le dossier de nuit."""

    def preparer(self):
        # 27/11 00:00 Paris = 26/11 23:00 UTC (hiver)
        self.fichier("a/revue-avant.md", entete(forme="spec"), mtime=utc(2026, 11, 26, 22, 59, 59))
        self.fichier("a/revue-pile-debut.md", entete(forme="tests"), mtime=utc(2026, 11, 26, 23, 0, 0))
        self.fichier("a/revue-dedans.md", entete(forme="ux"), mtime=utc(2026, 11, 27, 1, 0, 0))
        self.fichier("a/revue-pile-fin.md", entete(forme="sommet"), mtime=utc(2026, 11, 27, 2, 0, 0))
        self.fichier("a/revue-sans-avant.md", "# t", mtime=utc(2026, 11, 20, 2, 0, 0))
        self.fichier("a/revue-sans-dedans.md", "# t", mtime=utc(2026, 11, 27, 1, 30, 0))

    def test_sans_bornes_tout_est_compte(self):
        """« without bounds, every file »."""
        self.preparer()
        r = self.compter()
        self.assertEqual(sum(c["revues"] for c in r["comptes"]), 4)
        self.assertEqual(r["sans_entete"], 2)

    def test_depuis_inclus_jusqu_a_exclu(self):
        """« depuis included, jusqu-a excluded » (D5, repris par D7) : 22:59:59 avant, 23:00:00 pile compté, 02:00:00 pile exclu."""
        self.preparer()
        r = self.compter((utc(2026, 11, 26, 23, 0, 0), utc(2026, 11, 27, 2, 0, 0)))
        self.assertEqual(sorted(c["forme"] for c in r["comptes"]), ["tests", "ux"])
        self.assertEqual(r["sans_entete"], 1)

    def test_borne_basse_seule(self):
        """Bornes optionnelles : depuis seul."""
        self.preparer()
        r = self.compter((utc(2026, 11, 27, 0, 0, 0), None))
        self.assertEqual(sorted(c["forme"] for c in r["comptes"]), ["sommet", "ux"])

    def test_borne_haute_seule(self):
        """Bornes optionnelles : jusqu-a seul."""
        self.preparer()
        r = self.compter((None, utc(2026, 11, 26, 23, 0, 0)))
        self.assertEqual([c["forme"] for c in r["comptes"]], ["spec"])
        self.assertEqual(r["sans_entete"], 1)

    def test_en_ligne_de_commande_en_heure_de_paris(self):
        """« Paris time » : --depuis "2026-11-27 00:00" (hiver, UTC+1) inclut le fichier de 23:00:00 UTC et exclut celui de 22:59:59 UTC."""
        self.preparer()
        code, sortie, _ = self.lancer("--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 03:00", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(sorted(c["forme"] for c in json.loads(sortie)["comptes"]), ["tests", "ux"])

    def test_heure_d_ete_de_paris(self):
        """« Paris time » : en été (UTC+2), 01/07 00:00 Paris = 30/06 22:00 UTC : 21:59:59 UTC exclu, 22:00:00 UTC inclus."""
        self.fichier("a/revue-avant.md", entete(forme="spec"), mtime=utc(2026, 6, 30, 21, 59, 59))
        self.fichier("a/revue-pile.md", entete(forme="tests"), mtime=utc(2026, 6, 30, 22, 0, 0))
        code, sortie, _ = self.lancer("--depuis", "2026-07-01 00:00", "--json")
        self.assertEqual(code, 0)
        self.assertEqual([c["forme"] for c in json.loads(sortie)["comptes"]], ["tests"])

    def test_la_date_de_modification_est_celle_du_fichier(self):
        """D7 : « modification time of the file » : le contenu n'entre pas dans la plage."""
        self.fichier("a/revue-x.md", entete(), "2026-11-27\n", mtime=utc(2026, 1, 1, 12, 0, 0))
        self.assertEqual(self.compter((utc(2026, 11, 26, 23, 0, 0), None))["comptes"], [])

    def test_plage_et_illisibles(self):
        """« Range » s'applique à chaque fichier : un en-tête mal formé hors plage n'est pas nommé et ne change pas le code de sortie."""
        self.fichier("a/revue-hors.md", entete(forme="zzz"), mtime=utc(2026, 1, 1, 12, 0, 0))
        self.fichier("a/revue-ok.md", entete(), mtime=utc(2026, 11, 27, 1, 0, 0))
        code, sortie, _ = self.lancer("--depuis", "2026-11-27 00:00")
        self.assertEqual(code, 0)
        self.assertNotIn("en-tête illisible", sortie)


class CodesDeSortie(Base):
    """D7 / spec : « exit 0 when it has counted, 1 with a malformed header or an unreadable file, 2 on a usage error and 4 when the folder is missing »."""

    def test_code_0_compte(self):
        self.fichier("a/revue-x.md", entete())
        self.assertEqual(self.lancer()[0], 0)

    def test_code_0_avec_des_fichiers_sans_en_tete(self):
        """« Files without a header SHALL NOT change the exit code »."""
        self.fichier("a/revue-x.md", entete())
        self.fichier("a/revue-y.md", "# t")
        self.fichier("a/relecture-z.md", "# t")
        self.assertEqual(self.lancer()[0], 0)

    def test_code_1_en_tete_mal_forme(self):
        """Scenario « Malformed header » : forme inconnue => code 1."""
        self.fichier("a/revue-x.md", entete(forme="revue-rapide"))
        self.assertEqual(self.lancer()[0], 1)

    def test_code_1_malgre_des_en_tetes_valides(self):
        """Un seul en-tête mal formé suffit au code 1, les valides restent comptés."""
        self.fichier("a/revue-1.md", entete())
        self.fichier("a/revue-2.md", entete(verdict="passe", bloquants="3"))
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(sortie)["comptes"][0]["revues"], 1)

    def test_code_1_fichier_illisible(self):
        """« 1 with [...] an unreadable file » : fichier de revue sans droit de lecture."""
        if os.geteuid() == 0:
            self.skipTest("le droit de lecture est sans effet pour l'utilisateur root")
        chemin = self.fichier("a/revue-x.md", entete())
        chemin.chmod(0)
        self.addCleanup(chemin.chmod, 0o644)
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 1)
        self.assertEqual([i["chemin"] for i in json.loads(sortie)["illisibles"]], ["a/revue-x.md"])

    def test_code_2_date_invalide(self):
        """D7 : « 2 usage » : date invalide."""
        for option in ("--depuis", "--jusqu-a"):
            for valeur in ("hier", "2026-13-01 00:00", "2026-11-27", "27/11/2026 00:00", ""):
                with self.subTest(option=option, valeur=valeur):
                    self.assertEqual(self.lancer(option, valeur)[0], 2)

    def test_code_2_plage_vide_ou_inversee(self):
        """D7 : « 2 usage (invalid date, empty range) » (D5) : depuis égal à jusqu-a, ou après."""
        self.fichier("a/revue-x.md", entete())
        self.assertEqual(self.lancer("--depuis", "2026-11-27 00:00", "--jusqu-a", "2026-11-27 00:00")[0], 2)
        self.assertEqual(self.lancer("--depuis", "2026-11-28 00:00", "--jusqu-a", "2026-11-27 00:00")[0], 2)

    def test_code_2_option_inconnue_et_langue_inconnue(self):
        """D7 : « 2 usage »; --language fr|en seulement."""
        self.assertEqual(self.lancer("--nimporte")[0], 2)
        self.assertEqual(self.lancer("--language", "de")[0], 2)

    def test_code_4_dossier_absent_avec_son_message(self):
        """Scenario « Folder missing » : le dossier donné n'existe pas => « dossier des revues introuvable », code 4."""
        code, sortie, erreur = self.lancer(dossier=self.dossier / "absent")
        self.assertEqual(code, 4)
        self.assertIn("dossier des revues introuvable", sortie + erreur)

    def test_code_4_dossier_absent_en_anglais(self):
        """D9 : « review folder not found » dans le catalogue en."""
        code, sortie, erreur = self.lancer("--language", "en", dossier=self.dossier / "absent")
        self.assertEqual(code, 4)
        self.assertIn("review folder not found", sortie + erreur)

    def test_code_4_dossier_absent_en_json(self):
        """« 4 when the folder is missing » : le code ne dépend pas du format."""
        self.assertEqual(self.lancer("--json", dossier=self.dossier / "absent")[0], 4)

    def test_code_4_un_fichier_n_est_pas_un_dossier(self):
        """D7 : « 4 folder missing or not resolvable » : un fichier ordinaire donné comme dossier."""
        chemin = self.fichier("revue-x.md", entete())
        self.assertEqual(self.lancer(dossier=chemin)[0], 4)

    def test_le_dossier_absent_ne_cree_rien(self):
        """« It SHALL NOT [...] write a file » : le dossier absent n'est pas créé."""
        absent = self.dossier / "absent"
        self.lancer(dossier=absent)
        self.assertFalse(absent.exists())

    def lancer_sans_dossier(self, espace):
        env = dict(os.environ, PMZILLA_LAB_WORKSPACE=str(espace))
        return subprocess.run([sys.executable, "-I", str(OUTIL), "--json"], capture_output=True, text=True, timeout=30, env=env)

    def test_dossier_par_defaut_brouillons_du_dossier_du_lab(self):
        """D7 : « Default folder: brouillons/ of the lab folder (lab-paths module) »."""
        (self.dossier / "workspace").mkdir()
        self.fichier("brouillons/a/revue-1.md", entete())
        self.fichier("ailleurs/revue-2.md", entete())
        termine = self.lancer_sans_dossier(self.dossier / "workspace")
        self.assertEqual(termine.returncode, 0, termine.stderr)
        self.assertEqual(json.loads(termine.stdout)["comptes"][0]["revues"], 1)

    def test_code_4_brouillons_absent_par_defaut(self):
        """D7 : « 4 folder missing » : dossier du lab sans brouillons/."""
        (self.dossier / "workspace").mkdir()
        self.assertEqual(self.lancer_sans_dossier(self.dossier / "workspace").returncode, 4)

    def test_code_4_dossier_non_resolvable(self):
        """D7 : « 4 [...] not resolvable » : PMZILLA_LAB_WORKSPACE sur un dossier absent (lab_paths lève LabPathsError), jamais 78."""
        self.assertEqual(self.lancer_sans_dossier(self.dossier / "absent").returncode, 4)


class Sorties(Base):
    def test_rangee_du_texte(self):
        """D9 : rangée « <forme> | <modèle> | <revues> | <passe> | <à corriger> | <bloquants> »."""
        self.fichier("a/revue-1.md", entete(forme="complete", modele="opus", verdict="a-corriger", bloquants="2"))
        self.fichier("a/revue-2.md", entete(forme="complete", modele="opus", verdict="passe", bloquants="0"))
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("complete | opus | 2 | 1 | 1 | 2", sortie.splitlines())

    def test_ligne_sans_en_tete_en_francais(self):
        """D9 : « revues sans en-tête : <n> »."""
        self.fichier("a/revue-1.md", "# t")
        self.fichier("a/relecture-2.md", "# t")
        self.assertIn("revues sans en-tête : 2", self.lancer()[1].splitlines())

    def test_ligne_sans_en_tete_en_anglais(self):
        """D9 : « reviews without a header: <n> »."""
        self.fichier("a/revue-1.md", "# t")
        self.assertIn("reviews without a header: 1", self.lancer("--language", "en")[1].splitlines())

    def test_ligne_illisible_en_francais(self):
        """Scenario « Malformed header » : « en-tête illisible : <chemin> (champ forme) »."""
        self.fichier("a/revue-x.md", entete(forme="revue-rapide"))
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 1)
        self.assertIn("en-tête illisible : a/revue-x.md (champ forme)", sortie.splitlines())

    def test_ligne_illisible_en_anglais(self):
        """D9 : « unreadable header: <path> (field <field>) »."""
        self.fichier("a/revue-x.md", entete(modele="gpt"))
        code, sortie, _ = self.lancer("--language", "en")
        self.assertEqual(code, 1)
        self.assertIn("unreadable header: a/revue-x.md (field modele)", sortie.splitlines())

    def test_json_est_le_dictionnaire_du_service(self):
        """« The text and JSON outputs only format [the service function] » (D7, D9) : --json imprime exactement le dictionnaire de compter_revues."""
        self.fichier("a/revue-1.md", entete())
        self.fichier("a/revue-2.md", "# t")
        self.fichier("b/revue-3.md", entete(forme="zzz"))
        code, sortie, _ = self.lancer("--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(sortie), self.compter())

    def test_json_sans_texte_autour(self):
        """--json : la sortie standard est un seul document JSON."""
        self.fichier("a/revue-1.md", entete())
        json.loads(self.lancer("--json")[1])

    def test_lancement_isole_comme_dans_la_spec(self):
        """D7 : « python3 -I tools/revues_entetes.py [--dossier …] [--json] » : le script se lance seul, en mode isolé."""
        self.fichier("a/revue-1.md", entete())
        termine = subprocess.run([sys.executable, "-I", str(OUTIL), "--dossier", str(self.dossier), "--json"], capture_output=True, text=True, timeout=30)
        self.assertEqual(termine.returncode, 0, termine.stderr)
        self.assertEqual(json.loads(termine.stdout)["comptes"][0]["revues"], 1)


class RevueCompleteAuSommet(Base):
    """routes-gardes-sensibles, D5 : `revue_complete_au_sommet` vit dans tools/revues_entetes.py ; le dossier n'est injecté que par l'argument (tests)."""

    SOMMET = "a" * 40

    def ecrire(self, nom="revue-x.md", **champs):
        champs.setdefault("sommet", self.SOMMET[:12])
        champs.setdefault("verdict", "passe")
        champs.setdefault("bloquants", "0")
        self.fichier(nom, entete(**champs))

    def lire(self, sommet=None):
        return outil().revue_complete_au_sommet(self.SOMMET if sommet is None else sommet, self.dossier)

    def test_l_en_tete_complete_opus_passe_zero_bloquant_au_sommet_exact_est_vraie(self):
        self.ecrire()
        self.assertIs(self.lire(), True)

    def test_un_autre_sommet_est_faux(self):
        self.ecrire(sommet="b" * 12)
        self.assertIs(self.lire(), False)

    def test_un_prefixe_sous_douze_caracteres_est_faux(self):
        self.ecrire(sommet=self.SOMMET[:11])
        self.assertIs(self.lire(), False)

    def test_a_corriger_ou_un_bloquant_est_faux(self):
        self.ecrire(verdict="a-corriger", bloquants="1")
        self.assertIs(self.lire(), False)

    def test_une_autre_forme_ou_un_autre_modele_est_faux(self):
        self.ecrire("revue-a.md", forme="ordinaire")
        self.ecrire("revue-b.md", modele="sonnet")
        self.assertIs(self.lire(), False)

    def test_un_dossier_absent_est_faux(self):
        self.assertIs(outil().revue_complete_au_sommet(self.SOMMET, self.dossier / "absent"), False)


if __name__ == "__main__":
    unittest.main()
