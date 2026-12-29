"""Les migrations de la CI locale et de l'e2e chargent une liste interdite fictive (change jira-flow-forbidden-project-lock, revue d'Argus, constat P2).

La migration du verrou exige la liste `forbidden_projects` des réglages de flux (code 6 sinon). Dans le conteneur il n'y a pas de Flux-Lab/flux.yaml, et sur
le Mac le chemin par défaut est le fichier de l'auteur : les deux chemins de migration de la preuve donnent donc eux-mêmes un fichier fictif
(clé SUPX seule) par PMZILLA_LAB_FLOW_CONFIG, sur le modèle de mothra/server/test/db/base-jetable.ts :

  - `ms_arbre` de tools/ci_local.sh (mesure du masquage, texte intérieur du conteneur) ;
  - `e2e_migrer` de tools/e2e_steps.sh (appelé avec E2E_VARIABLES_BASE vide : l'étape porte la variable, pas l'appelant).

Aucun uv réel, aucune base, aucun Docker : un faux `uv` note la variable et le dossier de travail de chaque appel. L'environnement de départ ne porte
pas PMZILLA_LAB_FLOW_CONFIG : la variable vient de l'étape. Le fichier doit se lire par le lecteur commun et valoir exactement SUPX.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flux_config  # noqa: E402

FAUX_UV = """#!/bin/bash
echo "ARGS=$*|FLOW=${PMZILLA_LAB_FLOW_CONFIG-<absente>}|CWD=$PWD" >> "$FAUX_UV_LOG"
case "$*" in
  *masked-cell-keys*) for i in 0 1 2 3 4 5 6 7 8 9; do if [ "$i" -lt 3 ]; then s=masquee; else s=publiee; fi; echo "cle v_fictive col$i ab$i $s"; done ;;
  *flow_views.py*) echo "view v_fictive: 3 masked cells out of 10, 2 published" ;;
esac
exit 0
"""


def lancer(script):
    """Exécute un script bash avec un faux uv en tête du PATH ; rend (code, erreur, lignes du journal du faux uv)."""
    with tempfile.TemporaryDirectory() as dossier:
        bin_ = Path(dossier) / "bin"
        bin_.mkdir()
        faux = bin_ / "uv"
        faux.write_text(FAUX_UV, encoding="utf-8")
        faux.chmod(0o755)
        journal = Path(dossier) / "journal"
        journal.write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "PMZILLA_LAB_FLOW_CONFIG"}
        env.update(PATH=f"{bin_}:{env.get('PATH', '')}", FAUX_UV_LOG=str(journal))
        fini = subprocess.run(["bash", "-c", script], cwd=RACINE, env=env, capture_output=True, text=True, timeout=60)
        return fini.returncode, fini.stderr, journal.read_text(encoding="utf-8").splitlines()


def appel_de_migration(lignes):
    migrations = [l for l in lignes if "tools/db.py migrate" in l]
    return migrations


class ListeFictive(unittest.TestCase):
    def verifier(self, lignes):
        migrations = appel_de_migration(lignes)
        self.assertEqual(len(migrations), 1, lignes)
        champs = dict(c.split("=", 1) for c in migrations[0].split("|"))
        self.assertNotEqual(champs["FLOW"], "<absente>", "la migration ne reçoit pas PMZILLA_LAB_FLOW_CONFIG")
        chemin = Path(champs["FLOW"])
        if not chemin.is_absolute():
            chemin = Path(champs["CWD"]) / chemin
        self.assertTrue(chemin.is_file(), "le fichier de réglages fictifs n'existe pas à l'appel de la migration")
        self.assertEqual(flux_config.forbidden_from_file(chemin), ("SUPX",))
        self.assertNotEqual(chemin.name + chemin.parent.name, "flux.yamlFlux-Lab", "le fichier de l'auteur est donné aux migrations")

    def test_e2e_migrer_donne_une_liste_fictive(self):
        code, erreur, lignes = lancer(". tools/e2e_steps.sh; e2e_retraits; E2E_VARIABLES_BASE=(); e2e_migrer")
        self.assertEqual((code, erreur), (0, ""))
        self.verifier(lignes)

    def test_ms_arbre_donne_une_liste_fictive(self):
        texte = (RACINE / "tools" / "ci_local.sh").read_text(encoding="utf-8")
        trouve = re.search(r"^ms_arbre\(\) \{.*?^\}$", texte, re.S | re.M)
        self.assertIsNotNone(trouve, "ms_arbre introuvable dans tools/ci_local.sh")
        script = ("ms_sql() { cat > /dev/null; }; MS_BASE_ENV=(); MS_RESET_PY=x; MS_ROLES_PY=y\n" + trouve.group(0)
                  + '\nms_arbre "$PWD"\n')
        code, erreur, lignes = lancer(script)
        self.assertEqual(code, 0, erreur)
        self.verifier(lignes)


if __name__ == "__main__":
    unittest.main()
