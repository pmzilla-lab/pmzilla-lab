#!/bin/bash
# PMZilla Lab : la passe de nuit des suites portables sous macOS (change portable-suites-macos-nightly, #742, design D1 à D11).
# Lancé chaque jour à 01:00 par launchd (com.pmzilla.portables-mac.plist), hors session Claude Code et hors bac à sable. Journal : ~/Library/Logs/pmzilla-portables-mac.log
#
#     bash tools/portables_mac.sh        aucun argument
#
# Ce que fait une passe :
#   1. refus : un argument (code 2), une session Claude Code (3), une variable de test sous launchd (6), des dossiers du lab inutilisables ou un
#      fichier de résultat non inscriptible (4), une autre passe en cours (5) ; un lancement refusé en 2, 3, 5 ou 6 n'écrit aucune ligne ;
#   2. saut : quand main est celui de la dernière ligne `vert`, une ligne `inchangé` et rien d'autre (code 0) ;
#   3. attente : tant que le lecteur du train (tools/finish_lock.py refuse --protected) ou la garde du matin (tools/morning_state.sh runner) disent
#      non, une ligne par période d'attente et une relecture toutes les cinq minutes, jusqu'à six heures après le lancement ;
#   4. préparation : un clone local du dépôt, avec son historique, sur le sommet de main, un dossier de contexte vide, npm ci hors ligne dans mothra ;
#   5. passe : `tests/run_all.sh --portable` sous un environnement fermé, puis un seul relancement des tests échoués (la suite entière quand le lanceur n'en nomme aucun) ;
#   6. une ligne dans resultats.tsv du dossier de la tâche (<dossier du lab>/portables-mac/), l'arbre retiré.
# Une suite rouge dont la sortie porte « run_all : tests en échec : <suite> : <id> … » n'est relancée que par ces tests (nom « <suite>--<module>--<Classe>--<méthode> », design D2/D3 de test-runner-rerun-failed-only) ;
# un nom que le relancement ne peut pas rejouer compte rouge, jamais vert (D7). Chaque ligne de ce journal porte son heure locale (D5).
# Jamais à côté d'un train : de la préparation à la fin du relancement, le lecteur est relu toutes les cinq minutes ; un train arrête l'étape ou
# envoie TERM au groupe du lanceur (le script y survit), l'arbre est retiré, aucune ligne n'est écrite et la passe recommence après le train, une
# seule fois par lancement.
# Les règles sont des fonctions (le saut, l'attente, la lecture du train, le verdict, les suites lentes, la ligne de résultat) ; les lignes de
# sortie ne font que les mettre en forme. Le script ne contient aucune liste de suites (celle du lanceur est tests/suites_mac.txt).
# Codes : 0 passe finie (tout verdict, `impossible` compris), 2 usage, 3 session, 4 dossiers ou résultat, 5 autre passe, 6 variable de test sous launchd.
#
# Variables de test (design D11), jamais dans le modèle launchd, refusées sous launchd (code 6) : PORTABLES_MAC_LANCEUR (remplace
# `bash tests/run_all.sh`), PORTABLES_MAC_LECTEUR (remplace `python3 -I -B tools/finish_lock.py`), PORTABLES_MAC_GARDE_MATIN (remplace
# `bash tools/morning_state.sh`), PORTABLES_MAC_INTERVALLE et PORTABLES_MAC_PLAFOND (secondes entières), PORTABLES_MAC_COPIE (remplace tools/copie_epinglee.sh, appelée avec `update` après une preuve lourde verte seulement) et PORTABLES_MAC_PLAFOND_COPIE (secondes entières : durée maximale de cette mise à jour, code 124 au dépassement).
# La nuit du trunk (voie 1, test-strategy-night-without-freeze) ne cherche plus de commit fautif, ne défait rien et ne pose aucune marque : après une ligne rouge, elle mesure les échappements du juge (tools/nuit_trunk.py) et le dit au matin.
# Remplace : rien dans le code ; en pratique, le runner complet de l'auteur comme seul lieu où les suites portables rencontrent macOS. Retrait : quand la
# preuve d'une branche lance les suites portables sous macOS, ou par décision de l'auteur.
#
# Bash 3.2 (celui du Mac) : pas de tableau associatif, pas de mapfile, pas de ${var,,}.

PM_ETIQUETTE="com.pmzilla.portables-mac"
PM_INTERVALLE_SECONDES=300   # cinq minutes entre deux relectures du lecteur du train
PM_PLAFOND_COPIE_SECONDES=1800   # une demi-heure : durée maximale de la mise à jour de la copie épinglée (PORTABLES_MAC_PLAFOND_COPIE en test)
PM_PLAFOND_SECONDES=21600    # six heures : âge maximal par défaut du verrou de fin, tools/finish_lock.py (DEFAULT_MAX_AGE), la source de cette valeur
PM_FRAIS_SECONDES=10         # dix secondes sans pid lisible : règle de tools/finish_lock.py (FRESH_SECONDS), la source de cette valeur
PM_DELAI_SUITE=3600          # RUN_ALL_SUITE_TIMEOUT du lanceur pour cette tâche seulement
PM_SEUIL_LENTE=900           # une suite du premier lancement plus longue que cela est « lente sur le Mac »
PM_SORTIES_GARDEES=10        # dossiers de sorties de la preuve lourde gardés au plus (train-run-tree-follows-main, D5) ; seule la variable de test PORTABLES_MAC_SORTIES_GARDEES le change, refusée sous launchd
PM_ENTETE=$'debut\tfin\tsecondes\tsommet\tverdict\tetape\tsuites\trouges_confirmees\trouges_non_reproduites\tlentes'
# La preuve lourde de main (reduire-gestes-auteur-preuve-courte, D4, D5 ; R-20261205-40) : une ligne par lancement dans preuve-lourde.tsv du dossier de la tâche.
PM_ENTETE_LOURDE=$'debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes\tsuites_vertes'
PM_ENTETE_LOURDE_ANCIEN=$'debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes'   # l'en-tête d'avant la colonne suites_vertes

# --- phrases (design, « Exit codes, messages and labels ») ------------------------------------------------------------------------------
# Chaque ligne du journal de la passe commence par l'heure locale lue à l'impression, au format de PM_DEBUT_ISO (test-runner-rerun-failed-only, D5) ; la phrase qui suit est inchangée.
# Remplace : rien. Retrait : permanent tant que le journal est lu par des personnes.
pm_dire() { printf '%s portables_mac : %s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$1"; }

pm_phrase() {   # clé : une phrase fixe
  case "$1" in
    session) pm_dire "session Claude Code, lancement refusé" ;;
    autre-passe) pm_dire "une autre passe est en cours" ;;
    verrou-perime) pm_dire "verrou de la passe périmé, retiré" ;;
    dossiers) pm_dire "dossiers du lab inutilisables ou ligne de résultat non inscriptible" ;;
    doublure-sur-reel) pm_dire "variable de test posée sans dossier de test : le dossier de la tâche est le vrai, lancement refusé" ;;
    usage) pm_dire "usage : bash tools/portables_mac.sh" ;;
    test-launchd) pm_dire "variable de test posée sous launchd, lancement refusé" ;;
    inchange) pm_dire "main inchangé depuis la dernière passe verte : rien à faire" ;;
    attente-train) pm_dire "attente : train en cours" ;;
    attente-matin) pm_dire "attente : veille ou sauvegarde du matin en cours" ;;
    train-pendant) pm_dire "train pendant la passe : lanceur arrêté, reprise après le train" ;;
    sortie-non-gardee) pm_dire "sortie de la preuve lourde non gardée" ;;
    nuit-trunk-mesure) pm_dire "nuit du trunk : mesure non écrite" ;;
    echappements-noms) pm_dire "échappements : noms des rouges indisponibles, rien appris" ;;
    *) return 2 ;;
  esac
}

pm_phrase_passe() {   # verdict suites confirmées non-reproduites lentes minutes
  pm_dire "passe $1 : $2 suite(s), $3 rouge(s) confirmée(s), $4 rouge(s) non reproduite(s), $5 lente(s) sur le Mac, $6 min"
}

pm_phrase_impossible() {   # étape [code du lanceur]
  case "$1" in
    lanceur) pm_dire "passe impossible : lanceur (code ${2:-?})" ;;
    *) pm_dire "passe impossible : $1" ;;
  esac
}

# --- lecture du fichier des durées du lanceur (colonnes : 2 identifiant, 5 suite, 6 genre, 7 secondes, 9 verdict) -------------------------
pm_identifiants() {   # fichier : les identifiants de lancement, dans l'ordre du fichier, chacun une fois
  LC_ALL=C awk -F'\t' 'NR > 1 && $2 != "" && !($2 in vu) { vu[$2] = 1; print $2 }' "$1" 2>/dev/null
}

pm_rouges() {   # fichier identifiant : les noms de suites dont une ligne du lancement n'est pas `ok`, chacun une fois (un nom couvre ses deux genres)
  LC_ALL=C awk -F'\t' -v id="$2" 'NR > 1 && $2 == id && $5 != "preparation" && $9 != "ok" && !($5 in vu) { vu[$5] = 1; print $5 }' "$1" 2>/dev/null
}

