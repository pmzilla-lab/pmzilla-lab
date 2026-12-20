#!/bin/sh
# Test du hook pre-push après le retrait de l'ancien (change test-strategy-old-removal, décision de l'auteur R-20261212-99) : le hook ne garde que le contrôle des noms
# sensibles dans les messages qui partent ; pour main, la porte de pousser_main.sh décide seule. Dépôt Git temporaire avec un remote nu temporaire ; liste et extrait des équipes
# fictifs (noms inventés, PMZILLA_LAB_SENSITIVE_NAMES), jamais la vraie liste.
# Retrait (shell, hors du compte de test_comptes) : les assertions sur l'empreinte complète, le lanceur factice, les preuves du conteneur, légère, courte et suite, la voie allégée
# et le repli du lanceur complet partent avec ce que le hook ne fait plus ; test_pre_push_suite.sh est réduit à un cas (la porte suite n'existe plus). Détail : brouillons/ts-retrait-ancien/penelope-1212-chutes.md.
# Renforcé : tout le bloc des noms est gardé, et un bloc neuf prouve que le hook ne lance plus run_all et n'exige plus aucune preuve.
# Lancement à la main : sh tests/hooks/test_pre_push.sh
set -u
unset PMZILLA_SKIP_GREEN_CHECK PRE_PUSH_RUNNER PMZILLA_NOMS
unset CLAUDECODE   # le marqueur de session n'est pas hérité : la suite passe aussi bien dans une session qu'au Terminal
hook="$(cd "$(dirname "$0")/../../tools/hooks" && pwd)/pre-push"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
NOM="Vexillonia"; EQUIPE="Quarkonaute Sud"
mkdir -p "$tmp/listes"
printf '# liste fictive\n%s\n' "$NOM" > "$tmp/listes/noms-sensibles.txt"
printf 'referential_teams:\n- name: %s\n  jira_team_ids: []\ncatalogue_teams: []\n' "$EQUIPE" > "$tmp/listes/equipes-lisibles.yaml"
export PMZILLA_LAB_SENSITIVE_NAMES="$tmp/listes/noms-sensibles.txt"
# dossier de données fictif et vide : jamais le vrai ~/.pmzilla-lab
export PMZILLA_LAB_DATA="$tmp/donnees-fictives"; mkdir -p "$PMZILLA_LAB_DATA/ci"
git init -q --bare "$tmp/distant.git"
git init -q -b main "$tmp/depot" && cd "$tmp/depot" || exit 1
git config user.email t@example.org && git config user.name test
git remote add origin "$tmp/distant.git"
ln -sf "$hook" .git/hooks/pre-push
ok=0; ko=0
verifie() { # description code-attendu ; reste : commande
  desc=$1; attendu=$2; shift 2
  sortie=$("$@" 2>&1); code=$?
  if [ "$code" -eq "$attendu" ]; then echo "ok : $desc"; ok=$((ok+1)); else echo "ECHEC : $desc (code $code, attendu $attendu) $sortie"; ko=$((ko+1)); fi
}
valide() { echo "$1" > f.md; git add f.md; git commit -q --no-verify -m "$1"; }   # le commit sans hook : le test porte sur pre-push
distant_main() { git --git-dir="$tmp/distant.git" rev-parse main; }
contient() { case "$1" in *"$2"*) return 0;; *) return 1;; esac; }

