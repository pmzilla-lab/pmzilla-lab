#!/bin/sh
# Test du hook pre-push après le retrait de l'ancien (change test-strategy-old-removal, design D4, tâche 2.5) : le contrôle des noms sensibles remplace la garde de noms
# de tools/train_auto.py : toute poussée de main, même d'un arbre déjà prouvé, même avec PMZILLA_SKIP_GREEN_CHECK, refuse un nom sensible dans un message qui part,
# sans fichier ni outil du train. Dépôt Git temporaire, remote nu temporaire, liste et extrait fictifs (noms inventés) : jamais la vraie liste.
# Lancement à la main : sh tests/retrait_ancien/test_pre_push_noms_main.sh
# Suite shell retrait_ancien (tests/suites_shell.txt, propre au Mac : tests/suites_mac.txt) : sélectionnée seulement par la branche du lot (D10), jamais par la suite hooks.
set -u
unset PMZILLA_SKIP_GREEN_CHECK PRE_PUSH_RUNNER PMZILLA_NOMS CLAUDECODE
hook="$(cd "$(dirname "$0")/../../tools/hooks" && pwd)/pre-push"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
NOM="Vexillonia"
mkdir -p "$tmp/listes" "$tmp/donnees/ci"
printf '# liste fictive\n%s\n' "$NOM" > "$tmp/listes/noms-sensibles.txt"
printf 'referential_teams: []\ncatalogue_teams: []\n' > "$tmp/listes/equipes-lisibles.yaml"
export PMZILLA_LAB_SENSITIVE_NAMES="$tmp/listes/noms-sensibles.txt" PMZILLA_LAB_DATA="$tmp/donnees"
git init -q --bare "$tmp/distant.git"
git init -q -b main "$tmp/depot" && cd "$tmp/depot" || exit 1
git config user.email t@example.org && git config user.name test
git remote add origin "$tmp/distant.git"
ln -sf "$hook" .git/hooks/pre-push
ok=0; ko=0
verifie() { desc=$1; attendu=$2; shift 2; sortie=$("$@" 2>&1); code=$?
  if [ "$code" -eq "$attendu" ]; then echo "ok : $desc"; ok=$((ok+1)); else echo "ECHEC : $desc (code $code, attendu $attendu) $sortie"; ko=$((ko+1)); fi; }
vert() { git rev-parse --git-path pmzilla-run-all-ok; }
valide() { echo "$1" > f.md; git add f.md; git commit -q --no-verify -m "$2"; }
contient() { case "$1" in *"$2"*) return 0;; *) return 1;; esac; }

valide un "propre"
git rev-parse 'HEAD^{tree}' > "$(vert)"
verifie "main : message propre, arbre prouvé : part" 0 git push -q origin main

valide deux "ajoute la vue de $NOM"
git rev-parse 'HEAD^{tree}' > "$(vert)"
verifie "main : nom sensible dans un message qui part, arbre prouvé : refusé" 1 git push -q origin main
refus=$(git push -q origin main 2>&1)
contient "$refus" "nom sensible"; verifie "main : le refus dit « nom sensible »" 0 test $? -eq 0
contient "$refus" "$NOM"; verifie "main : le nom n'est jamais imprimé" 1 test $? -eq 0
verifie "main : PMZILLA_SKIP_GREEN_CHECK=1 ne lève pas le refus des noms" 1 env PMZILLA_SKIP_GREEN_CHECK=1 git push -q origin main
verifie "main : le dépôt jetable n'a ni outil ni fichier du train (tools/ absent)" 1 test -e tools

git reset -q --hard HEAD~1
valide trois "propre bis"
git rev-parse 'HEAD^{tree}' > "$(vert)"
verifie "main : après correction du message, part" 0 git push -q origin main

# le crochet lui-même ne lit plus la preuve légère du train (--legere) : seul le texte de la poussée par les deux enveloppes remplace (design D3, hook « unchanged beyond the removal of --legere »)
verifie "le crochet ne nomme plus preuve_arbre.py --legere" 1 grep -q -e '--legere' "$hook"
verifie "le crochet ne nomme plus un outil du train" 1 grep -q -e 'train_auto' -e 'train_ready' -e 'finish_train' "$hook"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