pm_nombre_suites() {   # fichier identifiant : le nombre de suites (paires nom, genre) du lancement, préparation exclue
  local n
  n=$(LC_ALL=C awk -F'\t' -v id="$2" 'NR > 1 && $2 == id && $5 != "preparation" && !(($5 SUBSEP $6) in vu) { vu[$5 SUBSEP $6] = 1; n++ } END { print n + 0 }' "$1" 2>/dev/null)
  echo "${n:-0}"
}

pm_lentes() {   # fichier identifiant : les noms dont une ligne du lancement dépasse le seuil, séparés par une virgule
  LC_ALL=C awk -F'\t' -v id="$2" -v seuil="$PM_SEUIL_LENTE" 'NR > 1 && $2 == id && $5 != "preparation" && $7 + 0 > seuil + 0 && !($5 in vu) { vu[$5] = 1; s = (s == "" ? $5 : s "," $5) } END { print s }' "$1" 2>/dev/null
}

# Seul un vert positif compte vert au relancement (D3, D7) : la suite doit avoir une ligne `ok` dans le fichier des durées du relancement et aucune ligne qui ne l'est pas ; absente du relancement, elle reste confirmée rouge.
pm_croiser() {   # fichier id1 id2 mode : les noms rouges au premier lancement qui sont (mode c) ou ne sont pas (mode n) rouges au relancement
  LC_ALL=C awk -F'\t' -v id1="$2" -v id2="$3" -v mode="$4" '
    NR > 1 && $5 != "preparation" {
      if ($2 == id1 && $9 != "ok" && !($5 in vu)) { vu[$5] = 1; ordre[++n] = $5 }
      if ($2 == id2 && id2 != "") { if ($9 == "ok") bon[$5] = 1; else deux[$5] = 1 }
    }
    END { for (i = 1; i <= n; i++) { rouge = ((ordre[i] in deux) || !(ordre[i] in bon)); if ((mode == "c") == rouge) s = (s == "" ? ordre[i] : s "," ordre[i]) } print s }' "$1" 2>/dev/null
}

# Les noms du relancement (D3, D4) : pour chaque suite rouge (virgules en $2), ses noms au niveau du test quand la sortie du lancement ($1) porte « run_all : tests en échec : <suite> : <id> … », sinon son nom ;
# une ligne d'annonce par suite (« rejeu par test : <suite> (<n> test(s)) » ou « rejeu de la suite entière : <suite> »), sans nom de test. Les identifiants sont relus ici en ASCII ([A-Za-z0-9_]), le point devenant « -- ».
# Sortie (stdout) : les noms séparés par des espaces ; les annonces vont par pm_dire (stderr non utilisé : appelé sans substitution pour les annonces, voir pm_noms_rejeu_lire).
pm_ids_de_suite() {   # sortie suite : les noms au niveau du test de la suite, un par ligne ; rien quand la sortie porte un succès inattendu (le rejeu des seuls FAIL le perdrait : la suite est rejouée entière)
  ! grep -aqE '^UNEXPECTED SUCCESS: |unexpected successes=' "$1" 2>/dev/null || return 0
  LC_ALL=C awk -v suite="$2" '
    index($0, "run_all : tests en échec : " suite " : ") == 1 {
      ligne = substr($0, length("run_all : tests en échec : " suite " : ") + 1)
      n = split(ligne, ids, " ")
      for (k = 1; k <= n; k++) if (ids[k] ~ /^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$/ && !vu[ids[k]]++) { id = ids[k]; gsub(/\./, "--", id); print suite "--" id }
    }' "$1" 2>/dev/null
}

pm_noms_rejeu() {   # sortie suites(virgules) : pose PM_NOMS_REJEU (espaces) et dit chaque relancement
  local s ids n
  PM_NOMS_REJEU=""
  for s in $(printf '%s' "$2" | tr ',' ' '); do
    ids=$(pm_ids_de_suite "$1" "$s")
    if [ -n "$ids" ]; then
      n=$(printf '%s\n' "$ids" | awk 'END { print NR }')
      pm_dire "rejeu par test : $s ($n test(s))"
      PM_NOMS_REJEU="${PM_NOMS_REJEU:+$PM_NOMS_REJEU }$(printf '%s' "$ids" | tr '\n' ' ' | sed 's/ $//')"
    else
      pm_dire "rejeu de la suite entière : $s"
      PM_NOMS_REJEU="${PM_NOMS_REJEU:+$PM_NOMS_REJEU }$s"
    fi
  done
}

pm_confirmees() { pm_croiser "$1" "$2" "$3" c; }
pm_non_reproduites() { pm_croiser "$1" "$2" "$3" n; }

pm_verdict() {   # fichier id1 [id2] : vert, rouge non reproduit ou rouge confirmé (rien quand le relancement manque alors qu'il y a un rouge)
  local rouges
  rouges=$(pm_rouges "$1" "$2")
  if [ -z "$rouges" ]; then echo "vert"; return 0; fi
  [ -n "${3:-}" ] || return 1
  if [ -n "$(pm_confirmees "$1" "$2" "$3")" ]; then echo "rouge confirmé"; else echo "rouge non reproduit"; fi
}

pm_compter() { if [ -z "$1" ]; then echo 0; else printf '%s' "$1" | awk -F',' '{ print NF }'; fi; }

# --- la ligne de résultat ------------------------------------------------------------------------------------------------------------
pm_ecrire_resultat() {   # fichier debut fin secondes sommet verdict étape suites confirmées non-reproduites lentes
  local f=$1 debut=$2 fin=$3 secondes=$4 sommet=$5 verdict=$6 etape=$7 suites=$8 conf=$9 nonrep=${10} lentes=${11}
  case "$verdict" in
    impossible) case "$etape" in archive|dépôt|npm|lanceur|attente|train) ;; *) return 2 ;; esac ;;
    vert|"rouge non reproduit"|"rouge confirmé"|inchangé) etape="" ;;
    *) return 2 ;;
  esac
  case "$verdict" in inchangé|impossible) suites=0; conf=""; nonrep=""; lentes="" ;; esac
  (
    umask 077
    if [ ! -s "$f" ]; then printf '%s\n' "$PM_ENTETE" >> "$f" || exit 1; fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$debut" "$fin" "$secondes" "$sommet" "$verdict" "$etape" "$suites" "$conf" "$nonrep" "$lentes" >> "$f"
  ) 2>/dev/null || return 1
  chmod 600 "$f" 2>/dev/null || return 1
}

pm_a_sauter() {   # fichier sommet : main est-il le sommet de la dernière ligne `vert` ? (seul `vert` compte comme vert)
  local dernier
  [ -f "$1" ] || return 1
  dernier=$(LC_ALL=C awk -F'\t' 'NR > 1 && $5 == "vert" { s = $4 } END { print s }' "$1" 2>/dev/null)
  [ -n "$dernier" ] && [ "$dernier" = "$2" ]
}

# --- lecture du train et de la garde du matin ----------------------------------------------------------------------------------------------
pm_tete_ok() {   # la tête de l'espace de travail est main ou détachée : sinon `--protected` ne gèlerait pas, c'est un doute
  local ref rc
  ref=$(git -C "$PM_ESPACE" symbolic-ref -q HEAD 2>/dev/null); rc=$?
  case "$rc" in
    0) [ "$ref" = "refs/heads/main" ] ;;
    1) git -C "$PM_ESPACE" rev-parse -q --verify HEAD >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}

pm_lecteurs_env() {   # commande... : sous les vrais dossiers du lab, sans jeton de fin ni âge maximal du verrou, sans aucune variable de la passe
  env -u FINISH_LOCK_TOKEN -u PMZILLA_FINISH_LOCK_MAX_AGE -u RUN_ALL_SUITE_TIMEOUT -u UV_OFFLINE \
    PMZILLA_LAB_WORKSPACE="$LAB_CONTENT_ROOT" PMZILLA_LAB_DATA="$LAB_DATA_FOLDER" PMZILLA_LAB_WORKTREES="$LAB_WORKTREES_FOLDER" \
    PMZILLA_LAB_RUN="$LAB_RUN_TREE" PMZILLA_LAB_CONTEXT="$LAB_CONTEXT_FOLDER" "$@" </dev/null >/dev/null 2>&1
}

pm_train() {   # 0 : train en cours ou doute ; 1 : libre (seul le code 0 du lecteur, avec une tête sûre, dit libre)
  [ -n "$PM_COMMUN" ] || return 0
  pm_tete_ok || return 0
  pm_lecteurs_env "${PM_CMD_LECTEUR[@]}" refuse --common "$PM_COMMUN" --worktree "$PM_ESPACE" --protected && return 1
  return 0
}

pm_garde_matin() {   # 0 : permis ; autre : la veille ou la sauvegarde tournent, ou la garde ne répond pas
  pm_lecteurs_env "${PM_CMD_GARDE[@]}" runner
}

