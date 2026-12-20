#!/bin/sh
# Le hook pre-commit ne garde que les contrôles rapides (noms, secrets, format) : plus aucune empreinte de lancement ni preuve d'arbre exigée (test-strategy-old-removal,
# décision de l'auteur du 12/12 13:32 ; la preuve est celle des enveloppes et de la nuit). Dépôt Git temporaire, hook installé, liste de noms factice.
# Lancement à la main : sh tests/hooks/test_pre_commit_green.sh
set -u
unset PMZILLA_SKIP_GREEN_CHECK
unset CLAUDECODE   # R-20261026-06 : le marqueur de session n'est pas hérité ; les cas de session le posent eux-mêmes
hook="$(cd "$(dirname "$0")/../../tools/hooks" && pwd)/pre-commit"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
cd "$tmp" || exit 1
git init -q -b main . && git config user.email t@example.org && git config user.name test
mkdir -p .git/hooks && ln -sf "$hook" .git/hooks/pre-commit
printf 'NomFactice\n' > "$tmp/noms.txt"   # liste factice : sans liste, le garde-fou des noms refuse (R-47)
export PMZILLA_NOMS="$tmp/noms.txt"
ok=0; ko=0
verifie() { # description commande-attendue-en-échec|succès (0/1) ; reste : commande
  desc=$1; attendu=$2; shift 2
  sortie=$("$@" 2>&1); code=$?
  if [ "$code" -eq "$attendu" ]; then echo "ok : $desc"; ok=$((ok+1)); else echo "ECHEC : $desc (code $code, attendu $attendu) $sortie"; ko=$((ko+1)); fi
}
vert() { git rev-parse --git-path pmzilla-run-all-ok; }
cible() { git rev-parse --git-path pmzilla-run-targeted-ok; }
sans_message() { # description : le refus ne parle plus d'un lancement de tests
  desc=$1; shift
  sortie=$("$@" 2>&1)
  if printf '%s' "$sortie" | grep -q "run_all"; then echo "ECHEC : $desc (la sortie cite encore run_all) $sortie"; ko=$((ko+1)); else echo "ok : $desc"; ok=$((ok+1)); fi
}

echo un > f.md; git add f.md
verifie "main, sans aucune empreinte : le commit est accepté" 0 git commit -q -m t
echo deux > f.md; git add f.md; git write-tree > "$(vert)"; echo trois > f.md; git add f.md
verifie "main, empreinte complète périmée : sans effet, accepté" 0 git commit -q -m t
echo quatre > f.md; git add f.md; git write-tree > "$(cible)"; echo cinq > f.md; git add f.md
verifie "main, empreinte ciblée d'un autre index : sans effet, accepté" 0 git commit -q -m t
echo six > f.md
verifie "commit -a, sans empreinte : accepté" 0 git commit -q -a -m t
git checkout -q -b travail
echo sept > f.md; git add f.md
verifie "branche de travail, sans empreinte : accepté" 0 git commit -q -m t
echo huit > f.md; git add f.md
verifie "branche de travail, sans PMZILLA_SKIP_GREEN_CHECK : aucun refus à lever" 0 env -u PMZILLA_SKIP_GREEN_CHECK git commit -q -m t
echo neuf > f.md; git add f.md
git checkout -q --detach
verifie "tête détachée, sans empreinte : accepté" 0 git commit -q -m t

# Les contrôles rapides tiennent seuls, sans empreinte : un nom de la liste est refusé, une branche ou main n'y change rien.
echo "une NomFactice ici" > g.md; git add g.md
verifie "tête détachée : un nom sensible est refusé sans empreinte" 1 git commit -q -m t
git reset -q; rm -f g.md
git checkout -q travail
echo "une NomFactice ici" > g.md; git add g.md
verifie "branche de travail : un nom sensible est refusé" 1 git commit -q -m t
git commit -q -m t > "$tmp/sortie" 2>&1; grep -q "nom sensible dans g.md" "$tmp/sortie" && { echo "ok : le refus des noms garde sa phrase"; ok=$((ok+1)); } || { echo "ECHEC : phrase du refus des noms"; ko=$((ko+1)); }
git reset -q; rm -f g.md

# La preuve de l'arbre n'est plus lue : un module cassé, ou une session, ne change pas le résultat du commit (aucune lecture de preuves, jamais d'import de preuve_arbre).
export PMZILLA_LAB_DATA="$tmp/donnees"; mkdir -p "$PMZILLA_LAB_DATA/ci"
cp -R "$(cd "$(dirname "$hook")/.." && pwd)" "$tmp/outils-casses"
printf '%s\n' 'raise RuntimeError("casse")' > "$tmp/outils-casses/preuve_arbre.py"
ln -sf "$tmp/outils-casses/hooks/pre-commit" .git/hooks/pre-commit
echo dix > f.md; git add f.md
verifie "preuve_arbre.py cassé : le hook ne l'importe plus, commit accepté" 0 git commit -q -m t
echo onze > f.md; git add f.md
verifie "session (CLAUDECODE), sans preuve dans le dossier du compte : accepté" 0 env CLAUDECODE=1 git commit -q -m t
ln -sf "$hook" .git/hooks/pre-commit

# Le code du hook (hors docstring et commentaires) ne nomme plus ni empreinte de lancement, ni lancement ciblé, ni preuve d'arbre, ni contournement du second garde-fou.
for motif in pmzilla-run-all-ok pmzilla-run-targeted-ok preuve_arbre "run_all.sh --staged" verifie_lancement_vert PMZILLA_SKIP_GREEN_CHECK; do
  if python3 -I -c 'import sys; print(open(sys.argv[1], encoding="utf-8").read().split("\"\"\"", 2)[2])' "$hook" | grep -v '^ *#' | grep -q -- "$motif"; then echo "ECHEC : le code du hook cite encore $motif"; ko=$((ko+1)); else echo "ok : le code du hook ne cite plus $motif"; ok=$((ok+1)); fi
done

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