# --- le hook ne lance plus run_all et n'exige plus aucune preuve (R-20261212-99) : un témoin laissé par tout lanceur ou par un faux tests/run_all.sh du dépôt
echo "echo lance > $tmp/lance; echo rouge; exit 1" > "$tmp/rouge.sh"
mkdir -p tests; printf '#!/bin/sh\necho lance > %s/lance-run-all\nexit 1\n' "$tmp" > tests/run_all.sh; git add tests/run_all.sh
valide un
verifie "main : aucune empreinte, aucune preuve, lanceur rouge fourni : accepté (la porte de pousser_main décide seule)" 0 env PRE_PUSH_RUNNER="sh $tmp/rouge.sh" git push -q origin main
verifie "main : le lanceur PRE_PUSH_RUNNER n'a pas tourné" 1 test -e "$tmp/lance"
verifie "main : tests/run_all.sh du dépôt n'a pas tourné" 1 test -e "$tmp/lance-run-all"
valide deux; echo sale > f.md
verifie "main : arbre sale, sans empreinte : accepté (aucune exigence d'arbre propre)" 0 git push -q origin main
verifie "main : arbre sale : run_all n'a pas tourné" 1 test -e "$tmp/lance-run-all"
git checkout -q -- f.md
inconnu=1234567890123456789012345678901234567890
sortie=$(printf 'refs/heads/main %s refs/heads/main %s\n' "$inconnu" 0000000000000000000000000000000000000000 | PRE_PUSH_RUNNER="sh $tmp/rouge.sh" sh "$hook" origin x 2>&1); code=$?
case "$sortie" in *"exécution complète"*) echo "ECHEC : aucune phrase de preuve attendue"; ko=$((ko+1));; *) echo "ok : aucune phrase de preuve dans les sorties du hook"; ok=$((ok+1));; esac
verifie "PMZILLA_SKIP_GREEN_CHECK n'a plus d'objet : main part sans lui" 0 env -u PMZILLA_SKIP_GREEN_CHECK git push -q origin main
grep -v '^[[:space:]]*#' "$hook" > "$tmp/hook-code"   # le code du hook, sans ses commentaires (qui racontent ce qui est retiré)
for motif in run_all PRE_PUSH_RUNNER preuve_arbre pmzilla-run-all-ok pmzilla-run-branch-ok pmzilla-main-validated pmzilla-light-ok preuves-index preuves-train legere; do
  verifie "le texte du hook ne nomme plus « $motif »" 1 grep -q -e "$motif" "$tmp/hook-code"
done
verifie "le hook garde le contrôle des noms (commit_names_scan.py)" 0 grep -q commit_names_scan.py "$hook"

