"""
change test-strategy-pinned-copy, design D4 : tools/etapes/migrations_groupees.zsh, le geste groupé des migrations (gabarit modele-geste, A4), avec de FAUX lanceurs.

    bash tests/run_all.sh migrations_groupees      (suite propre au Mac : zsh)

Aucune vraie base, aucun vrai conteneur : une fausse copie épinglée <base>/pinned reçoit une copie du script, de tools/lab_paths.sh, de faux outils (bash) et un faux uv ;
chaque faux lanceur ajoute une ligne à ordre.txt, son code vient de scn/<nom>.code (0 par défaut).

Interface imposée au script (frontière avec la branche de la copie épinglée : seuls les appels `bash tools/copie_epinglee.sh status` (codes 0 à jour, 8 en retard, 4 absente), `verrouiller` (11 si le verrou est déjà posé : traité en code 4, le verrou d'autrui reste) et `deverrouiller`) :
  - racine = deux dossiers au-dessus du script ; commandes lancées DEPUIS la racine : `bash tools/copie_epinglee.sh verrouiller` (en premier), `bash tools/copie_epinglee.sh status`, `uv run tools/db.py status`, `bash tools/db_backup.sh`,
    `bash tools/db_restore_test.sh`, `bash tools/db_rehearsal.sh up` puis `bash tools/db_rehearsal.sh down` (toujours, même si up échoue), `uv run tools/db.py migrate`, `uv run tools/db.py status`, puis `bash tools/copie_epinglee.sh deverrouiller` en dernier (toute sortie après la prise : 0, 1, 4 de copie en retard, 5, 6, signaux) ;
  - la racine doit être égale à PMZILLA_LAB_PINNED (sinon code 4, avant toute commande) ; la copie doit répondre 0 à `status` (sinon 4) ;
  - migrations en attente = lignes « En attente : <fichier> » de `db.py status` ; contenu lu dans db/migrations/<fichier> de la racine, schéma après « -- Schéma touché : » ;
  - réponse de confirmation lue sur l'entrée standard, seule « o » applique ; CLAUDECODE posé : code 3 avant tout ; un argument : code 2 ;
  - échec d'une étape avant l'application : code 1, nom du script de l'étape imprimé ; migration en échec : « La migration <fichier> a échoué » dans la sortie de db.py, code 6,
    « migration en échec : <fichier> » et le dossier des sauvegardes (DB_BACKUP_SAUVEGARDES) imprimés ;
  - en mode à blanc (ETAPE_A_BLANC=1) toute lecture de la base passe par `faire` (la simulation ne voit aucune sortie) : voir test_simulation.
"""
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = RACINE / "tools" / "etapes" / "migrations_groupees.zsh"
PATH_SYSTEME = os.environ.get("PATH", "/usr/bin:/bin")
SECRETS = ("S3CRET-mdp-4711", "S3CRET-flow-0815")
# Noms des variables de mot de passe construits à l'exécution : le littéral « nom: valeur » n'apparaît pas dans le fichier (secret_scan).
NOM_MDP = "PMZILLA_LAB_DB_" + "PASSWORD"
MDP_ADRESSE = SECRETS[0]
MDP_URL = "S3CRET-url-9999"
M1, M2, M3 = "0021_alpha.sql", "0022_beta.sql", "0023_gamma.sql"
STATUS_2 = f"Appliquée  : 0020_ancienne.sql\nEn attente : {M1}\nEn attente : {M2}\nÉtat : aucun problème.\n"
STATUS_3 = f"Appliquée  : 0020_ancienne.sql\nEn attente : {M1}\nEn attente : {M2}\nEn attente : {M3}\nÉtat : aucun problème.\n"
STATUS_0 = "Appliquée  : 0020_ancienne.sql\nÉtat : aucun problème.\n"