pm_attendre() {   # 0 : libre ; 1 : plafond atteint. Une ligne par période d'attente, une relecture à chaque intervalle
  local dernier="" raison
  while :; do
    raison=""
    if pm_train; then raison=train; elif ! pm_garde_matin; then raison=matin; fi
    [ -n "$raison" ] || return 0
    if [ "$raison" != "$dernier" ]; then
      if [ "$raison" = train ]; then pm_phrase attente-train; else pm_phrase attente-matin; fi
      dernier=$raison
    fi
    [ "$(date +%s)" -lt "$PM_ECHEANCE" ] || return 1
    sleep "$PM_INTERVALLE"
  done
}

# --- une étape surveillée : son propre groupe de processus, le lecteur relu à chaque intervalle ----------------------------------------
pm_surveille() {   # sortie commande... : rend le code de la commande, ou 98 quand un train l'a fait arrêter
  local sortie=$1 pid code attente=0
  shift
  PM_INTERROMPU=0
  set -m
  "$@" </dev/null >>"$sortie" 2>&1 &
  pid=$!
  PM_PID_ETAPE=$pid
  set +m
  while kill -0 "$pid" 2>/dev/null; do
    if [ "$(date +%s)" -ge "$PM_PROCHAINE" ]; then
      PM_PROCHAINE=$(( $(date +%s) + PM_INTERVALLE ))
      if pm_train; then
        PM_INTERROMPU=1
        kill -TERM -- "-$pid" 2>/dev/null
        while kill -0 "$pid" 2>/dev/null && [ "$attente" -lt 300 ]; do sleep 0.2; attente=$(( attente + 1 )); done
        kill -0 "$pid" 2>/dev/null && kill -KILL -- "-$pid" 2>/dev/null
        break
      fi
    fi
    sleep 0.2
  done
  { wait "$pid"; code=$?; } 2>/dev/null
  PM_PID_ETAPE=""
  [ "$PM_INTERROMPU" -eq 0 ] || return 98
  return "$code"
}

pm_etape() {   # étape sortie commande... : 0, 98 (train) ou 10 (étape en échec, PM_ETAPE posée)
  local etape=$1 code
  shift
  pm_surveille "$@"; code=$?
  case "$code" in
    0) return 0 ;;
    98) return 98 ;;
    *) PM_ETAPE=$etape; return 10 ;;
  esac
}

# La copie de nuit est un clone local du dépôt, avec son historique, amené sur le sommet de main (R-20261214, décision de l'auteur du 14/12, B) : les suites qui lisent l'historique
# (git log, commit de référence) voient ce que voient celles du Mac. Un clone, non un worktree : le dépôt réel n'est ni écrit ni encombré de métadonnées, et le nettoyage reste un rm -rf du dossier.
# Le dossier de contexte de la passe est vide : aucune donnée du vrai dossier de contexte n'est copiée ni gardée.
pm_etape_archive() {
  set -o pipefail
  git clone -q --local --no-checkout "$PM_ESPACE" "$PM_ARBRE" || return 1
  git -C "$PM_ARBRE" remote remove origin || return 1
  git -C "$PM_ARBRE" remote get-url origin >/dev/null 2>&1 && return 1   # le remote d'origine doit être retiré : aucune poussée possible depuis le clone de nuit
  git -C "$PM_ARBRE" -c core.hooksPath=/dev/null checkout -q -B main "$PM_SOMMET" || return 1
  ( umask 077; mkdir -p "$PM_LAB/contexte" && chmod 700 "$PM_LAB/contexte" ) || return 1   # vide, privé : les suites n'en demandent que l'existence
}

pm_etape_depot() {   # l'historique vient du clone : l'étape ne fait plus que vérifier que la copie est bien sur le sommet de main
  [ "$(git -C "$PM_ARBRE" rev-parse HEAD 2>/dev/null)" = "$PM_SOMMET" ]
}

pm_etape_npm() {
  [ -d "$PM_ARBRE/mothra" ] || return 0
  cd "$PM_ARBRE/mothra" || return 1
  env -i HOME="$HOME" PATH="$PATH" npm ci --offline --ignore-scripts
}

pm_lanceur() {   # arguments du lanceur : sous l'environnement fermé du design D3, rien d'autre
  cd "$PM_ARBRE" || return 1
  env -i HOME="$HOME" PATH="$PATH" UV_OFFLINE=1 RUN_ALL_SUITE_TIMEOUT="$PM_DELAI_SUITE" PMZILLA_LAB_WORKSPACE="$PM_ARBRE" \
    PMZILLA_LAB_DATA="$PM_DONNEES" PMZILLA_LAB_WORKTREES="$PM_LAB/worktrees" PMZILLA_LAB_RUN="$PM_LAB/run" PMZILLA_LAB_CONTEXT="$PM_LAB/contexte" \
    "${PM_CMD_LANCEUR[@]}" "$@"
}

pm_nettoyer_arbre() {
  case "${PM_ARBRE:-}" in */portables-mac/lab/arbre) rm -rf "$PM_ARBRE" ;; esac
}

# --- une passe : 0 (verdict posé), 10 (étape en échec), 98 (train pendant la passe) --------------------------------------------------
pm_passe() {
  local code c1 c2 f id1 id2 noms
  PM_PROCHAINE=$(( $(date +%s) + PM_INTERVALLE ))
  PM_SOMMET=$(git -C "$PM_ESPACE" rev-parse --verify -q "refs/heads/main^{commit}" 2>/dev/null) || { PM_ETAPE=archive; return 10; }
  rm -rf "$PM_LAB"
  mkdir -p "$PM_ARBRE" "$PM_DONNEES" "$PM_LAB/worktrees" "$PM_LAB/run" "$PM_LAB/contexte" || { PM_ETAPE=archive; return 10; }
  pm_etape archive "$PM_DONNEES/sortie-preparation.txt" pm_etape_archive; code=$?; [ "$code" -eq 0 ] || return "$code"
  pm_etape dépôt "$PM_DONNEES/sortie-preparation.txt" pm_etape_depot; code=$?; [ "$code" -eq 0 ] || return "$code"
  pm_etape npm "$PM_DONNEES/sortie-preparation.txt" pm_etape_npm; code=$?; [ "$code" -eq 0 ] || return "$code"
  f="$PM_DONNEES/mesures/run_all-durees.tsv"
  pm_surveille "$PM_DONNEES/sortie-1.txt" pm_lanceur --portable; c1=$?
  [ "$c1" -ne 98 ] || return 98
  case "$c1" in 0|1) ;; *) PM_ETAPE=lanceur; PM_CODE_LANCEUR=$c1; return 10 ;; esac
  id1=$(pm_identifiants "$f" | sed -n 1p)
  PM_SUITES=0; PM_LENTES=""; PM_CONFIRMEES=""; PM_NON_REPRODUITES=""
  if [ -n "$id1" ]; then PM_SUITES=$(pm_nombre_suites "$f" "$id1"); PM_LENTES=$(pm_lentes "$f" "$id1"); fi
  if [ "$c1" -eq 0 ]; then
    # R9 (R-20261126-05) : `vert` demande au moins une suite lancée ; sans ligne de durées ni suite comptée, la passe est impossible
    if [ -z "$id1" ] || [ "$PM_SUITES" -eq 0 ]; then PM_ETAPE=lanceur; PM_CODE_LANCEUR=0; return 10; fi
    PM_VERDICT=vert; return 0
  fi
  noms=$(pm_rouges "$f" "$id1")
  if [ -z "$id1" ] || [ -z "$noms" ]; then PM_ETAPE=lanceur; PM_CODE_LANCEUR=1; return 10; fi
  pm_noms_rejeu "$PM_DONNEES/sortie-1.txt" "$(printf '%s' "$noms" | tr '\n' ',' | sed 's/,$//')"
  # shellcheck disable=SC2086
  pm_surveille "$PM_DONNEES/sortie-2.txt" pm_lanceur $PM_NOMS_REJEU; c2=$?
  [ "$c2" -ne 98 ] || return 98
  case "$c2" in
    0|1) ;;
    2|5) # le lanceur refuse ou ne connaît pas un nom du relancement (D7) : rien n'est rejoué, les suites restent rouges confirmées, jamais non reproduites
      PM_VERDICT="rouge confirmé"; PM_CONFIRMEES=$(pm_confirmees "$f" "$id1" "aucun"); PM_NON_REPRODUITES=""; return 0 ;;
    *) PM_ETAPE=lanceur; PM_CODE_LANCEUR=$c2; return 10 ;;
  esac
  id2=$(pm_identifiants "$f" | sed -n 2p)
  if [ -z "$id2" ]; then PM_ETAPE=lanceur; PM_CODE_LANCEUR=$c2; return 10; fi
  PM_VERDICT=$(pm_verdict "$f" "$id1" "$id2")
  PM_CONFIRMEES=$(pm_confirmees "$f" "$id1" "$id2")
  PM_NON_REPRODUITES=$(pm_non_reproduites "$f" "$id1" "$id2")
  if [ "$c2" -eq 1 ] && [ -z "$PM_CONFIRMEES" ]; then PM_ETAPE=lanceur; PM_CODE_LANCEUR=1; return 10; fi
  return 0
}