# --- noms sensibles dans les messages des commits qui partent (fix/sorties-et-masquage, point 3) : toute référence poussée, plage
# distant..local (ou tous les commits absents du distant pour une nouvelle référence) ; refus avec le compte et les SHA courts, jamais le nom ;
# fermé par défaut sans liste ; PMZILLA_SKIP_GREEN_CHECK ne lève pas ce refus.
contient() { case "$1" in *"$2"*) return 0;; *) return 1;; esac; }
git checkout -q -B noms "$(distant_main)"
valide "propre avant"
echo n > n.md; git add n.md; git commit -q --no-verify -m "ajoute la vue de $NOM"
touche=$(git rev-parse --short HEAD)
verifie "noms : branche de travail, nom dans un message qui part : refusé" 1 git push -q origin noms
refus=$(git push -q origin noms 2>&1)   # pas « sortie » : verifie() l'écrase
contient "$refus" "$touche"; verifie "noms : le SHA court du commit touché est donné" 0 test $? -eq 0
contient "$refus" "2 commit(s) lu(s), 1 dont le message contient un nom"; verifie "noms : le compte est donné" 0 test $? -eq 0
contient "$refus" "pre-push : push refusé"; verifie "noms : le refus est dit" 0 test $? -eq 0
contient "$refus" "$NOM"; verifie "noms : le nom n'est jamais imprimé" 1 test $? -eq 0
contient "$refus" "ajoute la vue"; verifie "noms : le message n'est jamais imprimé" 1 test $? -eq 0
verifie "noms : PMZILLA_SKIP_GREEN_CHECK=1 ne lève pas le refus des noms" 1 env PMZILLA_SKIP_GREEN_CHECK=1 git push -q origin noms
git tag t-noms
verifie "noms : étiquette sur un commit touché absent du distant : refusée" 1 git push -q origin refs/tags/t-noms
git tag -d t-noms >/dev/null
git push -q --no-verify origin noms   # le commit touché arrive sur le distant sans crochet : il n'est plus « qui part »
valide "suite propre"
verifie "noms : commit touché déjà sur le distant, pas recompté : accepté" 0 git push -q origin noms
git checkout -q -b noms2
verifie "noms : nouvelle branche sans commit absent du distant : acceptée" 0 git push -q origin noms2
echo e > e.md; git add e.md; git commit -q --no-verify -m "revue de l'équipe $EQUIPE"
verifie "noms : nom de l'extrait des équipes dans un message qui part : refusé" 1 git push -q origin noms2
refus=$(git push -q origin noms2 2>&1)
contient "$refus" "$touche"; verifie "noms : le commit déjà sur le distant n'est pas recompté" 1 test $? -eq 0
contient "$refus" "1 commit(s) lu(s), 1 dont"; verifie "noms : seul le commit qui part est lu" 0 test $? -eq 0
contient "$refus" "Quarkonaute"; verifie "noms : le nom de l'extrait n'est jamais imprimé" 1 test $? -eq 0
git reset -q --hard HEAD~1
git checkout -q -b noms3
echo m > m.md; git add m.md; git commit -q --no-verify -m "mot collé ${NOM}x seulement"
verifie "noms : nom collé à une lettre, pas un nom entier : nouvelle branche acceptée" 0 git push -q origin noms3
mv "$tmp/listes/noms-sensibles.txt" "$tmp/listes/absente.txt"
valide "neutre sans liste"
verifie "noms : liste absente : refusé (fermé par défaut)" 1 git push -q origin noms3
refus=$(git push -q origin noms3 2>&1)
contient "$refus" "liste des noms sensibles absente"; verifie "noms : liste absente : le refus le dit" 0 test $? -eq 0
verifie "noms : suppression d'une branche distante, rien ne part : aucun contrôle" 0 git push -q origin :noms2
mv "$tmp/listes/absente.txt" "$tmp/listes/noms-sensibles.txt"
verifie "noms : liste revenue : accepté" 0 git push -q origin noms3
# revue Opus, point 1 : le message d'une étiquette annotée part aussi (git log pèle jusqu'au commit, qui est propre)
git tag -a t-annotee -m "version de $NOM"
verifie "noms : étiquette annotée dont le message porte un nom : refusée" 1 git push -q origin refs/tags/t-annotee
refus=$(git push -q origin refs/tags/t-annotee 2>&1)
contient "$refus" "étiquette annotée"; verifie "noms : étiquette annotée : le refus le dit" 0 test $? -eq 0
contient "$refus" "$NOM"; verifie "noms : étiquette annotée : le nom n'est jamais imprimé" 1 test $? -eq 0
git tag -d t-annotee >/dev/null
git tag -a t-propre -m "version propre"
verifie "noms : étiquette annotée propre : acceptée" 0 git push -q origin refs/tags/t-propre
# revue Opus, point 5 : distant donné par adresse (aucune référence de suivi) : le sommet distant connu est exclu, et le hook le dit
valide "par adresse"
refus=$(git push -q "$tmp/distant.git" noms3 2>&1); code_adresse=$?
verifie "noms : distant par adresse, branche existante : seule la plage distant..local est lue, accepté" 0 test "$code_adresse" -eq 0
contient "$refus" "distant donné par adresse"; verifie "noms : distant par adresse : le hook le dit" 0 test $? -eq 0
git checkout -q -b noms4
valide "nouvelle par adresse"
verifie "noms : distant par adresse, nouvelle branche : tout l'historique est relu, l'ancien commit touché refuse" 1 git push -q "$tmp/distant.git" noms4
# revue Opus, point 7 : plusieurs références dans un seul push, l'entrée du crochet n'est pas avalée par l'outil (la seconde est contrôlée)
git checkout -q -b noms5 noms3
echo p > p.md; git add p.md; git commit -q --no-verify -m "propre cinq"
git checkout -q -b noms6
echo q > q.md; git add q.md; git commit -q --no-verify -m "six cite $NOM"
verifie "noms : deux références poussées ensemble, la seconde touchée : refusé" 1 git push -q origin noms5 noms6
git checkout -q main

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
