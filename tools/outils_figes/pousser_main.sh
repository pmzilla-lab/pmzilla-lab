#!/bin/bash
# PMZilla Lab : enveloppe figée du tronc direct, ALLÉGÉE (change test-strategy-simple-push, design D4, D6, D8 ; R-20261216-14, -15, -16) : elle pousse main depuis le dépôt de la session.
#
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/pousser_main.sh <branche>
#
# Une seule forme : la branche. Toute autre (la forme atelier, les formes de retour en arrière) : 96 (« argument refusé : branche »). Aucune ligne n'imprime le nom de la branche. Dans cet ordre, au premier échec l'arrêt, rien n'est fait :
#  - le relevé des empreintes (97) : l'enveloppe, enveloppe.sh, dossiers.conf et les outils de contrôle de la copie figée ; puis la clé `trunk` de dossiers.conf : tant qu'elle n'est pas `actif`, 95
#    « pas encore en service : trunk non activé », avant les arguments ;
#  - les arguments (96) ; aucun verrou de fin vivant (95) ; le dépôt de la clé `workspace` est sur main (95) ;
#  - l'avance rapide de main vers le sommet (95) ; la route R2 (92) ; le code 91 réduit (refus_tronc.py : liste de masquage, liste des suites de protection ou garde Jira desserrée, geste de l'auteur) ;
#  - le relevé avant poussée de l'arbre exact (<donnees>/ci/avant-poussee/<arbre>.json) : absent, illisible ou d'un autre arbre, 95 « relevé manquant » ; rouge, 95 « relevé rouge » ;
#  - quand la plage touche la liste sensible (voie_protegee.py, code 1) : la revue d'Argus de l'arbre exact (<donnees>/revue-poussee/<arbre>.json) verte, sinon 95 ;
#  - `git merge --ff-only` du SOMMET EXACT lu au départ (jamais du nom de la branche), puis `git push origin <sommet>:refs/heads/main`, jamais forcé (refus : 94 « poussée refusée par le dépôt distant : main
#    local avancé de <a> à <b> », l'avance locale reste et est rapportée) ; `run_worktree.sh update` une fois (ligne « dossier d'exécution : code <n> », l'enveloppe rend 0).
# Les contrôles de la voie, de la route R2 et du 91 sont lancés depuis la COPIE FIGÉE (copie/tools/), sous `python3 -I`, dans l'environnement fermé, le dépôt étant le dossier courant : jamais l'outil du dépôt ni de la branche.
# Journal : chaque appel qui passe le verrou de fin et lit l'arbre ajoute une ligne à <donnees>/trunk/poussees.tsv : date, forme, main avant, main après, arbre court, cause (poussee, pas-d-avance-rapide, route-r2,
# protection-donnees-reelles, releve-manquant, releve-rouge, revue-argus-absente), durée de la poussée avant-poussée lue du relevé (vide sans relevé), durée de l'enveloppe en secondes ; ni nom de branche ni chemin.
# Les enregistrements lus ne sont jamais écrits ici. Aucune marque de nuit n'est lue : une nuit en échec ne suspend rien.
# Codes : 0 poussé ; 91 protection des données réelles ; 92 route R2 ; 94 poussée refusée après l'avance locale ; 95 état refusé, rien n'a été fait ; 96 argument refusé ; 97 empreinte ou outil absent (le code 93 n'est plus rendu).
# Elle ne pousse JAMAIS autre chose que main, jamais en force, jamais une étiquette. Bash 3.2 (macOS) : `[[ ]]` et `$$` seulement.
# Installation : A6, par l'auteur. Remplace : la version qui lisait le verdict du juge, la sélection et la voie protégée entière. Retrait : permanent tant que le tronc est la route du produit.
# R-20261111-13, -15 : première instruction, avant tout nom de commande (une fonction exportée ou BASH_ENV ne doit rien exécuter ici). Relance sous `env -i` (rien de la session ne passe) par /bin/bash --noprofile --norc ;
# le marqueur est le PID, conservé par exec. Limite réelle (R-20261111-19 à -22, -23, -38) : l'appel se fait dans la forme /bin/bash --noprofile --norc -p. Sur le /bin/bash 3.2.57 du Mac, -p ferme BASH_ENV, ENV, les fonctions
# importées et SHELLOPTS ; CDPATH y reste suivi : il est tenu par la relance sous `env -i` ci-dessus et par la garde de session. Restent à la garde : PATH, IFS, LANG, LC_*, et le marqueur.
if [[ ${FIGE_RELANCE-} != "$$" ]]; then
  exec /usr/bin/env -i "FIGE_RELANCE=$$" /bin/bash --noprofile --norc "$0" "$@"