# --- la preuve lourde de main (reduire-gestes-auteur-preuve-courte, design D4, D5) ------------------------------------------------------------------------
# Avant la passe portable de chaque lancement, quand main n'est pas le sommet de la dernière ligne `vert` de preuve-lourde.tsv : (1) le conteneur complet (portable, base, bout en bout) sur l'archive de main,
# (2) `tests/run_all.sh --mac`, (3) la preuve mécanique (passage M, outils de main) quand la plage depuis le dernier vert touche un chemin de la liste retirée des chemins du runner. Même attente, même règle « jamais à côté
# d'un train ». Colima arrêté est démarré par la tâche elle-même (R-20261205-52, Q1 : jamais depuis une session). Une ligne par lancement ; aucune sortie de suite, aucun chemin, aucune valeur d'environnement.
# Variables de test, refusées sous launchd : PORTABLES_MAC_CONTENEUR, PORTABLES_MAC_MAC, PORTABLES_MAC_MECANIQUE, PORTABLES_MAC_COLIMA (remplacent la commande) et PORTABLES_MAC_SANS_LOURDE (saute l'étape).
pm_ecrire_lourde() {   # fichier debut fin secondes sommet dernier_vert verdict étape rouges instables lentes vertes
  local f=$1 premiere
  case "$7" in vert|rouge|impossible|inchangé) ;; *) return 2 ;; esac
  (
    umask 077
    if [ ! -s "$f" ]; then
      printf '%s\n' "$PM_ENTETE_LOURDE" >> "$f" || exit 1
    else   # l'ancien en-tête de dix noms est réécrit (temporaire puis renommage) : les lecteurs par nom y trouvent suites_vertes ; les anciennes lignes gardent leurs dix champs
      IFS= read -r premiere < "$f"
      if [ "$premiere" = "$PM_ENTETE_LOURDE_ANCIEN" ]; then
        { printf '%s\n' "$PM_ENTETE_LOURDE"; tail -n +2 "$f"; } > "$f.tmp" && mv "$f.tmp" "$f" || exit 1
      fi
    fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" "${10}" "${11}" "${12}" >> "$f"
  ) 2>/dev/null || return 1
  chmod 600 "$f" 2>/dev/null || return 1
}

pm_connues_lourde() {   # fichier : les suites rouges ou instables de la dernière ligne (colonnes nommées par l'en-tête), en virgules ; rien quand le fichier ou la ligne manque
  [ -f "$1" ] || return 0
  LC_ALL=C awk -F'\t' 'NR == 1 { for (i = 1; i <= NF; i++) { if ($i == "suites_rouges") r = i; if ($i == "instables") s = i } } NR > 1 && NF > 0 { a = (r ? $r : ""); b = (s ? $s : "") } END { if (a != "" && b != "") print a "," b; else print a b }' "$1" 2>/dev/null
}

pm_dernier_vert_lourd() {   # fichier : le sommet de la dernière ligne `vert`, ou rien
  [ -f "$1" ] || return 0
  LC_ALL=C awk -F'\t' 'NR > 1 && $6 == "vert" { s = $4 } END { print s }' "$1" 2>/dev/null
}

# Chemins du runner et de la preuve : liste vivante, ici (l'ancienne liste de chemins est retirée) ; un dossier écrit avec « / » final.
PM_CHEMINS_RUNNER=(tests/run_all.sh ci/passage.sh tools/preuve_arbre.py tools/e2e_steps.sh tools/famille_outillage.py tools/preuve_mecanique.py)

pm_route_touchee() {   # base sommet : 0 quand un chemin changé entre eux est un chemin de PM_CHEMINS_RUNNER (ou quand on ne peut pas le dire)
  local changes p e
  changes=$(git -C "$PM_ESPACE" diff --name-only --no-renames "$1" "$2" 2>/dev/null) || return 0
  while IFS= read -r p; do
    [ -n "$p" ] || continue
    for e in "${PM_CHEMINS_RUNNER[@]}"; do
      case "$e" in
        */) case "$p" in "$e"*) return 0 ;; esac ;;
        *) [ "$p" = "$e" ] && return 0 ;;
      esac
    done
  done <<< "$changes"
  return 1
}

pm_etape_colima() {   # Colima arrêté : démarré ici (jamais depuis une session) ; un démarrage qui échoue est une étape en échec
  "${PM_CMD_COLIMA[@]}" status && return 0
  "${PM_CMD_COLIMA[@]}" start
}

pm_retraits_lourde() {   # les variables que la preuve lourde ne reçoit jamais (celles du train : jamais la vraie base)
  local v
  PM_RETRAITS=()
  for v in $(compgen -e PMZILLA_LAB_DB_) $(compgen -v CI_LOCAL_) $(compgen -v FINISH_) $(compgen -v PORTABLES_MAC_) PMZILLA_NO_EVALS PMZILLA_SKIP_GREEN_CHECK; do PM_RETRAITS+=(-u "$v"); done
}

pm_etape_conteneur() {   # [--travail suites] : le conteneur complet sur l'archive de main, ou le rejeu des suites rouges seules, sous l'environnement fermé : HOME, PATH et les dossiers du lab
  cd "$PM_ARBRE" || return 1
  pm_retraits_lourde
  env ${PM_RETRAITS[@]+"${PM_RETRAITS[@]}"} -i HOME="$HOME" PATH="$PATH" PMZILLA_LAB_WORKSPACE="$LAB_CONTENT_ROOT" PMZILLA_LAB_DATA="$LAB_DATA_FOLDER" \
    PMZILLA_LAB_WORKTREES="$LAB_WORKTREES_FOLDER" PMZILLA_LAB_RUN="$LAB_RUN_TREE" PMZILLA_LAB_CONTEXT="$LAB_CONTEXT_FOLDER" "${PM_CMD_CONTENEUR[@]}" run "$@"
}

pm_etape_mac() {   # [suites] : la passe Mac, ou le rejeu des suites rouges seules : même environnement fermé que la passe portable
  cd "$PM_ARBRE" || return 1
  [ "$#" -gt 0 ] || set -- --mac
  env -i HOME="$HOME" PATH="$PATH" UV_OFFLINE=1 RUN_ALL_SUITE_TIMEOUT="$PM_DELAI_SUITE" PMZILLA_LAB_WORKSPACE="$PM_ARBRE" \
    PMZILLA_LAB_DATA="$PM_DONNEES" PMZILLA_LAB_WORKTREES="$PM_LAB/worktrees" PMZILLA_LAB_RUN="$PM_LAB/run" PMZILLA_LAB_CONTEXT="$PM_LAB/contexte" \
    "${PM_CMD_MAC[@]}" "$@"
}

pm_etape_mecanique() {   # etape [arguments de la sortie de la porte] : l'outil de preuve mécanique de main, passage M seul
  local etape=$1
  shift
  pm_retraits_lourde
  env ${PM_RETRAITS[@]+"${PM_RETRAITS[@]}"} "${PM_CMD_MECANIQUE[@]}" run --sommet-train "$PM_SOMMET" --sommet-branche "$PM_SOMMET" --base "$PM_DERNIER_VERT" \
    --depot "$PM_ESPACE" --etape "$etape" "$@"
}

pm_rouges_conteneur() {   # sortie : les suites rouges de la phase portable (virgules), ou le nom de la phase base ou e2e ; rien quand aucune ligne rouge n'est lisible
  local phase suites
  for phase in base e2e portable; do
    if grep -aqE "^ci_passage : phase $phase : rouge" "$1" 2>/dev/null; then
      if [ "$phase" != portable ]; then echo "$phase"; return 0; fi
      suites=$(sed -n 's/^ci_passage : phase portable : rouge · [0-9]* s : \(.*\)$/\1/p' "$1" | sed -n 1p)
      case "$suites" in ''|code\ *|aucune\ *) return 0 ;; esac
      printf '%s\n' "$suites" | sed 's/[, ][, ]*/,/g'
      return 0
    fi
  done
}

pm_rouges_mac() {   # sortie : les suites rouges de la passe Mac (virgules), rien quand la ligne TOTAL n'est pas lisible
  sed -n 's/^TOTAL : .* suite(s) en échec : \(.*\) · durée totale.*/\1/p' "$1" | sed -n 1p | sed 's/[, ][, ]*/,/g'
}

