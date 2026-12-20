#!/bin/bash
# Test de tools/ci_local.sh et de ci/passage.sh, suite ci_local_phases (change train-proof-time-base-e2e-phases, C4 ; design D4, D5, interfaces I6 et I7) : les options `--base` et `--e2e` de `run --index`,
# les phases du script intérieur (suites de base nommées, `toutes`, base sans suite, règle de la couverture du serveur, gardes toujours lancées), la ligne de preuve d'index à cinq champs.
# Scénarios de la spec `tooling-local-ci` : « Two base suites », « End-to-end without base suites », « Server coverage not asked », « Base suite of the Mac list », « Red base phase », « End-to-end without object ».
# Écrit AVANT le code, rouge pour la bonne raison (les options n'existent pas : code 2 d'usage ou lignes absentes). Aucune vraie image, aucun conteneur, aucun réseau : faux Docker de tests/ci_local/aide_ci_local.sh.
# Décision de test à confirmer (la spec, design D4, ne fixe pas la syntaxe du script intérieur) : `ci_passage --rejeu [--base <s1,s2,…|toutes>] [--e2e] [<suite> …]`, la forme de ci_local.sh (I6) reprise.
# Remplace : rien (fichier neuf, aucun test existant touché ; les trois suites ci_local_* gardent leurs assertions). Retrait : avec les options.
# Lancement à la main : bash tests/ci_local/test_ci_local_phases.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

# Faux Docker complété : les modes idx_* de FAUX_PASSAGE imprimant les lignes d'un passage --index avec phases ; tout le reste est délégué au faux Docker de l'aide.
export bin
mv "$bin/docker" "$bin/docker.aide"
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
if [ "${1:-}" = run ]; then
  case "${FAUX_PASSAGE:-}" in
    idx_*)
      echo "docker $*" >> "$FAUX_LOG"
      cat > "$FX/archive.tar"
      prec=""; for a in "$@"; do [ "$prec" = -c ] && printf '%s' "$a" > "$FX/interieur"; prec=$a; done
      echo "ci_passage : rejeu : verte · 3 s"
      case "$FAUX_PASSAGE" in
        idx_vert_base_e2e) echo "ci_passage : phase base : verte · 9 s"; echo "ci_passage : phase e2e : verte · 6 tests · 7 s" ;;
        idx_vert_base) echo "ci_passage : phase base : verte · 9 s" ;;
        idx_vert_e2e) echo "ci_passage : phase base : aucune suite demandée"; echo "ci_passage : phase e2e : verte · 6 tests · 7 s" ;;
        idx_base_rouge) echo "ci_passage : phase base : rouge · 9 s : db"; exit 1 ;;
        idx_e2e_sans_objet) echo "ci_passage : phase base : verte · 9 s"; echo "ci_passage : phase e2e : sans objet (aucune spécification de bout en bout dans l'arbre)" ;;
        idx_e2e_rouge) echo "ci_passage : phase base : verte · 9 s"; echo "ci_passage : phase e2e : rouge · 7 s : passe"; exit 1 ;;
      esac
      exit 0 ;;
  esac
fi
exec "$bin/docker.aide" "$@"
SCRIPT
chmod +x "$bin/docker"

