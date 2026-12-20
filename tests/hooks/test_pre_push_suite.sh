#!/bin/sh
# Test du hook pre-push après le retrait de la porte suite (change test-strategy-old-removal, décision de l'auteur R-20261212-99) : une avance rapide de main dont la plage a un ensemble
# avec phase base ou bout en bout n'a plus de preuve à porter dans le hook (ci/preuves-index, ligne du train, empreinte de branche : plus lus). Le hook ne lance rien, ne lit rien
# de ces preuves ; la porte de pousser_main.sh décide seule. Les assertions de la preuve de la porte suite sont retirées (suite shell, hors du compte de test_comptes).
# Le fichier garde son nom et sa suite (pre-push-suite) : l'inscription dans tests/suites_shell.txt, tests/suites_mac.txt et tests/run_all/test_run_all.py reste vraie.
# Lancement à la main : sh tests/hooks/test_pre_push_suite.sh
set -u
unset PMZILLA_SKIP_GREEN_CHECK PRE_PUSH_RUNNER PMZILLA_NOMS CLAUDECODE
hook="$(cd "$(dirname "$0")/../../tools/hooks" && pwd)/pre-push"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/listes"
printf '# liste fictive\nVexillonia\n' > "$tmp/listes/noms-sensibles.txt"
printf 'referential_teams:\n- name: Quarkonaute Sud\n  jira_team_ids: []\ncatalogue_teams: []\n' > "$tmp/listes/equipes-lisibles.yaml"
export PMZILLA_LAB_SENSITIVE_NAMES="$tmp/listes/noms-sensibles.txt"
dl="$tmp/donnees"; mkdir -p "$dl/ci"; export PMZILLA_LAB_DATA="$dl"
git init -q --bare "$tmp/distant.git"
git init -q -b main "$tmp/depot" && cd "$tmp/depot" || exit 1
git config user.email t@example.org && git config user.name test
git remote add origin "$tmp/distant.git"
ln -sf "$hook" .git/hooks/pre-push
ok=0; ko=0
verifie() { desc=$1; attendu=$2; shift 2; sortie=$("$@" 2>&1); code=$?
  if [ "$code" -eq "$attendu" ]; then echo "ok : $desc"; ok=$((ok+1)); else echo "ECHEC : $desc (code $code, attendu $attendu) $sortie"; ko=$((ko+1)); fi; }
commit() { mkdir -p "$(dirname "$1")"; echo "$2" > "$1"; git add "$1"; git commit -q --no-verify -m "$2"; }
echo "echo lance > $tmp/lance; echo rouge; exit 1" > "$tmp/rouge.sh"
pousse() { env PRE_PUSH_RUNNER="sh $tmp/rouge.sh" git push -q origin main; }

commit tools/outil_a.py "x = 1"
verifie "suite : structure de base, aucune preuve : acceptée" 0 pousse
commit tests/e2e/test_a.py "x = 2"
verifie "suite : plage avec phase de bout en bout, aucune ligne d'index ni du train : acceptée (le hook ne lit plus ces preuves)" 0 pousse
commit tests/hooks/test_a.py "x = 3"
verifie "suite : plage avec une suite du Mac, aucune empreinte de branche : acceptée" 0 pousse
verifie "suite : aucun lanceur n'a tourné" 1 test -e "$tmp/lance"
printf '%s\tcle\tidentifiants_personnels\tbase:aucune\te2e:non\n' "$(git rev-parse 'HEAD^{tree}')" > "$dl/ci/preuves-index"
commit tools/outil_b.py "x = 4"
verifie "suite : une ligne d'index partielle ne change rien (ni refus ni lecture) : acceptée" 0 pousse
grep -v '^[[:space:]]*#' "$hook" > "$tmp/hook-code"
verifie "suite : le code du hook ne nomme plus la porte suite" 1 grep -q -e '--suite' -e 'preuves-index' -e 'preuves-train' "$tmp/hook-code"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