fi
unset FIGE_RELANCE
case "$0" in */*) ICI=${0%/*} ;; *) ICI=. ;; esac
ICI=$(cd -P -- "$ICI" 2>/dev/null && pwd -P) || exit 97
FIGES=$ICI
if [ ! -r "$FIGES/enveloppe.sh" ]; then
  printf "outil figé : empreinte différente de son relevé, rien n'est lancé : enveloppe.sh\n" >&2
  exit 97
fi
. "$FIGES/enveloppe.sh"
fige_verifier pousser_main.sh enveloppe.sh dossiers.conf copie/tools/voie_protegee.py copie/tools/select_suites.py copie/tools/route_r2.py copie/tools/causes_r2.py copie/tools/run_worktree.sh copie/tools/lab_paths.sh copie/tools/refus_tronc.py copie/tools/clearance_masquage.py copie/tools/finish_lock.sh
fige_conf_controle
# Le verrou de fin (décision de l'auteur du 12/12 12:33, Q2) : le module de la copie figée est sourcé après le relevé des empreintes ; l'enveloppe prend le verrou avant tout contrôle de l'état et le libère à la sortie.
. "$FIGES/copie/tools/finish_lock.sh"
[ "$(fige_conf trunk)" = actif ] || fige_etat_refuse "pas encore en service : trunk non activé"

# Les arguments : une seule forme, la branche. Aucune valeur d'argument n'est imprimée.
[ $# -eq 1 ] || fige_arg_refuse branche
branche=$1
case "$branche" in ""|main*|-*|HEAD|*[!A-Za-z0-9._/-]*) fige_arg_refuse branche ;; esac

maison=$(fige_conf_exige maison) || exit 97
workspace=$(fige_conf_exige workspace) || exit 97
donnees=$(fige_conf_exige donnees) || exit 97
crochets=$(fige_conf_exige crochets) || exit 97
interp=$(fige_conf_exige python) || exit 97
[ -x "$interp" ] || fige_97 "interpréteur de contrôle absent (python3 -I)"
fige_env
fige_git_cfg "$crochets"
fige_git() {
  /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "GIT_TERMINAL_PROMPT=0" "LC_ALL=C" "FINISH_LOCK_TOKEN=${FINISH_LOCK_TOKEN-}" "GIT_AUTHOR_NAME=PMZilla Lab tronc" "GIT_AUTHOR_EMAIL=tronc@pmzilla.invalid" \
    "GIT_COMMITTER_NAME=PMZilla Lab tronc" "GIT_COMMITTER_EMAIL=tronc@pmzilla.invalid" "${GIT_CFG[@]}" git "$@"
}

# Lecture des enregistrements et des sorties des outils : un petit programme Python, sous `python3 -I`, qui refuse un JSON non conforme (clé répétée, format inconnu, type inattendu) par le code 9.
IFS= read -r -d '' PYJ <<'PYEOF' || true
import json, math, re, sys
def dup(paires):
    d = {}
    for k, v in paires:
        if k in d:
            raise ValueError("cle repetee")
        d[k] = v
    return d
def charge(src, formats=(1,)):
    if src == "-":
        brut = sys.stdin.buffer.read(1048577)
    else:
        with open(src, "rb") as f:
            brut = f.read(1048577)
    if len(brut) > 1048576:
        raise ValueError("trop gros")
    o = json.loads(brut.decode("utf-8"), object_pairs_hook=dup)
    if not isinstance(o, dict) or isinstance(o.get("format"), bool) or o.get("format") not in formats:
        raise ValueError("format")
    return o
def liste(o, cle):
    v = o.get(cle)
    if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
        raise ValueError(cle)
    return v
mode, src, args = sys.argv[1], sys.argv[2], sys.argv[3:]
try:
    o = charge(src, (1, 2) if mode == "releve" else (1,))
    if mode == "revue":
        if o.get("arbre") != args[0] or o.get("verdict") != "vert":
            raise ValueError("verdict")
        print("VERT")
    elif mode == "releve":
        if o.get("arbre") != args[0] or o.get("verdict") not in ("vert", "rouge", "herite"):
            raise ValueError("releve")
        d = o.get("duree_s")
        ok = isinstance(d, (int, float)) and not isinstance(d, bool) and math.isfinite(d) and d >= 0
        print("V", o["verdict"])
        print("D", ("%.1f" % d) if ok else "")
        m = o.get("masquage")
        sommet = args[1] if len(args) > 1 else None
        print("M", "ok" if isinstance(m, dict) and m.get("etat") == "conforme" and sommet and m.get("sommet") == sommet and isinstance(m.get("raisons"), list) else "ko")
        if o["verdict"] == "herite":
            # test-strategy-push-inherited-red (D5) : un relevé herite n'est admis que prouvé ; jamais d'exception levée ici (le refus est « non prouvé », pas « manquant »).
            # args : arbre, sommet, main avant, liste des gardes de main, liste des gardes du sommet.
            def noms(texte):
                return {x.split("#")[0].strip() for x in texte.splitlines() if x.split("#")[0].strip()}
            def sur(x):
                return isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,200}", x) is not None
            try:
                gardes = noms(args[3]) | noms(args[4])
                ok = o.get("format") == 2 and o.get("base") == args[2] and bool(noms(args[3])) and bool(noms(args[4]))
                g = o.get("gardes")
                ok = ok and isinstance(g, list) and all(isinstance(e, dict) and isinstance(e.get("code"), int) and not isinstance(e.get("code"), bool) and e["code"] == 0 for e in g)
                ok = ok and (m is None or (isinstance(m, dict) and m.get("etat") == "conforme" and sommet and m.get("sommet") == sommet))
                h = o.get("heritees")
                ok = ok and isinstance(h, list) and len(h) > 0
                lignes = []
                for e in (h if ok else []):
                    ok = ok and isinstance(e, dict) and sur(e.get("suite")) and e["suite"] not in gardes and isinstance(e.get("tests"), list) and len(e["tests"]) > 0
                    for t in (e["tests"] if ok else []):
                        ok = ok and isinstance(t, dict) and sur(t.get("test")) and t.get("genre") in ("echec", "erreur")
                        if ok:
                            lignes.append(e["suite"] + "." + t["test"])
            except Exception:
                ok = False
            print("P", "ok" if ok else "ko")
            if ok:
                print("H", ", ".join(lignes))
    elif mode == "plage":
        code = int(args[0])
        chemins = liste(o, "paths")
        if code not in (0, 1) or (code == 0) != (len(chemins) == 0):
            raise ValueError("plage")
        print("N", len(chemins))
    elif mode == "voie":
        code = int(args[0])
        chemins = liste(o, "chemins")
        if code not in (0, 1) or o.get("raison") is not None or (code == 0) != (len(chemins) == 0):
            raise ValueError("voie")
        print("N", len(chemins))
    elif mode == "route":
        code = int(args[0])
        causes = liste(o, "causes")
        if code not in (0, 1) or o.get("raison") is not None or (code == 0) != (len(causes) == 0):
            raise ValueError("route")
        for c in causes:
            print("CAUSE", " ".join(c.split())[:300])
    elif mode == "tronc":
        code = int(args[0])
        listes, garde = liste(o, "listes"), liste(o, "garde_jira")
        raison = o.get("raison")
        if code not in (0, 1) or (raison is not None and not isinstance(raison, str)) or (code == 0) != (not listes and not garde and raison is None):
            raise ValueError("tronc")
        print("N", len(listes) + len(garde) + (1 if raison else 0))
    else:
        raise ValueError("mode")
except Exception:
    sys.exit(9)
PYEOF
fige_pj() { /usr/bin/env -i "$interp" -I -c "$PYJ" "$@" 2>/dev/null; }
# fige_enreg <dossier> <mode> <arbre> : <donnees>/<dossier>/<arbre>.json, un fichier ordinaire (jamais un lien) de l'arbre exact ; le résultat est dans fige_lu.
fige_enreg() {
  local f="$donnees/$1/$3.json"
  { [ -f "$f" ] && [ ! -L "$f" ] && [ -r "$f" ] && [ "$(wc -c < "$f")" -le 65536 ]; } || return 1
  fige_lu=$(fige_pj "$2" "$f" "$3" "${4-}" "${5-}" "${6-}" "${7-}") || return 1
}
# fige_outil <nom> <argument>... : le contrôle de la copie figée, depuis le dépôt de la session pris comme dossier courant ; fige_sortie et fige_code reçoivent sa sortie et son code.
fige_outil() {
  local nom=$1
  shift
  fige_code=0
  fige_sortie=$(cd -- "$workspace" && /usr/bin/env -i "${ENV_FIGE[@]}" "$interp" -I "$FIGES/copie/tools/$nom.py" "$@" 2>/dev/null) || fige_code=$?
}

# Le journal des poussées : fige_journal <cause> <main après>. Une ligne ; un échec d'écriture est dit, jamais fatal.
debut=$(date +%s)
duree_releve=""
fige_journal() {
  local f="$donnees/trunk/poussees.tsv"
  if mkdir -p -- "$donnees/trunk" 2>/dev/null && [ ! -L "$f" ] && printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" push "$main_avant" "$2" "${arbre:0:12}" "$1" "$duree_releve" "$(( $(date +%s) - debut ))" >> "$f"; then
    return 0
  fi
  fige_dire "ligne du registre des poussées non écrite"
}
# fige_refus_j <cause> <code> <phrase> : la ligne du journal, puis le refus.
fige_refus_j() {
  local cause=$1 code=$2
  shift 2
  fige_journal "$cause" "$main_avant"
  fige_refuse "$code" "$*"
}

# fige_avancer <main avant> <nouveau> : l'avance rapide, la poussée sans force, la mise à jour du dossier d'exécution, la ligne du journal.
fige_avancer() {
  local avant=$1 nouveau=$2 code_run
  if ! fige_git -C "$workspace" merge --ff-only "$nouveau" >/dev/null 2>&1; then
    # l'avance rapide est vérifiée plus haut (rev-list) : un échec du merge est un arbre de travail modifié, un rebase n'y change rien
    if [ -z "$(fige_git -C "$workspace" rev-list -n 1 refs/heads/main --not "$nouveau" 2>/dev/null)" ]; then
      fige_etat_refuse "poussée refusée : avance rapide impossible (arbre de travail modifié)"
    fi
    fige_refus_j pas-d-avance-rapide 95 "poussée refusée : pas d'avance rapide (git rebase main)"
  fi
  if ! fige_git -C "$workspace" push -q origin "$nouveau:refs/heads/main" >/dev/null 2>&1; then
    fige_refuse 94 "poussée refusée par le dépôt distant : main local avancé de ${avant:0:12} à ${nouveau:0:12}"
  fi
  code_run=97
  if [ -f "$FIGES/copie/tools/run_worktree.sh" ]; then
    (cd -- "$workspace" && /usr/bin/env -i "${ENV_FIGE[@]}" "PMZILLA_RUN_DEPOT=$workspace" /bin/bash "$FIGES/copie/tools/run_worktree.sh" update)
    code_run=$?
  fi
  printf "dossier d'exécution : code %s\n" "$code_run"
  fige_journal "${cause_poussee-poussee}" "$nouveau"
  # Le retrait du worktree de la branche poussée (décision de l'auteur du 12/12 13:29).
  fige_retire_worktree "$branche"
  exit 0
}

phrase_refus="poussée refusée"
! fige_verrou_vivant "$workspace/.git" || fige_etat_refuse "$phrase_refus : fin en cours"
# La prise du verrou de fin, pour toute la durée du contrôle, de la fusion et de la poussée : libéré à la sortie, même sur une erreur. Le jeton passe à git et aux outils lancés ici.
finish_lock_acquire "$workspace/.git" pousser_main
case $? in 0) ;; 1) fige_etat_refuse "$phrase_refus : fin en cours" ;; *) fige_etat_refuse "$phrase_refus : verrou de fin impossible" ;; esac
trap finish_lock_release EXIT
ENV_FIGE+=("FINISH_LOCK_TOKEN=${FINISH_LOCK_TOKEN-}")
courante=$(fige_git -C "$workspace" symbolic-ref --short -q HEAD) || courante=""
[ "$courante" = main ] || fige_etat_refuse "$phrase_refus : le dépôt n'est pas sur main"
main_avant=$(fige_git -C "$workspace" rev-parse --verify -q "refs/heads/main^{commit}") || fige_etat_refuse "$phrase_refus : main illisible"
case "$main_avant" in *[!0-9a-f]*|"") fige_etat_refuse "$phrase_refus : main illisible" ;; esac

# Le rattrapage du dossier d'exécution : sans refuser jamais l'appel, un dossier d'exécution en retard sur main (« status » : code 8) est mis à jour UNE fois ; le code est imprimé. Le script lancé est la copie figée,
# le dépôt est désigné par PMZILLA_RUN_DEPOT (jamais le dossier courant).
fige_rattraper() {
  local code_etat=0 code_rattrape=0
  (cd -- "$workspace" && /usr/bin/env -i "${ENV_FIGE[@]}" "PMZILLA_RUN_DEPOT=$workspace" /bin/bash "$FIGES/copie/tools/run_worktree.sh" status >/dev/null 2>&1) || code_etat=$?
  case "$code_etat" in 0|8) ;; *) fige_etat_refuse "rattrapage refusé : état du dossier d'exécution illisible (code $code_etat)" ;; esac
  if [ "$code_etat" -eq 8 ]; then
    (cd -- "$workspace" && /usr/bin/env -i "${ENV_FIGE[@]}" "PMZILLA_RUN_DEPOT=$workspace" /bin/bash "$FIGES/copie/tools/run_worktree.sh" update >/dev/null 2>&1) || code_rattrape=$?
    fige_dire "dossier d'exécution : code $code_rattrape"
  fi
}

fige_git -C "$workspace" check-ref-format --branch "$branche" >/dev/null 2>&1 || fige_arg_refuse branche
sommet=$(fige_git -C "$workspace" rev-parse --verify -q "refs/heads/$branche^{commit}") || fige_arg_refuse branche
case "$sommet" in *[!0-9a-f]*) fige_arg_refuse branche ;; esac
[ "${#sommet}" -eq 40 ] || fige_arg_refuse branche
arbre=$(fige_git -C "$workspace" rev-parse --verify -q "$sommet^{tree}") || fige_etat_refuse "poussée refusée : arbre illisible"
fige_rattraper

# 1. L'avance rapide de main vers le sommet : aucune commande de contrôle ne tourne avant.
reste=$(fige_git -C "$workspace" rev-list -n 1 refs/heads/main --not "$sommet") || fige_refus_j pas-d-avance-rapide 95 "poussée refusée : pas d'avance rapide (git rebase main)"
[ -z "$reste" ] || fige_refus_j pas-d-avance-rapide 95 "poussée refusée : pas d'avance rapide (git rebase main)"
plage="$main_avant...$sommet"

# 2. La route R2.
fige_outil route_r2 "$plage" --json
lu=$(fige_pj route - "$fige_code" <<<"$fige_sortie") || fige_refus_j route-r2 92 "renvoi en route R2 : calcul impossible"
if [ -n "$lu" ]; then
  while IFS= read -r cause; do fige_dire "renvoi en route R2 : ${cause#CAUSE }"; done <<<"$lu"
  fige_journal route-r2 "$main_avant"
  exit 92
fi

# 3. Le code 91 réduit : les listes desserrées (masquage) et la garde d'écriture de Jira, du sommet exact.
fige_outil refus_tronc desserre --repo "$workspace" --base "$main_avant" --tip "$sommet" --json
lu=$(fige_pj tronc - "$fige_code" <<<"$fige_sortie") || fige_refus_j protection-donnees-reelles 91 "pousser_main : baisse d'une protection des données réelles : calcul impossible (geste de l'auteur)"
n=${lu#N }
[ "$n" = 0 ] || fige_refus_j protection-donnees-reelles 91 "pousser_main : baisse d'une protection des données réelles : geste de l'auteur ($n)"

# 4. Le relevé avant poussée de l'arbre exact.
court=${arbre:0:12}
# Les listes des gardes des données réelles de main et du sommet : l'union sert au contrôle d'un relevé herite ; illisible, la liste est vide et le relevé herite n'est pas prouvé.
# La liste est lue par le lecteur de la copie figée (select_suites.py --gardes <révision>, un nom par ligne) : aucun chemin de test dans l'outillage figé ; lecteur en échec ou sans nom : liste vide, donc non prouvé.
fige_liste_gardes() {
  fige_outil select_suites --gardes "$1"
  [ "$fige_code" -eq 0 ] && [ -n "$fige_sortie" ] || return 1
  printf '%s\n' "$fige_sortie"
}
garde_main=$(fige_liste_gardes "$main_avant") || garde_main=""
garde_sommet=$(fige_liste_gardes "$sommet") || garde_sommet=""
fige_enreg ci/avant-poussee releve "$arbre" "$sommet" "$main_avant" "$garde_main" "$garde_sommet" || fige_refus_j releve-manquant 95 "pousser_main : relevé manquant pour l'arbre $court"
preuve_herite=ko; liste_herites=""
while IFS= read -r ligne_lue; do
  case "$ligne_lue" in "V "*) verdict_releve=${ligne_lue#V } ;; "D "*) duree_releve=${ligne_lue#D } ;; "M "*) masquage_releve=${ligne_lue#M } ;; "P "*) preuve_herite=${ligne_lue#P } ;; "H "*) liste_herites=${ligne_lue#H } ;; esac
done <<<"$fige_lu"
cause_poussee=poussee
case "${verdict_releve-}" in
  vert) ;;
  herite)
    [ "$preuve_herite" = ok ] || fige_refus_j herite-non-prouve 95 "pousser_main : rouges hérités non prouvés pour l'arbre $court"
    cause_poussee=poussee-rouges-herites ;;
  *) fige_refus_j releve-rouge 95 "pousser_main : relevé rouge pour l'arbre $court" ;;
esac

# 4 bis. La plage touche-t-elle la liste de masquage (lecteur unique de la copie figée) : alors le relevé porte masquage {mesure, prediction} entiers et égaux, sinon 95.
fige_outil clearance_masquage masking-range "$main_avant...$sommet" --repo "$workspace" --json
lu=$(fige_pj plage - "$fige_code" <<<"$fige_sortie") || fige_refus_j releve-masquage 95 "pousser_main : calcul de la plage du masquage impossible pour l'arbre $court"
if [ "${lu#N }" != 0 ] && [ "${masquage_releve-}" != ok ]; then
  fige_refus_j releve-masquage 95 "pousser_main : relevé sans masquage conforme du sommet exact pour l'arbre $court"
fi

# 5. La revue d'Argus de l'arbre exact, quand la plage touche la liste sensible.
fige_outil voie_protegee "$plage" --json
lu=$(fige_pj voie - "$fige_code" <<<"$fige_sortie") || fige_etat_refuse "pousser_main : classement de la plage impossible pour l'arbre $court"
if [ "${lu#N }" != 0 ]; then
  fige_enreg revue-poussee revue "$arbre" || fige_refus_j revue-argus-absente 95 "pousser_main : chemin sensible sans revue d'Argus verte pour l'arbre $court"
fi

# 6. La poussée.
[ "$cause_poussee" = poussee ] || fige_dire "pousser_main : rouges hérités de main : $liste_herites"
fige_avancer "$main_avant" "$sommet"