nouveau_depot
mkdir -p "$depot/tools" "$depot/tests"
echo "SUITES_PAR_DEFAUT=(db alpha_base hooks mothra)" > "$depot/tools/dbtest.sh"
printf '# liste\nhooks:shell # raison\n' > "$depot/tests/suites_mac.txt"
commit_depot "liste de base et liste du Mac"
: > "$FX/images"; construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-c4"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-c4"; : > "$CI_LOCAL_PREUVES"
export CI_LOCAL_PREUVES_INDEX="$tmp/preuves-index-c4"; : > "$CI_LOCAL_PREUVES_INDEX"
unset FAUX_INFO FAUX_PASSAGE
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"
cible_bloc() { sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d'; }
ARBRE_C4=$(git -C "$depot" write-tree)
tab=$(printf '\t')
derniere_preuve() { tail -1 "$CI_LOCAL_PREUVES_INDEX"; }

# --- I6 : les refus d'usage, code 2 avant tout conteneur
refuse() { # description, arguments...
  desc=$1; shift
  remise; lance run "$@"
  verifie "ci_local : $desc : code 2, aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
}
refuse "--base sans --index" --base db alpha
refuse "--e2e sans --index" --e2e alpha
refuse "--base avec --travail" --travail --base db alpha
refuse "--e2e avec --travail" --travail --e2e alpha
refuse "--base avec --rejeu" --rejeu portable --base db alpha
refuse "--base avec un nom de branche" feat/x --base db
refuse "un nom de --base avec un espace" --index --base 'db alpha_base' alpha
refuse "un nom de --base avec un point-virgule" --index --base 'db;x' alpha
refuse "un nom de --base qui commence par un tiret" --index --base '-db' alpha
refuse "un nom de --base absent de la liste par défaut de l'arbre" --index --base inconnue alpha
refuse "un nom de --base de la liste du Mac" --index --base hooks alpha
refuse "--base sans valeur" --index --base
remise; lance run --index --base 'db,alpha_base' --e2e alpha
verifie "ci_local : --index --base --e2e avec des noms valides : jamais refusé à l'usage (code différent de 2)" "$([ $code -ne 2 ]; echo $?)"

# --- D4 : la place de preuve, les arguments, aucune interpolation
remise; FAUX_PASSAGE=idx_vert_base_e2e lance run --index --base db,alpha_base --e2e alpha
verifie "ci_local --index --base --e2e : code 0, une base créée (place de preuve : suites et base)" "$([ $code -eq 0 ] && [ "$(n_appels 'docker create')" -eq 1 ]; echo $?)"
verifie "ci_local --index --base --e2e : le conteneur reçoit les deux options et la suite portable, jamais interpolées" "$(cible_bloc | grep -q -- '--base db,alpha_base' && cible_bloc | grep -q -- '--e2e' && cible_bloc | grep -q -- ' alpha'; echo $?)"
remise; FAUX_PASSAGE=idx_vert_base lance run --index --base toutes alpha
verifie "ci_local --index --base toutes : code 0, le mot toutes est passé au conteneur" "$([ $code -eq 0 ] && cible_bloc | grep -q -- '--base toutes'; echo $?)"

# --- D5 : la ligne de preuve d'index à cinq champs, écrite seulement quand toute phase demandée est verte
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_vert_base_e2e lance run --index --base db,alpha_base --e2e alpha
verifie "preuve : base nommée et e2e : une ligne arbre, clé, suites, base:db,alpha_base, e2e:oui" "$([ "$(derniere_preuve | awk -F'\t' '{ print NF }')" = 5 ] && derniere_preuve | grep -q "^$ARBRE_C4$tab[^$tab]*$tab""alpha$tab""base:db,alpha_base$tab""e2e:oui\$"; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_vert_base lance run --index --base toutes alpha
verifie "preuve : base toutes sans e2e : base:toutes, e2e:non" "$(derniere_preuve | grep -q "$tab""base:toutes$tab""e2e:non\$"; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_vert_e2e lance run --index --e2e alpha
verifie "preuve : e2e sans suite de base : base:aucune, e2e:oui" "$(derniere_preuve | grep -q "$tab""base:aucune$tab""e2e:oui\$"; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha beta
verifie "preuve : un passage sans phase garde la ligne à trois champs (portable seulement)" "$([ "$(derniere_preuve | awk -F'\t' '{ print NF }')" = 3 ]; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_base_rouge lance run --index --base db --e2e alpha
verifie "preuve : phase base rouge : code non nul et aucune ligne écrite" "$([ $code -ne 0 ] && [ ! -s "$CI_LOCAL_PREUVES_INDEX" ]; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_e2e_rouge lance run --index --base db --e2e alpha
verifie "preuve : phase e2e rouge : aucune ligne écrite" "$([ $code -ne 0 ] && [ ! -s "$CI_LOCAL_PREUVES_INDEX" ]; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_e2e_sans_objet lance run --index --base db --e2e alpha
verifie "preuve : phase e2e sans objet : jamais un vert, aucune ligne écrite" "$([ ! -s "$CI_LOCAL_PREUVES_INDEX" ]; echo $?)"
: > "$CI_LOCAL_PREUVES_INDEX"
remise; FAUX_PASSAGE=idx_vert_base lance run --index --base db --e2e alpha
verifie "preuve : e2e demandé mais aucune ligne de phase e2e verte dans la sortie : aucune ligne écrite" "$([ ! -s "$CI_LOCAL_PREUVES_INDEX" ]; echo $?)"

# --- D4 : le script intérieur (ci/passage.sh) sur les faux arbres de l'aide ; le faux run_all écrit « ARGS=<arguments> » ; la liste par défaut est celle du vrai tools/dbtest.sh
pw="pw-faux-c4"
passage() { # arguments du script intérieur ; variables en préfixe ; sortie dans $tmp/spq
  rm -rf "$tmp/hp"; mkdir -p "$tmp/hp"; : > "$tmp/sondes"
  ( cd "$tmp" && HOME="$tmp/hp" FAUX_SONDES="$tmp/sondes" PMZILLA_LAB_DB_PASSWORD="$pw" CI_PASSAGE_CPUS=3 PATH="$fq:$fp:$PATH" bash "$PASSAGE" "$@" < "$tmp/arbre-q.tar" ) > "$tmp/spq" 2>&1; code=$?
}
noms_mac() { sed -n 's/^\([A-Za-z0-9_.-]*\):[a-z].*/\1/p' "$racine/tests/suites_mac.txt"; }
liste_defaut=$(sed -n 's/^SUITES_PAR_DEFAUT=(\([^)]*\)).*/\1/p' "$racine/tools/dbtest.sh" | head -1)
suites_base=$(echo $liste_defaut | tr ' ' '\n' | grep -vx -f <(noms_mac))
nom_base=$(echo "$suites_base" | sed -n 1p)
autre_base=$(echo "$suites_base" | sed -n 2p)

passage --rejeu --base "$nom_base" alpha
verifie "script intérieur : une suite de base nommée : seule cette suite tourne en phase base (ARGS=$nom_base), la phase est verte" "$(grep -q "^ARGS=$nom_base\$" "$tmp/spq" && ! grep -q "^ARGS=$autre_base\$" "$tmp/spq" && grep -q '^ci_passage : phase base : verte' "$tmp/spq"; echo $?)"
verifie "script intérieur : la suite portable nommée tourne avant, sans la phase portable complète (aucun --portable)" "$(grep -q '^ARGS=alpha$' "$tmp/spq" && ! grep -q '^ARGS=--portable' "$tmp/spq"; echo $?)"
verifie "script intérieur : aucune suite de la liste hors de la demande n'est lancée" "$([ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 2 ]; echo $?)"
verifie "script intérieur : la suite mothra non demandée : la couverture du serveur est dite non lancée" "$(grep -qF 'ci_passage : couverture serveur : non lancée (suite mothra non demandée)' "$tmp/spq"; echo $?)"
verifie "script intérieur : sans --e2e, aucune ligne de phase e2e" "$(! grep -q '^ci_passage : phase e2e' "$tmp/spq"; echo $?)"

passage --rejeu --base toutes alpha
nb_base=$(echo "$suites_base" | wc -l | tr -d ' ')
verifie "script intérieur : --base toutes lance toute la liste par défaut moins les suites du Mac (1 portable + $nb_base de base)" "$([ "$(grep -c '^ARGS=' "$tmp/spq")" -eq $((1 + nb_base)) ]; echo $?)"

passage --rejeu --e2e alpha
verifie "script intérieur : --e2e sans --base : aucune suite de base, la ligne le dit" "$(grep -qF 'ci_passage : phase base : aucune suite demandée' "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
verifie "script intérieur : --e2e demandé : une ligne de la phase e2e est imprimée (verte, sans objet, non lancée ou rouge, jamais absente)" "$(grep -q '^ci_passage : phase e2e : ' "$tmp/spq"; echo $?)"

FAUX_BASE_INJOIGNABLE=1 passage --rejeu --base "$nom_base" alpha
verifie "script intérieur : la joignabilité de la base est vérifiée même avec une seule suite nommée : phase base rouge" "$(grep -q 'base du conteneur injoignable' "$tmp/spq" && grep -q '^ci_passage : phase base : rouge' "$tmp/spq"; echo $?)"
FAUX_TRUST=1 passage --rejeu --base "$nom_base" alpha
verifie "script intérieur : la garde de la base en trust tourne aussi : phase base rouge" "$(grep -q 'base en trust' "$tmp/spq" && grep -q '^ci_passage : phase base : rouge' "$tmp/spq"; echo $?)"
FAUX_BASE_INJOIGNABLE=1 passage --rejeu --e2e alpha
verifie "script intérieur : --e2e seul demande aussi la joignabilité et la garde : base injoignable dite" "$(grep -q 'base du conteneur injoignable' "$tmp/spq"; echo $?)"
FAUX_SUITES_ROUGES="$nom_base" passage --rejeu --base "$nom_base" alpha
verifie "script intérieur : la suite de base nommée rouge rend la phase base rouge (code 1)" "$([ $code -ne 0 ] && grep -q "^ci_passage : phase base : rouge .*$nom_base" "$tmp/spq"; echo $?)"

# --- revue d'Argus (P1) : le rejeu SANS option (forme de la porte courte, de la porte légère et du rejeu du train : « ci_passage --rejeu <suites> ») ne lance que les suites nommées,
# jamais le passage complet (phase portable entière, phase base) : aucune ligne de phase, une seule ligne de rejeu.
passage --rejeu alpha
verifie "script intérieur : --rejeu <suites> sans option : seule la suite nommée tourne (une seule ligne ARGS=alpha)" "$(grep -q '^ARGS=alpha$' "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
verifie "script intérieur : --rejeu <suites> sans option : jamais la phase portable entière (aucun --portable)" "$(! grep -q '^ARGS=--portable' "$tmp/spq"; echo $?)"
verifie "script intérieur : --rejeu <suites> sans option : la ligne « rejeu : verte » est imprimée" "$(grep -q '^ci_passage : rejeu : verte' "$tmp/spq"; echo $?)"
verifie "script intérieur : --rejeu <suites> sans option : aucune ligne de phase (portable, base, e2e, couverture)" "$(! grep -q '^ci_passage : \(phase \|couverture\)' "$tmp/spq"; echo $?)"
verifie "script intérieur : --rejeu <suites> sans option : code 0 et base jamais sondée" "$([ $code -eq 0 ] && [ ! -s "$tmp/sondes" ]; echo $?)"
FAUX_SUITES_ROUGES=alpha passage --rejeu alpha
verifie "script intérieur : --rejeu <suites> sans option, suite rouge : « rejeu : rouge » nomme la suite, code non nul, aucune phase" "$([ $code -ne 0 ] && grep -q '^ci_passage : rejeu : rouge .*alpha' "$tmp/spq" && ! grep -q '^ci_passage : phase ' "$tmp/spq"; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
