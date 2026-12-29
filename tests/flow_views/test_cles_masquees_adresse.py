"""
Garde de la base de masked-cell-keys (tools/flow_views.py) : l'adresse de la base est jugée comme la garde du lancement (tests/run_all.sh) depuis l'audit Q1,
par la règle unique de tools/db.py (verifier_url). Constat DN1 (décision de l'auteur du 17/12 ; lecture d'Iris : session_sans_base_jetable ne lit que le port de
l'autorité et laisse passer un `?port=`). Écrit avant le code, par le comportement (comme tests/run_all/test_avant_poussee_base_url.py : aucun test ne regarde
comment la garde est écrite, seulement ce qu'elle refuse) ; jamais de connexion : `lire` est simulée, le port 5432 n'est jamais joint.

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -v

Scénarios :
  1. une adresse avec `?port=` (seule, après un paramètre permis, avec le port du repère ou non) est refusée : code 9, rien imprimé, aucune lecture ;
  2. `DBTEST_PORT` vide avec une adresse posée est refusé, dedans comme dehors d'une session ;
  3. la règle unique de tools/db.py est celle qui juge : toute adresse que verifier_url refuse (`#`, `@` hors autorité, plusieurs hôtes, mot de passe, hôte distant,
     service, paramètre hors liste blanche) est refusée même sur le port du repère ; une adresse propre à paramètre permis reste servie (témoin) ;
  4. sans tools/db.py, la garde se ferme (jamais une ouverture sur une absence) : sous-processus sur une copie de tools/ sans db.py, aucune clé imprimée, code non nul ;
  5. tools/flow_views.py n'importe plus tools/mothra_accounts.py (aucun import, tardif compris) ; la copie figée du lecteur (suite outils_figes) le vérifie par
     tests/outils_figes/test_cles_masquees_copie_figee.py.
Rouges avant le code : 1, 3 (adresses que le port seul laisse passer) et 5 ; 2, 4 et le témoin sont des gardes de non-régression (4 : flow_views.py importait déjà db en tête,
l'absence de db.py échouait déjà à l'import, code 7 ; il n'a pas été rouge avant le code, et sa preuve est un mutant : une garde qui s'ouvrirait sur l'absence tente une lecture et le fait virer au rouge).
"""
import ast
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_views as fv  # noqa: E402
from test_masked_cells import lecture  # noqa: E402

VARIABLES = ("CLAUDECODE", "DBTEST_PORT", "PMZILLA_LAB_DB_PORT", "PMZILLA_LAB_DB_URL", "PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")
PORT = "55432"
BASE = f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla"
JETABLE = {"DBTEST_PORT": PORT, "PMZILLA_LAB_DB_PORT": PORT}
REFUS_FR = "flow_views : clés des cellules refusées hors de la base de test (garde des données réelles)"


def lancer(env):
    sortie, erreur = io.StringIO(), io.StringIO()
    propre = {k: v for k, v in os.environ.items() if k not in VARIABLES}
    propre.update(env)
    simulee = mock.Mock(side_effect=lecture())
    with mock.patch.dict(os.environ, propre, clear=True), mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), \
            mock.patch.object(fv.db, "marque_jetable_lue", create=True, return_value=True), mock.patch.object(fv, "lire", simulee), contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(["masked-cell-keys"])
    return code, sortie.getvalue(), erreur.getvalue(), simulee


class Base(unittest.TestCase):
    def refuse(self, env):
        code, sortie, erreur, simulee = lancer(env)
        self.assertEqual(code, 9, (sortie, erreur))
        self.assertEqual(sortie, "", "aucune clé imprimée")
        self.assertIn(REFUS_FR, erreur)
        simulee.assert_not_called()      # aucune connexion, aucune lecture


class ParametreDeDestinationDansLAdresse(Base):
    def test_port_en_requete_refuse_meme_egal_au_repere(self):
        for url in (f"{BASE}?port=5432", f"{BASE}?port={PORT}", f"{BASE}?sslmode=disable&port=5432", f"{BASE}?port=5432&sslmode=disable",
                    f"{BASE}?port=", f"postgresql://postgres@127.0.0.1:{PORT}?port=5432"):
            for session in ({}, {"CLAUDECODE": "1"}):
                with self.subTest(url=url, session=bool(session)):
                    self.refuse({**JETABLE, **session, "PMZILLA_LAB_DB_URL": url})


class RepereVide(Base):
    def test_repere_vide_avec_une_adresse_refuse_dedans_et_dehors_d_une_session(self):
        for session in ({}, {"CLAUDECODE": "1"}):
            with self.subTest(session=bool(session)):
                self.refuse({**session, "DBTEST_PORT": "", "PMZILLA_LAB_DB_PORT": PORT, "PMZILLA_LAB_DB_URL": BASE})
                self.refuse({**session, "DBTEST_PORT": "", "PMZILLA_LAB_DB_URL": BASE})