# Le rejeu des suites rouges (design D1) : une seule relance, les suites rouges seules, dans la phase où elles étaient rouges. Rouges aux deux passages : confirmées (PM_L_ROUGES) ; vertes au rejeu :
# instables (PM_L_INSTABLES, jamais dans PM_L_ROUGES). Un rejeu dont la sortie ne montre ni la phase verte ni un nom rouge est un doute : tout reste confirmé. Rend 98 quand un train l'arrête.
# Les noms rejoués sont filtrés (`[A-Za-z0-9_.-]`, jamais développés en motif) ; `base`, `e2e` et `mecanique` ne se rejouent pas : ils restent confirmés rouges, seuls les autres noms d'une liste mixte sont relancés.
# Chaque suite Python rouge dont la sortie nomme ses tests n'est rejouée que par eux (pm_noms_rejeu) ; un nom que le rejeu ne peut pas rejouer (code 2 ou 5 du lanceur, aucune ligne verte) reste dans suites_rouges, jamais dans instables (D7).
pm_rejeu() {   # phase suites
  local phase=$1 suites sortie="$PM_DONNEES/sortie-rejeu.txt" rc vert=0 rouges="" confirmees="" instables="" s fixes="" modifie=0
  suites=$(printf '%s' "$2" | tr ',' '\n' | awk '/^[A-Za-z0-9_.-]+$/ && !vu[$0]++ && $0 != "base" && $0 != "e2e" && $0 != "mecanique" { s = (s == "" ? $0 : s "," $0) } END { print s }')
  # Les noms qui ne se rejouent pas (base, e2e, mecanique, ou un nom que le filtre refuse) restent confirmés rouges (D7) : jamais lâchés par un rejeu vert des autres.
  fixes=$(printf '%s' "$2" | tr ',' '\n' | awk -v ok=",$suites," 'NF && index(ok, "," $0 ",") == 0 && !vu[$0]++ { s = (s == "" ? $0 : s "," $0) } END { print s }')
  [ -n "$suites" ] || return 0
  rm -f "$sortie"
  # Les noms du rejeu (D3) : les tests nommés par la sortie de la phase, ou la suite entière.
  if [ "$phase" = conteneur ]; then pm_noms_rejeu "$PM_DONNEES/sortie-conteneur.txt" "$suites"; else pm_noms_rejeu "$PM_DONNEES/sortie-mac.txt" "$suites"; fi
  if [ "$phase" = conteneur ]; then pm_surveille "$sortie" pm_etape_conteneur --travail $PM_NOMS_REJEU; rc=$?; else pm_surveille "$sortie" pm_etape_mac $PM_NOMS_REJEU; rc=$?; fi
  [ "$rc" -ne 98 ] || return 98
  if [ "$rc" -eq 0 ]; then
    if [ "$phase" = conteneur ]; then
      if grep -aq '^ci_passage : phase portable : verte' "$sortie" && ! grep -aqE '^ci_passage : phase [a-z0-9]* : rouge' "$sortie"; then vert=1; fi
    elif grep -aq '^TOTAL : .*· tous réussis ·' "$sortie"; then vert=1; fi
  elif [ "$rc" -eq 1 ]; then
    if [ "$phase" = conteneur ]; then rouges=$(pm_rouges_conteneur "$sortie"); else rouges=$(pm_rouges_mac "$sortie"); fi
  fi
  if [ "$vert" -eq 1 ]; then
    PM_L_ROUGES=""; PM_L_INSTABLES=$suites; modifie=1
  elif [ -n "$rouges" ]; then
    for s in ${suites//,/ }; do
      case ",$rouges," in *",$s,"*) confirmees="${confirmees:+$confirmees,}$s" ;; *) instables="${instables:+$instables,}$s" ;; esac
    done
    [ -z "$confirmees" ] || { PM_L_ROUGES=$confirmees; PM_L_INSTABLES=$instables; modifie=1; }
  fi
  if [ "$modifie" -eq 1 ] && [ -n "$fixes" ]; then PM_L_ROUGES="$fixes${PM_L_ROUGES:+,$PM_L_ROUGES}"; fi   # les noms qui ne se rejouent pas restent confirmés
  return 0
}

pm_l_impossible() { PM_L_VERDICT=impossible; PM_L_ETAPE=$1; PM_L_ROUGES=""; PM_L_INSTABLES=""; PM_L_VERTES=""; }

# une passe de la preuve lourde : 0 (verdict posé dans PM_L_*) ou 98 (un train l'a interrompue)
# La colonne suites_vertes : les suites passées vertes de la passe, lues dans la ligne « suites vertes : a b c » de la sortie de chaque phase lancée (conteneur puis Mac), noms sobres, sans doublon,
# jamais une suite rouge ni instable ; la sortie d'un rejeu n'y ajoute rien. Une phase lancée sans cette ligne (ou une phase base ou e2e rouge, ou une ligne autre que vert ou rouge) : la colonne entière est vide.
pm_vertes_lire() {   # fichier : les noms de la ligne (virgules), 1 quand la ligne manque
  grep -aq '^suites vertes :' "$1" 2>/dev/null || return 1
  sed -n 's/^suites vertes :[ ]*//p' "$1" | tr ' ,' '\n\n' | awk '/^[A-Za-z0-9_.-]+$/ && !vu[$0]++ { s = (s == "" ? $0 : s "," $0) } END { print s }'
}

pm_vertes_poser() {   # PM_L_VERTES d'après les sorties de la passe qui vient de rendre son verdict
  local c m tout=""
  PM_L_VERTES=""
  case "$PM_L_VERDICT:$PM_L_ETAPE" in
    vert:*|rouge:mac|rouge:mecanique)
      c=$(pm_vertes_lire "$PM_DONNEES/sortie-conteneur.txt") || return 0
      m=$(pm_vertes_lire "$PM_DONNEES/sortie-mac.txt") || return 0
      tout="$c,$m" ;;
    rouge:conteneur)
      case "$PM_L_ROUGES" in base|e2e) return 0 ;; esac
      tout=$(pm_vertes_lire "$PM_DONNEES/sortie-conteneur.txt") || return 0 ;;
    *) return 0 ;;
  esac
  PM_L_VERTES=$(printf '%s' "$tout" | tr ',' '\n' | awk -v ex=",$PM_L_ROUGES,$PM_L_INSTABLES," 'NF && !vu[$0]++ && index(ex, "," $0 ",") == 0 { s = (s == "" ? $0 : s "," $0) } END { print s }')
}

pm_lourde_passe() {   # 0 (verdict posé dans PM_L_*, suites vertes comprises) ou 98 (un train l'a interrompue)
  local code
  pm_lourde_passe_corps; code=$?
  if [ "$code" -eq 0 ]; then pm_vertes_poser; fi
  return "$code"
}

pm_lourde_passe_corps() {
  local code rc1 rc2 suites sortie_c sortie_m
  PM_L_VERDICT=""; PM_L_ETAPE=""; PM_L_ROUGES=""; PM_L_INSTABLES=""; PM_L_VERTES=""
  PM_PROCHAINE=$(( $(date +%s) + PM_INTERVALLE ))
  PM_SOMMET=$PM_SOMMET_LU
  rm -rf "$PM_LAB"
  mkdir -p "$PM_ARBRE" "$PM_DONNEES" "$PM_LAB/worktrees" "$PM_LAB/run" "$PM_LAB/contexte" || { pm_l_impossible archive; return 0; }
  for code in archive dépôt npm; do
    case "$code" in archive) pm_etape archive "$PM_DONNEES/sortie-preparation.txt" pm_etape_archive ;; dépôt) pm_etape dépôt "$PM_DONNEES/sortie-preparation.txt" pm_etape_depot ;;
      npm) pm_etape npm "$PM_DONNEES/sortie-preparation.txt" pm_etape_npm ;; esac
    rc1=$?
    [ "$rc1" -ne 98 ] || return 98
    [ "$rc1" -eq 0 ] || { pm_l_impossible "$PM_ETAPE"; return 0; }
  done
  sortie_c="$PM_DONNEES/sortie-conteneur.txt"; sortie_m="$PM_DONNEES/sortie-mac.txt"
  pm_surveille "$PM_DONNEES/sortie-colima.txt" pm_etape_colima; rc1=$?
  [ "$rc1" -ne 98 ] || return 98
  [ "$rc1" -eq 0 ] || { pm_l_impossible colima; return 0; }
  pm_surveille "$sortie_c" pm_etape_conteneur; rc1=$?
  [ "$rc1" -ne 98 ] || return 98
  case "$rc1" in
    0) if grep -aqE '^ci_passage : phase [a-z0-9]* : rouge' "$sortie_c" || ! grep -aq '^ci_passage : phase portable : verte' "$sortie_c" \
          || ! grep -aq '^ci_passage : phase base : verte' "$sortie_c" || ! grep -aq '^ci_passage : phase e2e : verte' "$sortie_c"; then pm_l_impossible conteneur; return 0; fi ;;
    1) suites=$(pm_rouges_conteneur "$sortie_c")
       if [ -z "$suites" ]; then pm_l_impossible conteneur; return 0; fi
       PM_L_VERDICT=rouge; PM_L_ETAPE=conteneur; PM_L_ROUGES=$suites
       case "$suites" in base|e2e) ;; *) pm_rejeu conteneur "$suites"; rc1=$?; [ "$rc1" -ne 98 ] || return 98 ;; esac
       return 0 ;;
    *) pm_l_impossible conteneur; return 0 ;;
  esac
  pm_surveille "$sortie_m" pm_etape_mac; rc2=$?
  [ "$rc2" -ne 98 ] || return 98
  case "$rc2" in
    0) grep -aq '^TOTAL : .*· tous réussis ·' "$sortie_m" || { pm_l_impossible mac; return 0; } ;;
    1) suites=$(pm_rouges_mac "$sortie_m")
       if [ -z "$suites" ]; then pm_l_impossible mac; return 0; fi
       PM_L_VERDICT=rouge; PM_L_ETAPE=mac; PM_L_ROUGES=$suites
       pm_rejeu mac "$suites"; rc1=$?; [ "$rc1" -ne 98 ] || return 98
       return 0 ;;
    *) pm_l_impossible mac; return 0 ;;
  esac
  if [ -n "$PM_DERNIER_VERT" ] && pm_route_touchee "$PM_DERNIER_VERT" "$PM_SOMMET"; then
    pm_surveille "$PM_DONNEES/sortie-mecanique-1.txt" pm_etape_mecanique temoins; rc1=$?
    [ "$rc1" -ne 98 ] || return 98
    if [ "$rc1" -eq 0 ]; then
      pm_surveille "$PM_DONNEES/sortie-mecanique-2.txt" pm_etape_mecanique compte --sortie-gate "$sortie_c" --code-gate 0 --sortie-gate-mac "$sortie_m" --code-gate-mac "$rc2"; rc1=$?
      [ "$rc1" -ne 98 ] || return 98
    fi
    if [ "$rc1" -ne 0 ]; then
      if [ "$rc1" -ge 126 ]; then pm_l_impossible mecanique; else PM_L_VERDICT=rouge; PM_L_ETAPE=mecanique; PM_L_ROUGES=mecanique; fi
      return 0
    fi
  fi
  PM_L_VERDICT=vert; PM_L_ETAPE=""; PM_L_ROUGES=""
  return 0
}