class Banc:
    def __init__(self, test):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-migr-")))
        test.addCleanup(shutil.rmtree, self.base, True)
        self.lab = self.base / "lab" / "workspace"
        self.lab.mkdir(parents=True)
        self.scn = self.base / "scn"
        self.scn.mkdir()
        self.etapes = self.base / "etapes"
        self.etapes.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.ordre = self.base / "ordre.txt"
        self.pinned = self.arbre("pinned")
        self.autre = self.arbre("autre")
        self.ecrire_scn("db_status.out", STATUS_2)
        self._bin("osascript", "exit 0\n")
        self._bin("uv", '''d="__BASE__"; s="$d/scn"
[ "$1" = run ] && [ "$2" = tools/db.py ] || exit 99
printf '%s|%s\\n' "$PWD" "$*" >> "$d/args.log"
case "$3" in
  status) echo "db status" >> "$d/ordre.txt"
          k=$(( $(cat "$d/statuscount" 2>/dev/null || echo 0) + 1 )); echo "$k" > "$d/statuscount"
          [ ! -f "$s/db_status.out2" ] || { [ ! -f "$d/migre" ] || { cat "$s/db_status.out2"; exit "$(cat "$s/db_status.code.$k" 2>/dev/null || echo 0)"; }; }
          if [ -f "$s/db_status.out.$k" ]; then cat "$s/db_status.out.$k"; else cat "$s/db_status.out"; fi
          exit "$(cat "$s/db_status.code.$k" 2>/dev/null || cat "$s/db_status.code" 2>/dev/null || echo 0)" ;;
  migrate) echo "db migrate" >> "$d/ordre.txt"; touch "$d/migre"; cat "$s/migrate.out" 2>/dev/null; exit "$(cat "$s/migrate.code" 2>/dev/null || echo 0)" ;;
  *) exit 98 ;;
esac
'''.replace("__BASE__", str(self.base)))

    def arbre(self, nom):
        """Une fausse copie : script réel, lab_paths.sh réel, faux outils, migrations d'essai."""
        racine = self.base / nom
        (racine / "tools" / "etapes").mkdir(parents=True)
        (racine / "db" / "migrations").mkdir(parents=True)
        if SCRIPT.exists():
            shutil.copy(SCRIPT, racine / "tools" / "etapes" / "migrations_groupees.zsh")
        shutil.copy(RACINE / "tools" / "lab_paths.sh", racine / "tools" / "lab_paths.sh")
        self._copie_epinglee(racine)
        for nom_script, ligne in (("db_backup.sh", "backup"), ("db_restore_test.sh", "restore")):
            self._outil(racine, nom_script, ligne, f"{nom_script.split('.')[0]}")
        self._outil(racine, "db_rehearsal.sh", 'rehearsal "$1"', 'rehearsal_$1')
        for nom_m, schema in ((M1, "flow"), (M2, "quality"), (M3, "knowledge")):
            (racine / "db" / "migrations" / nom_m).write_text(f"-- Schéma touché : {schema} (essai).\nSELECT 'CONTENU-{nom_m}';\n", encoding="utf-8")
        (racine / "db" / "migrations" / "0020_ancienne.sql").write_text("-- Schéma touché : flow.\nSELECT 'CONTENU-DEJA-APPLIQUE';\n", encoding="utf-8")
        return racine

    @property
    def verrou(self):
        return self.base / "lab" / "portables-mac" / "copie-epinglee.verrou"

    def _copie_epinglee(self, racine):
        """R-20261210-113 (1) : faux de la commande de la branche feat/ts-copie-epinglee (status, verrouiller : code 11 si déjà posé, deverrouiller)."""
        chemin = racine / "tools" / "copie_epinglee.sh"
        chemin.write_text(f'''#!/bin/bash
d="{self.base}"; v="{self.verrou}"
printf '%s|%s\\n' "$PWD" "$*" >> "$d/args.log"
case "$1" in
  verrouiller) mkdir -p "$(dirname "$v")"; mkdir "$v" 2>/dev/null || exit 11; echo "copie verrouiller" >> "$d/ordre.txt"; exit 0 ;;
  deverrouiller) rmdir "$v" 2>/dev/null; echo "copie deverrouiller" >> "$d/ordre.txt"; exit 0 ;;
  status) echo "copie status" >> "$d/ordre.txt"; [ -d "$v" ] && echo "verrou present" >> "$d/ordre.txt"
          exit "$(cat "$d/scn/copie_epinglee.code" 2>/dev/null || echo 0)" ;;
  *) exit 97 ;;
esac
''', encoding="utf-8")
        chemin.chmod(0o755)

    def _outil(self, racine, nom, ligne, scn):
        chemin = racine / "tools" / nom
        chemin.write_text(f'''#!/bin/bash
d="{self.base}"
echo "{ligne}" >> "$d/ordre.txt"
printf '%s|%s\\n' "$PWD" "$*" >> "$d/args.log"
env > "$d/env.{nom}"
cat "$d/scn/{scn}.out" 2>/dev/null
exit "$(cat "$d/scn/{scn}.code" 2>/dev/null || echo 0)"
''', encoding="utf-8")
        chemin.chmod(0o755)

    def _bin(self, nom, texte):
        (self.bin / nom).write_text("#!/bin/bash\n" + texte, encoding="utf-8")
        (self.bin / nom).chmod(0o755)

    def ecrire_scn(self, nom, texte):
        (self.scn / nom).write_text(texte, encoding="utf-8")

    def code(self, nom, valeur):
        self.ecrire_scn(nom + ".code", str(valeur))

    def lire_ordre_complet(self):
        try:
            return self.ordre.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []

    def lire_ordre(self):
        """L'ordre des outils hors verrou : les cas du verrou lisent lire_ordre_complet."""
        return [x for x in self.lire_ordre_complet() if x not in ("copie verrouiller", "copie deverrouiller", "verrou present")]

    def lancer(self, reponse="o\n", arbre=None, args=(), sonde=None, **sup):
        env = {"HOME": str(self.base / "maison"), "PATH": f"{self.bin}:{PATH_SYSTEME}", "LC_ALL": "C", "TMPDIR": str(self.base), "ETAPE_DIR": str(self.etapes),
               "PMZILLA_LAB_WORKSPACE": str(self.lab), "PMZILLA_LAB_PINNED": str(self.pinned), "DB_BACKUP_SAUVEGARDES": str(self.base / "sauvegardes"),
               NOM_MDP: SECRETS[0], NOM_MDP + "_PMZILLA_FLOW": SECRETS[1],
               "PMZILLA_LAB_DB_URL": f"postgresql://postgres:{MDP_ADRESSE}@127.0.0.1:5432/pmzilla"}
        for k, v in sup.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        racine = arbre or self.pinned
        if sonde is not None:   # F28 : la sonde lance elle-même le geste (groupe de processus propre) et rend (code, sortie)
            return sonde(["zsh", "-f", str(racine / "tools" / "etapes" / "migrations_groupees.zsh"), *args], env, reponse)
        r = subprocess.run(["zsh", "-f", str(racine / "tools" / "etapes" / "migrations_groupees.zsh"), *args], input=reponse, capture_output=True, text=True,
                           env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def journaux(self):
        return "".join(p.read_text(encoding="utf-8", errors="replace") for p in self.etapes.glob("*.log") if p.is_file())


class Cas(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def sans_application(self):
        self.assertNotIn("db migrate", self.b.lire_ordre())


class Refus(Cas):
    def test_en_session_code_3_et_rien_ne_tourne(self):
        code, sortie = self.b.lancer(CLAUDECODE="1")
        self.assertEqual(code, 3, sortie)
        self.assertEqual(self.b.lire_ordre(), [])

    def test_depuis_un_autre_dossier_code_4_sans_lire_l_etat_de_la_base(self):
        code, sortie = self.b.lancer(arbre=self.b.autre)
        self.assertEqual(code, 4, sortie)
        self.assertEqual(self.b.lire_ordre(), [])

    def test_copie_en_retard_ou_absente_code_4_sans_lire_l_etat_de_la_base(self):
        for retour in (8, 4, 10):
            with self.subTest(retour):
                self.b.code("copie_epinglee", retour)
                (self.b.base / "ordre.txt").unlink(missing_ok=True)
                code, sortie = self.b.lancer()
                self.assertEqual(code, 4, sortie)
                self.assertEqual(self.b.lire_ordre(), ["copie status"])

    def test_un_argument_donne_2(self):
        code, _ = self.b.lancer(args=("--vite",))
        self.assertEqual(code, 2)
        self.assertEqual(self.b.lire_ordre(), [])


class OrphanedTee(Cas):
    """Night red of 24/12: a tee that never sees end of file must not keep the caller's output open. The fake tee copies normally, then stays alive."""

    def test_refusal_returns_within_seconds_when_tee_never_ends(self):
        self.b._bin("tee", '/usr/bin/tee "$@"; exec sleep 300\n')

        def probe(command, env, answer):
            p = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
            try:
                output, _ = p.communicate(timeout=15)
            except subprocess.TimeoutExpired:
                output = None
            finally:
                try:
                    os.killpg(p.pid, signal.SIGKILL)   # own group: the fake tee never survives the test
                except (ProcessLookupError, PermissionError):
                    pass
            if output is None:
                p.communicate(timeout=15)
                self.fail("the gesture did not release its output within 15 s: tee outlives it")
            return p.returncode, output

        code, output = self.b.lancer(sonde=probe, CLAUDECODE="1")
        self.assertEqual(code, 3, output)
        self.assertIn("code 3 (ÉCHEC)", output)


class RienEnAttente(Cas):
    def test_zero_en_attente_code_0_et_ni_sauvegarde_ni_repetition_ni_migration(self):
        self.b.ecrire_scn("db_status.out", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn("migrations en attente : 0", sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status"])


class AvantApplication(Cas):
    def test_les_migrations_en_attente_sont_montrees_dans_l_ordre_avec_schema_et_contenu(self):
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertIn("migrations en attente : 2", sortie)
        positions = [sortie.index(x) for x in (M1, "flow", f"CONTENU-{M1}", M2, "quality", f"CONTENU-{M2}")]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("CONTENU-DEJA-APPLIQUE", sortie)
        self.assertNotIn(f"CONTENU-{M3}", sortie)

    def test_la_confirmation_vient_apres_sauvegarde_et_repetition(self):
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(code, 5, sortie)
        self.assertIn("appliquer ces 2 migrations sur la vraie base ? (o/n)", sortie)
        # F17 : les noms sont rappelés après la répétition et avant la question
        positions = [sortie.index(x) for x in ("répétition verte", f"migrations : {M1}, {M2}", "appliquer ces 2 migrations")]
        self.assertEqual(positions, sorted(positions), sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status", "backup", "restore", "rehearsal up", "rehearsal down"])

    def test_le_test_de_restauration_en_echec_code_1_nomme_l_etape_et_n_applique_rien(self):
        self.b.code("db_restore_test", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.assertIn("étape en échec : db_restore_test.sh", sortie)   # F5 : la ligne « + bash tools/... » de faire ne suffit pas
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status", "backup", "restore"])

    def test_la_sauvegarde_en_echec_code_1_et_pas_de_restauration(self):
        self.b.code("db_backup", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.assertIn("étape en échec : db_backup.sh", sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status", "backup"])

    def test_la_repetition_en_echec_code_1_retire_la_copie_de_repetition_et_n_applique_rien(self):
        self.b.code("rehearsal_up", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.assertIn("étape en échec : db_rehearsal.sh", sortie)
        self.assertEqual(self.b.lire_ordre()[-2:], ["rehearsal up", "rehearsal down"])
        self.sans_application()

    def test_l_etat_de_la_base_illisible_code_1_et_rien_n_est_applique(self):
        self.b.code("db_status", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status"])


class Confirmation(Cas):
    def test_toute_reponse_autre_que_o_donne_5_sans_application(self):
        for reponse in ("n\n", "\n", "O\n", "oui\n", "o o\n", ""):
            with self.subTest(repr(reponse)):
                (self.b.base / "ordre.txt").unlink(missing_ok=True)
                code, sortie = self.b.lancer(reponse=reponse)
                self.assertEqual(code, 5, sortie)
                self.sans_application()


class Application(Cas):
    def test_confirmee_applique_dans_l_ordre_puis_relit_l_etat(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\nAppliquée : {M2}\n")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        for phrase in ("sauvegarde vérifiée", "répétition verte", "appliquées : 2"):
            self.assertIn(phrase, sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status", "backup", "restore", "rehearsal up", "rehearsal down", "db status", "db migrate", "db status"])   # F2 : relecture juste avant migrate (D4)

    def test_toutes_les_commandes_partent_de_la_racine_de_la_copie(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)   # F7 : un arrêt précoce ne doit pas laisser le test vert
        lignes = (self.b.base / "args.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), 11, lignes)   # R-20261210-113 : neuf commandes plus verrouiller et deverrouiller
        for nom in ("verrouiller", "deverrouiller"):
            self.assertEqual([l.split("|", 1)[1] for l in lignes].count(nom), 1, (nom, lignes))
        for ligne in lignes:
            self.assertEqual(ligne.split("|", 1)[0], str(self.b.pinned), ligne)

    def test_la_deuxieme_sur_trois_en_echec_code_6_la_premiere_reste_appliquee(self):
        self.b.ecrire_scn("db_status.out", STATUS_3)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\nLa migration {M2} a échoué et a été annulée : boom\n")
        self.b.code("migrate", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 6, sortie)
        self.assertIn(f"migration en échec : {M2}", sortie)
        self.assertIn(str(self.b.base / "sauvegardes"), sortie)
        self.assertEqual(self.b.lire_ordre().count("db migrate"), 1)   # jamais relancée, la troisième n'est pas tentée à part
        self.assertNotIn("appliquées : 3", sortie)


class PortesFermees(Cas):
    """F2, F3, F4 : la porte ferme quand l'état n'est pas celui qui a été montré, lu ou obtenu."""

    def test_f2_la_liste_change_entre_l_affichage_et_migrate_code_1_sans_application(self):
        self.b.ecrire_scn("db_status.out.2", STATUS_3)   # deuxième lecture (juste avant migrate) : une migration de plus
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.sans_application()
        self.assertEqual(self.b.lire_ordre().count("db status"), 2)

    def test_f2_la_liste_relue_identique_laisse_passer(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.b.lire_ordre().count("db status"), 3)

    def test_f3_contenu_d_une_migration_illisible_code_1_avant_la_sauvegarde(self):
        self.b.ecrire_scn("db_status.out", STATUS_3)
        (self.b.pinned / "db" / "migrations" / M3).unlink()
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status", "db status"])

    def test_f4_statut_final_encore_en_attente_code_non_nul_et_pas_de_appliquees(self):
        self.b.ecrire_scn("db_status.out2", STATUS_2)   # après migrate : toujours en attente
        code, sortie = self.b.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertNotIn("appliquées : 2", sortie)

    def test_f4_statut_final_en_echec_code_non_nul_et_pas_de_appliquees(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.b.ecrire_scn("db_status.code.3", "1")   # troisième lecture = l'état final (le faux uv lit db_status.code.<k>)
        code, sortie = self.b.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertNotIn("appliquées : 2", sortie)


class CodesDocumentes(Cas):
    """F16 : le code 6 couvre aussi l'état final non conforme ; l'en-tête et l'aide (message d'usage) le disent."""
    PHRASE = "état final non conforme"

    def test_f16_l_en_tete_documente_le_code_6_avec_l_etat_final(self):
        ligne = next((l for l in SCRIPT.read_text(encoding="utf-8").splitlines()[:20] if l.startswith("# ") and "Codes :" in l), "")
        morceau = ligne.split("6 ", 1)[1] if "6 " in ligne else ""
        self.assertIn(self.PHRASE, morceau, ligne)
        self.assertIn("migration en échec", morceau, ligne)

    def test_f16_l_aide_documente_le_code_6_avec_l_etat_final(self):
        code, sortie = self.b.lancer(args=("--aide",))
        self.assertEqual(code, 2, sortie)
        lignes = [l for l in sortie.splitlines() if "6" in l and self.PHRASE in l]
        self.assertTrue(lignes, sortie)
        self.assertEqual(self.b.lire_ordre(), [])


class SortiesDesOutilsRelayees(Cas):
    """F12 : db_backup.sh, db_restore_test.sh et db_rehearsal.sh ont leur sortie jetée : seuls la commande, le nom de l'étape et le code passent ; ni ligne de donnée ni adresse à l'écran ni au journal."""
    CONTEXTE = "CONTEXT:  COPY patients, line 3: VALEUR-LIGNE-1234"
    URL = "postgresql://postgres:" + MDP_URL + "@127.0.0.1:5432/pmzilla"
    SORTIE = f"{CONTEXTE}\nconnexion {URL}\n"
    PARASITES = (CONTEXTE, "VALEUR-LIGNE-1234", "S3CRET-url-9999", "postgresql://", "127.0.0.1", "COPY patients")

    def verifie(self, sortie):
        for texte, lieu in ((sortie, "sortie"), (self.b.journaux(), "journal")):
            for parasite in self.PARASITES:
                self.assertNotIn(parasite, texte, f"{parasite} dans {lieu}")

    def test_f12_les_trois_outils_reussis_ne_relaient_aucune_ligne(self):
        for scn in ("db_backup", "db_restore_test", "rehearsal_up", "rehearsal_down"):
            self.b.ecrire_scn(scn + ".out", self.SORTIE)
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.verifie(sortie)

    def test_f12_lignes_d_echec_de_comptes_et_d_adresse_jetees_succes_comme_echec(self):
        """R-20261215-86 : ECHEC avec valeur, ligne MANQUE avec compte, ligne portant = ou @ : rien n'atteint l'ecran ni le journal."""
        lignes = ("ÉCHEC : VALEUR-1234\n"
                  "  flow.x                                    - / 1234 MANQUE dans la base restaurée\n"
                  "  cle=VALEUR-1234 utilisateur@hote-9876\n")
        parasites = ("VALEUR-1234", "1234", "MANQUE dans la base restaurée", "flow.x", "utilisateur@hote-9876", "cle=")
        for code_outil in (0, 1):
            with self.subTest(code_outil=code_outil):
                self.b = Banc(self)   # un banc neuf par cas : l'etat « migre » d'un lancement ne doit pas fuir dans le suivant
                self.b.ecrire_scn("db_restore_test.out", lignes)
                self.b.code("db_restore_test", code_outil)
                if not code_outil:
                    self.b.ecrire_scn("db_status.out2", STATUS_0)
                code, sortie = self.b.lancer()
                if code_outil:
                    self.assertEqual(code, 1, sortie)
                    self.assertIn("étape en échec : db_restore_test.sh", sortie)
                for texte, lieu in ((sortie, "sortie"), (self.b.journaux(), "journal")):
                    for parasite in parasites:
                        self.assertNotIn(parasite, texte, f"{parasite} dans {lieu}")

    def test_f12_chaque_outil_en_echec_garde_son_nom_et_son_code_sans_relayer_ses_lignes(self):
        for scn, nom in (("db_backup", "db_backup.sh"), ("db_restore_test", "db_restore_test.sh"), ("rehearsal_up", "db_rehearsal.sh"), ("rehearsal_down", "db_rehearsal.sh")):
            with self.subTest(scn):
                for effacer in (self.b.scn.glob("*.code"), self.b.scn.glob("*.out")):
                    for p in effacer:
                        p.unlink()
                self.b.ecrire_scn("db_status.out", STATUS_2)
                self.b.ecrire_scn(scn + ".out", self.SORTIE)
                self.b.code(scn, 1)
                for p in self.b.etapes.iterdir():
                    p.unlink()
                code, sortie = self.b.lancer()
                self.assertEqual(code, 1, sortie)
                self.assertIn(f"étape en échec : {nom}", sortie)
                self.verifie(sortie)
                self.sans_application()


class MessagesDeLaRepetitionAuJournal(Cas):
    """Décision de l'auteur (23/12, point 5) : quand la répétition échoue, ses seules lignes de message (ÉCHEC, Refus, ATTENTION, variable absente) sont gardées."""
    MESSAGES = ("ÉCHEC : table non vide dans la copie : flow.issues",
                "Refus : le port 49153 est celui de la vraie base.",
                "ATTENTION : la copie pmzilla-lab-rehearsal-1-2 existe encore ; la supprimer : docker rm -f -v pmzilla-lab-rehearsal-1-2",
                "variable absente : " + NOM_MDP + " (valeur jamais affichée)")
    AUTRES = ("DETAIL:  Key (nom)=(VALEUR-LIGNE-1234) already exists.", "  flow.issues 1234",
              "connexion postgresql://postgres:" + MDP_URL + "@127.0.0.1:5432/pmzilla")

    def test_repetition_en_echec_seules_les_lignes_de_message_vont_a_l_ecran_et_au_journal(self):
        self.b.ecrire_scn("rehearsal_up.out", "\n".join(self.MESSAGES + self.AUTRES) + "\n")
        self.b.code("rehearsal_up", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        for texte, lieu in ((sortie, "sortie"), (self.b.journaux(), "journal")):
            for message in self.MESSAGES:
                self.assertIn(message, texte, f"message absent de {lieu}")
            for parasite in ("VALEUR-LIGNE-1234", "flow.issues 1234", MDP_URL, "postgresql://"):
                self.assertNotIn(parasite, texte, f"{parasite} dans {lieu}")
        self.sans_application()


class InterruptionSansTraceBrute(Cas):
    """F13 : la sortie brute de db.py ne reste jamais dans le dossier des étapes (journaux compris), même si le geste est interrompu pendant db.py."""
    DETAIL = "DETAIL:  Key (nom)=(VALEUR-LIGNE-1234) already exists."

    def faux_uv_qui_s_interrompt(self, sous_commande):
        """Le faux uv imprime un DETAIL puis envoie TERM au processus le plus haut dont la ligne de commande porte le nom du script."""
        texte = (self.b.bin / "uv").read_text(encoding="utf-8")
        cible = f'''  {sous_commande} '''
        self.assertIn(cible, texte)   # sous_commande : « migrate) » ou « status) »
        piege = (f'echo "{self.DETAIL}"; p=$PPID; h=""; while [ "$p" -gt 1 ]; do '
                 'c=$(ps -o command= -p "$p"); case "$c" in *migrations_groupees.zsh*) h=$p;; esac; '
                 'p=$(ps -o ppid= -p "$p" | tr -d " "); done; [ -z "$h" ] || kill -TERM "$h"; sleep 1; exit 1; ')
        texte = texte.replace(cible, cible + piege, 1)
        (self.b.bin / "uv").write_text(texte, encoding="utf-8")

    def verifie(self, code, sortie):
        self.assertEqual(code, 143, sortie)
        self.assertNotIn("VALEUR-LIGNE-1234", sortie)
        fichiers = [p for p in self.b.etapes.iterdir() if p.is_file() and not p.is_symlink()]
        self.assertTrue(fichiers)   # au moins le journal : l'inspection n'est pas vide
        for p in fichiers:
            self.assertNotIn("VALEUR-LIGNE-1234", p.read_text(encoding="utf-8", errors="replace"), p.name)

    def test_f13_interrompu_pendant_db_py_migrate(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.faux_uv_qui_s_interrompt("migrate)")
        code, sortie = self.b.lancer()
        self.verifie(code, sortie)
        self.assertEqual(self.b.lire_ordre().count("db migrate"), 0)   # le piège précède l'écriture de l'ordre : db.py n'a pas fini

    def test_f13_interrompu_pendant_db_py_status(self):
        self.faux_uv_qui_s_interrompt("status)")
        code, sortie = self.b.lancer()
        self.verifie(code, sortie)


class SecoursCopieEpinglee(Cas):
    """F6 : repli du chemin de la copie quand PMZILLA_LAB_PINNED est absent (<parent du workspace>/copie-epinglee)."""

    def test_f6_sans_cle_et_script_dans_copie_epinglee_le_geste_va_jusqu_a_la_confirmation(self):
        secours = self.b.arbre("lab/copie-epinglee")
        code, sortie = self.b.lancer(reponse="n\n", arbre=secours, PMZILLA_LAB_PINNED=None)
        self.assertEqual(code, 5, sortie)
        self.assertEqual(self.b.lire_ordre()[:2], ["copie status", "db status"])

    def test_f6_sans_cle_et_script_ailleurs_code_4_sans_rien_lancer(self):
        code, sortie = self.b.lancer(PMZILLA_LAB_PINNED=None)
        self.assertEqual(code, 4, sortie)
        self.assertEqual(self.b.lire_ordre(), [])

    def test_f6_sans_cle_et_sans_workspace_code_4_sans_rien_lancer(self):
        code, sortie = self.b.lancer(PMZILLA_LAB_PINNED=None, PMZILLA_LAB_WORKSPACE=None)
        self.assertEqual(code, 4, sortie)
        self.assertEqual(self.b.lire_ordre(), [])


class SortiesFiltrees(Cas):
    """F1 : db.py status et migrate sont filtrés dans le script avant le journal : lignes de forme connue seulement, le reste remplacé par un marqueur."""
    LIGNE_DONNEE = "DETAIL:  Key (nom)=(VALEUR-LIGNE-1234) already exists."
    URL = "postgresql://postgres:" + MDP_URL + "@127.0.0.1:5432/pmzilla"
    PARASITES = (LIGNE_DONNEE, "VALEUR-LIGNE-1234", "S3CRET-url-9999", "postgresql://", "127.0.0.1")

    def verifie(self, sortie):
        journal = self.b.journaux()
        for texte, lieu in ((sortie, "sortie"), (journal, "journal")):
            for parasite in self.PARASITES:
                self.assertNotIn(parasite, texte, f"{parasite} dans {lieu}")

    def test_f1_migrate_en_echec_ne_laisse_passer_ni_detail_ni_adresse(self):
        self.b.ecrire_scn("db_status.out", STATUS_3)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\nLa migration {M2} a échoué et a été annulée : boom\n{self.LIGNE_DONNEE}\nconnexion {self.URL}\n")
        self.b.code("migrate", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 6, sortie)
        self.verifie(sortie)
        self.assertIn(f"migration en échec : {M2}", sortie)   # les lignes de forme connue passent
        self.assertIn(f"Appliquée : {M1}", sortie)

    def test_f1_migrate_reussi_filtre_aussi_les_lignes_inconnues(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\nAppliquée : {M2}\n{self.LIGNE_DONNEE}\n{self.URL}\n")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.verifie(sortie)
        self.assertIn(f"Appliquée : {M1}", sortie)

    def test_f1_status_filtre_les_lignes_inconnues_et_laisse_les_lignes_connues(self):
        self.b.ecrire_scn("db_status.out", STATUS_2 + f"{self.LIGNE_DONNEE}\n{self.URL}\n")
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(code, 5, sortie)
        self.verifie(sortie)
        self.assertIn("migrations en attente : 2", sortie)
        self.assertIn(f"En attente : {M1}", sortie)

    def test_f1_status_en_echec_n_imprime_pas_sa_sortie_brute(self):
        self.b.ecrire_scn("db_status.out", f"{self.LIGNE_DONNEE}\n{self.URL}\n")
        self.b.code("db_status", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.verifie(sortie)

    def test_f1_le_fichier_de_sortie_brute_n_est_pas_laisse_dans_le_dossier_des_etapes(self):
        # le journal est lu par la session : la sortie brute de migrate ne doit pas rester dans le dossier d'étape
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\n{self.LIGNE_DONNEE}\n")
        self.b.lancer()
        for p in self.b.etapes.iterdir():
            if p.is_file() and not p.is_symlink():
                self.assertNotIn("VALEUR-LIGNE-1234", p.read_text(encoding="utf-8", errors="replace"), p.name)


class Secrets(Cas):
    def test_aucun_mot_de_passe_ni_adresse_dans_la_sortie_le_journal_ou_les_arguments(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.b.ecrire_scn("migrate.out", f"Appliquée : {M1}\nAppliquée : {M2}\n")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        journal = self.b.journaux()
        self.assertIn("TERMINÉ : migrations_groupees", journal)
        arguments = (self.b.base / "args.log").read_text(encoding="utf-8")
        for secret in SECRETS:
            for lieu, texte in (("sortie", sortie), ("journal", journal), ("arguments", arguments)):
                self.assertNotIn(secret, texte, lieu)
        for texte in (sortie, journal):
            self.assertNotIn("postgresql://", texte)

    def test_le_journal_et_le_bandeau_du_gabarit(self):
        self.b.lancer(reponse="n\n")
        journaux = list(self.b.etapes.glob("migrations_groupees-*.log"))
        self.assertEqual(len(journaux), 1)
        self.assertTrue((self.b.etapes / "migrations_groupees.log").exists())
        self.assertIn("code 5 (ÉCHEC)", journaux[0].read_text(encoding="utf-8"))


class VerrouDeLaCopie(Cas):
    """F15, R-20261210-113 (1) : le geste prend le verrou de la copie (copie_epinglee.sh verrouiller) avant de lire la liste, et le rend à toute sortie."""
    V, D = "copie verrouiller", "copie deverrouiller"

    def rendu(self, code, sortie):
        o = self.b.lire_ordre_complet()
        self.assertEqual(o.count(self.V), 1, (o, sortie))
        self.assertEqual(o.count(self.D), 1, (o, sortie))
        self.assertEqual(o[-1], self.D, (o, sortie))   # rendu en dernier, après toute commande
        self.assertLess(o.index(self.V), o.index("copie status"))
        self.assertFalse(self.b.verrou.exists(), "le verrou est resté posé")
        self.assertNotIn("S3CRET", sortie)

    def test_pris_avant_status_et_avant_la_lecture_de_la_liste_rendu_en_dernier_a_la_reussite(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        o = self.b.lire_ordre_complet()
        self.assertEqual(o[:3], [self.V, "copie status", "verrou present"], o)   # la copie ne peut plus bouger pendant la vérification
        self.assertLess(o.index(self.V), o.index("db status"))
        self.rendu(code, sortie)

    def test_rien_en_attente_rend_le_verrou(self):
        self.b.ecrire_scn("db_status.out", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.rendu(code, sortie)

    def test_verrou_deja_pose_code_11_traite_en_refus_rien_ne_tourne_et_le_verrou_d_autrui_reste(self):
        self.b.verrou.mkdir(parents=True)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 4, sortie)   # refus : même code que « copie non disponible » (4)
        self.assertIn("verrou", sortie)
        self.assertEqual(self.b.lire_ordre_complet(), [], sortie)   # ni status, ni db, ni sauvegarde, et pas de deverrouiller : le verrou n'est pas le sien
        self.assertTrue(self.b.verrou.exists(), "le verrou d'un autre a été retiré")

    def test_rendu_quand_la_copie_est_en_retard(self):
        self.b.code("copie_epinglee", 8)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 4, sortie)
        self.rendu(code, sortie)
        self.assertEqual(self.b.lire_ordre(), ["copie status"])

    def test_rendu_quand_la_confirmation_est_refusee(self):
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(code, 5, sortie)
        self.rendu(code, sortie)

    def test_rendu_quand_une_etape_avant_application_echoue(self):
        self.b.code("db_restore_test", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.rendu(code, sortie)

    def test_rendu_quand_l_etat_de_la_base_est_illisible(self):
        self.b.code("db_status", 1)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 1, sortie)
        self.rendu(code, sortie)

    def test_rendu_quand_la_migration_echoue(self):
        self.b.code("migrate", 1)
        self.b.ecrire_scn("migrate.out", f"La migration {M2} a échoué\n")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 6, sortie)
        self.rendu(code, sortie)

    def test_garde_jusqu_a_la_fin_de_l_application(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        o = self.b.lire_ordre_complet()
        self.assertGreater(o.index(self.D), max(i for i, x in enumerate(o) if x.startswith("db ")))

    def test_pas_de_verrou_pris_quand_le_geste_refuse_avant_la_copie(self):
        for kw, attendu in ((dict(CLAUDECODE="1"), 3), (dict(args=("--vite",)), 2), (dict(arbre=self.b.autre), 4)):
            with self.subTest(attendu):
                code, sortie = self.b.lancer(**kw)
                self.assertEqual(code, attendu, sortie)
                self.assertEqual(self.b.lire_ordre_complet(), [])
                self.assertFalse(self.b.verrou.exists())

    DETAIL = InterruptionSansTraceBrute.DETAIL
    faux_uv_qui_s_interrompt = InterruptionSansTraceBrute.faux_uv_qui_s_interrompt

    def test_rendu_a_l_interruption_pendant_db_py_status(self):
        self.faux_uv_qui_s_interrompt("status)")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 143, sortie)
        self.rendu(code, sortie)

    def test_rendu_a_l_interruption_pendant_db_py_migrate(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        self.faux_uv_qui_s_interrompt("migrate)")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 143, sortie)
        self.rendu(code, sortie)

    # F27 : sortie qui ne passe ni par sortir ni par les pièges INT, TERM, HUP du corps (SIGPIPE) ; une erreur de set -u n'est pas atteignable par l'environnement : HOME est reposé par zsh, ETAPE_DIR et les chemins sont gardés avant la prise
    def test_rendu_a_un_sigpipe_pendant_db_py_status(self):
        self.faux_uv_qui_s_interrompt("status)")
        texte = (self.b.bin / "uv").read_text(encoding="utf-8")
        self.assertIn("kill -TERM", texte)
        (self.b.bin / "uv").write_text(texte.replace("kill -TERM", "kill -PIPE", 1), encoding="utf-8")
        code, sortie = self.b.lancer()
        self.assertEqual(code, 141, sortie)
        self.rendu(code, sortie)

    # F28 : un Ctrl-C de l'auteur envoie INT à tout le groupe de processus, sous-shell de $(…) compris
    def test_ctrl_c_au_groupe_rend_le_verrou_une_seule_fois(self):
        self.b._bin("uv", (self.b.bin / "uv").read_text(encoding="utf-8").split("\n", 1)[1].replace(
            "  status) echo", f'  status) touch "{self.b.base}/en_cours"; sleep 20; echo', 1))
        marque = self.b.base / "en_cours"

        def sonde(cmd, env, reponse):
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, start_new_session=True)
            try:
                for _ in range(300):
                    if marque.exists():
                        break
                    time.sleep(0.1)
                self.assertTrue(marque.exists(), "db.py status n'est jamais arrivé")
                os.killpg(os.getpgid(p.pid), signal.SIGINT)
                sortie, _ = p.communicate(reponse, timeout=60)
            finally:
                if p.poll() is None:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                    p.wait()
            return p.returncode, sortie

        code, sortie = self.b.lancer(sonde=sonde)
        self.assertEqual(code, 130, sortie)
        self.rendu(code, sortie)   # exige un seul deverrouiller, le dernier

    def test_le_journal_dit_le_verrou_pris_et_rendu(self):
        self.b.lancer()
        self.assertIn("verrouiller", self.b.journaux())
        self.assertIn("deverrouiller", self.b.journaux())


class ListeAdmise(Cas):
    """fix/migrations-attente-admises : le test de restauration reste AVANT l'application et recoit la liste exacte de db.py status
    par l'argument --migrations-attente "<noms separes par des espaces>" (R-20261215-87) : seul ecart admis, une migration en attente listee.
    Aucune variable d'environnement n'est lue par l'outil : une variable heritee n'atteint pas l'argument."""

    def _args_recus(self):
        lignes = (self.b.base / "args.log").read_text(encoding="utf-8").splitlines()
        return [l.split("|", 1)[1] for l in lignes if "--migrations-attente" in l and not l.split("|", 1)[1].startswith("up")]

    def test_le_test_de_restauration_recoit_la_liste_exacte_de_db_py_status(self):
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(self._args_recus(), [f"--migrations-attente {M1} {M2}"], sortie)

    def test_la_liste_suit_db_py_status_a_trois_migrations(self):
        self.b.ecrire_scn("db_status.out", STATUS_3)
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(self._args_recus(), [f"--migrations-attente {M1} {M2} {M3}"], sortie)

    def test_le_test_reste_avant_l_application_et_apres_la_lecture_de_l_etat(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        ordre = self.b.lire_ordre()
        self.assertEqual(code, 0, sortie)
        self.assertLess(ordre.index("db status"), ordre.index("restore"))
        self.assertLess(ordre.index("restore"), ordre.index("db migrate"))
        self.assertEqual(self._args_recus(), [f"--migrations-attente {M1} {M2}"])

    def test_une_variable_deja_posee_dans_l_environnement_n_atteint_pas_l_argument(self):
        code, sortie = self.b.lancer(reponse="n\n", DB_RESTORE_MIGRATIONS_ATTENTE="9999_intruse.sql", DB_RESTORE_GESTE="migrations_groupees")
        recus = self._args_recus()
        self.assertEqual(recus, [f"--migrations-attente {M1} {M2}"], sortie)
        self.assertNotIn("9999_intruse.sql", "".join(recus))


class RepetitionRecoitLaListe(Cas):
    """fix/repetition-attente (H1) : la repetition recoit, comme le test de restauration, la liste exacte de db.py status par
    l'argument --migrations-attente "<noms separes par des espaces>" ; la forme de db_rehearsal.sh est "up --migrations-attente <noms>"."""

    def _args_repetition(self):
        lignes = (self.b.base / "args.log").read_text(encoding="utf-8").splitlines()
        return [l.split("|", 1)[1] for l in lignes if l.split("|", 1)[1].startswith("up")]

    def test_la_repetition_recoit_la_liste_exacte_de_db_py_status(self):
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(self._args_repetition(), [f"up --migrations-attente {M1} {M2}"], sortie)

    def test_la_liste_suit_db_py_status_a_trois_migrations(self):
        self.b.ecrire_scn("db_status.out", STATUS_3)
        code, sortie = self.b.lancer(reponse="n\n")
        self.assertEqual(self._args_repetition(), [f"up --migrations-attente {M1} {M2} {M3}"], sortie)

    def test_la_repetition_et_le_test_de_restauration_recoivent_la_meme_liste(self):
        code, sortie = self.b.lancer(reponse="n\n")
        lignes = (self.b.base / "args.log").read_text(encoding="utf-8").splitlines()
        listes = [l.split("--migrations-attente ", 1)[1] for l in lignes if "--migrations-attente" in l]
        self.assertEqual(len(listes), 2, (lignes, sortie))
        self.assertEqual(listes[0], listes[1])

    def test_la_repetition_garde_sa_place_entre_la_sauvegarde_et_l_application(self):
        self.b.ecrire_scn("db_status.out2", STATUS_0)
        code, sortie = self.b.lancer()
        ordre = self.b.lire_ordre()
        self.assertEqual(code, 0, sortie)
        self.assertLess(ordre.index("restore"), ordre.index("rehearsal up"))
        self.assertLess(ordre.index("rehearsal up"), ordre.index("db migrate"))

    def test_la_commande_down_ne_recoit_pas_la_liste(self):
        code, sortie = self.b.lancer(reponse="n\n")
        lignes = (self.b.base / "args.log").read_text(encoding="utf-8").splitlines()
        downs = [l.split("|", 1)[1] for l in lignes if l.split("|", 1)[1].startswith("down")]
        self.assertEqual(downs, ["down"], sortie)

    def test_une_variable_deja_posee_dans_l_environnement_n_atteint_pas_l_argument(self):
        code, sortie = self.b.lancer(reponse="n\n", DB_REHEARSAL_MIGRATIONS_ATTENTE="9999_intruse.sql")
        self.assertEqual(self._args_repetition(), [f"up --migrations-attente {M1} {M2}"], sortie)


ATTENTE_REELLE = ("0055_forbidden_project_lock.sql", "0056_flow_t3_suites_trimestres.sql", "0057_releve_ro_role.sql", "0058_flow_wip_flow_weekly.sql")
ROLE_ABSENT = "Rôle pmzilla_releve_ro : problème : absent de la base"   # forme figée par tests/db/test_restaurer_sans_parallelisme.py
PG_OK = "pg_search : ok (0.0.0)"


def statut(attente=ATTENTE_REELLE, problemes=(ROLE_ABSENT,), pg=PG_OK, compte=None):
    """Sortie de « db.py status » : migrations en attente, lignes de rôles, pg_search, état final (compte des problèmes)."""
    n = compte if compte is not None else len(problemes) + ("problème" in pg)
    lignes = ["Appliquée  : 0054_ancienne.sql", *(f"En attente : {m}" for m in attente), "Rôle pmzilla_flow : ok", *problemes, pg,
              "État : aucun problème." if not n else f"État : {n} problème(s)."]
    return "\n".join(lignes) + "\n"


class RoleDeReleveAbsentAvant0057(Cas):
    """B1 d'Argus (apres-nuit-verte) : avant 0057, db.py status sort en 3 pour le seul rôle pmzilla_releve_ro absent, que 0057 crée.
    Ce cas précis seul est admis (0057 en attente, aucun autre problème) ; le code 3 n'est jamais ignoré en bloc."""

    def setUp(self):
        super().setUp()
        for nom in ATTENTE_REELLE:
            (self.b.pinned / "db" / "migrations" / nom).write_text(f"-- Schéma touché : flow.\nSELECT 'CONTENU-{nom}';\n", encoding="utf-8")

    def avant(self, sortie, code=3):
        self.b.ecrire_scn("db_status.out", sortie)
        self.b.code("db_status", code)
        self.b.ecrire_scn("db_status.out2", statut(attente=(), problemes=()))

    def refuse_avant_application(self, code, sortie):
        self.assertEqual(code, 1, sortie)
        self.sans_application()

    def test_le_seul_role_absent_avec_0057_en_attente_va_jusqu_a_l_application(self):
        self.avant(statut())
        code, sortie = self.b.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn("appliquées : 4", sortie)
        self.assertIn("db migrate", self.b.lire_ordre())

    def test_autre_probleme_en_plus_arrete(self):
        self.avant(statut(problemes=(ROLE_ABSENT, "Rôle pmzilla_mothra : problème : absent de la base")))
        self.refuse_avant_application(*self.b.lancer())

    def test_autre_role_absent_seul_arrete(self):
        self.avant(statut(problemes=("Rôle pmzilla_mothra : problème : absent de la base",)))
        self.refuse_avant_application(*self.b.lancer())

    def test_autre_probleme_du_role_de_releve_arrete(self):
        self.avant(statut(problemes=("Rôle pmzilla_releve_ro : problème : mot de passe rangé mais connexion interdite",)))
        self.refuse_avant_application(*self.b.lancer())

    def test_role_absent_sans_0057_en_attente_arrete(self):
        self.avant(statut(attente=("0058_flow_wip_flow_weekly.sql",)))
        self.refuse_avant_application(*self.b.lancer())

    def test_probleme_de_pg_search_en_plus_arrete(self):
        self.avant(statut(pg="pg_search : problème : extension absente"))
        self.refuse_avant_application(*self.b.lancer())

    def test_compte_de_problemes_superieur_aux_lignes_reconnues_arrete(self):
        self.avant(statut(compte=2))
        self.refuse_avant_application(*self.b.lancer())

    def test_autre_code_que_3_arrete(self):
        self.avant(statut(), code=1)
        self.refuse_avant_application(*self.b.lancer())

    def test_nouveau_probleme_a_la_relecture_avant_application_arrete(self):
        self.avant(statut())
        self.b.ecrire_scn("db_status.out.2", statut(problemes=(ROLE_ABSENT, "Rôle pmzilla_mothra : problème : absent de la base")))
        self.refuse_avant_application(*self.b.lancer())

    def test_role_encore_absent_apres_l_application_reste_non_conforme(self):
        self.avant(statut())
        self.b.ecrire_scn("db_status.out2", statut(attente=()))
        self.b.ecrire_scn("db_status.code.3", "3")   # troisième lecture : l'état final
        code, sortie = self.b.lancer()
        self.assertEqual(code, 6, sortie)


# The public edition ships this script with a workshop.json made from a template: this class does not depend on either settings file.
# The product's own file test_product_simulation.py runs the tool as a user would, with the real workshop.json.
REGLAGES_SIMULATION = {"password_prefix": NOM_MDP,
                       "password_variables": [NOM_MDP, NOM_MDP + "_PMZILLA_FLOW", NOM_MDP + "_PMZILLA_FLOW_VIEWS"],
                       "launcher_process": "tests/run_all.sh",
                       "container_filters": ["pmzilla-ci-", "pmzilla-lab-test-db"],
                       "container_label": "conteneur de preuve ou de dbtest",
                       "rehearsal_script": "db_rehearsal.sh",
                       "clearance_tool": "tools/clearance_masquage.py",
                       "image_file": "docker-compose.yml",
                       "throwaway_server": "pmzilla-lab-simulation"}
APPEL_SIMULATION = "import json, sys; sys.path.insert(0, sys.argv[1]); import simulation_geste as s; sys.exit(s.simuler(sys.argv[2], json.loads(sys.argv[3])))"


class Simulation(unittest.TestCase):
    def test_la_simulation_dit_verte_sur_le_script(self):
        self.assertTrue(SCRIPT.exists(), "tools/etapes/migrations_groupees.zsh absent")
        # Faux pgrep et docker vides : le contrôle « agents » ne dépend pas de l'état de la machine (run_all en cours compris).
        with tempfile.TemporaryDirectory() as t:
            fauxbin = Path(os.path.realpath(t))
            for nom, corps in (("pgrep", "#!/bin/sh\nexit 1\n"), ("docker", "#!/bin/sh\nexit 0\n")):
                (fauxbin / nom).write_text(corps, encoding="utf-8")
                (fauxbin / nom).chmod(0o755)
            env = {"PATH": f"{fauxbin}:{PATH_SYSTEME}", "HOME": tempfile.gettempdir(), "LC_ALL": "C"}
            r = subprocess.run(["python3", "-I", "-B", "-c", APPEL_SIMULATION, str(RACINE / "tools"), str(SCRIPT), json.dumps(REGLAGES_SIMULATION)],
                               capture_output=True, text=True, env=env, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("simulation : verte", r.stdout)


if __name__ == "__main__":
    unittest.main()