class RegleUniqueDeDb(Base):
    """Les refus de tools/db.py verifier_url valent pour la garde, même sur le port du repère."""

    ADRESSES_REFUSEES = {
        "fragment": f"{BASE}#f",
        "arobase hors de l'autorité": f"postgresql://127.0.0.1:{PORT}/pmzilla@x",
        "plusieurs hôtes": f"postgresql://postgres@127.0.0.1:{PORT},db.exemple.invalid:5432/pmzilla",
        "mot de passe": "postgresql://postgres:" + "x" * 3 + f"@127.0.0.1:{PORT}/pmzilla",
        "hôte distant": f"postgresql://postgres@db.exemple.invalid:{PORT}/pmzilla",
        "paramètre service": f"{BASE}?service=reelle",
        "paramètre host": f"{BASE}?host=db.exemple.invalid",
        "paramètre hors liste blanche": f"{BASE}?options=-cx",
        "forme clé=valeur": f"host=127.0.0.1 port={PORT} dbname=pmzilla",
    }

    def test_toute_adresse_que_verifier_url_refuse_est_refusee(self):
        for nom, url in self.ADRESSES_REFUSEES.items():
            with self.subTest(nom):
                self.refuse({**JETABLE, "PMZILLA_LAB_DB_URL": url})

    def test_temoin_adresse_propre_a_parametre_permis_servie(self):
        for url in (BASE, f"{BASE}?sslmode=disable", f"{BASE}?connect_timeout=5&application_name=x"):
            for session in ({}, {"CLAUDECODE": "1"}):
                with self.subTest(url=url, session=bool(session)):
                    code, _, erreur, simulee = lancer({**JETABLE, **session, "PMZILLA_LAB_DB_URL": url})
                    self.assertEqual(code, 5, erreur)      # 5 tant que des vues sont refusées ; passe à 0 quand la liste est vidée (levée du refus), jamais 6 (masking-code-six-remnants, D3)
                    self.assertTrue(simulee.called)


class SansDb(unittest.TestCase):
    """Une garde ne s'ouvre jamais sur une absence : sans tools/db.py, aucune clé n'est imprimée et le code n'est pas 0."""

    SCRIPT = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "try:\n"
        "    import flow_views as fv\n"
        "    fv.seuil_configure = lambda *a, **k: fv.PLANCHER\n"
        "    def lire(*a, **k):\n"
        "        print('LECTURE')\n"
        "        raise AssertionError('lecture')\n"
        "    fv.lire = lire\n"
        "    code = fv.main(['masked-cell-keys'])\n"
        "except BaseException as e:\n"
        "    print('ECHEC', type(e).__name__)\n"
        "    sys.exit(7)\n"
        "print('CODE', code)\n"
        "sys.exit(code)\n"
    )

    def test_sans_db_py_la_garde_est_fermee(self):
        with tempfile.TemporaryDirectory() as tmp:
            copie = Path(tmp).resolve() / "tools"
            shutil.copytree(RACINE / "tools", copie, ignore=shutil.ignore_patterns("db.py", "__pycache__", "*.sh", "node_modules"))
            self.assertFalse((copie / "db.py").exists())
            env = {k: v for k, v in os.environ.items() if k not in VARIABLES}
            env.update({**JETABLE, "PMZILLA_LAB_DB_URL": BASE})
            r = subprocess.run([sys.executable, "-B", "-I", "-c", self.SCRIPT, str(copie)], capture_output=True, text=True, env=env, cwd=tmp)
        self.assertNotEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertFalse([l for l in r.stdout.splitlines() if l.startswith("cle ")], "aucune clé imprimée")
        self.assertNotIn("CODE 0", r.stdout)
        self.assertNotIn("LECTURE", r.stdout, "la garde ne s'ouvre pas sur l'absence de db.py : aucune lecture tentée")


class PlusDImportDeMothraAccounts(unittest.TestCase):
    def test_flow_views_n_importe_pas_mothra_accounts_meme_tardivement(self):
        arbre = ast.parse((RACINE / "tools" / "flow_views.py").read_text(encoding="utf-8"))
        noms = set()
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                noms |= {a.name.split(".")[0] for a in noeud.names}
            elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                noms.add(noeud.module.split(".")[0])
            elif isinstance(noeud, ast.Call) and getattr(noeud.func, "id", getattr(noeud.func, "attr", "")) in ("__import__", "import_module"):
                noms |= {a.value for a in noeud.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
        self.assertNotIn("mothra_accounts", noms)


if __name__ == "__main__":
    unittest.main()