# La sortie d'une preuve lourde `rouge` ou `impossible` (train-run-tree-follows-main, D5) : copiée octet pour octet, avant que la passe portable ne retire le dossier du lab, dans
# <dossier du job>/sorties-lourdes/<début>-<sommet12>/ (dossier 700, fichiers 600) ; PM_NB_GARDEES dossiers au plus, les plus anciens retirés, jamais un nom d'une autre forme.
# Une copie ou un élagage en échec ne change rien d'autre qu'une phrase. Remplace : rien (la sortie partait avec le dossier du lab). Retrait : permanent.
pm_garder_sorties() {   # début_iso sommet : 0 gardée (nom dans PM_NOM_GARDE), 1 rien à garder, 2 échec
  local debut="$1" sommet="$2" base="$PM_JOB/sorties-lourdes" nom dossier f nb existe=0 d n
  for f in sortie-mac.txt sortie-conteneur.txt sortie-preparation.txt sortie-colima.txt sortie-mecanique-1.txt sortie-mecanique-2.txt; do
    [ ! -f "$PM_DONNEES/$f" ] || existe=1
  done
  [ "$existe" -eq 1 ] || return 1
  nom="$(printf '%s' "$debut" | tr ':' '-')-$(printf '%s' "$sommet" | cut -c1-12)"
  dossier="$base/$nom"
  ( umask 077; mkdir -p "$base" && mkdir "$dossier" ) 2>/dev/null || return 2
  chmod 700 "$dossier" 2>/dev/null || return 2
  for f in sortie-mac.txt sortie-conteneur.txt sortie-preparation.txt sortie-colima.txt sortie-mecanique-1.txt sortie-mecanique-2.txt; do
    [ -f "$PM_DONNEES/$f" ] || continue
    cp "$PM_DONNEES/$f" "$dossier/$f" 2>/dev/null && chmod 600 "$dossier/$f" 2>/dev/null || return 2
  done
  PM_NOM_GARDE=$nom
  nb=0
  for d in "$base"/*; do
    n=$(basename "$d")
    case "$n" in
      [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f])
        [ -d "$d" ] && [ ! -L "$d" ] && nb=$(( nb + 1 )) ;;
    esac
  done
  for d in "$base"/*; do
    [ "$nb" -gt "$PM_NB_GARDEES" ] || break
    n=$(basename "$d")
    case "$n" in
      [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f])
        if [ -d "$d" ] && [ ! -L "$d" ]; then rm -rf "$d" 2>/dev/null || return 2; nb=$(( nb - 1 )); fi ;;
    esac
  done
  return 0
}

pm_copie_apres_vert() {   # test-strategy-pinned-copy, D3 : la mise à jour de la copie épinglée, une fois, après une preuve lourde verte seulement ; son échec ne change pas le verdict
  local code plafond pid debut attente=0 depasse=0
  [ "$PM_L_VERDICT" = vert ] || return 0
  plafond=$(pm_entier "${PORTABLES_MAC_PLAFOND_COPIE:-}" "$PM_PLAFOND_COPIE_SECONDES")
  debut=$(date +%s)
  set -m
  "${PM_CMD_COPIE[@]}" update </dev/null >/dev/null 2>&1 &
  pid=$!
  PM_PID_ETAPE=$pid
  set +m
  while kill -0 "$pid" 2>/dev/null; do
    if [ $(( $(date +%s) - debut )) -ge "$plafond" ]; then   # trop longue : arrêtée avec son groupe, le verdict de la nuit ne change pas
      depasse=1
      kill -TERM -- "-$pid" 2>/dev/null
      while kill -0 "$pid" 2>/dev/null && [ "$attente" -lt 25 ]; do sleep 0.2; attente=$(( attente + 1 )); done
      kill -0 "$pid" 2>/dev/null && kill -KILL -- "-$pid" 2>/dev/null
      break
    fi
    sleep 0.2
  done
  { wait "$pid"; code=$?; } 2>/dev/null
  PM_PID_ETAPE=""
  [ "$depasse" -eq 0 ] || code=124
  pm_dire "copie épinglée : code $code"
}

# --- la nuit du trunk (test-strategy-night-pass, design D5 à D8 ; voie 1, test-strategy-night-without-freeze, design D4 ; test-strategy-switchover-follow-up, design D2) ---------------------------------------------------------------------
# Après une ligne de preuve lourde `rouge` : la mesure des rouges de la nuit, sans juge, sans recherche de commit fautif, sans retour en arrière, sans marque de suspension et sans commit nommé. Chaque suite rouge confirmée est classée par tools/nuit_trunk.py (nouvelle ou
# déjà connue de la ligne de preuve lourde précédente), les instables sont comptées à part ; une ligne de nuit/mesure.tsv et les lignes du matin suivent.
# `impossible`, `inchangé` et `vert` écrivent la ligne de la nuit sans classe (pm_nuit_verte).
# Une ligne de mesure chaque nuit (D5) : verte, inchangée ou impossible, sans rouge (pm_nuit_verte).
# Remplace : la recherche du commit fautif, l'action et la marque de suspension de la nuit. Retrait : permanent tant que le trunk est la route du produit.
pm_nt() { python3 -I -B "$PM_CODE/tools/nuit_trunk.py" "$@"; }
pm_ech() { python3 -I -B "$PM_CODE/tools/echappements.py" "$@"; }   # test-strategy-escapes (D1) : l'apprentissage des échappements, appelé après la mesure d'une nuit rouge

pm_nt_jour_de_nuit() {   # PM_NT_JOUR : la date de Paris de la fin de la plage de la nuit (22:00 à 07:00) : une passe finie à 23:30 est la nuit du lendemain, comme la section du dossier de nuit
  PM_NT_JOUR=$(pm_nt jour-de-nuit --instant "$(date +%s)" 2>/dev/null) || PM_NT_JOUR=""   # un échec de Python ne donne jamais la date locale : le jour vide arrête la mesure (nuit-trunk-mesure)
}

pm_nt_noms() {   # liste (virgules) : les seuls noms de suites bien formés, chacun une fois, en virgules
  printf '%s' "$1" | tr ',' '\n' | awk '/^[A-Za-z0-9_.-]+$/ && !vu[$0]++ { s = (s == "" ? $0 : s "," $0) } END { print s }'
}

pm_nt_dire_lignes() { local ligne; while IFS= read -r ligne; do [ -z "$ligne" ] || pm_dire "$ligne"; done; }

pm_nuit_verte() {   # nuit sans ligne rouge (vert, inchangé, impossible) : une ligne de mesure sans rouge (design D5 : une ligne par nuit)
  pm_nt_jour_de_nuit
  [ -n "$PM_NT_JOUR" ] || { pm_phrase nuit-trunk-mesure; return 0; }
  pm_nt mesure --verte --donnees "$LAB_DATA_FOLDER" --jour "$PM_NT_JOUR" --ecrire >/dev/null 2>&1 \
    || { pm_phrase nuit-trunk-mesure; return 0; }
}

pm_nuit_trunk() {   # après une ligne rouge : la mesure des rouges de la nuit et les lignes du matin ; PM_CONNUES : les suites rouges ou instables de la ligne de preuve lourde précédente
  local suites instables connues code_ech
  pm_nt_jour_de_nuit
  [ -n "$PM_NT_JOUR" ] || { pm_phrase nuit-trunk-mesure; return 0; }
  suites=$(pm_nt_noms "$PM_L_ROUGES"); instables=$(pm_nt_noms "$PM_L_INSTABLES"); connues=$(pm_nt_noms "$PM_CONNUES")
  pm_nt mesure --donnees "$LAB_DATA_FOLDER" --jour "$PM_NT_JOUR" --suites "$suites" --connues "$connues" --instables "$instables" --ecrire >/dev/null 2>&1 \
    || pm_phrase nuit-trunk-mesure
  # test-strategy-escapes (D1) : les mêmes listes que la mesure, plus la preuve lourde de la tâche ; l'échec ne change aucun code de la nuit ; la phrase des noms indisponibles sort du seul code 4 ; la nuit n'écrit que les liens en attente (D2) : ni branche ni commit, appliquer est lancé par Janus dans un worktree apprentissage/<AAAAMMJJ>
  code_ech=0
  pm_ech apprendre --donnees "$LAB_DATA_FOLDER" --jour "$PM_NT_JOUR" --root "$PM_ESPACE" --lourde "$PM_JOB/preuve-lourde.tsv" --suites "$suites" --connues "$connues" --instables "$instables" >/dev/null 2>&1 || code_ech=$?
  [ "$code_ech" -ne 4 ] || pm_phrase echappements-noms
  pm_nt ligne-matin --donnees "$LAB_DATA_FOLDER" --jour "$PM_NT_JOUR" --verdict rouge --rouges "$suites" 2>/dev/null | pm_nt_dire_lignes
  return 0
}

pm_lourde_principal() {   # 0 : la ligne est écrite ; 1 : le fichier n'est pas inscriptible
  local f="$PM_JOB/preuve-lourde.tsv" debut debut_iso essai=1 code fin_iso etape_ecrite
  debut=$(date +%s); debut_iso=$(date +%Y-%m-%dT%H:%M:%S)
  PM_L_INSTABLES=""; PM_L_VERTES=""
  PM_DERNIER_VERT=$(pm_dernier_vert_lourd "$f")
  PM_CONNUES=$(pm_connues_lourde "$f")   # lues avant l'écriture de la ligne de cette passe : les suites rouges ou instables de la ligne précédente
  PM_ECHEANCE=$(( debut + PM_PLAFOND ))
  if [ -z "$PM_SOMMET_LU" ]; then
    PM_L_VERDICT=impossible; PM_L_ETAPE=archive; PM_L_ROUGES=""
  elif [ "$PM_DERNIER_VERT" = "$PM_SOMMET_LU" ]; then
    PM_L_VERDICT=inchangé; PM_L_ETAPE=""; PM_L_ROUGES=""
  else
    while :; do
      if ! pm_attendre; then pm_nettoyer_arbre; pm_l_impossible attente; break; fi
      pm_lourde_passe; code=$?
      pm_nettoyer_arbre
      if [ "$code" -ne 98 ]; then break; fi
      if [ "$essai" -ge 2 ]; then pm_l_impossible train; break; fi
      essai=2
      pm_phrase train-pendant
    done
  fi
  fin_iso=$(date +%Y-%m-%dT%H:%M:%S)
  etape_ecrite=$PM_L_ETAPE   # Q20 : un lancement hors launchd (XPC_SERVICE_NAME autre que l'étiquette, posée par launchd seul) marque sa ligne `vert` « manuelle-F » dans la colonne d'étape
  if [ "$PM_L_VERDICT" = vert ] && [ -z "$etape_ecrite" ] && [ "${XPC_SERVICE_NAME:-}" != "$PM_ETIQUETTE" ]; then etape_ecrite=manuelle-F; fi
  pm_ecrire_lourde "$f" "$debut_iso" "$fin_iso" "$(( $(date +%s) - debut ))" "$PM_SOMMET_LU" "$PM_DERNIER_VERT" "$PM_L_VERDICT" "$etape_ecrite" "$PM_L_ROUGES" "$PM_L_INSTABLES" "" "$PM_L_VERTES" || return 1
  pm_dire "preuve lourde $PM_L_VERDICT : ${PM_L_ETAPE:-aucune} · ${PM_L_ROUGES:-aucune}"
  pm_copie_apres_vert
  case "$PM_L_VERDICT:$PM_L_ETAPE" in   # D5 : rouge ou impossible seulement, jamais à l'étape attente (aucune étape lancée, le dossier du lab date d'un autre lancement)
    *:attente) ;;
    rouge:*|impossible:*)
      if [ -n "$PM_SOMMET_LU" ]; then
        pm_garder_sorties "$debut_iso" "$PM_SOMMET_LU"; code=$?
        case "$code" in 0) pm_dire "sortie de la preuve lourde gardée : $PM_NOM_GARDE" ;; 2) pm_phrase sortie-non-gardee ;; esac
      fi ;;
  esac
  if [ "$PM_L_VERDICT" = rouge ]; then pm_nuit_trunk || true; else pm_nuit_verte || true; fi   # la nuit du trunk ne change aucun code
  return 0
}

# --- le verrou de la tâche (design D1) : un dossier avec son pid et son début, écrits puis renommés ---------------------------------------
pm_ecrire_nombre() { printf '%s\n' "$2" > "$1.tmp" && mv "$1.tmp" "$1"; }

pm_age_dossier() { python3 -I -c 'import os, sys, time; print(int(time.time() - os.stat(sys.argv[1]).st_mtime))' "$1" 2>/dev/null; }

pm_verrou_prendre() {   # 0 : pris ; 5 : tenu par une autre passe. Un verrou périmé est retiré avec sa ligne, puis la prise recommence
  local verrou="$PM_JOB/verrou" pid age perime tentative=0
  while [ "$tentative" -lt 3 ]; do
    if mkdir "$verrou" 2>/dev/null; then
      pm_ecrire_nombre "$verrou/pid" "$$" && pm_ecrire_nombre "$verrou/debut" "$(date +%s)"
      PM_VERROU_PRIS=1
      return 0
    fi
    pid=$(cat "$verrou/pid" 2>/dev/null)
    case "$pid" in
      ""|*[!0-9]*)
        age=$(pm_age_dossier "$verrou")
        if [ -n "$age" ] && [ "$age" -gt "$PM_FRAIS_SECONDES" ]; then perime=1; else perime=0; fi ;;
      *)
        if kill -0 "$pid" 2>/dev/null; then perime=0; else perime=1; fi ;;
    esac
    [ "$perime" -eq 1 ] || return 5
    rm -rf "$verrou"
    pm_phrase verrou-perime
    tentative=$(( tentative + 1 ))
  done
  return 5
}

pm_sortie() {   # à la sortie, quelle qu'elle soit : l'étape en cours arrêtée (son groupe), l'arbre retiré, le verrou rendu s'il est le nôtre
  local pid=${PM_PID_ETAPE:-} attente=0
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null
    while kill -0 "$pid" 2>/dev/null && [ "$attente" -lt 300 ]; do sleep 0.2; attente=$(( attente + 1 )); done
    kill -0 "$pid" 2>/dev/null && kill -KILL -- "-$pid" 2>/dev/null
  fi
  PM_PID_ETAPE=""
  pm_nettoyer_arbre
  if [ "${PM_VERROU_PRIS:-0}" -eq 1 ] && [ "$(cat "$PM_JOB/verrou/pid" 2>/dev/null)" = "$$" ]; then rm -rf "$PM_JOB/verrou"; fi
}

pm_variable_de_test() {
  [ -n "${PORTABLES_MAC_LANCEUR+x}" ] || [ -n "${PORTABLES_MAC_LECTEUR+x}" ] || [ -n "${PORTABLES_MAC_GARDE_MATIN+x}" ] \
    || [ -n "${PORTABLES_MAC_INTERVALLE+x}" ] || [ -n "${PORTABLES_MAC_PLAFOND+x}" ] \
    || [ -n "${PORTABLES_MAC_CONTENEUR+x}" ] || [ -n "${PORTABLES_MAC_MAC+x}" ] || [ -n "${PORTABLES_MAC_MECANIQUE+x}" ] \
    || [ -n "${PORTABLES_MAC_COLIMA+x}" ] || [ -n "${PORTABLES_MAC_SANS_LOURDE+x}" ] || [ -n "${PORTABLES_MAC_SORTIES_GARDEES+x}" ] \
    || [ -n "${PORTABLES_MAC_COPIE+x}" ] || [ -n "${PORTABLES_MAC_PLAFOND_COPIE+x}" ] \
    || [ -n "${PORTABLES_MAC_MANUELLE_F+x}" ]
}

pm_job_reel() {   # 0 si le dossier de la tâche (PM_JOB) est, par realpath, celui du vrai lab (dossier du clone commun de ce code, sans aucune variable d'environnement) ; une résolution impossible vaut vrai (fermé en cas de doute)
  local commun reel ici
  commun=$(git -C "$PM_CODE" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return 0
  reel=$(cd -P "$(dirname "$(dirname "$commun")")" 2>/dev/null && pwd -P) || return 0
  ici=$(cd -P "$PM_JOB" 2>/dev/null && pwd -P) || return 0
  [ "$ici" = "$reel/portables-mac" ]
}

pm_entier() {   # valeur défaut : la valeur quand c'est un entier positif, sinon le défaut
  case "$1" in ""|*[!0-9]*|0*) echo "$2" ;; *) echo "$1" ;; esac
}

pm_ecrire_ligne() {   # verdict étape suites confirmées non-reproduites lentes sommet : la ligne de cette passe, fin et durée lues maintenant
  pm_ecrire_resultat "$PM_RESULTATS" "$PM_DEBUT_ISO" "$(date +%Y-%m-%dT%H:%M:%S)" "$(( $(date +%s) - PM_DEBUT ))" "$7" "$1" "$2" "$3" "$4" "$5" "$6"
}

pm_impossible() {   # étape [code du lanceur] : la ligne `impossible` et sa phrase
  pm_ecrire_ligne impossible "$1" 0 "" "" "" "${PM_SOMMET:-$PM_SOMMET_LU}" || return 4
  pm_phrase_impossible "$1" "${2:-}"
}

pm_principal() {
  local code essai=1 minutes
  [ "$#" -eq 0 ] || { pm_phrase usage; return 2; }
  [ -z "${CLAUDECODE+x}" ] || { pm_phrase session; return 3; }
  if [ "${XPC_SERVICE_NAME:-}" = "$PM_ETIQUETTE" ] && pm_variable_de_test; then pm_phrase test-launchd; return 6; fi
  # Le script se lance par son lien du dossier du lab : on résout le lien pour trouver le dossier de code, jamais le dossier du lab.
  local soi="$0" cible
  while [ -L "$soi" ]; do
    cible=$(readlink "$soi")
    case "$cible" in /*) soi=$cible ;; *) soi="$(dirname "$soi")/$cible" ;; esac
  done
  PM_CODE=$(cd "$(dirname "$soi")/.." && pwd -P) || { pm_phrase dossiers; return 4; }
  . "$PM_CODE/tools/lab_paths.sh" 2>/dev/null || { pm_phrase dossiers; return 4; }
  lab_paths_init >/dev/null 2>&1 || { pm_phrase dossiers; return 4; }
  PM_ESPACE=$LAB_CONTENT_ROOT
  PM_JOB="$LAB_FOLDER/portables-mac"
  PM_RESULTATS="$PM_JOB/resultats.tsv"
  PM_LAB="$PM_JOB/lab"; PM_ARBRE="$PM_LAB/arbre"; PM_DONNEES="$PM_LAB/data"
  ( umask 077; mkdir -p "$PM_JOB" ) 2>/dev/null || { pm_phrase dossiers; return 4; }
  if pm_variable_de_test && pm_job_reel; then pm_phrase doublure-sur-reel; return 4; fi   # N1 : avec une doublure, preuve-lourde.tsv ne se résout jamais (realpath) vers celui du vrai dossier de données, quelle que soit la variable d'environnement héritée
  PM_VERROU_PRIS=0
  trap pm_sortie EXIT
  trap 'exit 143' INT TERM
  pm_verrou_prendre; code=$?
  if [ "$code" -ne 0 ]; then pm_phrase autre-passe; return 5; fi
  ( umask 077; : >> "$PM_RESULTATS" ) 2>/dev/null || { pm_phrase dossiers; return 4; }
  set -u
  PM_INTERVALLE=$(pm_entier "${PORTABLES_MAC_INTERVALLE:-}" "$PM_INTERVALLE_SECONDES")
  PM_PLAFOND=$(pm_entier "${PORTABLES_MAC_PLAFOND:-}" "$PM_PLAFOND_SECONDES")
  PM_NB_GARDEES=$(pm_entier "${PORTABLES_MAC_SORTIES_GARDEES:-}" "$PM_SORTIES_GARDEES")
  PM_CMD_LANCEUR=("$(command -v bash)" tests/run_all.sh)
  [ -z "${PORTABLES_MAC_LANCEUR:-}" ] || PM_CMD_LANCEUR=("$PORTABLES_MAC_LANCEUR")
  PM_CMD_LECTEUR=(python3 -I -B "$PM_CODE/tools/finish_lock.py")
  [ -z "${PORTABLES_MAC_LECTEUR:-}" ] || PM_CMD_LECTEUR=("$PORTABLES_MAC_LECTEUR")
  PM_CMD_GARDE=(bash "$PM_CODE/tools/morning_state.sh")
  [ -z "${PORTABLES_MAC_GARDE_MATIN:-}" ] || PM_CMD_GARDE=("$PORTABLES_MAC_GARDE_MATIN")
  PM_CMD_CONTENEUR=(bash "$PM_CODE/tools/ci_local.sh")
  [ -z "${PORTABLES_MAC_CONTENEUR:-}" ] || PM_CMD_CONTENEUR=("$PORTABLES_MAC_CONTENEUR")
  PM_CMD_MAC=("$(command -v bash)" tests/run_all.sh)
  [ -z "${PORTABLES_MAC_MAC:-}" ] || PM_CMD_MAC=("$PORTABLES_MAC_MAC")
  PM_CMD_MECANIQUE=(python3 -I "$PM_CODE/tools/preuve_mecanique.py")
  [ -z "${PORTABLES_MAC_MECANIQUE:-}" ] || PM_CMD_MECANIQUE=("$PORTABLES_MAC_MECANIQUE")
  PM_CMD_COPIE=(bash "$PM_CODE/tools/copie_epinglee.sh")
  [ -z "${PORTABLES_MAC_COPIE:-}" ] || PM_CMD_COPIE=("$PORTABLES_MAC_COPIE")
  PM_CMD_COLIMA=(colima)
  [ -z "${PORTABLES_MAC_COLIMA:-}" ] || PM_CMD_COLIMA=("$PORTABLES_MAC_COLIMA")
  PM_COMMUN=$(git -C "$PM_ESPACE" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || PM_COMMUN=""
  PM_DEBUT=$(date +%s); PM_DEBUT_ISO=$(date +%Y-%m-%dT%H:%M:%S)
  PM_ECHEANCE=$(( PM_DEBUT + PM_PLAFOND ))
  PM_ETAPE=""; PM_CODE_LANCEUR=""; PM_INTERROMPU=0; PM_PROCHAINE=0; PM_VERDICT=""
  PM_SUITES=0; PM_LENTES=""; PM_CONFIRMEES=""; PM_NON_REPRODUITES=""
  PM_SOMMET_LU=$(git -C "$PM_ESPACE" rev-parse --verify -q "refs/heads/main^{commit}" 2>/dev/null) || PM_SOMMET_LU=""
  PM_SOMMET=$PM_SOMMET_LU
  if [ -z "${PORTABLES_MAC_SANS_LOURDE+x}" ]; then   # la preuve lourde de main d'abord ; la passe portable de ce lancement suit, avec son propre plafond d'attente
    pm_lourde_principal; PM_CODE_LOURDE=$?
    if [ "$PM_CODE_LOURDE" -ne 0 ]; then pm_phrase dossiers; return 4; fi
    PM_DEBUT=$(date +%s); PM_DEBUT_ISO=$(date +%Y-%m-%dT%H:%M:%S)
    PM_ECHEANCE=$(( PM_DEBUT + PM_PLAFOND ))
  fi
  if [ -n "$PM_SOMMET_LU" ] && pm_a_sauter "$PM_RESULTATS" "$PM_SOMMET_LU"; then
    pm_ecrire_ligne inchangé "" 0 "" "" "" "$PM_SOMMET_LU" || { pm_phrase dossiers; return 4; }
    pm_phrase inchange
    return 0
  fi
  while :; do
    if ! pm_attendre; then
      pm_nettoyer_arbre
      pm_impossible attente || { pm_phrase dossiers; return 4; }
      return 0
    fi
    pm_passe; code=$?
    pm_nettoyer_arbre
    case "$code" in
      0)
        pm_ecrire_ligne "$PM_VERDICT" "" "$PM_SUITES" "$PM_CONFIRMEES" "$PM_NON_REPRODUITES" "$PM_LENTES" "$PM_SOMMET" || { pm_phrase dossiers; return 4; }
        minutes=$(( ( $(date +%s) - PM_DEBUT + 30 ) / 60 ))
        pm_phrase_passe "$PM_VERDICT" "$PM_SUITES" "$(pm_compter "$PM_CONFIRMEES")" "$(pm_compter "$PM_NON_REPRODUITES")" "$(pm_compter "$PM_LENTES")" "$minutes"
        return 0 ;;
      98)
        if [ "$essai" -ge 2 ]; then
          pm_impossible train || { pm_phrase dossiers; return 4; }
          return 0
        fi
        essai=2
        pm_phrase train-pendant ;;
      *)
        pm_impossible "$PM_ETAPE" "$PM_CODE_LANCEUR" || { pm_phrase dossiers; return 4; }
        return 0 ;;
    esac
  done
}

# Lancé directement (et non sourcé) : la passe ; sourcé, les fonctions seules (les tests).
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  pm_principal "$@"
  exit $?
fi
