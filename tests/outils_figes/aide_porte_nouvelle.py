"""
Aide commune des tests de la branche fix/porte-nouvelle (décision de l'auteur du 12/12 12:33, R-20261212-31 et -33) : les doublures des outils que les deux enveloppes lisent dans la copie figée en plus
de ceux des bancs existants. Aucun banc existant n'est modifié : les tests de cette branche posent eux-mêmes ces fichiers (les bancs existants, eux, devront les poser : voir le rapport de Pénélope).

  - refus_tronc.py desserre --repo <depot> --base <base> --tip <sommet> --json : {"format": 1, "listes": [...], "garde_jira": [...], "raison": null|texte} ; code 0 rien, 1 au moins un élément ou un calcul impossible ;
  - finish_lock.sh : le VRAI module du verrou de fin (tools/finish_lock.sh), copié tel quel : c'est le format du verrou (dossier pmzilla-fin-en-cours, fichiers pid, debut, branche, jeton) ;
  - porte_masquage.py verifier <branche> [--json] : doublure de la porte du masquage au contrat du vrai outil : sortie JSON {"format": 1, "branche", "sommet", "etat": "conforme"|"refuse"|"impossible", ...},
    code 0 conforme, 1 refusée, 4 impossible ; elle note l'état du verrou de fin qu'elle voit (vivant | mort | absent) ; porte-code.txt choisit le code, porte-sommet.txt remplace le sommet nommé.
"""
import json
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

VIDE = {"format": 1, "listes": [], "garde_jira": [], "raison": None}
REFUS_TRONC = '''import json, os, sys
aux = {aux!r}
argv = sys.argv[1:]
with open(os.path.join(aux, "appels.jsonl"), "a") as f:
    f.write(json.dumps({{"outil": "refus_tronc.py", "argv": argv, "cwd": os.path.realpath(os.getcwd()), "isole": bool(sys.flags.isolated)}}) + "\\n")
p = os.path.join(aux, "rep-refus_tronc.json")
rep = json.load(open(p)) if os.path.exists(p) else {{"code": 0, "stdout": {vide!r}}}
sys.stdout.write(rep["stdout"])
sys.exit(rep["code"])
'''
PORTE = '''import json, os, subprocess, sys
AUX = {aux!r}
with open(AUX + "/appels.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({{"outil": "porte_masquage.py", "argv": sys.argv[1:], "cwd": os.getcwd(), "isole": sys.flags.isolated}}) + "\\n")
d = {ws!r} + "/.git/pmzilla-fin-en-cours"
etat = "absent"
if os.path.isdir(d):
    etat = "mort"
    try:
        os.kill(int(open(d + "/pid").read().strip()), 0)
        etat = "vivant"
    except Exception:
        pass
with open(AUX + "/verrou-porte.txt", "a") as f:
    f.write(etat + "\\n")
c = AUX + "/porte-code.txt"
code = int(open(c).read()) if os.path.exists(c) else 0
branche = sys.argv[2] if len(sys.argv) > 2 else ""
s = AUX + "/porte-sommet.txt"
sommet = open(s).read().strip() if os.path.exists(s) else subprocess.run(["git", "rev-parse", "refs/heads/" + branche], capture_output=True, text=True).stdout.strip()
print(json.dumps({{"format": 1, "branche": branche, "sommet": sommet, "etat": {{0: "conforme", 1: "refuse"}}.get(code, "impossible"), "raisons": [], "impossible": None, "comparaison": None}}))
sys.exit(code)
'''


# Doublure UNIQUE du lecteur de la plage du masquage (clearance_masquage.py masking-range) ; change test-strategy-switchover-follow-up, D1.
# Réponse et code lus dans aux/rep-clearance_masquage.json (défaut : aucun chemin, code 0), un appel par ligne dans aux/appels.jsonl avec ses arguments et l'indicateur d'isolation (python -I).
PLAGE_VIDE = {"code": 0, "stdout": json.dumps({"format": 1, "paths": []})}
CLEARANCE_PLAGE = '''import json, os, sys
aux = {aux!r}
with open(os.path.join(aux, "appels.jsonl"), "a") as f:
    f.write(json.dumps({{"outil": "clearance_masquage", "argv": sys.argv[1:], "cwd": os.path.realpath(os.getcwd()), "isole": bool(sys.flags.isolated)}}) + "\\n")
p = os.path.join(aux, "rep-clearance_masquage.json")
rep = json.load(open(p)) if os.path.exists(p) else {defaut!r}
sys.stdout.write(rep["stdout"])
sys.exit(rep["code"])
'''


def poser_lock(banc):
    shutil.copy(RACINE / "tools" / "finish_lock.sh", banc.figes / "copie" / "tools" / "finish_lock.sh")


def poser_pousser_main(banc):
    """Ce que pousser_main.sh lit en plus dans la copie figée : refus_tronc.py (doublure) et finish_lock.sh (le vrai) ; relevé refait."""
    banc.ecrire(banc.figes / "copie" / "tools" / "refus_tronc.py", REFUS_TRONC.format(aux=str(banc.aux), vide=json.dumps(VIDE)))
    poser_lock(banc)
    banc.ecrire(banc.figes / "copie" / "tools" / "clearance_masquage.py", CLEARANCE_PLAGE.format(aux=str(banc.aux), defaut=PLAGE_VIDE))
    banc.releve()


def repondre_refus_tronc(banc, code, stdout):
    (banc.aux / "rep-refus_tronc.json").write_text(json.dumps({"code": code, "stdout": stdout}), encoding="utf-8")


def repondre_plage_masquage(banc, code=0, chemins=(), stdout=None):
    """Ce que la doublure du lecteur de la plage du masquage répond au prochain appel (défaut : aucun chemin, code 0)."""
    sortie = json.dumps({"format": 1, "paths": list(chemins)}) if stdout is None else stdout
    (banc.aux / "rep-clearance_masquage.json").write_text(json.dumps({"code": code, "stdout": sortie}), encoding="utf-8")


def reponse_tronc(listes=(), garde_jira=(), raison=None, **autres):
    return json.dumps({"format": 1, "listes": list(listes), "garde_jira": list(garde_jira), "raison": raison, **autres})
