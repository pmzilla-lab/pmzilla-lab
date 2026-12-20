#!/bin/bash
# Lance toutes les suites de tests de PMZilla Lab d'un coup : les suites Python (uv run python -m unittest) de
# chaque dossier tests/<nom>/ qui contient des test_*.py, puis les tests shell (hook des noms, hook post-commit, evals_auto.sh, liens).
# Affiche une ligne par suite, le total et sort avec le code 1 si une suite a échoué (0 sinon).
#
#     bash tests/run_all.sh           toutes les suites
#     bash tests/run_all.sh watch_lab seulement les suites dont le nom est donné (dossier ou « hooks », « installation »)
#     bash tests/run_all.sh -v        en plus, la sortie complète de chaque suite
#     bash tests/run_all.sh --staged  lancement CIBLÉ : tools/select_suites.py lit l'index et choisit les suites ; il exige l'exécution
#                                     complète pour un fichier qu'aucune suite ne nomme (alors c'est un lancement complet, empreinte comprise)
#     bash tests/run_all.sh --portable  les suites absentes de tests/suites_mac.txt (conteneur de la CI locale), après la ligne
#                                     « run_all : suites propres au Mac non lancées : <n> (<nom:genre …>) »
#     bash tests/run_all.sh --mac       seulement les suites de tests/suites_mac.txt (passe Mac)
#     bash tests/run_all.sh --avant-poussee  lancement AVANT POUSSÉE (change test-strategy-simple-push, design D2 et D3 ; R-20261216-14, -16) : forme nue, seule (tout autre argument : code 2).
#                                     Natif, aussi en session (aucun appel du conteneur), sur une branche de travail au worktree propre, plage main...HEAD. D'abord les gardes des données réelles (jamais
#                                     coupées) : toujours secret_scan et identifiants_personnels, les trois du masquage quand la plage touche un chemin du masquage (classeur tools/voie_protegee.py), voie_protegee et migrations_groupees
#                                     quand le sélecteur les nomme (toutes quand il exige l'exécution complète) ; puis les suites EXIGÉES du produit (celles que tools/select_suites.py --range choisit ; toutes en exécution complète, code 3, R-20261216-48), qui tournent en entier, jamais coupées ; seul le RESTE
#                                     des suites du produit est coupé au plafond RUN_ALL_PLAFOND_S (480 s par défaut, durées estimées de RUN_ALL_DURATIONS : gardes et exigées comptées d'abord), la plus longue d'abord. La porte est rouge si une suite exigée n'a pas tourné en entier. Ligne des suites du reste coupées :
#                                     « run_all : suites produit coupées au plafond : <n> (<noms séparés par ", ">) ; elles tournent la nuit ». Quand la plage touche la liste du masquage, la porte
#                                     (python3 -I tools/porte_masquage.py verifier <branche> --json) donne le champ masquage {etat, sommet, raisons} ; tout état autre que « conforme » est rouge.
#                                     Le relevé <dossier de données du compte>/ci/avant-poussee/<arbre>.json (format, arbre, base, debut, duree_s, gardes, produit, masquage, verdict) est écrit par cette seule commande,
#                                     d'un bloc, lisible du seul propriétaire, vert ou rouge ; pas de relevé (« run_all : relevé avant poussée non écrit (arbre non propre ou changé pendant le lancement) »,
#                                     code 1) quand l'arbre de HEAD ou le worktree a changé. Codes : 0 relevé vert, 1 rouge ou non écrit, 2 usage ou worktree sale, 4 gel. Les suites tournent par ce lanceur,
#                                     sans la variable de session (un enfant nommé : le chemin natif). Le lancement complet nu reste refusé en session (code 6). --branch est retirée : code 2.
#                                     Remplace : --branch et son empreinte de branche (retirés dans ce change). Retrait : avec le tronc direct.
#   --portable et --mac (local-ci-container, D3) : ni empreinte pre-commit écrite ni effacée, comme un lancement filtré ; avec --staged, un nom de
#   suite ou l'un avec l'autre : code 2 ; liste illisible : code 2. Liste : une ligne « <suite>:<python|shell> # <raison> » par suite
#   propre au Mac, commentaires et lignes vides permis ; un test de tests/run_all vérifie chaque entrée.
#   Remplace : rien (--mac n'écrivait rien). Retrait : tombe quand tests/suites_mac.txt ne liste plus aucune suite.
#   Rejeu des seuls tests échoués (test-runner-rerun-failed-only, D1 et D2) : après la liste des échecs d'une suite Python rouge, « run_all : tests en échec : <suite> : <id> … » (identifiants pointés ASCII, 50 au plus,
#   une fois chacun, rien pour un échec d'import ou de fixture) ; un nom « <suite>--<module>--<Classe>--<méthode> » ne lance que ce test (tous les noms d'une suite dans un seul processus ; avec le nom de la suite, elle tourne
#   entière) ; un autre nom contenant « -- » est inconnu (code 5). Aucune empreinte, aucun verdict, aucun compte ne change. Remplace : rien. Retrait : avec le rejeu de la passe (tools/portables_mac.sh).
#
# Codes de sortie : 0 tout vert, 1 une suite en échec, 2 usage ou aucune suite trouvée sans nom donné, 4 fin de branche en cours (gel),
# 5 des noms de suites donnés dont aucun ne correspond à une suite (« run_all : aucune suite ne correspond aux noms donnés (<noms>) » : aucune
# suite lancée, aucune empreinte ni durée écrite ; deux noms dont un existe lancent celui-là ; --staged garde son code 2, le sélecteur décide),
# 6 lancement refusé dans une session Claude Code (voir ci-dessous : lancement complet, --branch et --portable compris, la preuve passe par le conteneur), 7 lancement complet arrêté avant la première suite : Node ou node_modules
# de Mothra à mettre en conformité (voir « Suites npm » ci-dessous ; installation.md dit quand lancer npm ci),
# 9 session Claude Code : conteneur indisponible (codes 3, 5, 6, 7 ou 8 de tools/ci_local.sh, ou script introuvable : 127), sans repli sur le Mac, aucune suite
# lancée (celles du Mac comprises), aucune empreinte écrite ni effacée, aucune ligne de durées. Phrase :
# run_all : conteneur indisponible (code <c>) : aucune suite portable lancée ; rien n'est écrit
# Le code 8 (garde des lancements non complets, son script et le prétest de Mothra) est RETIRÉ avec le verrou de session (tooling-proof-in-container, T2,
# R-20261104-7 P2) : remplacé par rien ; plus aucun runner complet ne tourne sur le Mac en session, une forme directe ne produit aucune preuve.
# 10 session Claude Code, enveloppe figée de la CI locale PRÉSENTE (~/.pmzilla-lab/outils-figes/ci_local.sh ; bash-sandbox-n2, D10 et D12, tâche 9.1) : le lanceur
# n'appelle plus ni le script de la CI ni l'enveloppe (son enfant resterait sous le bac à sable, sans la socket de Docker : code 9 certain). Il lance ici les
# suites propres au Mac, puis dit l'appel que la session doit faire elle-même, seul dans son appel Bash :
# run_all : suites portables à lancer d'abord, seules, par l'enveloppe : /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/ci_local.sh run --travail --worktree ~/PMZilla-Lab/worktrees/<n> <suites>
# (la forme unique des enveloppes exclues du bac à sable, D13, R-20261111-22, -48, tâche 19.8 ; remplace : la forme `bash ~/…` puis la forme avec `~` ; retrait : avec le bac à sable)
# R-20261111-54 : cette forme n'est imprimée que si le fichier géré du bac à sable est présent (/Library/Application Support/ClaudeCode/managed-settings.d/50-pmzilla-bac-a-sable.json,
# remplacé par un faux fichier dans la copie du lanceur des tests) ; absent, la ligne est « run_all : suites portables à lancer d'abord, seules, en commande directe : bash tools/ci_local.sh run --travail <suites> »
# (`--index` pour un --staged). Remplace : R-20261110-20 (Q7, deux signaux). Retrait : avec le bac à sable.
# Délai par suite en session (reduire-gestes-auteur-session, D2 ; R-20261205-35 (4)) : quand RUN_ALL_SUITE_TIMEOUT est posée, la session ajoute `--delai-suite <n>` juste après `run`, à son appel de
# tools/ci_local.sh et à la ligne de l'enveloppe qu'elle imprime, et dit « run_all : délai par suite transmis au conteneur : <n> s » ; sans la variable, aucune option.
# et sort avec le code 10 ; une suite du Mac rouge garde le code 1 et la ligne est imprimée quand même. Un --staged sans ligne verte de la preuve d'index
# (tools/preuve_arbre.py --index, pour l'arbre de l'index et les suites choisies, ou « complet ») dit la même ligne avec « run --index » (sans suite pour un
# --staged devenu complet), puis « run_all : aucune empreinte écrite ni effacée », ne lance aucune suite, n'écrit ni n'efface rien et sort avec le code 10 ;
# la session lance l'enveloppe, puis relance --staged. Avec cette ligne verte, il lance les suites propres au Mac ; plus d'empreinte ciblée écrite (test-strategy-old-removal).
# Preuve complète de l'index (gates-rebase-and-index-proof, D7, R-20261127-08 (7)) : avant la sélection et tout appel du conteneur, un --staged demande à tools/preuve_arbre.py (avec
# --index-complet) la preuve de l'arbre de l'index et lit le MOT imprimé ; sur `complete` ou `conteneur` il dit « run_all : preuve complète de l'index (arbre <court>, <mot>) : aucune
# suite lancée ; rien n'est écrit » et sort en 0, sans lancer de suite ni écrire ou effacer d'empreinte ou de durée. Il y arrive après les refus d'usage, le code 6 des variables de verrou,
# le gel (code 4) et, en session, les refus d'une racine injectée et d'un dossier de données étranger (code 6, mêmes phrases) ; un autre mot (`ciblee`, `plage`, `aucune`) ou un appel en échec :
# le chemin d'avant. Remplace : pour un arbre qui a déjà sa preuve complète, le second passage du conteneur et la passe Mac. Retrait : permanent tant que le conteneur est la preuve.
# Le chemin de l'enveloppe est le dossier personnel de la base des comptes, calculé à l'exécution (jamais écrit dans ce fichier) ; l'argument du worktree s'écrit avec « ~ ». Sans enveloppe, ou hors session : le chemin d'avant (conteneur
# appelé par le lanceur, codes 0, 1 et 9), rien ne change ; aucun signal du bac à sable n'est lu : seule la présence du fichier de l'enveloppe compte.
# Remplace : le code 9 qu'une session reçoit pour une suite portable sous le bac à sable (conteneur injoignable depuis un enfant du bac). Retrait : avec la règle
# D10 qu'il sert (permanent tant que les sessions tournent sous le bac et que le conteneur est le lanceur des suites portables) ; sans enveloppe, le chemin
# d'avant reste.
#
# Ordre de départ (D1) : avec plus d'une tâche, les suites en parallèle partent d'abord sans mesure (ordre déclaré), puis par durée estimée
# décroissante : tools/suite_order.py lit le fichier des durées (médiane des cinq dernières durées vertes d'un passage complet). Fichier
# inutilisable : l'ordre déclaré et une ligne le disant. Remplace la liste statique PREMIERES_SUITES (R-139), retirée dans la même branche.
#
# Chevauchement de la phase en série (D2) : MODE_SERIE donne à chaque entrée de EN_SERIE son mode, « chevauche » ou « seule ». Une entrée
# « seule » part quand plus rien ne tourne. Une entrée « chevauche » part quand toutes les suites en parallèle ont démarré, qu'au plus la moitié
# des tâches (au moins une) tournent encore, qu'aucune entrée de SANS_CHEVAUCHEMENT ne tourne et qu'aucune autre suite en série ne tourne.
# RUN_ALL_OVERLAP=0 coupe le chevauchement. Une tâche ou la base jetable : comme avant.
#
# Journal des runners complets (D4) : chaque lancement complet ajoute une ligne à journal/run-all-complets.tsv (dossier de données du compte en
# session, du lab sinon ; sur une racine injectée, seulement avec RUN_ALL_RUNS_JOURNAL) : début, fin, secondes, verdict, contexte, poste,
# tâches, suites, seul ou concurrent, autres au plus, genres des autres, charge au plus. Les lancements en cours laissent une entrée
# journal/run-all-presence/<pid>. Ni chemin, ni nom de suite, ni sortie. Une panne du journal est dite en une ligne sans changer le code.
#
# Sortie des suites rouges gardée (R-20261101-01, Q136 (a)) : un passage qui se termine rouge écrit la sortie de chacune de ses suites rouges dans UN
# fichier suites-rouges/rouge-<date>-<pid>.txt du dossier de données (celui du compte en session, du lab sinon ; sur une racine injectée, seulement
# avec RUN_ALL_RED_DIR), hors dépôt, avec le nom de la suite, son verdict, la date et le mode du lancement ; les dix derniers fichiers au plus (les
# plus anciens effacés). Aucune valeur n'est ajoutée : seulement la sortie que les suites ont produite. Le passage dit en fin « run_all : sortie des
# suites rouges gardée : ~/.pmzilla-lab/suites-rouges/<fichier> » (le nom du fichier seul hors du dossier du compte : jamais le nom du compte). Une écriture impossible est un avertissement d'une ligne : ni le code de sortie ni les empreintes ne changent.
# Un passage vert, interrompu ou refusé n'écrit rien. Remplace : rien (la sortie était dans un dossier temporaire supprimé à la sortie, donc perdue).
# Retrait : permanent, tant que le lanceur affiche la fin de sortie de ses suites rouges, car sans cette copie la cause d'un rouge disparaît avec le passage.
# Dossier du compte refusé en écriture (bac à sable, bash-sandbox-n2, D10 et tâche 9.4) : la même sortie va alors dans le dossier temporaire de la session,
# ${TMPDIR:-/tmp}/pmzilla-suites-rouges/rouge-<date>-<pid>.txt (dix fichiers au plus), et la ligne d'avertissement l'ajoute : « run_all : sortie des suites
# rouges non gardée (écriture impossible) ; copie dans le dossier temporaire de la session : pmzilla-suites-rouges/<fichier> » (le nom du dossier et du fichier
# seuls, jamais le chemin). L'écriture refusée déclenche elle-même le repli : aucun signal du bac n'est lu. Si le repli échoue aussi : l'avertissement d'avant,
# seul. Les journaux (session, runners complets, présence, durées) restent en échec doux : une ligne, le code de sortie inchangé ; en session, une seule ligne
# « run_all : journaux de session non écrits (écriture impossible) » pour le journal de session et la présence. Remplace : rien en dehors d'une écriture refusée
# (le dossier du compte reste la destination). Retrait : avec le bac à sable (retour arrière final de bash-sandbox-n2).
#
# Préparation des environnements uv (R-20261101-104, sortie rouge du 2026-11-01 : deux uv run concurrents sur un même script à dépendances en ligne
# se disputaient la construction de son environnement dans le cache uv). Avant la phase parallèle, et seulement quand elle existe (plus d'une
# tâche et plus d'une suite), le lanceur construit à la suite, un script après l'autre, l'environnement de chaque script Python des dossiers tools,
# tests et .claude/skills qui porte un bloc « # /// script » : « uv sync --script <script> », qui installe sans lancer le script. Sélection : les
# fichiers SUIVIS par Git (git ls-files, filtre sur l'en-tête), comme le conteneur (git archive) et la clé de l'image ; la source unique est l'étape de
# préparation de ci/Dockerfile (ligne 53), parce qu'elle construit l'image ; tools/ci_local.sh (scripts_pep723) et ce lanceur la suivent, et un test de
# tests/run_all compare les trois lectures sur l'arbre du dépôt. Différences avec la commande du Dockerfile (« uv sync --script » seul, dans une copie
# jetable) : ici le tri est fixé (LC_ALL=C), « --frozen » est ajouté quand <script>.lock est suivi (jamais de verrou réécrit dans le dépôt) et un
# verrou créé par la préparation est retiré (l'arbre reste propre). Hors ligne quand le lanceur l'est (UV_OFFLINE, posée par tools/ci_local.sh dans le
# conteneur). Une préparation en échec est un AVERTISSEMENT, pas un rouge (décision de l'auteur, R-20261101-106) : une ligne « run_all :
# avertissement : préparation uv en échec : <script> (code N) » avec la fin de la sortie de uv, les autres scripts sont préparés, aucune suite n'est
# sautée, le code de sortie ne change pas, et la ligne TOTAL finit par « · avertissement : préparation uv en échec : <scripts> » (tools/ci_local.sh
# la reprend dans son rapport et dans son verdict). Ni journal ni sortie gardée propres : l'avertissement n'est pas un rouge, la ligne TOTAL suffit
# et le passage suit sa vie normale. Sa durée est une ligne du fichier des
# durées (suite « preparation », type « uv ») et figure dans la liste des plus lentes. Ce n'est pas un ordonnancement des suites (R-20261101-58) :
# l'ordre de départ ne change pas. Sans script à bloc (racine factice des tests), ou en série (une tâche, base jetable), rien n'est lancé ni dit.
# Coût : un « uv sync --script » par script (environ cent), coût à mesurer (R-104, preuve).
# Remplace : la course du cache uv entre uv run concurrents (R-104). Retrait : permanent tant que des scripts à dépendances en ligne tournent en parallèle.
#
# Session Claude Code (session-runner, décisions 1 à 3 de l'auteur) :
# CLAUDECODE posée (même vide). Après les contrôles d'usage et PMZILLA_NO_EVALS, avant le gel :
#  - FINISH_LOCK_TOKEN, DBTEST_PORT ou PMZILLA_FINISH_LOCK_MAX_AGE non vides : code 6 pour tout lancement (elles lèveraient le gel ou laisseraient
#    passer la vraie base) ;
#  - PREUVE PAR LE CONTENEUR (tooling-proof-in-container, T1, D3, R-20261102-40 et R-20261102-44) : un lancement complet NU (sans nom de suite, ni
#    --staged, --portable ou --mac) et --branch sont refusés en code 6, aucune suite, aucune empreinte écrite ni effacée : « run_all : lancement
#    complet refusé en session : la preuve passe par le conteneur (bash tools/ci_local.sh run <branche> ; passe Mac (bash tests/run_all.sh --mac) seulement pour une branche qui touche un chemin sensible) » et
#    « run_all : --branch refusé en session : la preuve passe par le conteneur (bash tools/ci_local.sh run <branche> ; passe Mac (bash tests/run_all.sh --mac) seulement pour une branche qui touche un chemin sensible) » ; --portable de même (« run_all : --portable refusé en session : … »). Hors session, le runner complet du Mac reste la voie de l'auteur (R-76) : rien ne change.
#    Remplace : la garde du lancement complet nu et de --branch en session (matin, verrou), session-runner D1-D3. Retrait : permanent tant que la CI est le runner.
#  - LES SUITES DE LA SESSION (T2, D1, D4, D8 ; R-20261104-7 P3, P5, P6) : un lancement nommé ou --staged coupe ses suites par tests/suites_mac.txt, dit
#    « run_all : suites portables envoyées au conteneur : <n> ; suites propres au Mac lancées ici : <m> », envoie les suites portables à
#    tools/ci_local.sh (trouvé à côté du lanceur, jamais par la racine) et lance ICI les seules suites propres au Mac. Nommé : « run --travail <suites> »
#    (arbre de travail, aucune preuve). --staged : « run --index <suites> » (arbre de l'index). --staged qui devient
#    complet (sélecteur en échec, absent, vide ou exigeant l'exécution complète) : « run --index » sans suite (mode complet : trois phases) puis toute
#    la passe Mac, l'empreinte COMPLÈTE n'étant ni écrite ni effacée. Le script reçoit un environnement sans aucune variable CI_LOCAL_* présente (liste
#    lue par compgen, R-20261105-7) et PMZILLA_LAB_DATA = le dossier du
#    compte. Un --staged devenu complet refuse RUN_ALL_ROOT et un PMZILLA_LAB_DATA qui n'est pas celui du compte (getpwuid ; realpath des deux côtés), code 6,
#    avant tout appel et tout effacement d'empreinte.
#    Plus d'empreinte ciblée : ni écrite ni effacée (test-strategy-old-removal) ; le code de sortie est celui du conteneur et de la partie Mac.
#    Un --staged devenu complet garde, avant tout appel, la garde du matin légère (R-20261102-3 et -5 : veille ou sauvegarde du jour, module
#    tools/morning_state.sh runner, refus fermé) : GARDÉE par décision de l'auteur du 2026-11-04 (T2-1 (a)). --portable est refusé en session (code 6,
#    même phrase que le complet nu, T2-2 (a)). Un code du script du conteneur hors 0, 1, 3, 5, 6, 7, 127 : rien n'est lancé, code 1, une phrase qui
#    donne le code (T2-3 (b)).
#    Remplace : les lancements nommés et ciblés des suites portables sur le Mac en session et le verrou « un seul runner complet de session »
#    (R-20261029-31), RETIRÉS. Retrait : permanent, tant que la CI est le runner.
#  - Chaque décision de session (lancement au conteneur, refus) ajoute une ligne au journal journal/run-all-session.tsv du dossier de données
#    (date, verdict, motif, poste ; ni chemin, ni nom, ni sortie) ; les lignes de plus d'un an sont purgées à chaque écriture ; une panne du
#    journal ne change ni le code ni le lancement.
# Un refus de session : aucune suite, aucune empreinte écrite ni effacée, aucune ligne de durées. --mac (sauf les deux variables
# de gel) et hors session : rien ne change. Le gel (code 4) reste lu pour tout lancement qui n'est pas refusé avant lui.
#
# Suites shell (R-130) : tests/suites_shell.txt, une ligne « <chemin> <nom> <interprète> » par suite, triée par chemin ; le lanceur les lance
# dans l'ordre du fichier. Une ligne mal formée : code 2, « run_all : tests/suites_shell.txt, ligne <n> mal formée » ; liste illisible : code 2.
# Un test shell listé mais absent du disque est un ÉCHEC nommé (jamais un saut silencieux) ; un filtre ne concerne que ses suites.
# Un script de test shell sous tests/ qui n'est pas dans tests/suites_shell.txt doit être déclaré auxiliaire (lignes « AUXILIAIRE »), sinon
# tests/run_all/test_run_all.py échoue en le nommant.
# AUXILIAIRE tests/db_scripts/test_db_restore_test.sh : lancé par tests/db_scripts/test_db_scripts.sh (suite voisine) ; le lister le ferait tourner deux fois.
# AUXILIAIRE tests/db_scripts/test_db_rehearsal.sh : lancé par tests/db_scripts/test_db_scripts.sh (suite voisine) ; le lister le ferait tourner deux fois.
# AUXILIAIRE tests/ci_local/aide_ci_local.sh : aide commune des quatre suites ci_local (workflow-pruning, E-D9), sourcée par chacune, jamais lancée seule.
# AUXILIAIRE tests/fin_piege/ancien-bloc.sh : données du cas témoin de tests/fin_piege/test_fin_piege.sh (ancien piège de fin), jamais lancé seul.
# AUXILIAIRE tests/sandbox_sonde/sonde.sh : sonde du bac à sable de Bash (bash-sandbox-n2, D9), jouée par la seule session de répétition sous le vrai bac, jamais par le lanceur ; la suite sandbox_config la lit sans la lancer. Retrait : avec la sonde.
#
# Suites npm (mothra-slices, groupe 3, design D9) : la ligne « SUITES_NPM=(<dossier>:<nom> …) » de ce fichier (UNE ligne, sans commentaire à sa
# suite : tools/ci_local.sh, tools/select_suites.py, tools/dbtest.sh et tests/db/test_couverture_base.py la lisent telle quelle ; dossier : un
# dossier de la racine, sans « / » ni « .. »). Entrée mal formée : code 2, « run_all : SUITES_NPM, entrée <n> mal formée ». Une suite npm est la paire
# (nom, « npm »), après les suites shell dans l'ordre de la ligne. Pour les tests de ce script, RUN_ALL_SUITES_NPM remplace la ligne (entrées séparées
# par des blancs, vide : aucune) ; sur une racine injectée (RUN_ALL_ROOT) sans cette variable, aucune suite npm : la ligne est celle du dépôt réel.
# Elle passe par le même relais que les autres (groupe de processus, RUN_ALL_SUITE_TIMEOUT, entrée fermée, TMPDIR propre,
# PMZILLA_LAB_DB_* et MOTHRA_DB_* retirées sauf avec DBTEST_PORT, en série avec DBTEST_PORT) et lance « npm test » dans son dossier, sans réseau,
# SEULEMENT si :
#  - le dossier existe, sinon ÉCHEC nommé « suite npm absente : <nom> » ;
#  - le Node trouvé est celui du fichier <dossier>/.node-version, sinon « Node de Mothra différent de la version fixée » (la suite n'est pas lancée) ;
#  - node_modules correspond au verrou (tools/npm_lock_check.py), sinon « dépendances npm absentes ou différentes du verrou : <nom>
#    (lancer npm ci dans <dossier>/) » : le lanceur n'installe, ne met à jour et ne télécharge jamais un paquet.
# Arrêt immédiat (code 7) : un lancement COMPLET (sans nom de suite, sans --portable ni --mac, y compris un --staged qui devient complet) dont une
# suite npm a son dossier mais un Node différent de <dossier>/.node-version, ou un node_modules qui ne correspond pas au verrou, s'arrête AVANT la
# première suite, sans effacer d'empreinte : « run_all : dépendances npm à mettre en conformité avant un lancement complet (<raison>) » puis la commande à lancer
# (« cd <racine>/<dossier> && npm ci », ou le choix de la bonne version de Node d'abord). Un lancement nommé, ciblé ou filtré garde l'échec nommé de la suite.
# Le rapporteur lit les lignes de RÉSUMÉ de « node --test » (formats spec et TAP : le bloc « tests », « pass », « fail », « cancelled », « skipped »,
# sommé sur tous les paquets ; une ligne « # pass » imprimée par un test, hors d'un bloc de résumé, n'est pas comptée), imprime une ligne « saut : <nom> »
# par test sauté puis « N réussis, M échec(s) » (N = tests − fail − cancelled, les sautés comptent comme réussis, comme une suite shell ; « tests 0 » est
# un échec nommé) ; la sortie de npm test est aussi imprimée en direct (un délai dépassé la montre) ; la ligne de la suite prend la forme shell
# « OK (sautés=<c>) » ou « ÉCHEC (code <c>, <r> échec(s), sautés=<c>) » ; la ligne « Tests sautés » gagne « , suites npm <c> » seulement si une suite
# npm a été lancée ; le fichier des durées prend le type « npm ».
#
# Garde-fou de commit : PMZILLA_NO_EVALS (réservée à git commit) fait refuser le lancement (code 2). Un lancement COMPLET (sans nom
# de suite) qui se termine sans échec écrit l'empreinte de l'index (git write-tree) dans .git/pmzilla-run-all-ok ; le hook pre-commit ne la lit plus
# (il ne garde que les contrôles rapides). Un lancement filtré n'écrit rien.
# Un lancement ciblé (--staged) n'écrit plus d'empreinte ciblée (le marqueur .git/pmzilla-run-targeted-ok est retiré : le hook pre-commit ne garde que les contrôles rapides).
# Un lancement ciblé n'écrit ni n'efface l'empreinte complète (sauf s'il a dû passer en exécution complète).
#
# Base de données (test-speed-2, D2) : hors passage de la base jetable (DBTEST_PORT, posé par tools/dbtest.sh, absent ou vide), le lanceur
# retire de l'environnement de chaque suite, Python ou shell, toute variable PMZILLA_LAB_DB_* et l'écrit en une ligne avant la première suite ;
# avec DBTEST_PORT, elles passent telles quelles. Son propre environnement, ses codes et ses empreintes ne changent pas.
#
# Gel pendant une fin de branche (multi-session-piloting, D7, rendu ciblé par autonomous-trains-merge, D18) : après ses contrôles d'usage et avant
# toute suite, le lanceur cherche le verrou de fin de branche (dossier pmzilla-fin-en-cours du dossier Git commun de sa racine ; une racine injectée
# lit le verrou de CETTE racine seulement). Un verrou vivant dont le jeton n'est pas celui de FINISH_LOCK_TOKEN (variable absente comprise) et que
# finish_lock.freezes() couvre (la racine est dans la liste du verrou, le lancement écrit main ou le dossier d'exécution, ou le verrou n'a pas de
# liste lisible) : code 4, « run_all : fin de branche en cours (<branche>), lancement refusé », aucune suite, aucune empreinte écrite ni effacée,
# aucune ligne de durées, aucune attente ; lancement complet, ciblé ou filtré. Jeton égal, verrou absent ou racine que la liste ne nomme pas :
# rien ne change. Verrou périmé (processus mort, plus vieux que PMZILLA_FINISH_LOCK_MAX_AGE
# secondes, 21600 par défaut, ou sans pid lisible depuis plus de dix secondes) : « run_all : verrou de fin périmé, ignoré », puis le lancement
# continue. Le lanceur ne crée, ne retire ni ne modifie jamais le verrou.
#
# Tests sautés (test-speed-2, D25) : après la liste des plus lentes et avant la ligne de total, « Tests sautés : <total> (suites Python <p>,
# branches shell <s>) ». Suite Python : le nombre après « skipped= » de sa dernière ligne (0 sans) ; suite shell : les lignes de sa sortie
# qui commencent par « saut : » (une par branche sautée) ; une suite en délai dépassé compte 0. Ni les lignes de suite, ni le total, ni le
# fichier des durées, ni les codes ne changent.
# Sauts d'une suite shell (skips-visible, D1) : s'il y en a, sa ligne les montre dans le verdict, « OK (sautés=<n>) » ou
# « ÉCHEC (code <c>, <r> échec(s), sautés=<n>) » ; sans saut, la ligne est celle d'avant. Le même compte sert à la ligne « Tests sautés ».
#
# Suites en parallèle (test-speed-2, D19 à D23). RUN_ALL_JOBS : nombre entier positif de suites à la fois (autre valeur : code 2 avant toute
# suite) ; par défaut la moitié des processeurs logiques (sysctl -n hw.logicalcpu, à défaut getconf _NPROCESSORS_ONLN), au moins 1, 1 si
# illisible. Avec 1 : le passage en
# série d'avant, mêmes lignes dans le même ordre. Avec plus d'une tâche, une ligne « run_all : <n> suites à la fois, puis en série : <liste> »
# précède la première suite. Les suites de EN_SERIE ci-dessous passent après toutes les autres, une à la fois, dans l'ordre déclaré ;
# les suites mesurées partent par durée décroissante (voir « Ordre de départ »). Avec DBTEST_PORT (base jetable) : toutes les suites une à la fois (les rôles de la
# base sont communs à l'instance). Chaque suite garde son groupe de processus, son chien de garde, son entrée fermée et sa sortie, reçoit
# son propre TMPDIR (retiré à la fin) et PYTHONDONTWRITEBYTECODE=1, en série comme en parallèle. Les lignes sortent dans l'ordre déclaré
# (dossiers Python, puis liste shell), chacune dès que sa suite et toutes les précédentes ont fini ; la durée d'une suite est la sienne.
# Une suite est la paire (nom, genre) : « offsite_backup » Python et shell sont deux suites. Sondage toutes les dixièmes de seconde (bash 3.2
# n'a pas wait -n). Interruption (INT, TERM) : TERM puis KILL sur chaque groupe en cours, fichiers temporaires retirés, aucune empreinte,
# sortie par le signal reçu.
#
# Aucun appel réseau ni payant ; chaque suite travaille dans un dossier temporaire (voir son en-tête).
# Variables (pour les tests de ce script) : RUN_ALL_ROOT (racine du dépôt), RUN_ALL_DEPS (options `uv run --with …`).
# Délai par suite : RUN_ALL_SUITE_TIMEOUT (secondes entières, défaut 900). Une suite plus longue est arrêtée avec ses processus
# (TERM puis KILL sur son groupe), comptée en échec « délai dépassé », et le lanceur passe à la suivante. Valeur invalide : code 2.
# Mesures (change test-speed) : chaque ligne de suite finit par sa durée (« · 12,3 s »), les dix suites les plus lentes sont listées avant
# la ligne de total, qui finit par « durée totale ». Une ligne par suite est ajoutée au fichier des durées (dix champs séparés par une
# tabulation), mesures/run_all-durees.tsv du dossier de données du lab (tools/lab_paths.sh), commun à l'espace de travail et aux worktrees ;
# jamais de chemin, de nom de test ni de sortie. RUN_ALL_DURATIONS désigne un autre fichier ; sur une racine injectée (RUN_ALL_ROOT) sans
# cette variable, aucun fichier n'est écrit. Une panne de mesure est dite en une ligne et ne change ni le code, ni les lignes, ni les empreintes.
set -u
exec </dev/null   # entrée standard fermée : aucune suite, aucun outil lancé par une suite ne peut attendre le clavier (D1)
LANCEUR_DIR=$(cd "$(dirname "$0")" && pwd -P)   # dossier du lanceur, lu avant tout cd : une session y trouve tools/ci_local.sh, tools/preuve_arbre.py et tools/morning_state.sh
RACINE="${RUN_ALL_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
# pymupdf4llm<2 : la 2.0 (parue le 2026-10-19) ne déclare plus pymupdf, que les suites de convert_books importent.
DEPS="${RUN_ALL_DEPS---with numpy --with httpx --with pyyaml --with requests --with feedparser --with trafilatura --with beautifulsoup4 --with markdownify --with "pymupdf4llm<2" --with ebooklib --with "psycopg[binary]" --with jsonschema}"
# Suites npm (mothra-slices, groupe 3, D9) : « <dossier>:<nom> » par suite. UNE ligne, sans commentaire à sa suite (voir l'en-tête).
SUITES_NPM=(mothra:mothra)
if [ -n "${RUN_ALL_SUITES_NPM+x}" ]; then read -r -a SUITES_NPM <<< "$RUN_ALL_SUITES_NPM"   # tests de ce script : remplace la ligne ci-dessus
elif [ -n "${RUN_ALL_ROOT+x}" ]; then SUITES_NPM=()   # racine injectée : la ligne est celle du dépôt réel, pas de celle de la racine factice
fi
BAVARD=0
CIBLE=0
AVANT=0   # --avant-poussee (test-strategy-simple-push, D2)
SESSION_SPLIT=0   # 1 : lancement de session scindé entre le conteneur et le Mac (tooling-proof-in-container, T2, D4) ; posé par session_scinder
SESSION_RIEN_ICI=0   # 1 : rien à lancer sur le Mac dans ce lancement de session (toutes les suites sont parties au conteneur)
FILTRE_MAC=0   # 1 : toute la passe Mac d'un --staged qui devient complet en session (suites de tests/suites_mac.txt seulement, sans empreinte Mac)
CONTENEUR_CODE=0; ARBRE_SESSION=""; PORTABLES=(); NOMS_MAC=()
MODE=""   # vide, portable ou mac (local-ci-container, D3)
NOMS=()
for argument in "$@"; do
  case "$argument" in
    -v) BAVARD=1 ;;
    --staged) CIBLE=1 ;;
    --branch) echo "run_all : --branch est retirée : la forme est --avant-poussee"; exit 2 ;;
    --avant-poussee) AVANT=1 ;;
    --portable|--mac)
      if [ -n "$MODE" ]; then echo "run_all : --portable et --mac ne se combinent pas"; exit 2; fi
      MODE=${argument#--} ;;
    *) NOMS+=("$argument") ;;
  esac
done
if [ "$AVANT" -eq 1 ] && [ $# -ne 1 ]; then
  echo "run_all : --avant-poussee s'écrit seule (aucun nom de suite ni autre option)"
  exit 2
fi
# Garde de la base du lancement avant poussée (test-strategy-simple-push, tâche 2.11 ; décision de l'auteur du 16/12 08:54) : après les refus d'usage, avant tout autre refus et toute suite, le lanceur
# refuse (code 3) quand une base est visée (DBTEST_PORT non vide) et que ce n'est pas la base de test : règle unique de tools/db.py (base_jetable_refusee, verifier_url), appliquée aussi hors session.
# Base de test : DBTEST_PORT de forme décimale simple (1 à 65535, sans zéro en tête), différent de 5432, PMZILLA_LAB_DB_PORT égal à lui, et PMZILLA_LAB_DB_URL, si elle est posée, sur ce même port.
# Constat d'audit Q1 (décision de l'auteur du 17/12) : l'URL ne porte aucun paramètre de destination (port, host, hostaddr, service : libpq s'y connecte malgré l'adresse), et DBTEST_PORT vide avec une URL posée est refusé.
# DBTEST_PORT absente ou vide sans PMZILLA_LAB_DB_URL : aucune base visée, la passe continue. Remplace : rien. Retrait : avec le lancement natif avant poussée.
if [ "$AVANT" -eq 1 ] && { [ -n "${DBTEST_PORT:-}" ] || [ -n "${PMZILLA_LAB_DB_URL:-}" ]; }; then
  base_refusee=0
  case "$DBTEST_PORT" in
    [1-9]|[1-9][0-9]|[1-9][0-9][0-9]|[1-9][0-9][0-9][0-9]|[1-9][0-9][0-9][0-9][0-9]) ;;
    *) base_refusee=1 ;;
  esac
  if [ "$base_refusee" -eq 0 ] && { [ "$DBTEST_PORT" -gt 65535 ] || [ "$DBTEST_PORT" -eq 5432 ] || [ "${PMZILLA_LAB_DB_PORT:-}" != "$DBTEST_PORT" ]; }; then base_refusee=1; fi
  if [ "$base_refusee" -eq 0 ] && [ -n "${PMZILLA_LAB_DB_URL:-}" ]; then
    adresse_hote=${PMZILLA_LAB_DB_URL#*://}; adresse_hote=${adresse_hote%%[/?#]*}; adresse_hote=${adresse_hote##*@}
    case "$adresse_hote" in
      *:*) [ "${adresse_hote##*:}" = "$DBTEST_PORT" ] || base_refusee=1 ;;
      *) base_refusee=1 ;;
    esac
    # Règle unique de tools/db.py (adresse_ambigue, verifier_url ; audit Q1, P1 et P2) : schéma en minuscules, ni # ni plusieurs hôtes ni @ hors de l'autorité, liste blanche de la requête. Python isolé, sans connexion ; l'adresse passe par l'environnement.
    # Repli de sécurité, sans dépendance : même refus en shell pour les formes les plus nettes (une racine sans tools/db.py, comme la copie des tests, ne les laisse pas passer).
    case "$PMZILLA_LAB_DB_URL" in postgresql://*|postgres://*) ;; *) base_refusee=1 ;; esac
    case "$PMZILLA_LAB_DB_URL" in *\#*) base_refusee=1 ;; esac
    autorite_url=${PMZILLA_LAB_DB_URL#*://}
    case "$autorite_url" in */*) apres_autorite=${autorite_url#*/}; autorite_url=${autorite_url%%/*} ;; *) apres_autorite="" ;; esac
    case "$autorite_url" in *,*|*\?*) base_refusee=1 ;; esac
    case "$apres_autorite" in *@*) base_refusee=1 ;; esac
    case "$PMZILLA_LAB_DB_URL" in
      *\?*)
        requete=${PMZILLA_LAB_DB_URL#*\?}; requete=${requete%%#*}
        saved_ifs=$IFS; IFS='&'
        set -f
        for couple in $requete; do
          cle=$(printf '%s' "${couple%%=*}" | tr 'A-Z' 'a-z')
          case "$cle" in
            port|host|hostaddr|service|*%*) base_refusee=1 ;;
          esac
        done
        set +f
        IFS=$saved_ifs ;;
    esac
  fi
  # Une garde de base réelle ne s'ouvre jamais sur une absence : sans tools/db.py, ou si l'appel Python échoue (refus ou toute autre erreur), le lancement est refusé.
  # Règle unique de tools/db.py (base_jetable_refusee, qui juge aussi verifier_url, host et hostaddr compris ; audit Q1 et S5) : appelée avec l'environnement du lancement, avec ou sans adresse.
  if [ ! -f "$LANCEUR_DIR/../tools/db.py" ]; then
    base_refusee=1
  else
    # S6 (change test-strategy-test-database-mark, D3) : la règle lit la marque dans la base, donc a besoin du pilote : `uv run … python -I` (forme de ci/passage.sh) ; sans uv ni pilote, l'appel échoue et le lancement est refusé.
    uv run --no-project --with "psycopg[binary]" python -I -c '
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("db_garde_lanceur", sys.argv[1])
db = importlib.util.module_from_spec(spec)
sys.modules["db_garde_lanceur"] = db
spec.loader.exec_module(db)
try:
    refusee = db.base_jetable_refusee(os.environ)
except Exception:
    sys.exit(1)
sys.exit(1 if refusee else 0)
' "$LANCEUR_DIR/../tools/db.py" >/dev/null 2>&1 || base_refusee=1
  fi
  if [ "$base_refusee" -eq 1 ]; then
    echo "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
    exit 3
  fi
fi
if [ "$CIBLE" -eq 1 ] && [ ${#NOMS[@]} -gt 0 ]; then
  echo "run_all : --staged ne se combine pas avec des noms de suites (${NOMS[*]})"
  exit 2
fi
if [ -n "$MODE" ] && [ "$CIBLE" -eq 1 ]; then
  echo "run_all : --$MODE ne se combine pas avec --staged"
  exit 2
fi
if [ -n "$MODE" ] && [ ${#NOMS[@]} -gt 0 ]; then
  echo "run_all : --$MODE ne se combine pas avec des noms de suites (${NOMS[*]})"
  exit 2
fi
DELAI_DEFAUT=900   # délai par suite par défaut ; le repère de la sortie en est la moitié (reduire-gestes-auteur-preuve-courte, D8)
DELAI="${RUN_ALL_SUITE_TIMEOUT-$DELAI_DEFAUT}"
case "$DELAI" in
  ''|*[!0-9]*|0*) echo "run_all : délai par suite invalide ($DELAI) : un nombre entier de secondes est attendu"; exit 2 ;;
esac
if [ -n "${RUN_ALL_JOBS+x}" ]; then
  case "$RUN_ALL_JOBS" in
    ''|*[!0-9]*|0*) echo "run_all : nombre de tâches invalide ($RUN_ALL_JOBS) : un nombre entier positif est attendu"; exit 2 ;;
  esac
  TACHES=$RUN_ALL_JOBS
else
  processeurs=$(sysctl -n hw.logicalcpu 2>/dev/null) || processeurs=""
  case "$processeurs" in   # sysctl illisible (Linux, conteneur de la CI locale) : getconf avant le repli à 1 (local-ci-container, D3)
    ''|*[!0-9]*) processeurs=$(getconf _NPROCESSORS_ONLN 2>/dev/null) || processeurs="" ;;
  esac
  case "$processeurs" in
    ''|*[!0-9]*) TACHES=1 ;;
    *) TACHES=$(( processeurs / 2 )); [ "$TACHES" -ge 1 ] || TACHES=1 ;;
  esac
fi
[ -z "${DBTEST_PORT:-}" ] || TACHES=1   # base jetable : une suite à la fois
cd "$RACINE" || { echo "Racine introuvable : $RACINE"; exit 2; }

# Suites propres au Mac (local-ci-container, D3) : lues seulement avec --portable ou --mac, une entrée « nom:genre » par ligne.
LISTE_MAC=()
if [ -n "$MODE" ] || [ -n "${CLAUDECODE+x}" ]; then   # T2 : une session scinde ses lancements par cette liste (D4)
  if [ ! -r tests/suites_mac.txt ]; then
    echo "run_all : liste des suites propres au Mac illisible (tests/suites_mac.txt)"
    exit 2
  fi
  while IFS= read -r entree || [ -n "$entree" ]; do
    entree=${entree%%#*}; entree=${entree//[[:space:]]/}
    [ -n "$entree" ] && LISTE_MAC+=("$entree")
  done < tests/suites_mac.txt
fi

# Suites shell (R-130) : tests/suites_shell.txt de la racine, à défaut celui qui est à côté du lanceur (racine injectée des tests). Une ligne
# « <chemin> <nom> <interprète> », commentaires et lignes vides permis ; la première ligne mal formée fait refuser le lancement (code 2).
ligne_shell_valide() {   # chemin nom interprète [reste] : 0 si la ligne a exactement ces trois champs, bien formés
  [ $# -eq 3 ] || return 1
  case "$1" in tests/?*.sh) ;; *) return 1 ;; esac
  case "$1" in *[!A-Za-z0-9_./-]*) return 1 ;; esac
  case "$2" in ''|*[!A-Za-z0-9_-]*) return 1 ;; esac
  case "$3" in sh|bash|zsh) ;; *) return 1 ;; esac
  return 0
}
LISTE_SHELL=tests/suites_shell.txt
[ -r "$LISTE_SHELL" ] || LISTE_SHELL="$(dirname "$0")/suites_shell.txt"
if [ ! -r "$LISTE_SHELL" ]; then
  echo "run_all : liste des suites shell illisible (tests/suites_shell.txt)"
  exit 2
fi
SHELL_CHEMIN=(); SHELL_NOM=(); SHELL_INTERP=()
numero_ligne=0
while IFS= read -r brute || [ -n "$brute" ]; do
  numero_ligne=$((numero_ligne + 1))
  sans_commentaire=${brute%%#*}
  set -f; set -- $sans_commentaire; set +f   # champs séparés par des blancs, sans développement des jokers
  [ $# -eq 0 ] && continue
  if ! ligne_shell_valide "$@"; then
    echo "run_all : tests/suites_shell.txt, ligne $numero_ligne mal formée : « $brute »"
    exit 2
  fi
  SHELL_CHEMIN+=("$1"); SHELL_NOM+=("$2"); SHELL_INTERP+=("$3")
done < "$LISTE_SHELL"

# Suites npm (mothra-slices, groupe 3, D9) : les entrées « <dossier>:<nom> » de SUITES_NPM, déclarée en tête de ce fichier.
entree_npm_valide() {   # dossier:nom : 0 si l'entrée a exactement ces deux parties, bien formées
  case "$1" in *:*:*|:*|*:) return 1 ;; *:*) ;; *) return 1 ;; esac
  case "${1%%:*}" in ''|*[!A-Za-z0-9_-]*) return 1 ;; esac
  case "${1#*:}" in ''|*[!A-Za-z0-9_-]*) return 1 ;; esac
  return 0
}
NPM_DOSSIER=(); NPM_NOM=()
numero_entree=0
for entree_npm in ${SUITES_NPM[@]+"${SUITES_NPM[@]}"}; do
  numero_entree=$((numero_entree + 1))
  if ! entree_npm_valide "$entree_npm"; then
    echo "run_all : SUITES_NPM, entrée $numero_entree mal formée : « $entree_npm »"
    exit 2
  fi
  NPM_DOSSIER+=("${entree_npm%%:*}"); NPM_NOM+=("${entree_npm#*:}")
done

if [ -n "${PMZILLA_NO_EVALS+x}" ]; then
  echo "PMZILLA_NO_EVALS est définie : variable réservée à git commit (elle coupe le jeu d'essai du hook post-commit)."
  echo "Elle fausse les tests du hook : relance sans elle (env -u PMZILLA_NO_EVALS bash tests/run_all.sh)."
  exit 2
fi

# Session Claude Code (session-runner, décisions 1 à 3) : voir l'en-tête. Le marqueur posé, même vide, suffit.
JOURNAL_SESSION=""
POSTE_SESSION="espace"
ENVELOPPE=0   # 1 : session avec l'enveloppe figée de la CI locale présente (bash-sandbox-n2, D10) ; posé avec le dossier de données du compte
PANNE_SESSION=0
dire_panne_session() {   # bash-sandbox-n2, tâche 9.4 : le dossier du compte est refusé en écriture sous le bac ; une seule ligne, le code ne change pas
  [ "$PANNE_SESSION" -eq 0 ] || return 0
  PANNE_SESSION=1
  echo "run_all : journaux de session non écrits (écriture impossible)"
  return 0
}
journal_session() {   # verdict motif : une ligne au journal de session, purge des lignes de plus d'un an ; une panne est dite en une ligne et ne change rien
  [ -n "$JOURNAL_SESSION" ] || return 0
  local limite tmp_journal
  limite=$(date -v-365d +%Y-%m-%d 2>/dev/null || date -d '365 days ago' +%Y-%m-%d 2>/dev/null) || limite=""
  ( umask 077; mkdir -p "$(dirname "$JOURNAL_SESSION")" ) 2>/dev/null || { dire_panne_session; return 0; }
  if [ -f "$JOURNAL_SESSION" ] && [ -n "$limite" ]; then
    tmp_journal="$JOURNAL_SESSION.$$"
    awk -F'\t' -v limite="$limite" 'NR == 1 || substr($1, 1, 10) >= limite' "$JOURNAL_SESSION" > "$tmp_journal" 2>/dev/null \
      && mv -f "$tmp_journal" "$JOURNAL_SESSION" 2>/dev/null || rm -f "$tmp_journal" 2>/dev/null
  fi
  if [ ! -s "$JOURNAL_SESSION" ]; then
    printf 'date\tverdict\tmotif\tposte\n' >> "$JOURNAL_SESSION" 2>/dev/null || { dire_panne_session; return 0; }
  fi
  printf '%s\t%s\t%s\t%s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$1" "$2" "$POSTE_SESSION" >> "$JOURNAL_SESSION" 2>/dev/null || dire_panne_session
  return 0
}
refus_session() {   # motif message : journal, message, code 6
  journal_session refusé "$1"
  echo "run_all : session Claude Code : $2"
  exit 6
}
refus_preuve_conteneur() {   # motif message : refus de session d'un lanceur de preuve (R-20261102-40, D3) ; le message est dit tel quel, sans préfixe
  journal_session refusé "$1"
  echo "$2"
  exit 6
}
# Le verrou « un seul runner complet de session » est retiré avec T2 de tooling-proof-in-container (R-20261102-44, R-20261104-7 P2) : plus aucun runner complet
# ne tourne sur le Mac en session, donc rien à verrouiller. processus_vivant reste : la présence des runners complets (observer_concurrence) la lit.
processus_vivant() {   # pid : 0 s'il vit, y compris sous un autre compte (kill -0 refusé pour permission = vivant) ; 1 sinon
  local sortie
  sortie=$(LC_ALL=C kill -0 "$1" 2>&1) && return 0   # LC_ALL=C : le message de permission est celui que le motif ci-dessous reconnaît
  case "$sortie" in *ermitted*|*ermission*|*utoris*) return 0 ;; esac
  return 1
}
normaliser_lexical() {   # chemin absolu : forme sans « . », sans « .. » ni barres doublées (sans toucher au disque)
  local reste=$1 segment n=0 i=0 sortie=""
  local pile=()
  while [ -n "$reste" ]; do
    segment=${reste%%/*}
    if [ "$reste" = "$segment" ]; then reste=""; else reste=${reste#*/}; fi
    case "$segment" in
      ''|.) ;;
      ..) if [ "$n" -gt 0 ]; then n=$((n - 1)); fi ;;
      *) pile[n]=$segment; n=$((n + 1)) ;;
    esac
  done
  while [ "$i" -lt "$n" ]; do sortie="$sortie/${pile[i]}"; i=$((i + 1)); done
  printf '%s\n' "${sortie:-/}"
}
chemin_canonique() {   # chemin : forme absolue, liens symboliques résolus (realpath). Chemin inexistant : son plus proche ancêtre existant est
  local p=$1 resolu reste=""   # résolu, le reste est normalisé sans toucher au disque (ce cas est dit dans docs/pmzilla/installation.md)
  case "$p" in /*) ;; *) p="$PWD/$p" ;; esac
  if [ -d "$p" ]; then ( cd "$p" 2>/dev/null && pwd -P ); return; fi
  p=$(normaliser_lexical "$p")
  while [ ! -d "$p" ] && [ "$p" != / ]; do
    reste="/${p##*/}$reste"
    p=${p%/*}
    [ -n "$p" ] || p=/
  done
  resolu=$(cd "$p" 2>/dev/null && pwd -P) || return 1
  [ "$resolu" = / ] && resolu=""
  printf '%s%s\n' "$resolu" "$reste"
}
# Garde d'un --staged de session qui devient complet (T1 puis T2) : la racine injectée, le dossier de données de l'appelant et la garde du matin légère
# (R-20261102-3, -5 : veille ou sauvegarde du jour, module tools/morning_state.sh runner) sont refusés AVANT tout effacement d'empreinte et tout appel du
# conteneur (code 6). Seul le verrou « un seul runner complet de session » est retiré avec T2 (R-20261104-7 P2) ; la garde du matin est GARDÉE (décision de
# l'auteur du 2026-11-04, T2-1 (a)). Remplace : garde_lancement_complet_session (sans son verrou).
# Retrait : tombe avec l'escalade d'un --staged en session (permanent tant que la CI est le runner).
GARDE_COMPLET_FAITE=0
GARDE_RACINE_FAITE=0
# Première moitié de la garde, la racine injectée et le dossier de données de l'appelant : source unique, appelée par garde_donnees_session et, seule, par la
# reconnaissance de la preuve complète d'un --staged (gates-rebase-and-index-proof, D7). Remplace : la première moitié de garde_donnees_session, inchangée. Retrait : avec elle.
garde_racine_et_donnees() {
  [ "$GARDE_RACINE_FAITE" -eq 0 ] || return 0
  GARDE_RACINE_FAITE=1
  local demande
  [ -z "${RUN_ALL_ROOT+x}" ] || refus_session racine "RUN_ALL_ROOT posée pour un lancement complet, lancement refusé"
  [ -n "$vrai_home" ] && [ -n "$donnees_session" ] || refus_session donnees "dossier personnel du compte introuvable, lancement complet refusé"
  demande="${PMZILLA_LAB_DATA:-}"   # posée et non vide : doit désigner le dossier du compte (realpath des deux côtés), sinon code 6
  case "$demande" in
    "~") demande=$vrai_home ;;
    "~/"*) demande="$vrai_home/${demande#\~/}" ;;
  esac
  if [ -n "$demande" ]; then
    [ -n "$(chemin_canonique "$demande")" ] && [ "$(chemin_canonique "$demande")" = "$(chemin_canonique "$donnees_session")" ] \
      || refus_session donnees "PMZILLA_LAB_DATA différente du dossier de données du compte, lancement complet refusé"
  fi
}
garde_donnees_session() {
  [ "$GARDE_COMPLET_FAITE" -eq 0 ] || return 0
  GARDE_COMPLET_FAITE=1
  local ligne_matin code_matin
  garde_racine_et_donnees
  [ -f "$LANCEUR_DIR/../tools/morning_state.sh" ] \
    || refus_session matin "lancement complet refusé : tools/morning_state.sh introuvable à côté du lanceur"
  ligne_matin=$(env -i HOME="$vrai_home" PATH=/usr/bin:/bin:/usr/sbin:/sbin PMZILLA_LAB_DATA="$donnees_session" \
    /bin/bash "$LANCEUR_DIR/../tools/morning_state.sh" runner 2>&1)
  code_matin=$?
  ligne_matin=$(printf '%s\n' "$ligne_matin" | head -1)
  [ "$code_matin" -eq 0 ] || {   # 1 : la veille ou la sauvegarde tournent ; tout autre code : garde illisible, le refus reste fermé (R-20261102-3, -5)
    if [ "$code_matin" -eq 1 ]; then refus_session matin "lancement complet refusé : veille ou sauvegarde du jour en cours (${ligne_matin:-tools/morning_state.sh : code 1})"
    else refus_session matin "lancement complet refusé : garde du matin illisible (code $code_matin)"; fi
  }
}
if [ -n "${CLAUDECODE+x}" ]; then
  # Le dossier de données d'une session est celui du compte (getpwuid), jamais celui que désigne l'appelant : journal et module du matin.
  vrai_home=$(/usr/bin/perl -e 'print((getpwuid($<))[7])' 2>/dev/null) || vrai_home=""
  donnees_session=""
  [ -n "$vrai_home" ] && donnees_session="$vrai_home/.pmzilla-lab"
  [ -n "$donnees_session" ] && JOURNAL_SESSION="$donnees_session/journal/run-all-session.tsv"
  # Enveloppe figée de la CI locale (bash-sandbox-n2, D10, tâche 9.1) : sa présence décide du code 10 ; la forme imprimée dépend du fichier géré (R-20261111-54). Présente, le lanceur ne
  # lance plus le conteneur : il dit l'appel que la session doit faire (code 10). Absente : le chemin d'avant. Remplace : rien. Retrait : avec la règle D10.
  if [ -n "$donnees_session" ] && [ -f "$donnees_session/outils-figes/ci_local.sh" ]; then ENVELOPPE=1; fi
  # R-20261111-54 : le fichier géré du bac à sable décide de la forme imprimée (enveloppe ou commande directe) ; le chemin est en dur (aucune variable de contournement : les tests
  # remplacent le chemin dans leur copie du lanceur ; R-20261112-19). Remplace : R-20261110-20 (Q7). Retrait : avec le bac à sable.
  FICHIER_GERE="/Library/Application Support/ClaudeCode/managed-settings.d/50-pmzilla-bac-a-sable.json"
  if [ "$(cd "$(git rev-parse --git-dir 2>/dev/null)" 2>/dev/null && pwd -P)" != "$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P)" ]; then
    POSTE_SESSION="worktree"
  fi
  [ -z "${FINISH_LOCK_TOKEN:-}" ] || refus_session FINISH_LOCK_TOKEN "FINISH_LOCK_TOKEN posée, lancement refusé (réservée aux scripts de fin de l'auteur)"
  [ -z "${DBTEST_PORT:-}" ] || refus_session DBTEST_PORT "DBTEST_PORT posée, lancement refusé (la base jetable reste à l'auteur : tools/dbtest.sh)"
  [ -z "${PMZILLA_FINISH_LOCK_MAX_AGE:-}" ] || refus_session FINISH_LOCK_MAX_AGE "PMZILLA_FINISH_LOCK_MAX_AGE posée, lancement refusé (elle lèverait le gel d'une fin de branche)"
  # Preuve par le conteneur (tooling-proof-in-container, T1, D3, R-20261102-40) : en session, ni lancement complet ni --branch ; code 6, aucune suite,
  # aucune empreinte écrite ni effacée. Retrait : permanent tant que la CI est le runner. Seuls le complet NU et --branch sont refusés : un --staged
  # qui devient complet passe, depuis T2, par le mode complet du conteneur (D4) et la passe Mac.
  if [ ${#NOMS[@]} -eq 0 ] && [ "$CIBLE" -eq 0 ] && [ "$AVANT" -eq 0 ] && [ -z "$MODE" ]; then
    refus_preuve_conteneur conteneur-complet "run_all : lancement complet refusé en session : la preuve passe par le conteneur (bash tools/ci_local.sh run <branche> ; passe Mac (bash tests/run_all.sh --mac) seulement pour une branche qui touche un chemin sensible)"
  fi
  # --portable (T2, décision de l'auteur du 2026-11-04, T2-2 (a)) : il ferait tourner des suites portables sur le Mac en session ; refusé, code 6.
  if [ "$MODE" = portable ]; then
    refus_preuve_conteneur conteneur-portable "run_all : --portable refusé en session : la preuve passe par le conteneur (bash tools/ci_local.sh run <branche> ; passe Mac (bash tests/run_all.sh --mac) seulement pour une branche qui touche un chemin sensible)"
  fi
fi


# Gel pendant une fin de branche (multi-session-piloting, D7, rendu ciblé par autonomous-trains-merge, D18) : lecture seule du verrou du dossier Git
# commun de la racine, par la règle unique de tools/finish_lock.py (freezes(), appelée par `refuse --protected` : le lancement écrit main, le dossier
# d'exécution ou la liste prête quand la tête de la racine n'est pas une branche de travail). Aucune règle de gel propre au lanceur.
# Remplace : la lecture du verrou par le lanceur lui-même (gel général). Retrait : permanent. Un module de lecture introuvable, ou une réponse
# inattendue, vaut « gelé » tant qu'un dossier de verrou existe (échec fermé).
GEL_COMMUN=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)   # vide hors dépôt Git (faux dépôt des tests)
if [ -n "$GEL_COMMUN" ] && [ -d "$GEL_COMMUN/pmzilla-fin-en-cours" ]; then
  GEL_RACINE=$(git rev-parse --show-toplevel 2>/dev/null) || GEL_RACINE=$PWD
  GEL_SORTIE=$(python3 -I -B "$LANCEUR_DIR/../tools/finish_lock.py" refuse --common "$GEL_COMMUN" --worktree "$GEL_RACINE" --protected 2>/dev/null); GEL_CODE=$?
  case "$GEL_CODE:$GEL_SORTIE" in
    0:perime) echo "run_all : verrou de fin périmé, ignoré" ;;
    0:) ;;
    *) echo "run_all : fin de branche en cours (${GEL_SORTIE:-?}), lancement refusé"
       exit 4 ;;
  esac
fi

# --avant-poussee (test-strategy-simple-push, design D2 et D3 ; R-20261216-14, -16) : le lancement local avant une poussée et son relevé, pour l'arbre exact de HEAD. Natif, aussi en session
# (jamais d'appel du conteneur) : les suites tournent par un enfant de ce lanceur, nommé et sans la variable de session. Après les refus d'usage, de session et le gel ; avant tout le reste.
# Remplace : --branch (retiré). Retrait : avec le tronc direct.
touche_masquage() {   # 0 si la plage main...HEAD touche un chemin du masquage : la réponse du classeur unique (tools/voie_protegee.py, champ masquage ; change test-strategy-switchover-follow-up, design D3), jamais une lecture de liste ici ; classeur ou plage illisible : 0 (le doute touche)
  local sortie
  [ "$PLAGE_ILLISIBLE" -eq 0 ] || return 0
  sortie=$(cd "$RACINE" && python3 -I "$LANCEUR_DIR/../tools/voie_protegee.py" main...HEAD --json 2>/dev/null) || [ "$?" -eq 1 ] || return 0
  case "$sortie" in *'"masquage": []'*) return 1 ;; esac
  return 0
}
code_de_garde() {   # nom fichier-de-sortie code-de-l-enfant : 0 si la ligne de la suite est verte, 1 sinon ; sans ligne, le code de l'enfant (1 s'il est nul : une garde sans ligne n'est pas verte)
  local ligne_suite
  ligne_suite=$(awk -v n="$1" '$1 == n { print; exit }' "$2" 2>/dev/null)
  case "$ligne_suite" in
    '') if [ "$3" -ne 0 ]; then echo "$3"; else echo 1; fi ;;
    *ÉCHEC*) echo 1 ;;
    *) echo 0 ;;
  esac
}
# Relance des suites de produit rouges sur l'arbre de la base (test-strategy-push-inherited-red, design D1 à D4 ; R-20261216-52 (1)). Appelée par avant_poussee (ses variables locales : tmp, depart, plafond,
# base_commune, rouges_suites, toutes_gardes). Les suites rouges nommant leurs tests (echecs.branche), hors gardes, tournent une à une sur un dépôt Git jetable sous $tmp (git clone --shared --no-checkout puis checkout --detach de base_commune, hooks coupés ; rien n'est écrit dans le .git du dépôt, aucun worktree enregistré ; retiré à la sortie),
# dans ce qui reste du plafond ; une suite est héritée quand tous ses couples (test, genre, message, racine remplacée par <racine>) sont aussi rouges sur la base (revue d'Argus F1 : « dans le doute, nouveau »). Erreur de collecte, délai de suite, suite sans test nommé : jamais héritée (aucun test nommé).
# Rend 0 si une relance a eu lieu (n_herites, n_nouveaux, $tmp/heritees.tsv : suite, test, genre), 1 sinon (rien n'est relancé, tout est nouveau).
# Remplace : rien. Retrait : avec le tronc direct.
relance_sur_base() {
  local candidates=() nom_suite nom_garde garde_connue reste limite base_dir pid coupee=0 ligne_echec heritee k
  n_herites=0; n_nouveaux=${#rouges_suites[@]}
  : > "$tmp/heritees.tsv"
  for nom_suite in "${rouges_suites[@]}"; do
    garde_connue=0
    for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || garde_connue=1; done
    [ "$garde_connue" -eq 0 ] || continue
    awk -F'\t' -v s="$nom_suite" '$1 == s { trouve = 1 } END { exit trouve ? 0 : 1 }' "$tmp/echecs.branche" 2>/dev/null && candidates+=("$nom_suite")
  done
  [ "${#candidates[@]}" -gt 0 ] || return 1
  reste=$(( plafond - ( $(date +%s) - depart ) ))
  if [ "$reste" -le 0 ]; then
    echo "run_all : relance impossible, plafond atteint"
    return 1
  fi
  base_dir="$tmp/base"
  if [ -z "$base_commune" ] || ! git clone -q --shared --no-checkout -c core.hooksPath=/dev/null "$RACINE" "$base_dir" >/dev/null 2>&1 \
     || ! git -C "$base_dir" -c core.hooksPath=/dev/null checkout -q --detach "$base_commune" >/dev/null 2>&1; then
    echo "run_all : relance impossible, arbre de la base non extrait"
    return 1
  fi
  limite=$(( depart + plafond ))
  for nom_suite in "${candidates[@]}"; do
    [ "$(date +%s)" -lt "$limite" ] || break
    : > "$tmp/echecs.base"
    ( cd "$base_dir" && exec env -u CLAUDECODE RUN_ALL_ROOT="$base_dir" RUN_ALL_ECHECS_FICHIER="$tmp/echecs.base" bash "$LANCEUR_DIR/${0##*/}" "$nom_suite" ) > "$tmp/base.out" 2>&1 &
    pid=$!
    while kill -0 "$pid" 2>/dev/null; do
      if [ "$(date +%s)" -ge "$limite" ]; then
        kill -TERM "$pid" >/dev/null 2>&1
        k=0; while kill -0 "$pid" 2>/dev/null && [ "$k" -lt 30 ]; do sleep 0.2; k=$((k + 1)); done
        kill -KILL "$pid" >/dev/null 2>&1
        coupee=1
        break
      fi
      sleep 0.2
    done
    wait "$pid" 2>/dev/null
    [ "$coupee" -eq 0 ] || break
    heritee=1
    while IFS= read -r ligne_echec; do
      [ -n "$ligne_echec" ] || continue
      grep -Fxq -- "$ligne_echec" "$tmp/echecs.base" 2>/dev/null || { heritee=0; break; }
    done < <(awk -F'\t' -v s="$nom_suite" '$1 == s' "$tmp/echecs.branche")
    if [ "$heritee" -eq 1 ]; then
      awk -F'\t' -v s="$nom_suite" '$1 == s { print $1 "\t" $2 "\t" $3 }' "$tmp/echecs.branche" >> "$tmp/heritees.tsv"
      n_herites=$((n_herites + 1))
    fi
  done
  n_nouveaux=$(( ${#rouges_suites[@]} - n_herites ))
  echo "run_all : rouges vérifiés sur main (${base_commune:0:12}) : $n_herites hérités, $n_nouveaux nouveaux"
  return 0
}
avant_poussee() {
  local rouges_suites=() n_herites=0 n_nouveaux=0 rouge_dur=0 n_liste
  local branche etat_depart code_etat plafond donnees maison depart debut_iso arbre_depart base_commune brut nom_garde nom_suite selection code_sel complet=0
  local gardes_a=() gardes_codes="" produit=() lancees=() coupees=() sortie_porte code_porte etat_porte="" masq_json="" verdict=vert
  local estimations plan code_g code_p code_s arbre_fin etat_fin code_etat_fin dossier_releves fichier_releve budget somme_gardes liste_coupees n_coupees
  PLAGE_ILLISIBLE=0; CHEMINS_PLAGE=()
  branche=$(git symbolic-ref -q --short HEAD 2>/dev/null) || branche=""
  etat_depart=$(git status --porcelain 2>/dev/null); code_etat=$?
  if [ -z "$branche" ] || [ "$branche" = main ] || [ "$code_etat" -ne 0 ] || [ -n "$etat_depart" ]; then
    echo "run_all : --avant-poussee exige une branche de travail et un worktree propre"
    exit 2
  fi
  plafond="${RUN_ALL_PLAFOND_S-480}"
  case "$plafond" in
    ''|*[!0-9]*|0*) echo "run_all : plafond invalide ($plafond) : un nombre entier positif de secondes est attendu"; exit 2 ;;
  esac
  if [ ! -r tests/suites_protection.txt ]; then
    echo "run_all : liste des gardes illisible (tests/suites_protection.txt)"
    exit 2
  fi
  # Le dossier de données du compte : en session, celui de getpwuid (la garde du lanceur refuse une racine injectée et un dossier étranger) ; sinon celui que désigne PMZILLA_LAB_DATA, à défaut celui du compte.
  if [ -n "${CLAUDECODE+x}" ]; then
    garde_racine_et_donnees
    donnees=$donnees_session
  else
    donnees="${PMZILLA_LAB_DATA:-}"
    if [ -z "$donnees" ]; then   # hors session et sans variable : le dossier de données du lab, lu comme lire_donnees_lab (tools/lab_paths.sh)
      donnees=$( ( . "$LANCEUR_DIR/../tools/lab_paths.sh" 2>/dev/null && lab_paths_init 2>/dev/null && printf '%s' "$LAB_DATA_FOLDER" ) ) || donnees=""
      [ -n "$donnees" ] || { echo "run_all : dossier de données introuvable, --avant-poussee refusé"; exit 2; }
    fi
  fi
  depart=$(date +%s)
  debut_iso=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  arbre_depart=$(git rev-parse 'HEAD^{tree}' 2>/dev/null) || arbre_depart=""
  if [ -z "$arbre_depart" ]; then
    echo "run_all : --avant-poussee exige une branche de travail et un worktree propre"
    exit 2
  fi
  base_commune=$(git merge-base main HEAD 2>/dev/null) || base_commune=""
  AVANT_TMP=$(mktemp -d "${TMPDIR:-/tmp}/pmzilla-avant-poussee.XXXXXX") || { echo "run_all : dossier temporaire impossible"; exit 2; }
  trap 'rm -rf "$AVANT_TMP"' EXIT
  local tmp=$AVANT_TMP
  # La plage main...HEAD : ses chemins.
  if ! git rev-parse --verify -q main >/dev/null 2>&1; then PLAGE_ILLISIBLE=1
  elif ! git diff --name-only -z main...HEAD > "$tmp/plage" 2>/dev/null; then PLAGE_ILLISIBLE=1
  else
    while IFS= read -r -d '' brut; do CHEMINS_PLAGE+=("$brut"); done < "$tmp/plage"
  fi
  # Les suites : le sélecteur sur la plage ; code 3 ou échec : toutes les suites du produit sont candidates et toutes les gardes tournent.
  selection=$(python3 "$LANCEUR_DIR/../tools/select_suites.py" --range main...HEAD --root "$RACINE" 2>&1); code_sel=$?
  printf '%s\n' "$selection"
  local noms_selection=()
  if [ "$code_sel" -eq 0 ]; then
    while IFS= read -r nom_suite; do [ -n "$nom_suite" ] && noms_selection+=("$nom_suite"); done < <(printf '%s\n' "$selection" | sed -n 's/^select_suites : \([^ ]*\) : .*/\1/p')
  else
    complet=1
    [ "$code_sel" -eq 3 ] || echo "run_all : le sélecteur a échoué (code $code_sel) : exécution complète"
  fi
  # (a) Les gardes des données réelles, dans l'ordre de tests/suites_protection.txt : jamais coupées.
  local toutes_gardes=() voulue oracle_voulu=0
  # R-20261216-34 : oracle_masquage ne tourne que si la plage de masquage (clearance_masquage.py masking-range) n'est pas vide ; code 1 (chemins) ou 4 (liste illisible, doute) : il tourne ; 0 (vide) ou autre (outil absent, usage) : non. Jamais coupé au plafond.
  if [ -f "$LANCEUR_DIR/../tools/clearance_masquage.py" ]; then
    python3 -I "$LANCEUR_DIR/../tools/clearance_masquage.py" masking-range main...HEAD --repo "$RACINE" --json >/dev/null 2>&1; code_clr=$?
    case "$code_clr" in 1|4) oracle_voulu=1 ;; esac
  elif touche_masquage; then oracle_voulu=1   # outil absent : la liste du masquage décide
  fi
  while IFS= read -r brut || [ -n "$brut" ]; do
    nom_garde=${brut%%#*}; nom_garde=${nom_garde//[[:space:]]/}
    [ -n "$nom_garde" ] && toutes_gardes+=("$nom_garde")
  done < tests/suites_protection.txt
  for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do
    voulue=0
    case "$nom_garde" in
      secret_scan|identifiants_personnels) voulue=1 ;;
      porte_masquage|mutation_masking) if touche_masquage; then voulue=1; fi ;;
      oracle_masquage) if [ "$oracle_voulu" -eq 1 ]; then voulue=1; fi ;;
    esac
    if [ "$nom_garde" = oracle_masquage ]; then :   # R-20261216-34 : jamais lancé par défaut ni par le sélecteur ; la suite de nuit (complet) le garde
    elif [ "$voulue" -eq 0 ]; then
      if [ "$complet" -eq 1 ]; then voulue=1
      else for nom_suite in ${noms_selection[@]+"${noms_selection[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || voulue=1; done
      fi
    fi
    [ "$voulue" -eq 0 ] || gardes_a+=("$nom_garde")
  done
  # Les durées estimées : suite<TAB>secondes (le fichier des durées du lanceur) ; une ligne de garde d'abord pour que le fichier ne soit jamais vide.
  local fichier_durees="${RUN_ALL_DURATIONS:-$donnees/mesures/run_all-durees.tsv}"
  printf '__aucune__\t0\n' > "$tmp/estimations"
  if [ -f "$LANCEUR_DIR/../tools/suite_order.py" ] && [ -f "$fichier_durees" ]; then
    python3 -I -B "$LANCEUR_DIR/../tools/suite_order.py" --durations "$fichier_durees" 2>/dev/null | awk -F'\t' '{ n = split($1, a, ":"); print a[1] "\t" $2 }' >> "$tmp/estimations"
  fi
  somme_gardes=0
  if [ ${#gardes_a[@]} -gt 0 ]; then
    somme_gardes=$(printf '%s\n' "${gardes_a[@]}" | awk -F'\t' 'NR == FNR { e[$1] = $2; next } { s += ($1 in e ? e[$1] : 0) } END { printf "%d", s }' "$tmp/estimations" -)
  fi
  echo "run_all : --avant-poussee : ${#gardes_a[@]} garde(s) des données réelles : ${gardes_a[*]:-aucune}"
  if [ ${#gardes_a[@]} -gt 0 ]; then
    env -u CLAUDECODE bash "$LANCEUR_DIR/${0##*/}" "${gardes_a[@]}" > "$tmp/gardes.out" 2>&1; code_g=$?
    cat "$tmp/gardes.out"
    for nom_garde in "${gardes_a[@]}"; do
      code_p=$(code_de_garde "$nom_garde" "$tmp/gardes.out" "$code_g")
      gardes_codes="${gardes_codes:+$gardes_codes,}$nom_garde:$code_p"
      [ "$code_p" -eq 0 ] || verdict=rouge
    done
  fi
  # La mesure du masquage, quand la plage touche la liste du masquage : la porte, en lecture seule, sur la branche.
  if touche_masquage; then
    sortie_porte=$(python3 -I "$LANCEUR_DIR/../tools/porte_masquage.py" verifier "$branche" --json 2>/dev/null); code_porte=$?
    # Le champ du relevé (spec 8022593b9, D3) : etat, sommet, raisons recopiés de la sortie de la porte ; sortie illisible ou code ni 0, 1, 4 : impossible.
    masq_json=$(printf '%s' "$sortie_porte" | python3 -I -c '
import json, re, sys
impossible = {"etat": "impossible", "sommet": None, "raisons": []}
try:
    d = json.loads(sys.stdin.read())
    ok = (sys.argv[1] in ("0", "1", "4") and d["etat"] in ("conforme", "refuse", "impossible")
          and isinstance(d["raisons"], list)
          and (d["sommet"] is None or (isinstance(d["sommet"], str) and re.fullmatch(r"[0-9a-f]{40}", d["sommet"]))))
    r = {"etat": d["etat"], "sommet": d["sommet"], "raisons": d["raisons"]} if ok else impossible
except Exception:
    r = impossible
print(json.dumps(r, ensure_ascii=False))
' "$code_porte" 2>/dev/null) || masq_json='{"etat": "impossible", "sommet": null, "raisons": []}'
    [ -n "$masq_json" ] || masq_json='{"etat": "impossible", "sommet": null, "raisons": []}'
    etat_porte=$(printf '%s' "$masq_json" | python3 -I -c 'import json, sys; print(json.loads(sys.stdin.read())["etat"])' 2>/dev/null) || etat_porte=impossible
    echo "run_all : masquage : $etat_porte"
    [ "$etat_porte" = conforme ] || verdict=rouge
  fi
  # Revue d'Argus B1 : une garde rouge ou un masquage non conforme pose rouge_dur ici, avant toute phase produit, quels que soient le code du sélecteur et le budget.
  [ "$verdict" = vert ] || rouge_dur=1
  # (b) Les suites du produit, ordre fixe (R-20261216-41) : 1) les suites EXIGÉES (celles du sélecteur ; toutes en exécution complète) tournent en entier, jamais coupées, après les gardes ;
  # 2) ensuite seulement le RESTE, la plus longue d'abord, jusqu'au plafond : seul le reste peut être coupé ; la porte est rouge si une suite exigée n'a pas tourné en entier. Jamais une garde ici.
  local tout=() exigees=() reste=() exigees_lancees=() somme_exigees
  for dossier in tests/*/; do
    ls "$dossier"test_*.py >/dev/null 2>&1 || continue
    tout+=("$(basename "$dossier")")
  done
  for nom_suite in ${SHELL_NOM[@]+"${SHELL_NOM[@]}"} ${NPM_NOM[@]+"${NPM_NOM[@]}"}; do tout+=("$nom_suite"); done
  if [ "$complet" -eq 1 ]; then exigees=(${tout[@]+"${tout[@]}"}); else exigees=(${noms_selection[@]+"${noms_selection[@]}"}); fi
  : > "$tmp/exigees"
  for nom_suite in ${exigees[@]+"${exigees[@]}"}; do
    voulue=1
    for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || voulue=0; done
    grep -qx -- "$nom_suite" "$tmp/exigees" 2>/dev/null && voulue=0
    [ "$voulue" -eq 0 ] || { printf '%s\n' "$nom_suite" >> "$tmp/exigees"; exigees_lancees+=("$nom_suite"); }
  done
  # Le plancher (test-strategy-escapes, design D3) : sous le code 0 du sélecteur, les suites du plancher effectif absentes de la sélection s'ajoutent aux exigées (jamais coupées, après les gardes) ; sous le code 3, rien
  # (tout est exigé) ; `echappements.py socle` absent ou en échec : la liste entière de main (fermé par défaut). Une suite du plancher rouge alors que le sélecteur ne l'avait pas choisie est une prise (<donnees>/echappements/socle.tsv).
  local socle_lancees=() socle_noms=() socle_calcule=0 socle_texte="" socle_json="" socle_nom socle_liste=""
  if [ "$complet" -eq 0 ]; then
    if socle_json=$(python3 -I "$LANCEUR_DIR/../tools/echappements.py" socle --donnees "$donnees" --root "$RACINE" --json 2>/dev/null) \
       && socle_texte=$(printf '%s' "$socle_json" | python3 -I -c 'import json, sys
d = json.loads(sys.stdin.read())
assert d["format"] == 1 and isinstance(d["socle"], list)
print("\n".join(str(s) for s in d["socle"]))' 2>/dev/null); then
      socle_calcule=1
      while IFS= read -r socle_nom; do [ -z "$socle_nom" ] || socle_noms+=("$socle_nom"); done <<< "$socle_texte"
    elif socle_liste=$(git -C "$RACINE" show main:tests/socle_poussee.txt 2>/dev/null) || { [ -r tests/socle_poussee.txt ] && socle_liste=$(cat tests/socle_poussee.txt); }; then
      # la liste entière est celle de main (argus-bugs N5 : une branche qui réduit la liste ne réduit pas son plancher) ; la liste de l'arbre seulement quand main ne se lit pas
      while IFS= read -r brut || [ -n "$brut" ]; do
        socle_nom=${brut%%#*}; socle_nom=${socle_nom//[[:space:]]/}
        [ -z "$socle_nom" ] || socle_noms+=("$socle_nom")
      done <<< "$socle_liste"
    fi
    for socle_nom in ${socle_noms[@]+"${socle_noms[@]}"}; do
      case "$socle_nom" in ''|*[!A-Za-z0-9_.-]*) continue ;; esac
      voulue=0
      for nom_suite in ${tout[@]+"${tout[@]}"}; do [ "$nom_suite" != "$socle_nom" ] || voulue=1; done
      for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do [ "$nom_garde" != "$socle_nom" ] || voulue=0; done
      grep -qx -- "$socle_nom" "$tmp/exigees" 2>/dev/null && voulue=0
      [ "$voulue" -eq 0 ] || { printf '%s\n' "$socle_nom" >> "$tmp/exigees"; socle_lancees+=("$socle_nom"); }
    done
    if [ "$socle_calcule" -eq 0 ]; then echo "run_all : socle : liste entière (calcul impossible) : ${socle_lancees[*]:-aucune}"
    elif [ ${#socle_lancees[@]} -gt 0 ]; then echo "run_all : socle : ${socle_lancees[*]}"
    fi
  fi
  : > "$tmp/produit"
  for nom_suite in ${tout[@]+"${tout[@]}"}; do
    voulue=1
    for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || voulue=0; done
    grep -qx -- "$nom_suite" "$tmp/exigees" 2>/dev/null && voulue=0
    grep -qx -- "$nom_suite" "$tmp/produit" 2>/dev/null && voulue=0
    [ "$voulue" -eq 0 ] || printf '%s\n' "$nom_suite" >> "$tmp/produit"
  done
  somme_exigees=0
  if [ ${#exigees_lancees[@]} -gt 0 ] || [ ${#socle_lancees[@]} -gt 0 ]; then
    somme_exigees=$(awk -F'\t' 'NR == FNR { e[$1] = $2; next } { s += ($1 in e ? e[$1] : 0) } END { printf "%d", s }' "$tmp/estimations" "$tmp/exigees")
  fi
  budget=$(( plafond - somme_gardes - somme_exigees ))
  plan=$(awk -F'\t' 'NR == FNR { e[$1] = $2; next } { printf "%s\t%s\n", ($1 in e ? e[$1] : 0), $1 }' "$tmp/estimations" "$tmp/produit" \
    | LC_ALL=C sort -t "$(printf '\t')" -k1,1gr -k2,2 \
    | awk -F'\t' -v budget="$budget" '{ if (cumul + $1 <= budget) { cumul += $1; print "L\t" $2 } else { print "C\t" $2 } }')
  lancees=(${exigees_lancees[@]+"${exigees_lancees[@]}"} ${socle_lancees[@]+"${socle_lancees[@]}"})
  while IFS=$'\t' read -r marque nom_suite; do
    [ -n "$nom_suite" ] || continue
    if [ "$marque" = L ]; then reste+=("$nom_suite"); else coupees+=("$nom_suite"); fi
  done <<< "$plan"
  lancees+=(${reste[@]+"${reste[@]}"})
  n_coupees=${#coupees[@]}
  if [ "$n_coupees" -gt 0 ]; then
    liste_coupees=""; for nom_suite in "${coupees[@]}"; do liste_coupees="${liste_coupees:+$liste_coupees, }$nom_suite"; done
    echo "run_all : suites produit coupées au plafond : $n_coupees ($liste_coupees) ; elles tournent la nuit"
  fi
  : > "$tmp/echecs.branche"; : > "$tmp/heritees.tsv"; : > "$tmp/produit.out"
  code_p=0
  # Ordre fixe de main : les suites exigées d'abord, puis le reste ; une exigée rouge passe, comme le reste, par la relance sur la base (rouge hérité ou nouveau).
  if [ ${#exigees_lancees[@]} -gt 0 ]; then
    env -u CLAUDECODE RUN_ALL_ECHECS_FICHIER="$tmp/echecs.branche" bash "$LANCEUR_DIR/${0##*/}" "${exigees_lancees[@]}" 2>&1 | tee -a "$tmp/produit.out"; code_e=${PIPESTATUS[0]}
    [ "$code_e" -eq 0 ] || { code_p=$code_e; echo "run_all : une suite exigée n'a pas tourné en entier ou est rouge : porte rouge"; }
  fi
  for nom_suite in ${socle_lancees[@]+"${socle_lancees[@]}"}; do   # une suite à la fois : la prise nomme la suite rouge
    env -u CLAUDECODE bash "$LANCEUR_DIR/${0##*/}" "$nom_suite" 2>&1 | tee -a "$tmp/produit.out"; code_s=${PIPESTATUS[0]}   # sortie dans produit.out : une suite du plancher verte n'y est jamais comptée rouge ; code_p (exigée, reste) n'est jamais écrasé
    if [ "$code_s" -ne 0 ]; then
      verdict=rouge; echo "run_all : une suite du plancher est rouge : $nom_suite (prise)"
      # la ligne du jour (socle.tsv, trois colonnes) et sa jumelle datée à la seconde (socle-instants.tsv, instant ISO de Paris avec décalage) : la prise n'est dite qu'à un seul rapport du matin
      ( mkdir -p "$donnees/echappements" && instant_prise=$(TZ=Europe/Paris date +%Y-%m-%dT%H:%M:%S%z) && instant_prise="${instant_prise:0:22}:${instant_prise:22}" \
        && printf '%s\t%s\t%s\n' "${instant_prise:0:10}" "$nom_suite" "${arbre_depart:0:12}" >> "$donnees/echappements/socle.tsv" \
        && printf '%s\t%s\t%s\n' "$instant_prise" "$nom_suite" "${arbre_depart:0:12}" >> "$donnees/echappements/socle-instants.tsv" ) 2>/dev/null || true
    fi
  done
  if [ ${#reste[@]} -gt 0 ]; then
    env -u CLAUDECODE RUN_ALL_ECHECS_FICHIER="$tmp/echecs.branche" bash "$LANCEUR_DIR/${0##*/}" "${reste[@]}" 2>&1 | tee -a "$tmp/produit.out"; code_r=${PIPESTATUS[0]}
    [ "$code_r" -eq 0 ] || code_p=$code_r
  fi
  if [ "$code_p" -ne 0 ]; then
    # test-strategy-push-inherited-red : les suites rouges, puis (jamais après une garde ou le masquage rouge) leur relance sur la base ; verdict herite si toutes sont héritées.
    for nom_suite in "${lancees[@]}"; do
      [ "$(code_de_garde "$nom_suite" "$tmp/produit.out" "$code_p")" -eq 0 ] || rouges_suites+=("$nom_suite")
    done
    if [ ${#rouges_suites[@]} -eq 0 ] || [ "$rouge_dur" -eq 1 ]; then verdict=rouge
    elif relance_sur_base && [ "$n_nouveaux" -eq 0 ] && [ "$n_herites" -gt 0 ]; then verdict=herite
    else verdict=rouge
    fi
  fi
  # Le relevé : écrit ici et seulement ici, d'un bloc, lisible du seul propriétaire ; rien quand l'arbre de HEAD ou le worktree a changé depuis le départ.
  arbre_fin=$(git rev-parse 'HEAD^{tree}' 2>/dev/null) || arbre_fin=""
  etat_fin=$(git status --porcelain 2>/dev/null); code_etat_fin=$?
  if [ "$arbre_fin" != "$arbre_depart" ] || [ "$code_etat_fin" -ne 0 ] || [ -n "$etat_fin" ]; then
    echo "run_all : relevé avant poussée non écrit (arbre non propre ou changé pendant le lancement)"
    exit 1
  fi
  dossier_releves="$donnees/ci/avant-poussee"
  fichier_releve="$dossier_releves/$arbre_depart.json"
  local liste_lancees liste_coupees_csv
  liste_lancees=$(IFS=,; printf '%s' "${lancees[*]-}"); liste_coupees_csv=$(IFS=,; printf '%s' "${coupees[*]-}")
  if ( umask 077; mkdir -p "$dossier_releves" \
       && python3 -I -c '
import json, sys
a = sys.argv[1:]
def liste(t):
    return [x for x in t.split(",") if x]
gardes = [{"suite": s, "code": int(c)} for s, c in (x.rsplit(":", 1) for x in liste(a[5]))]
masquage = None if a[8] == "" else json.loads(a[8])
heritees = []
for ligne in open(a[9], encoding="utf-8").read().splitlines():
    suite, test, genre = ligne.split("\t")
    if not heritees or heritees[-1]["suite"] != suite:
        heritees.append({"suite": suite, "tests": []})
    heritees[-1]["tests"].append({"test": test, "genre": genre})
print(json.dumps({"format": 2, "arbre": a[0], "base": a[1], "debut": a[2], "duree_s": int(a[3]), "gardes": gardes,
                  "produit": {"lancees": liste(a[6]), "coupees": liste(a[7])}, "masquage": masquage, "heritees": heritees, "verdict": a[4]}, ensure_ascii=False, indent=2))
' "$arbre_depart" "$base_commune" "$debut_iso" "$(( $(date +%s) - depart ))" "$verdict" "$gardes_codes" "$liste_lancees" "$liste_coupees_csv" "$masq_json" "$tmp/heritees.tsv" > "$dossier_releves/.$arbre_depart.json.tmp.$$" ) 2>/dev/null \
     && mv "$dossier_releves/.$arbre_depart.json.tmp.$$" "$fichier_releve" 2>/dev/null; then
    if [ "$verdict" = herite ]; then echo "run_all : relevé avant poussée écrit pour l'arbre ${arbre_depart:0:12} (hérité de main : $n_herites suites rouges)"
    else echo "run_all : relevé avant poussée écrit pour l'arbre ${arbre_depart:0:12} ($verdict)"; fi
  else
    rm -f "$dossier_releves/.$arbre_depart.json.tmp.$$" 2>/dev/null
    echo "run_all : relevé avant poussée non écrit (écriture impossible)"
    exit 1
  fi
  [ "$verdict" = vert ] || [ "$verdict" = herite ] || exit 1
  exit 0
}
if [ "$AVANT" -eq 1 ]; then avant_poussee; fi

# Interpréteur de la suite npm de Mothra (mothra-local-accounts, tâche 16.6, R-20261116-04, design L14 « Interpreter of the test suites ») : avant « npm test »,
# le lanceur pose MOTHRA_PYTHON pour cette suite seule, jamais reprise de l'environnement de l'appelant. Sur le Mac : le chemin résolu (liens suivis) de
# l'interpréteur que « uv python find » donne dans la racine ; dans le conteneur de la CI locale (uname -s : Linux) : l'interpréteur de l'image, le chemin
# /usr/local/bin/python3 que ci/Dockerfile fixe. Jamais cherché dans PATH. Contrôles dans l'ordre, chacun rend la suite ROUGE par un « échec nommé : MOTHRA_PYTHON : <raison> »
# (jamais sautée, jamais un autre interpréteur à la place) : valeur trouvée, absolue, présente, fichier exécutable, hors des racines refusées de L14 (racine du
# dépôt, les quatre dossiers workspace, worktrees, brouillons et etapes de <dossier personnel du compte>/PMZilla-Lab lu par getpwuid et jamais par HOME, dossiers
# temporaires /tmp, /private/tmp et TMPDIR ; chemins résolus comparés, une racine absente ne refuse rien, un lien sous une racine qui pointe hors racine est accepté), version 3.10 ou plus.
# Pour les tests de ce script, sur une racine injectée (RUN_ALL_ROOT) seulement : RUN_ALL_FOURNIR_MOTHRA_PYTHON=1 active le contrôle (sans lui, une racine injectée ne
# pose rien : les autres tests du lanceur ne dépendent pas de uv), RUN_ALL_RACINES_REFUSEES (liste séparée par « : », non vide) remplace les racines refusées,
# RUN_ALL_PYTHON_IMAGE remplace le chemin de l'interpréteur de l'image. Si l'interpréteur de l'image est sous 3.10, la suite est rouge : la modification de l'image est celle de l'auteur.
# Remplace : rien (la suite npm de Mothra ne recevait aucun interpréteur ; /usr/bin/python3, 3.9 sur le Mac, est écarté par R-20261116-01).
# Retrait : avec la décision qui retire le réglage MOTHRA_PYTHON du serveur de Mothra (R-20261116-01, tâche 16.4), ou quand la CI cesse de lancer cette suite.
MOTHRA_PYTHON_ERREUR=""
fournir_mothra_python() {   # rend 0 et exporte MOTHRA_PYTHON ; sinon 1 et MOTHRA_PYTHON_ERREUR (une raison, jamais un chemin)
  local brut="" reel racine maison nom_compte
  local racines=() candidates=()
  unset MOTHRA_PYTHON
  MOTHRA_PYTHON_ERREUR=""
  if [ "$(uname -s)" = Linux ]; then
    brut=/usr/local/bin/python3   # ci/Dockerfile, ligne « ln -s … /usr/local/bin/python3 » : l'interpréteur de l'image
    [ -z "${RUN_ALL_ROOT+x}" ] || brut=${RUN_ALL_PYTHON_IMAGE:-$brut}
  else
    brut=$(cd "$RACINE" 2>/dev/null && uv python find 2>/dev/null) || brut=""
  fi
  case "$brut" in
    '') MOTHRA_PYTHON_ERREUR="interpréteur introuvable (aucune valeur trouvée, PATH jamais consulté)"; return 1 ;;
    /*) ;;
    *) MOTHRA_PYTHON_ERREUR="chemin non absolu"; return 1 ;;
  esac
  [ -e "$brut" ] || { MOTHRA_PYTHON_ERREUR="interpréteur introuvable (chemin absent)"; return 1; }
  reel=$(realpath "$brut" 2>/dev/null) || reel=""
  [ -n "$reel" ] || { MOTHRA_PYTHON_ERREUR="interpréteur introuvable (chemin non résolu)"; return 1; }
  if [ ! -f "$reel" ] || [ ! -x "$reel" ]; then MOTHRA_PYTHON_ERREUR="pas un fichier exécutable"; return 1; fi
  # Racines refusées (L14, R-20261116-06) : la liste de test ne vaut que sur une racine injectée.
  if [ -n "${RUN_ALL_ROOT+x}" ] && [ -n "${RUN_ALL_RACINES_REFUSEES:-}" ]; then
    local IFS=:
    candidates=($RUN_ALL_RACINES_REFUSEES)
  else
    nom_compte=$(id -un 2>/dev/null) || nom_compte=""
    maison=""   # le dossier du compte par « ~<compte> » (base des comptes), jamais par HOME ; un nom de compte inhabituel : racines inconnues
    case "$nom_compte" in ''|*[!A-Za-z0-9._-]*) ;; *) maison=$(eval "cd ~$nom_compte 2>/dev/null && pwd -P") || maison="" ;; esac
    if [ -z "$maison" ]; then MOTHRA_PYTHON_ERREUR="dossier personnel du compte illisible, racines refusées inconnues"; return 1; fi
    candidates=("$RACINE" "$maison/PMZilla-Lab/workspace" "$maison/PMZilla-Lab/worktrees" "$maison/PMZilla-Lab/brouillons" "$maison/PMZilla-Lab/etapes"
                /tmp /private/tmp "${TMPDIR:-/tmp}" "${RUN%/*}")
  fi
  for racine in ${candidates[@]+"${candidates[@]}"}; do
    [ -n "$racine" ] && [ -e "$racine" ] || continue   # une racine absente ne refuse rien
    racine=$(realpath "$racine" 2>/dev/null) || continue
    case "$reel/" in "$racine"/*) MOTHRA_PYTHON_ERREUR="chemin résolu sous une racine refusée"; return 1 ;; esac
  done
  if ! "$reel" -I -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    MOTHRA_PYTHON_ERREUR="version sous 3.10 ou interpréteur inutilisable"; return 1
  fi
  export MOTHRA_PYTHON="$reel"
  return 0
}

# Contrôles d'une suite npm (D9) : le Node trouvé est celui de <dossier>/.node-version, puis node_modules correspond au verrou (tools/npm_lock_check.py,
# sans Node ni réseau). Rend 0 si tout concorde ; sinon 1 avec CAUSE_NPM (« node » ou « verrou »), VERSION_ATTENDUE et VERSION_NODE, ou ECART_NPM (la ligne du contrôle).
CAUSE_NPM=""; ECART_NPM=""; VERSION_ATTENDUE=""; VERSION_NODE=""
controle_npm() {   # dossier
  local dossier=$1
  CAUSE_NPM=""; ECART_NPM=""
  VERSION_ATTENDUE=$(tr -d '[:space:]' < "$dossier/.node-version" 2>/dev/null); VERSION_ATTENDUE=${VERSION_ATTENDUE#v}
  VERSION_NODE=$(node --version 2>/dev/null | tr -d '[:space:]'); VERSION_NODE=${VERSION_NODE#v}
  if [ -z "$VERSION_ATTENDUE" ] || [ "$VERSION_NODE" != "$VERSION_ATTENDUE" ]; then CAUSE_NPM=node; return 1; fi
  ECART_NPM=$(python3 -I -B "$LANCEUR_DIR/../tools/npm_lock_check.py" "$dossier" 2>&1) || { CAUSE_NPM=verrou; return 1; }
  return 0
}
# Arrêt immédiat d'un lancement COMPLET (sans nom de suite ni --portable ni --mac ; un --staged devenu complet compte) dont une suite npm a son dossier
# mais un Node ou un node_modules qui ne conviennent pas : avant la première suite, avant tout effacement d'empreinte, code 7, la commande à lancer.
arret_si_lancement_complet_npm() {
  [ "$SESSION_SPLIT" -eq 0 ] || return 0   # session (T2) : Node et node_modules sont ceux du conteneur, pas du Mac
  [ ${#NOMS[@]} -eq 0 ] && [ -z "$MODE" ] || return 0
  local i=0 dossier
  while [ "$i" -lt "${#NPM_NOM[@]}" ]; do
    dossier=${NPM_DOSSIER[$i]}; i=$((i + 1))
    [ -d "$dossier" ] || continue   # un dossier absent reste l'échec nommé « suite npm absente »
    controle_npm "$dossier" && continue
    if [ "$CAUSE_NPM" = node ]; then
      echo "run_all : dépendances npm à mettre en conformité avant un lancement complet (Node ${VERSION_NODE:-introuvable} au lieu de ${VERSION_ATTENDUE:-?}, fixé par $dossier/.node-version)"
      echo "run_all : choisir cette version de Node, puis lancer : cd $RACINE/$dossier && npm ci"
    else
      echo "run_all : dépendances npm à mettre en conformité avant un lancement complet (node_modules absent ou différent du verrou : $dossier)"
      [ -z "$ECART_NPM" ] || echo "  $ECART_NPM"
      echo "run_all : lancer : cd $RACINE/$dossier && npm ci"
    fi
    echo "run_all : aucune suite lancée, aucune empreinte écrite ni effacée"
    exit 7
  done
  return 0
}

# Session Claude Code, T2 (tooling-proof-in-container, D1, D4, D8 ; R-20261104-7 P3, P5, P6). Aucune suite portable ne tourne sur le Mac : un lancement
# nommé envoie ses suites portables à « tools/ci_local.sh run --travail <suites> » (arbre de travail, aucune preuve), un --staged à « run --index <suites> »
# (arbre de l'index, preuve d'index si vert), un --staged qui devient complet à « run --index » sans suite (mode complet : trois phases) puis toute la passe
# Mac. Les suites de tests/suites_mac.txt tournent ici. Conteneur indisponible (codes 3, 5, 6, 7, 8 du script, ou script introuvable : 127) : code 9, rien n'est
# lancé, écrit ni effacé, pas même les suites propres au Mac. Code 1 du script (rouge) : la partie Mac tourne, le code final est 1. Tout autre code
# (2 usage, 4, interruption…) : rien n'est lancé ni écrit, code 1 et une phrase qui donne le code (T2-3 (b)).
# Le script reçoit un environnement privé de toute variable CI_LOCAL_* présente (liste lue à l'exécution par compgen, aucun nom écrit ici : décision de
# l'auteur R-20261105-7) et le dossier de données du COMPTE (jamais celui de l'appelant).
# Remplace : les lancements nommés et ciblés des suites portables sur le Mac, en session. Retrait : permanent, tant que la CI est le runner.
# Options « -u <nom> » de env pour chaque variable CI_LOCAL_* présente, rangées dans RETRAITS_CI (tableau, éventuellement vide). Servent l'appel du
# conteneur et celui de tools/preuve_arbre.py. Remplace : la liste écrite à la main de cinq noms (R-20261105-7). Retrait : permanent, tant que la session
# lance ces deux appels.
options_retrait_ci() {
  local nom
  RETRAITS_CI=()
  while IFS= read -r nom; do
    if [ -n "$nom" ]; then RETRAITS_CI+=(-u "$nom"); fi
  done < <(compgen -e CI_LOCAL_)
}
# Enveloppe figée présente (bash-sandbox-n2, D10 et D12, tâche 9.1) : le lanceur ne lance NI le script de la CI NI l'enveloppe. Il dit l'appel que la session
# fait elle-même, seul dans son appel Bash. Ligne : « run_all : suites portables à lancer d'abord, seules, par l'enveloppe : /bin/bash --noprofile --norc -p
# <dossier personnel>/.pmzilla-lab/outils-figes/ci_local.sh run <mode> --worktree ~/PMZilla-Lab/worktrees/<n> <suites> » : le chemin de l'enveloppe porte le dossier personnel de la
# base des comptes (R-20261111-48) ; l'argument du worktree garde « ~ » (le dossier du compte, logique ou physique, y est remplacé, jamais écrit).
# Remplace : l'appel du script de la CI par le lanceur en session. Retrait : avec la règle D10 (permanent tant que les sessions tournent sous le bac à sable).
ligne_appel_enveloppe() {   # mode [suite ...]
  local mode=$1 racine_w maison_physique chemin suites="" delai=""
  shift
  # reduire-gestes-auteur-session, D2 : le délai par suite de la session suit les suites portables jusqu'au conteneur (option de `run`, juste après `run`).
  if [ -n "${RUN_ALL_SUITE_TIMEOUT+x}" ]; then
    delai=" --delai-suite $DELAI"
    echo "run_all : délai par suite transmis au conteneur : $DELAI s"
  fi
  racine_w=$(git rev-parse --show-toplevel 2>/dev/null) || racine_w=$RACINE
  maison_physique=$(cd "$vrai_home" 2>/dev/null && pwd -P) || maison_physique=$vrai_home
  chemin=$racine_w
  case "$racine_w" in
    "$vrai_home"/*) chemin="~${racine_w#"$vrai_home"}" ;;
    "$maison_physique"/*) chemin="~${racine_w#"$maison_physique"}" ;;
  esac
  [ $# -eq 0 ] || suites=" $*"
  # R-20261111-54 : un seul signal, le fichier géré du bac à sable. Absent : la commande directe de la CI locale (sans --worktree : la session est dans le worktree).
  # Remplace : R-20261110-20 (Q7, deux signaux : la copie figée seule décidait de la forme imprimée). Retrait : avec le bac à sable.
  if [ ! -f "$FICHIER_GERE" ]; then
    echo "run_all : suites portables à lancer d'abord, seules, en commande directe : bash tools/ci_local.sh run$delai $mode$suites"
    return 0
  fi
  # R-20261111-48 : le chemin de l'enveloppe est le dossier personnel de la base des comptes ($vrai_home, getpwuid), jamais `~` ni HOME.
  echo "run_all : suites portables à lancer d'abord, seules, par l'enveloppe : /bin/bash --noprofile --norc -p $vrai_home/.pmzilla-lab/outils-figes/ci_local.sh run$delai $mode --worktree $chemin$suites"
}
# Une ligne verte de la preuve d'index porte-t-elle l'arbre de l'index et couvre-t-elle la demande ? (tools/preuve_arbre.py --index ; le fichier est celui du
# compte, jamais celui de l'appelant, et aucune variable CI_LOCAL_* ne passe). Source unique de cet appel : epilogue_session et session_enveloppe_index.
preuve_index_session() {   # suites séparées par des virgules, ou « complet »
  [ -n "$ARBRE_SESSION" ] && [ -n "$donnees_session" ] || return 1   # dossier du compte introuvable : aucune preuve, jamais le HOME de l'appelant (R-20261105-7)
  options_retrait_ci
  env ${RETRAITS_CI[@]+"${RETRAITS_CI[@]}"} PMZILLA_LAB_DATA="$donnees_session" python3 -I -B "$LANCEUR_DIR/../tools/preuve_arbre.py" \
    --index "$ARBRE_SESSION" --suites "$1" >/dev/null 2>&1
}
# --staged avec l'enveloppe : sans ligne verte pour l'index et les suites portables (ou « complet »), le lanceur dit l'appel « run --index », la phrase
# « aucune empreinte écrite ni effacée », ne lance aucune suite et sort avec le code 10 ; avec elle, il continue (suites du Mac).
session_enveloppe_index() {   # complet
  local complet=$1 demande
  [ "$CIBLE" -eq 1 ] || return 0                                    # un lancement nommé dit son appel à la fin (epilogue_session)
  [ "$complet" -eq 1 ] || [ ${#PORTABLES[@]} -gt 0 ] || return 0    # toutes les suites sont propres au Mac : rien à prouver
  if [ "$complet" -eq 1 ]; then demande=complet; else demande=$(IFS=,; printf '%s' "${PORTABLES[*]}"); fi
  if ! preuve_index_session "$demande"; then
    journal_session lancé enveloppe-index   # journalisé avant d'imprimer : une panne du journal s'écrit avant les lignes de D12, qui restent les dernières
    if [ "$complet" -eq 1 ]; then ligne_appel_enveloppe --index; else ligne_appel_enveloppe --index "${PORTABLES[@]}"; fi
    echo "run_all : aucune empreinte écrite ni effacée"
    exit 10
  fi
  [ "$complet" -eq 0 ] || echo "run_all : exécution complète en session : la preuve de l'enveloppe (mode complet), puis toute la passe Mac (${#LISTE_MAC[@]} suite(s) propres au Mac)"
  return 0
}
session_scinder() {
  local nom entree dans complet=0 mode=--travail code options_delai
  [ ${#NOMS[@]} -gt 0 ] || complet=1
  SESSION_SPLIT=1
  if [ "$complet" -eq 0 ]; then
    for nom in "${NOMS[@]}"; do
      dans=0
      for entree in ${LISTE_MAC[@]+"${LISTE_MAC[@]}"}; do [ "${entree%%:*}" = "$nom" ] && dans=1; done
      if [ "$dans" -eq 1 ]; then NOMS_MAC+=("$nom"); else PORTABLES+=("$nom"); fi
    done
    if [ "$ENVELOPPE" -eq 1 ]; then
      echo "run_all : suites portables à lancer par l'enveloppe : ${#PORTABLES[@]} ; suites propres au Mac lancées ici : ${#NOMS_MAC[@]}"
    else
      echo "run_all : suites portables envoyées au conteneur : ${#PORTABLES[@]} ; suites propres au Mac lancées ici : ${#NOMS_MAC[@]}"
    fi
  elif [ "$ENVELOPPE" -eq 0 ]; then
    echo "run_all : exécution complète en session : le conteneur (mode complet), puis toute la passe Mac (${#LISTE_MAC[@]} suite(s) propres au Mac)"
  fi
  if [ "$ENVELOPPE" -eq 1 ]; then
    session_enveloppe_index "$complet"   # peut sortir avec le code 10 ; ni le script de la CI ni l'enveloppe ne sont lancés d'ici
  elif [ "$complet" -eq 1 ] || [ ${#PORTABLES[@]} -gt 0 ]; then
    [ "$CIBLE" -eq 0 ] || mode=--index
    if [ -f "$LANCEUR_DIR/../tools/ci_local.sh" ]; then
      options_retrait_ci
      options_delai=()
      if [ -n "${RUN_ALL_SUITE_TIMEOUT+x}" ]; then   # D2 de reduire-gestes-auteur-session : option de run, jamais une variable d'environnement
        options_delai=(--delai-suite "$DELAI")
        echo "run_all : délai par suite transmis au conteneur : $DELAI s"
      fi
      env ${RETRAITS_CI[@]+"${RETRAITS_CI[@]}"} PMZILLA_LAB_DATA="$donnees_session" \
        bash "$LANCEUR_DIR/../tools/ci_local.sh" run ${options_delai[@]+"${options_delai[@]}"} "$mode" ${PORTABLES[@]+"${PORTABLES[@]}"}; code=$?
    else
      code=127
    fi
    # Code 8 de tools/ci_local.sh (place libre insuffisante, ci-local-image-prune D6) : sans rapport avec l'ancien code 8 de CE lanceur (retiré) ; chaque
    # script a sa table. Remplace : rien. Retrait : avec le code 8 de tools/ci_local.sh (source de la table ; un écart se voit en « code inattendu (8) »).
    case "$code" in
      3|5|6|7|8|127)
        journal_session refusé conteneur-indisponible
        echo "run_all : conteneur indisponible (code $code) : aucune suite portable lancée ; rien n'est écrit"
        exit 9 ;;
      0|1) ;;
      *)   # T2-3 : usage (2), entrée refusée (4), interruption… le conteneur n'a rien prouvé : rien n'est lancé ici, rien n'est écrit ni effacé
        journal_session refusé conteneur-code-inattendu
        echo "run_all : le script du conteneur a rendu un code inattendu ($code) : aucune suite lancée ; rien n'est écrit"
        exit 1 ;;
    esac
    CONTENEUR_CODE=$code
    journal_session lancé conteneur
  fi
  # Le conteneur a répondu : la partie Mac prend le relais (plus d'empreinte ciblée : test-strategy-old-removal).
  if [ "$complet" -eq 1 ]; then
    NOMS=(); FILTRE_MAC=1
  else
    NOMS=(${NOMS_MAC[@]+"${NOMS_MAC[@]}"})
    [ ${#NOMS[@]} -gt 0 ] || SESSION_RIEN_ICI=1
  fi
}
# Fin d'un lancement de session scindé : plus d'empreinte ciblée écrite (test-strategy-old-removal) ; ne reste que le code de sortie (1 si le conteneur ou la partie Mac
# sont rouges, 10 si l'enveloppe attend les suites portables d'un lancement nommé) et la ligne d'appel de l'enveloppe.
epilogue_session() { # <1 si une suite propre au Mac est rouge>
  local rouge_mac=$1 code=0
  [ "$rouge_mac" -eq 0 ] && [ "$CONTENEUR_CODE" -eq 0 ] || code=1
  # Enveloppe présente (bash-sandbox-n2, D10 et D12) : un lancement nommé a lancé ses suites du Mac ; les portables restent à la session, qui les lance par
  # l'enveloppe, seule dans son appel. La ligne est imprimée aussi quand une suite du Mac est rouge (le code reste 1) ; sinon le code est 10.
  if [ "$ENVELOPPE" -eq 1 ] && [ "$CIBLE" -eq 0 ] && [ ${#PORTABLES[@]} -gt 0 ]; then
    journal_session lancé enveloppe-travail   # journalisé avant d'imprimer : la ligne d'appel (D12) reste la dernière ligne
    ligne_appel_enveloppe --travail "${PORTABLES[@]}"
    [ "$code" -ne 0 ] || code=10
  fi
  exit "$code"
}

EMPREINTE=$(git rev-parse --git-path pmzilla-run-all-ok 2>/dev/null)   # vide hors dépôt Git (faux dépôt des tests)
ECRIRE_CIBLEE=0   # 1 : lancement ciblé dont le genre est « ciblé » ; plus d'empreinte ciblée écrite (test-strategy-old-removal)
# Un --staged dont l'arbre de l'index a déjà sa preuve complète (gates-rebase-and-index-proof, D7, R-20261127-08 (7)) : tools/preuve_arbre.py, avec la demande de la ligne d'index
# complète, dit `complete` ou `conteneur` pour l'arbre de l'index. Le lanceur lit le MOT imprimé, jamais le seul code de sortie (`ciblee` et `plage` sortent aussi en 0). Alors,
# après les refus d'usage, du verrou de session, du gel et, en session, de la racine injectée et d'un dossier de données étranger (chacun garde son code et sa phrase), il dit
# la phrase ci-dessous, ne lance aucune suite, n'écrit ni n'efface aucune empreinte ni ligne de durées, et sort en 0. Tout autre mot, ou un appel en échec : le chemin d'avant.
# Remplace : pour un arbre déjà prouvé en entier (historique réécrit par `reset --soft`, message corrigé), le second passage du conteneur et la passe Mac. Retrait : avec la preuve complète
# de l'index (permanent tant que le conteneur est la preuve).
preuve_complete_de_l_index() {   # arbre de l'index : le mot imprimé par l'outil de preuve ; rien quand l'appel échoue
  local racine_w
  racine_w=$(git rev-parse --show-toplevel 2>/dev/null) || return 0
  if [ -n "${CLAUDECODE+x}" ]; then
    [ -n "$donnees_session" ] || return 0   # dossier du compte introuvable : aucune preuve, jamais le HOME de l'appelant (R-20261105-7)
    options_retrait_ci
    env ${RETRAITS_CI[@]+"${RETRAITS_CI[@]}"} PMZILLA_LAB_DATA="$donnees_session" python3 -I -B "$LANCEUR_DIR/../tools/preuve_arbre.py" \
      "$1" --worktree "$racine_w" --index-complet 2>/dev/null </dev/null
  else
    python3 -I -B "$LANCEUR_DIR/../tools/preuve_arbre.py" "$1" --worktree "$racine_w" --index-complet 2>/dev/null </dev/null
  fi
}
if [ "$CIBLE" -eq 1 ]; then
  arbre_index=$(git write-tree 2>/dev/null) || arbre_index=""
  if [ -n "$arbre_index" ]; then
    mot_index=$(preuve_complete_de_l_index "$arbre_index") || mot_index=""
    case "$mot_index" in
      complete|conteneur)
        [ -z "${CLAUDECODE+x}" ] || garde_racine_et_donnees
        echo "run_all : preuve complète de l'index (arbre ${arbre_index:0:12}, $mot_index) : aucune suite lancée ; rien n'est écrit"
        exit 0 ;;
    esac
  fi
fi
if [ "$CIBLE" -eq 1 ]; then
  selection=$(python3 "$(dirname "$0")/../tools/select_suites.py" --root "$RACINE" 2>&1); code_selection=$?
  printf '%s\n' "$selection"
  if [ "$code_selection" -eq 0 ]; then
    while IFS= read -r nom_suite; do [ -n "$nom_suite" ] && NOMS+=("$nom_suite"); done < <(printf '%s\n' "$selection" | sed -n 's/^select_suites : \([^ ]*\) : .*/\1/p')
    ECRIRE_CIBLEE=1
  elif [ "$code_selection" -ne 3 ]; then
    echo "run_all : le sélecteur a échoué (code $code_selection) : exécution complète"
  fi
  echo
  if [ -n "${CLAUDECODE+x}" ]; then
    # Session (T2) : un --staged qui devient complet (sélecteur en échec, absent, ou exécution complète exigée) a la garde de la racine, du dossier de
    # données et du matin (gardée par T2-1 (a), R-20261104-17), avant tout appel du conteneur ; plus d'empreinte ciblée : session_scinder n'écrit ni n'efface rien
    # (sur le code 9, rien n'est écrit ni effacé).
    [ ${#NOMS[@]} -gt 0 ] || garde_donnees_session
    ARBRE_SESSION=$(git write-tree 2>/dev/null) || ARBRE_SESSION=""
  else
    arret_si_lancement_complet_npm   # un --staged devenu complet : arrêt immédiat (code 7) ; plus d'empreinte ciblée, rien n'est effacé
  fi
fi
# Session Claude Code (T2, D4) : les suites portables vont au conteneur, seules les suites de tests/suites_mac.txt tournent ici. --portable, --mac et
# --branch (refusé plus haut) ne sont pas scindés.
if [ -n "${CLAUDECODE+x}" ] && [ "$AVANT" -eq 0 ] && [ -z "$MODE" ]; then session_scinder; fi
arret_si_lancement_complet_npm   # lancement complet : arrêt immédiat avant d'effacer l'empreinte (code 7)
[ "$SESSION_SPLIT" -eq 0 ] && [ ${#NOMS[@]} -eq 0 ] && [ -z "$MODE" ] && [ -n "$EMPREINTE" ] && rm -f "$EMPREINTE"   # un lancement complet invalide l'empreinte précédente (jamais en session : T2)

if [ "${PMZILLA_ENTREES_JUGE_CHANGEES:-}" = "1" ]; then
  echo "ATTENTION : PMZILLA_ENTREES_JUGE_CHANGEES=1 : le test des entrées du juge (tests/posture_evals/test_entrees_juge.py) est IGNORÉ."
  echo "            Le commit qui change ces entrées doit le dire dans son message (« Entrées du juge modifiées : … ») ; plan 6.2."
  echo
fi

# Fichier des échecs du lancement avant poussée (design D8) : lu ici une fois, puis retiré de l'environnement du lanceur, donc de toute suite et de tout lanceur qu'une suite démarre ;
# seul ce lanceur-ci (celui que avant_poussee ou sa relance a démarré) y écrit, par ligne_tests_en_echec.
ECHECS_FICHIER=${RUN_ALL_ECHECS_FICHIER:-}
unset RUN_ALL_ECHECS_FICHIER

# Variables de la base (test-speed-2, D2) : hors passage de la base jetable (DBTEST_PORT absent ou vide), aucune suite ne reçoit de variable
# PMZILLA_LAB_DB_* (adresse, port, mots de passe, Trousseau) ; l'environnement du lanceur lui-même ne change pas.
RETRAIT=()
if [ -z "${DBTEST_PORT:-}" ]; then
  while IFS= read -r nom_variable; do
    [ -n "$nom_variable" ] && RETRAIT+=(-u "$nom_variable")
  done < <(compgen -e PMZILLA_LAB_DB_)
  if [ ${#RETRAIT[@]} -gt 0 ]; then
    echo "run_all : variables PMZILLA_LAB_DB_* retirées de l'environnement des suites (la base jetable passe par tools/dbtest.sh)"
  fi
fi

# Suites passées en série après toutes les autres (D20), chacune avec son genre et sa raison ; un test vérifie que chaque entrée nomme
# une suite existante du genre dit. Inventaire complet : annexe B de openspec/changes/test-speed-2/design.md.
EN_SERIE=(
  run_all:python   # lanceur imbriqué sur des racines factices : fenêtres d'une seconde pour des suites lancées par uv, processus sleep à tuer
  dbtest:shell     # signaux (kill -INT du processus lancé, relais SIGINT, #242) : en série par prudence, pas par obligation
)
# Mode de chaque entrée de EN_SERIE (run-all-faster-and-guarded, D2) : « nom:genre:mode », une entrée par ligne de EN_SERIE, mode « chevauche » (peut
# partir pendant la fin de la phase en parallèle, sous les quatre conditions de l'en-tête) ou « seule » (part quand plus rien ne tourne).
# Remplace : rien (avant, toute entrée de EN_SERIE était seule). Retrait : permanent tant que le lanceur a une phase en série. Un test vérifie que
# chaque entrée de EN_SERIE a exactement un mode et que chaque mode nomme une entrée de EN_SERIE.
MODE_SERIE=(
  run_all:python:chevauche   # longue (176 s au 2026-10-27) et presque sans processeur : elle peut partir pendant la queue de la phase en parallèle
  dbtest:shell:seule         # tests de signaux (kill -INT du processus lancé) : seule et en dernier, comme avant
)
# Suites qui ne tournent jamais pendant qu'une entrée « chevauche » démarre (D2) : leurs tests reposent sur des fenêtres de temps courtes, des
# attentes bornées ou des mesures de durée. Une entrée « nom:genre  # raison », la raison obligatoire. Retrait d'une entrée : quand sa suite perd ses
# fenêtres de temps (le change qui le fait cite la suite). La liste est permanente tant que le lanceur a une phase en série. Un test vérifie que
# chaque entrée nomme une suite existante du genre dit et porte sa raison. Candidats de #582 non gardés après lecture de leur en-tête et de leurs
# attentes (task 3.3) : finish_checks, finish_codes (aucune attente, seulement des délais de sécurité de 120 s), pre-push (aucune attente).
SANS_CHEVAUCHEMENT=(
  ci_local:shell             # cas d'interruption : kill -INT puis attente d'une seconde avant la sortie du faux processus
  ci_local_base:shell        # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; attentes bornées sur de vrais processus de fond
  ci_local_e2e:shell         # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; attentes de la file
  ci_local_index:shell       # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; places typées tenues par de vrais processus, cle en dernier
  run_worktree:shell         # fenêtres de 10 s sans pid lues sur l'horloge réelle
  post-commit:shell          # sondage borné du fichier d'appels : 30 tours de 0,1 s
)

# Le découpage des suites shell en morceaux parallèles (R-139 : tableau MORCEAUX, morceaux_de, SU_MORC, afficher_morceaux, option --chunks de tools/suite_order.py) est retiré
# avec la seule suite qui l'utilisait, finish_branch (B9, finish-single-b7-b9, décisions de l'auteur R-20261105-32 Q2 (b) et R-20261105-33 Q2 bis (a)). Chaque suite
# reçoit toujours `-u FINISH_MORCEAU` (le retrait de la variable de l'appelant reste). Remplace : ce découpage ; retrait : permanent.

voulue() {   # sans nom donné, tout est voulu
  [ "$SESSION_RIEN_ICI" -eq 0 ] || return 1   # session (T2) : toutes les suites nommées sont parties au conteneur, rien ne tourne ici
  local nom   # local : la boucle ne doit pas changer le nom de la suite de l'appelant (voulue_test le relit)
  [ ${#NOMS[@]} -eq 0 ] && return 0
  for nom in "${NOMS[@]}"; do [ "$nom" = "$1" ] && return 0; done
  return 1
}

# Nom au niveau du test (test-runner-rerun-failed-only, D2) : « <suite>--<c1>--<c2>-- … », les composants étant des identifiants ASCII ; la suite Python <suite> ne lance alors que le test
# <c1>.<c2>. … (tous les noms d'une suite dans un seul processus). Avec le nom de la suite lui-même, elle tourne entière, une fois. Tout autre nom contenant « -- » reste un nom inconnu.
# Remplace : rien. Retrait : avec le rejeu de la passe (tools/portables_mac.sh).
IDENT_ASCII='^[A-Za-z_][A-Za-z0-9_]*(--[A-Za-z_][A-Za-z0-9_]*)*$'
voulue_test() {   # nom de suite : un nom donné est-il un nom au niveau du test de cette suite ?
  local n LC_ALL=C
  for n in ${NOMS[@]+"${NOMS[@]}"}; do
    case "$n" in "$1"--*) [[ "${n#"$1"--}" =~ $IDENT_ASCII ]] && return 0 ;; esac
  done
  return 1
}
ids_de_suite() {   # nom de suite : les identifiants pointés des tests demandés, un par ligne ; rien quand la suite est demandée entière
  local n LC_ALL=C
  voulue "$1" && return 0
  for n in ${NOMS[@]+"${NOMS[@]}"}; do
    case "$n" in "$1"--*) [[ "${n#"$1"--}" =~ $IDENT_ASCII ]] && { n=${n#"$1"--}; printf '%s\n' "${n//--/.}"; } ;; esac
  done
  return 0
}

SAUTEES_MAC=()
retenue() {   # nom genre : la suite est-elle lancée selon --portable / --mac ? (sans option, toujours) ; note les suites sautées
  local entree dans=1
  [ -z "$MODE" ] && [ "$FILTRE_MAC" -eq 0 ] && return 0
  for entree in ${LISTE_MAC[@]+"${LISTE_MAC[@]}"}; do [ "$entree" = "$1:$2" ] && dans=0; done
  if [ "$FILTRE_MAC" -eq 1 ]; then return $dans; fi   # T2 : toute la passe Mac d'un --staged complet de session, sans l'empreinte Mac
  if [ "$MODE" = mac ]; then return $dans; fi
  [ "$dans" -eq 0 ] && { SAUTEES_MAC+=("$1:$2"); return 1; }
  return 0
}

en_serie() {   # nom genre : la suite est-elle dans EN_SERIE ?
  local entree
  for entree in "${EN_SERIE[@]}"; do
    entree=${entree%%#*}; entree=${entree%"${entree##*[! ]}"}
    [ "$entree" = "$1:$2" ] && return 0
  done
  return 1
}

mode_serie() {   # nom genre : le mode (chevauche ou seule) de la suite dans MODE_SERIE ; « seule » sans entrée (jamais de chevauchement par défaut)
  local entree
  for entree in "${MODE_SERIE[@]}"; do
    entree=${entree%%#*}; entree=${entree%"${entree##*[! ]}"}
    case "$entree" in "$1:$2:"*) echo "${entree##*:}"; return ;; esac
  done
  echo seule
}

sans_chevauchement() {   # nom genre : la suite est-elle dans SANS_CHEVAUCHEMENT ?
  local entree
  for entree in "${SANS_CHEVAUCHEMENT[@]}"; do
    entree=${entree%%#*}; entree=${entree%"${entree##*[! ]}"}
    [ "$entree" = "$1:$2" ] && return 0
  done
  return 1
}

# Les suites dans l'ordre déclaré : dossiers Python, puis liste shell. Une suite est la paire (nom, genre).
SU_NOM=(); SU_GENRE=(); SU_CHEMIN=(); SU_INTERP=(); SU_ABSENT=(); SU_SERIE=()
for dossier in tests/*/; do
  nom=$(basename "$dossier")
  ls "$dossier"test_*.py >/dev/null 2>&1 || continue
  voulue "$nom" || voulue_test "$nom" || continue
  retenue "$nom" python || continue
  SU_NOM+=("$nom"); SU_GENRE+=(python); SU_CHEMIN+=("$dossier"); SU_INTERP+=(""); SU_ABSENT+=(0)
  if en_serie "$nom" python; then SU_SERIE+=(1); else SU_SERIE+=(0); fi
done
indice_shell=0
while [ "$indice_shell" -lt "${#SHELL_CHEMIN[@]}" ]; do   # tests/suites_shell.txt, dans l'ordre du fichier
  chemin=${SHELL_CHEMIN[$indice_shell]}; nom=${SHELL_NOM[$indice_shell]}; interprete=${SHELL_INTERP[$indice_shell]}
  indice_shell=$((indice_shell + 1))
  voulue "$nom" || continue
  retenue "$nom" shell || continue
  SU_NOM+=("$nom"); SU_GENRE+=(shell); SU_CHEMIN+=("$chemin"); SU_INTERP+=("$interprete")
  if [ -f "$chemin" ]; then SU_ABSENT+=(0); else SU_ABSENT+=(1); fi
  if en_serie "$nom" shell; then SU_SERIE+=(1); else SU_SERIE+=(0); fi
done
indice_npm=0   # SUITES_NPM, dans l'ordre de la ligne, après les suites shell
while [ "$indice_npm" -lt "${#NPM_NOM[@]}" ]; do
  nom=${NPM_NOM[$indice_npm]}; dossier=${NPM_DOSSIER[$indice_npm]}
  indice_npm=$((indice_npm + 1))
  voulue "$nom" || continue
  retenue "$nom" npm || continue
  SU_NOM+=("$nom"); SU_GENRE+=(npm); SU_CHEMIN+=("$dossier"); SU_INTERP+=("")
  if [ -d "$dossier" ]; then SU_ABSENT+=(0); else SU_ABSENT+=(1); fi
  if en_serie "$nom" npm; then SU_SERIE+=(1); else SU_SERIE+=(0); fi
done
NB=${#SU_NOM[@]}
if [ "$MODE" = portable ]; then
  liste_sautees="${SAUTEES_MAC[*]+${SAUTEES_MAC[*]}}"
  echo "run_all : suites propres au Mac non lancées : ${#SAUTEES_MAC[@]} (${liste_sautees:-aucune})"
fi

# Dossier de données du lab (tools/lab_paths.sh), lu une fois et seulement quand un fichier en dépend (durées, journal des runners complets).
DONNEES_LAB=""; DONNEES_LAB_LUES=0
lire_donnees_lab() {
  [ "$DONNEES_LAB_LUES" -eq 0 ] || return 0
  DONNEES_LAB_LUES=1
  DONNEES_LAB=$( ( . "$LANCEUR_DIR/../tools/lab_paths.sh" 2>/dev/null && lab_paths_init 2>/dev/null && printf '%s' "$LAB_DATA_FOLDER" ) ) || DONNEES_LAB=""
  return 0
}
# Fichier des durées : RUN_ALL_DURATIONS, sinon (hors racine injectée) mesures/run_all-durees.tsv du dossier de données du lab. Lu avant l'ordre
# de départ (D1), qui s'en sert.
DUREES_FICHIER=""; DUREES_PANNE=""
if [ -n "${RUN_ALL_DURATIONS:-}" ]; then
  DUREES_FICHIER=$RUN_ALL_DURATIONS
elif [ -z "${RUN_ALL_ROOT+x}" ]; then
  lire_donnees_lab
  if [ -n "$DONNEES_LAB" ]; then DUREES_FICHIER="$DONNEES_LAB/mesures/run_all-durees.tsv"; else DUREES_PANNE="dossier de données introuvable"; fi
fi

# Mode de chevauchement de chaque suite (D2) : SU_CHEV vaut 1 pour une entrée en série de mode « chevauche », SU_SANS 1 pour une suite de la liste
# SANS_CHEVAUCHEMENT. RUN_ALL_OVERLAP=0 coupe le chevauchement ; toute autre valeur, ou aucune, le laisse.
SU_CHEV=(); SU_SANS=()
i=0; while [ "$i" -lt "$NB" ]; do
  if [ "${SU_SERIE[$i]}" = 1 ] && [ "$(mode_serie "${SU_NOM[$i]}" "${SU_GENRE[$i]}")" = chevauche ]; then SU_CHEV+=(1); else SU_CHEV+=(0); fi
  if sans_chevauchement "${SU_NOM[$i]}" "${SU_GENRE[$i]}"; then SU_SANS+=(1); else SU_SANS+=(0); fi
  i=$((i + 1))
done
CHEVAUCHEMENT=1
[ "${RUN_ALL_OVERLAP-}" != 0 ] || CHEVAUCHEMENT=0
MAX_CHEVAUCHEMENT=$(( TACHES / 2 )); [ "$MAX_CHEVAUCHEMENT" -ge 1 ] || MAX_CHEVAUCHEMENT=1   # au plus la moitié des tâches, au moins une

# Journal des runners complets (D4) : RUN_ALL_RUNS_JOURNAL, sinon journal/run-all-complets.tsv du dossier de données du compte en session, du lab
# hors session ; sur une racine injectée, rien sans la variable. Les entrées de présence sont dans le dossier voisin run-all-presence/.
JOURNAL_COMPLETS=""
if [ -n "${RUN_ALL_RUNS_JOURNAL:-}" ]; then
  JOURNAL_COMPLETS=$RUN_ALL_RUNS_JOURNAL
elif [ -z "${RUN_ALL_ROOT+x}" ]; then
  if [ -n "${CLAUDECODE+x}" ]; then
    [ -z "${donnees_session:-}" ] || JOURNAL_COMPLETS="$donnees_session/journal/run-all-complets.tsv"
  else
    lire_donnees_lab
    [ -z "$DONNEES_LAB" ] || JOURNAL_COMPLETS="$DONNEES_LAB/journal/run-all-complets.tsv"
  fi
fi
# Sortie des suites rouges (R-20261101-01) : RUN_ALL_RED_DIR, sinon suites-rouges/ du dossier de données du compte en session, du lab hors session ;
# sur une racine injectée, rien sans la variable.
ROUGES_DIR=""
# Préfixe d'affichage du fichier gardé (le chemin absolu contient le nom du compte, jamais imprimé) : « ~/.pmzilla-lab/suites-rouges/ » en session
# (dossier du compte), vide sinon (hors session, racine injectée, RUN_ALL_RED_DIR) : le nom du fichier seul.
ROUGES_AFFICHE=""
if [ -n "${RUN_ALL_RED_DIR:-}" ]; then
  ROUGES_DIR=$RUN_ALL_RED_DIR
elif [ -z "${RUN_ALL_ROOT+x}" ]; then
  if [ -n "${CLAUDECODE+x}" ]; then
    if [ -n "${donnees_session:-}" ]; then ROUGES_DIR="$donnees_session/suites-rouges"; ROUGES_AFFICHE="~/.pmzilla-lab/suites-rouges/"; fi
  else
    lire_donnees_lab
    if [ -n "$DONNEES_LAB" ]; then
      ROUGES_DIR="$DONNEES_LAB/suites-rouges"   # hors session : le nom du fichier seul est affiché (un seul appel au dossier du compte dans ce lanceur)
    fi
  fi
fi
PRESENCE_DIR=""
[ -z "$JOURNAL_COMPLETS" ] || PRESENCE_DIR="$(dirname "$JOURNAL_COMPLETS")/run-all-presence"

# Ordre de départ : avec une seule tâche, l'ordre déclaré ; avec plusieurs, les suites en parallèle (sans mesure d'abord, puis la plus longue
# estimée d'abord, D1), puis les suites en série dans l'ordre déclaré.
DEPART=()
if [ "$TACHES" -le 1 ]; then
  i=0; while [ "$i" -lt "$NB" ]; do DEPART+=("$i"); i=$((i + 1)); done
else
  LIGNE_ORDRE=""; ordre_calcule=0
  if [ -n "$DUREES_FICHIER" ] || [ -n "$DUREES_PANNE" ]; then
    LIGNE_ORDRE="run_all : ordre de départ déclaré (durées indisponibles)"   # sans durées utilisables (fichier absent, illisible, vide, outil muet)
    if [ -z "$DUREES_PANNE" ] && [ -f "$LANCEUR_DIR/../tools/suite_order.py" ]; then
      estimations_suites=$(python3 -I -B "$LANCEUR_DIR/../tools/suite_order.py" --durations "$DUREES_FICHIER" 2>/dev/null); code_estimations=$?
      if [ "$code_estimations" -eq 0 ]; then
        ordre_brut=$( { printf '%s\n' "$estimations_suites" | awk '{ print "E\t" $0 }'
                        i=0; while [ "$i" -lt "$NB" ]; do
                          [ "${SU_SERIE[$i]}" = 0 ] && printf 'S\t%s\t%s:%s\n' "$i" "${SU_NOM[$i]}" "${SU_GENRE[$i]}"
                          i=$((i + 1))
                        done; } \
          | awk -F'\t' '$1 == "E" { est[$2] = $3; next }
                        $1 == "S" { if ($3 in est) printf "1\t%d\t%d\t%s\n", 100000000 - int(est[$3] * 10 + 0.5), $2, $3; else printf "0\t0\t%d\t%s\n", $2, $3 }' \
          | sort -t $'\t' -k1,1n -k2,2n -k3,3n )
        while IFS= read -r i; do [ -n "$i" ] && DEPART+=("$i"); done <<< "$(printf '%s\n' "$ordre_brut" | cut -f3)"
        compte_mesures=$(printf '%s\n' "$ordre_brut" | awk -F'\t' 'NF == 4 && !vu[$4]++ { if ($1 == 1) k++; else u++ } END { printf "%d %d", k, u }')
        set -- $compte_mesures
        LIGNE_ORDRE="run_all : ordre de départ selon les durées mesurées ($1 suites mesurées, $2 sans mesure)"
        ordre_calcule=1
      fi
    fi
  fi
  if [ "$ordre_calcule" -eq 0 ]; then
    i=0; while [ "$i" -lt "$NB" ]; do
      [ "${SU_SERIE[$i]}" = 0 ] && DEPART+=("$i")
      i=$((i + 1))
    done
  fi
  liste_serie=""
  i=0; while [ "$i" -lt "$NB" ]; do
    if [ "${SU_SERIE[$i]}" = 1 ]; then DEPART+=("$i"); liste_serie="${liste_serie:+$liste_serie, }${SU_NOM[$i]}"; fi
    i=$((i + 1))
  done
  echo "run_all : $TACHES suites à la fois, puis en série : ${liste_serie:-aucune}"
  if [ "$CHEVAUCHEMENT" -eq 1 ]; then
    liste_chevauche=""; liste_sans=""
    i=0; while [ "$i" -lt "$NB" ]; do
      case ", $liste_chevauche, " in *", ${SU_NOM[$i]}, "*) ;; *) [ "${SU_CHEV[$i]}" = 1 ] && liste_chevauche="${liste_chevauche:+$liste_chevauche, }${SU_NOM[$i]}" ;; esac
      case ", $liste_sans, " in *", ${SU_NOM[$i]}, "*) ;; *) [ "${SU_SANS[$i]}" = 1 ] && liste_sans="${liste_sans:+$liste_sans, }${SU_NOM[$i]}" ;; esac
      i=$((i + 1))
    done
    echo "run_all : chevauchement de la phase en série : ${liste_chevauche:-aucune} ; jamais avec : ${liste_sans:-aucune}"
  else
    echo "run_all : chevauchement coupé (RUN_ALL_OVERLAP=0)"
  fi
  [ -z "$LIGNE_ORDRE" ] || echo "$LIGNE_ORDRE"
fi

RUN=$(mktemp -d "${TMPDIR:-/tmp}/pmzilla-suites.XXXXXX") || { echo "run_all : dossier temporaire impossible"; exit 2; }
RUNNING=(); WRAP=()

# Présence et journal des runners complets (run-all-faster-and-guarded, D4). Aucune de ces fonctions ne change le code, les lignes de suite ni les
# empreintes : une panne est dite en une ligne (PANNE_JOURNAL), jamais plus.
GENRE=""; DEBUT_TOTAL=""; DATE_DEBUT=""; PRESENCE=""; PANNE_JOURNAL=""
AUTRES_MAX=0; AUTRES_GENRES=""; CONCURRENT=0; CHARGE_MAX=""
presence_creer() {   # genre : l'entrée journal/run-all-presence/<pid>, retirée à la sortie et sur interruption
  [ -n "$PRESENCE_DIR" ] || return 0
  # Tâche 9.4 : en session, le dossier du compte peut être refusé en écriture (bac à sable) ; une ligne, jamais un changement de code. Hors session, comme avant.
  ( umask 077; mkdir -p "$PRESENCE_DIR" ) 2>/dev/null || { [ -z "${CLAUDECODE+x}" ] || dire_panne_session; return 0; }
  if printf '%s\n' "$1" > "$PRESENCE_DIR/$$" 2>/dev/null; then PRESENCE="$PRESENCE_DIR/$$"; else [ -z "${CLAUDECODE+x}" ] || dire_panne_session; fi
  return 0
}
presence_retirer() {
  [ -z "$PRESENCE" ] || rm -f "$PRESENCE" 2>/dev/null
  return 0
}
descend_de_ce_lanceur() {   # pid : 0 si ce processus descend de ce lanceur (chaîne des parents lue par ps), 1 sinon ou si la chaîne est illisible
  local p=$1 pp profondeur=0
  while [ "$profondeur" -lt 32 ]; do
    pp=$(ps -o ppid= -p "$p" 2>/dev/null) || return 1
    pp=${pp//[[:space:]]/}
    case "$pp" in ''|*[!0-9]*) return 1 ;; esac
    [ "$pp" = "$$" ] && return 0
    [ "$pp" -le 1 ] && return 1
    p=$pp
    profondeur=$((profondeur + 1))
  done
  return 1
}
observer_concurrence() {   # à chaque départ de suite et à la fin d'un lancement complet : les autres lancements vivants (hors ce lanceur et ses descendants), la charge
  [ "$GENRE" = complet ] && [ -n "$JOURNAL_COMPLETS" ] || return 0
  local fichier pid genre nombre=0 genres="" reste g charge
  if [ -d "$PRESENCE_DIR" ]; then
    for fichier in "$PRESENCE_DIR"/*; do
      [ -f "$fichier" ] || continue
      pid=${fichier##*/}
      case "$pid" in ''|*[!0-9]*) continue ;; esac
      [ "$pid" = "$$" ] && continue
      if ! processus_vivant "$pid"; then rm -f "$fichier" 2>/dev/null; continue; fi   # entrée d'un processus mort : ignorée et retirée
      descend_de_ce_lanceur "$pid" && continue
      genre=$(cat "$fichier" 2>/dev/null)
      nombre=$((nombre + 1))
      case ",$genres," in *",$genre,"*) ;; *) genres="${genres:+$genres,}$genre" ;; esac
    done
  fi
  if [ "$nombre" -gt 0 ]; then
    CONCURRENT=1
    [ "$nombre" -le "$AUTRES_MAX" ] || AUTRES_MAX=$nombre
    reste=$genres
    while [ -n "$reste" ]; do
      g=${reste%%,*}
      case "$reste" in *,*) reste=${reste#*,} ;; *) reste="" ;; esac
      case ",$AUTRES_GENRES," in *",$g,"*) ;; *) AUTRES_GENRES="${AUTRES_GENRES:+$AUTRES_GENRES,}$g" ;; esac
    done
  fi
  charge=$(sysctl -n vm.loadavg 2>/dev/null) || charge=""
  if [ -n "$charge" ]; then set -- $charge; charge=${2:-}; else charge=$(cut -d' ' -f1 /proc/loadavg 2>/dev/null) || charge=""; fi
  case "$charge" in ''|*[!0-9.]*) charge="" ;; esac
  if [ -n "$charge" ]; then
    CHARGE_MAX=$(LC_ALL=C awk -v a="$CHARGE_MAX" -v b="$charge" 'BEGIN { if (a == "" || b + 0 > a + 0) print b; else print a }')
  fi
  return 0
}
ecrire_journal() {   # verdict secondes : une ligne au journal des runners complets (purge des lignes de plus d'un an) ; panne : PANNE_JOURNAL
  [ "$GENRE" = complet ] && [ -n "$JOURNAL_COMPLETS" ] || return 0
  local limite tmp contexte concurrence charge=""
  observer_concurrence
  if [ -n "${CLAUDECODE+x}" ]; then contexte=session; elif [ -n "${FINISH_LOCK_TOKEN:-}" ]; then contexte=fin; else contexte=auteur; fi
  concurrence=seul; [ "$CONCURRENT" -eq 0 ] || concurrence=concurrent
  [ -z "$CHARGE_MAX" ] || charge=$(LC_ALL=C awk -v c="$CHARGE_MAX" 'BEGIN { printf "%.1f", c }')
  if ! ( umask 077; mkdir -p "$(dirname "$JOURNAL_COMPLETS")" ) 2>/dev/null; then PANNE_JOURNAL="écriture impossible"; return 0; fi
  limite=$(date -v-365d +%Y-%m-%d 2>/dev/null || date -d '365 days ago' +%Y-%m-%d 2>/dev/null) || limite=""
  # Purge : seulement si la première ligne de données a plus d'un an (les lignes sont dans l'ordre du temps) ; sinon le fichier n'est pas réécrit.
  premiere=""
  [ -f "$JOURNAL_COMPLETS" ] && premiere=$(awk -F'\t' 'NR == 2 { print substr($1, 1, 10); exit }' "$JOURNAL_COMPLETS" 2>/dev/null)
  if [ -n "$premiere" ] && [ -n "$limite" ] && [[ "$premiere" < "$limite" ]]; then
    tmp="$JOURNAL_COMPLETS.$$"
    awk -F'\t' -v limite="$limite" 'NR == 1 || substr($1, 1, 10) >= limite' "$JOURNAL_COMPLETS" > "$tmp" 2>/dev/null \
      && mv -f "$tmp" "$JOURNAL_COMPLETS" 2>/dev/null || rm -f "$tmp" 2>/dev/null
  fi
  if [ ! -s "$JOURNAL_COMPLETS" ]; then
    printf 'debut\tfin\tsecondes\tverdict\tcontexte\tposte\ttaches\tsuites\tconcurrence\tautres_max\tautres_genres\tcharge_max\n' >> "$JOURNAL_COMPLETS" 2>/dev/null \
      || { PANNE_JOURNAL="écriture impossible"; return 0; }
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$DATE_DEBUT" "$(date +%Y-%m-%dT%H:%M:%S)" "$2" "$1" "$contexte" "$POSTE" "$TACHES" \
    "${suites:-0}" "$concurrence" "$AUTRES_MAX" "$AUTRES_GENRES" "$charge" >> "$JOURNAL_COMPLETS" 2>/dev/null || PANNE_JOURNAL="écriture impossible"
  return 0
}

# Arrête les suites en cours : TERM puis KILL sur le groupe de chacune et sur son chien de garde.
arreter_suites() {
  local k=0 i pid garde
  while [ "$k" -lt "${#RUNNING[@]}" ]; do
    i=${RUNNING[$k]}
    pid=$(cat "$RUN/pid.$i" 2>/dev/null); garde=$(cat "$RUN/garde.$i" 2>/dev/null)
    [ -n "$garde" ] && kill -TERM -- "-$garde" >/dev/null 2>&1
    kill -TERM "${WRAP[$i]}" >/dev/null 2>&1
    [ -n "$pid" ] && kill -TERM -- "-$pid" >/dev/null 2>&1
    k=$((k + 1))
  done
  sleep 1
  k=0
  while [ "$k" -lt "${#RUNNING[@]}" ]; do
    i=${RUNNING[$k]}
    pid=$(cat "$RUN/pid.$i" 2>/dev/null); garde=$(cat "$RUN/garde.$i" 2>/dev/null)
    [ -n "$garde" ] && kill -KILL -- "-$garde" >/dev/null 2>&1
    kill -KILL "${WRAP[$i]}" >/dev/null 2>&1
    [ -n "$pid" ] && kill -KILL -- "-$pid" >/dev/null 2>&1
    k=$((k + 1))
  done
}
interrompre() {   # signal : arrêt des suites, nettoyage, sortie par le signal reçu (comme un lanceur interrompu d'avant)
  trap '' INT TERM
  arreter_suites
  # Un lancement complet interrompu écrit sa ligne de journal (verdict « interrompu ») ; une panne du journal n'y change rien.
  if [ "$GENRE" = complet ] && [ -n "$DEBUT_TOTAL" ]; then ecrire_journal interrompu "$(duree_point $(( $(horloge) - DEBUT_TOTAL )))"; fi
  rm -rf "$RUN"
  presence_retirer
  trap - EXIT; trap - "$1"
  kill -s "$1" $$
}
trap 'rm -rf "$RUN"; presence_retirer' EXIT
trap 'interrompre INT' INT
trap 'interrompre TERM' TERM

total=0; ignores=0; suites=0; echecs=0; echouees=(); sautes_python=0; sautes_shell=0; sautes_npm=0; npm_lancees=0
ligne() { printf "%-22s %5s tests · %s\n" "$1" "$2" "$3"; }

# Sortie des suites rouges gardée (R-20261101-01, Q136 (a)) : le texte de chaque suite rouge est accumulé ici, puis écrit une fois en fin de passage
# rouge (ecrire_rouges). Aucune valeur sensible n'est ajoutée : la sortie que la suite a produite, sous son nom, son verdict, la date et le mode.
ROUGES_TEXTE=""
garder_rouge() {   # étiquette verdict sortie
  [ -n "$ROUGES_DIR" ] || return 0
  ROUGES_TEXTE="$ROUGES_TEXTE=== $1 : $2"$'\n'"$3"$'\n\n'
  return 0
}

# Mesures (change test-speed, D1 à D4). Horloge en millisecondes par perl (Time::HiRes), à défaut les secondes entières du shell.
horloge() {
  local t
  t=$(perl -MTime::HiRes=time -e 'printf "%d\n", time() * 1000' 2>/dev/null) || t=""
  case "$t" in ''|*[!0-9]*) t=$(( $(date +%s) * 1000 )) ;; esac
  printf '%s' "$t"
}
duree() { printf '%d,%d' $(( $1 / 1000 )) $(( ($1 % 1000) / 100 )); }          # 12,3 (virgule décimale, pour l'affichage)
duree_point() { printf '%d.%d' $(( $1 / 1000 )) $(( ($1 % 1000) / 100 )); }    # 12.3 (point décimal, pour le fichier)
DEBUT_TOTAL=$(horloge)
DATE_DEBUT=$(date +%Y-%m-%dT%H:%M:%S)
IDENTIFIANT="$DATE_DEBUT-$$"
if [ "$SESSION_SPLIT" -eq 1 ]; then GENRE="filtré"; [ "$CIBLE" -eq 0 ] || GENRE="ciblé"   # session (T2) : jamais « complet » (ni journal des runners complets)
elif [ "$CIBLE" -eq 1 ] && [ "$ECRIRE_CIBLEE" -eq 1 ]; then GENRE="ciblé"; elif [ ${#NOMS[@]} -eq 0 ] && [ -z "$MODE" ]; then GENRE="complet"; else GENRE="filtré"; fi
POSTE="espace"
if [ "$(cd "$(git rev-parse --git-dir 2>/dev/null)" 2>/dev/null && pwd -P)" != "$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P)" ]; then POSTE="worktree"; fi
presence_creer "$GENRE"   # ce lancement est présent pour les lancements complets en cours (D4), jusqu'à sa sortie
LENTES=""; RANG=0
noter_suite() { # nom étiquette type verdict temps-unittest : liste des plus lentes et ligne du fichier des durées
  RANG=$((RANG + 1))
  LENTES="$LENTES$MS"$'\t'"$RANG"$'\t'"$2"$'\n'
  [ -n "$DUREES_FICHIER" ] && [ -z "$DUREES_PANNE" ] || return 0
  if [ ! -s "$DUREES_FICHIER" ]; then
    ( umask 077; mkdir -p "$(dirname "$DUREES_FICHIER")" ) 2>/dev/null \
      && printf 'lancement\tidentifiant\tgenre\tposte\tsuite\ttype\tsecondes\tsecondes_unittest\tverdict\traison\n' >> "$DUREES_FICHIER" 2>/dev/null \
      || { DUREES_PANNE="écriture impossible"; return 0; }
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t\n' "$DATE_DEBUT" "$IDENTIFIANT" "$GENRE" "$POSTE" "$1" "$3" "$(duree_point "$MS")" "$5" "$4" \
    >> "$DUREES_FICHIER" 2>/dev/null || DUREES_PANNE="écriture impossible"
}

# Corps d'une suite npm (D9), exécuté dans le groupe de processus de la suite : les contrôles dans l'ordre, puis « npm test » dans le dossier de la
# suite, puis le rapporteur. Un échec nommé est une ligne « échec nommé : <message> » et le code 1 ; rien n'est installé ni téléchargé.
corps_suite_npm() {   # dossier nom
  local dossier=$1 nom=$2 sortie_npm code bilan lignes_sauts nb_sauts attendus reussis rates
  if ! controle_npm "$dossier"; then
    if [ "$CAUSE_NPM" = node ]; then
      echo "échec nommé : Node de Mothra différent de la version fixée"
    else
      echo "échec nommé : dépendances npm absentes ou différentes du verrou : $nom (lancer npm ci dans $dossier/)"
      [ -z "$ECART_NPM" ] || echo "  $ECART_NPM"
    fi
    return 1
  fi
  unset MOTHRA_PYTHON   # jamais la valeur de l'appelant
  if [ -z "${RUN_ALL_ROOT+x}" ] || [ -n "${RUN_ALL_FOURNIR_MOTHRA_PYTHON:-}" ]; then
    if ! fournir_mothra_python; then
      echo "échec nommé : MOTHRA_PYTHON : $MOTHRA_PYTHON_ERREUR"
      return 1
    fi
  fi
  sortie_npm="$TMPDIR/npm-sortie"
  # La sortie de npm test passe par tee : imprimée en direct (un délai dépassé la montre), puis analysée.
  ( cd "$dossier" && npm test ) 2>&1 | tee "$sortie_npm"
  code=${PIPESTATUS[0]}
  # Bilan de node --test : seulement les lignes de RÉSUMÉ du rapporteur, en tête de ligne, formats spec (« ℹ tests 5 », « ℹ pass 3 ») et TAP
  # (« # tests 5 », « # pass 3 ») : un bloc qui commence par « tests », puis les compteurs qui le suivent sans rien entre eux, sommé sur la racine et
  # sur chaque paquet. Une ligne « # pass 9 » imprimée par un test, hors d'un tel bloc, n'est pas comptée.
  bilan=$(LC_ALL=C awk '$0 !~ /^[ \t]/ && ($1 == "ℹ" || $1 == "#") && NF == 3 && $3 ~ /^[0-9]+$/ {
        if ($2 == "tests") { bloc = 1; vu = 1; n["tests"] += $3; next }
        if (bloc && ($2 == "suites" || $2 == "pass" || $2 == "fail" || $2 == "cancelled" || $2 == "skipped" || $2 == "todo")) { n[$2] += $3; next }
      }
      { bloc = 0 }
      END { printf "%d %d %d %d\n", vu + 0, n["tests"] + 0, n["fail"] + n["cancelled"], n["skipped"] + 0 }' "$sortie_npm")
  set -- $bilan
  if [ "$1" -eq 0 ]; then
    [ "$code" -ne 0 ] || { echo "échec nommé : sortie de npm test sans bilan lisible"; return 1; }
    return "$code"
  fi
  if [ "$2" -eq 0 ]; then
    echo "échec nommé : npm test n'a lancé aucun test"
    return 1
  fi
  reussis=$(( $2 - $3 )); rates=$3; attendus=$4
  # Une ligne « saut : <nom> » par test sauté : les lignes marquées « # SKIP » de la sortie, complétées par le bilan s'il en compte davantage.
  lignes_sauts=$(LC_ALL=C awk '/^[[:space:]]*(ℹ|#)/ { next }
    /# SKIP/ { l = $0; sub(/[[:space:]]*# SKIP.*$/, "", l); sub(/^[[:space:]]*/, "", l); sub(/^(not )?ok [0-9]+ - /, "", l)
               if (match(l, /^[^ ]+ /) && substr(l, 1, RLENGTH - 1) !~ /[A-Za-z0-9]/) l = substr(l, RLENGTH + 1)
               sub(/ \([0-9.]+m?s\)$/, "", l); print "saut : " l }' "$sortie_npm")
  nb_sauts=0
  if [ -n "$lignes_sauts" ]; then printf '%s\n' "$lignes_sauts"; nb_sauts=$(printf '%s\n' "$lignes_sauts" | grep -c '^saut :'); fi
  while [ "$nb_sauts" -lt "$attendus" ]; do echo "saut : (test sauté, nom non relevé)"; nb_sauts=$((nb_sauts + 1)); done
  echo "$reussis réussis, $rates échec(s)"
  return "$code"
}

# Lance la suite d'indice $1 en arrière-plan : un processus relais qui met la suite dans son propre groupe de processus (set -m ; pas de
# commande timeout sur le bash 3.2 de macOS) avec un chien de garde : TERM sur le groupe à l'échéance, puis KILL après 2 s. Le relais
# écrit fin.<i> (code, délai dépassé, horloge de début, horloge de fin) quand plus aucun processus de la suite ne reste.
demarrer_suite() {
  local i=$1
  mkdir "$RUN/tmp.$i"
  (
    local debut fin pid garde code delai_depasse=0 drapeau="$RUN/delai.$i"
    debut=$(horloge)
    set -m
    if [ "${SU_GENRE[$i]}" = python ]; then
      # shellcheck disable=SC2086
      ids_test=$(ids_de_suite "${SU_NOM[$i]}")
      if [ -n "$ids_test" ]; then   # nom(s) au niveau du test : seulement ces tests, dans un seul processus (le dossier de la suite sur le chemin des modules, comme discover -s)
        # shellcheck disable=SC2086
        env ${RETRAIT[@]+"${RETRAIT[@]}"} -u FINISH_MORCEAU PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" PYTHONPATH="${SU_CHEMIN[$i]}${PYTHONPATH:+:$PYTHONPATH}" \
          uv run $DEPS python -W ignore -m unittest $ids_test >"$RUN/sortie.$i" 2>&1 &
      else
      # shellcheck disable=SC2086
      env ${RETRAIT[@]+"${RETRAIT[@]}"} -u FINISH_MORCEAU PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" \
        uv run $DEPS python -W ignore -m unittest discover -s "${SU_CHEMIN[$i]}" >"$RUN/sortie.$i" 2>&1 &
      fi
    elif [ "${SU_GENRE[$i]}" = npm ]; then
      # Suite npm (D9) : même relais, même groupe de processus. Les variables de la base retirées par RETRAIT (paires « -u NOM ») le sont ici par unset ;
      # npm ne contacte aucun registre (offline), ne vérifie rien en ligne et n'écrit aucune notice.
      (
        for mot_retrait in ${RETRAIT[@]+"${RETRAIT[@]}"}; do [ "$mot_retrait" = -u ] || unset "$mot_retrait"; done
        # Les variables de connexion du serveur de Mothra (MOTHRA_DB_*) ne passent, comme celles du lab, que dans le passage de la base jetable.
        if [ -z "${DBTEST_PORT:-}" ]; then
          for mot_retrait in $(compgen -e MOTHRA_DB_); do unset "$mot_retrait"; done
        fi
        unset FINISH_MORCEAU
        export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" npm_config_offline=true npm_config_audit=false npm_config_fund=false \
               npm_config_update_notifier=false npm_config_progress=false NO_COLOR=1 NODE_DISABLE_COLORS=1
        corps_suite_npm "${SU_CHEMIN[$i]}" "${SU_NOM[$i]}"
      ) >"$RUN/sortie.$i" 2>&1 &
    else
      env ${RETRAIT[@]+"${RETRAIT[@]}"} -u FINISH_MORCEAU PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" \
        "${SU_INTERP[$i]}" "${SU_CHEMIN[$i]}" >"$RUN/sortie.$i" 2>&1 &
    fi
    pid=$!
    printf '%s' "$pid" > "$RUN/pid.$i"
    # Au délai, avant l'arrêt : une ligne par processus encore vivant du groupe (5 au plus), ajoutée à la sortie de la suite. Diagnostic
    # seulement, aucun refus (R-20261030-22 et -23, blocage de convert_books du 2026-10-30). Pas de pile native : elle noierait la sortie
    # de la suite que le détail d'échec doit encore montrer.
    ( sleep "$DELAI"; : >"$drapeau"
      { vivants=$(pgrep -g "$pid" 2>/dev/null | head -5)
        [ -n "$vivants" ] && ps -o pid=,ppid=,stat=,etime=,command= -p "$(printf '%s' "$vivants" | tr '\n' ',')" 2>/dev/null | sed 's/^/run_all : vivant au délai : /'
      } >>"$RUN/sortie.$i" 2>/dev/null
      kill -TERM -- "-$pid"; sleep 2; kill -KILL -- "-$pid" ) >/dev/null 2>&1 &
    garde=$!
    printf '%s' "$garde" > "$RUN/garde.$i"
    set +m
    { wait "$pid"; code=$?; } 2>/dev/null
    if [ -f "$drapeau" ]; then
      delai_depasse=1
      { wait "$garde"; } 2>/dev/null   # le chien de garde finit son KILL : plus aucun processus de la suite
    else
      kill -TERM -- "-$garde" >/dev/null 2>&1
      { wait "$garde"; } 2>/dev/null
      kill -KILL -- "-$pid" >/dev/null 2>&1   # descendants éventuels restés après la fin normale
    fi
    fin=$(horloge)
    printf '%s %s %s %s\n' "$code" "$delai_depasse" "$debut" "$fin" > "$RUN/fin.$i.ecrit"
    mv "$RUN/fin.$i.ecrit" "$RUN/fin.$i"
  ) &
  WRAP[$i]=$!
}

# Liste complète des échecs d'une suite rouge (test-speed, idée #525), avant l'extrait de fin : genre et sortie de la suite. Python : chaque ligne
# « FAIL: » ou « ERROR: » avec la première ligne d'exception qui la suit ; shell : les lignes « ECHEC », « ÉCHEC » ou « not ok » de son bilan.
# Rien que ce que la suite imprime déjà ; rien d'imprimé s'il n'y en a aucune.
liste_echecs() {
  local liste
  if [ "$1" = python ]; then
    liste=$(printf '%s\n' "$2" | awk '
      /^(FAIL|ERROR): / { print "    " $0; attente = 1; next }
      /^(=====|-----)/ { next }
      attente && /^[^ \t]/ && !/^(Traceback|Ran |During handling|The above exception|OK|FAILED)/ { print "        " $0; attente = 0 }')
  else
    liste=$(printf '%s\n' "$2" | grep -E '^(ECHEC|ÉCHEC|not ok)' | sed 's/^/    /')
  fi
  [ -n "$liste" ] || return 0
  echo "    Tous les échecs de la suite :"
  printf '%s\n' "$liste"
}

# Ligne des tests en échec d'une suite Python rouge (test-runner-rerun-failed-only, D1) : « run_all : tests en échec : <suite> : <id> <id> … », les identifiants pointés <module>.<Classe>.<méthode> des entrées
# FAIL ou ERROR, dans l'ordre de première apparition, une fois chacun ; les deux formes d'unittest (« test_x (mod.C.test_x) » et « test_x (mod.C) »). Aucune ligne si une entrée n'est pas une méthode de test
# (setUpClass, échec d'import…), si un composant n'est pas un identifiant ASCII, ou au-delà de 50 identifiants : la suite est alors relancée entière. Ne change ni verdict, ni compte, ni code. Argument : nom de la suite, sortie.
# Remplace : rien. Retrait : avec le rejeu de la passe.
ligne_tests_en_echec() {
  local liste sortie_awk genres racine_reelle
  racine_reelle=$(cd "$RACINE" 2>/dev/null && pwd -P) || racine_reelle=$RACINE
  sortie_awk=$(printf '%s\n' "$2" | LC_ALL=C RACINE_A="$RACINE" RACINE_B="$racine_reelle" awk '
    BEGIN { a = ENVIRON["RACINE_A"]; b = ENVIRON["RACINE_B"]; if (length(a) >= length(b)) { long_r = a; court_r = b } else { long_r = b; court_r = a } }
    /^UNEXPECTED SUCCESS: / || /unexpected successes=/ { mauvais = 1 }   # un succes inattendu est rouge sans etre un FAIL ni un ERROR : le rejeu des seuls FAIL le perdrait (revue Argus, P1)
    function remplacer(s, r, m,   i, sortie) { if (r == "") return s; sortie = ""; while ((i = index(s, r)) > 0) { sortie = sortie substr(s, 1, i - 1) m; s = substr(s, i + length(r)) } return sortie s }
    /^(FAIL|ERROR): / {
      encours = 0; courant = ""
      ligne = $0; genre_ligne = ($0 ~ /^FAIL: /) ? "echec" : "erreur"; sub(/^(FAIL|ERROR): /, "", ligne)
      if (!match(ligne, /^[A-Za-z0-9_]+ \([^)]*\)/)) { mauvais = 1; next }
      nom = ligne; sub(/ .*$/, "", nom)
      interieur = substr(ligne, length(nom) + 3, RLENGTH - length(nom) - 3)
      if (nom !~ /^test/) { mauvais = 1; next }
      if (substr(interieur, length(interieur) - length(nom)) == "." nom) id = interieur; else id = interieur "." nom
      n = split(id, parties, ".")
      for (k = 1; k <= n; k++) if (parties[k] !~ /^[A-Za-z_][A-Za-z0-9_]*$/) { mauvais = 1 }
      if (id ~ /^unittest\.loader\./) mauvais = 1
      if (!(id in vus)) { vus[id] = 1; ordre[++nb] = id; genre_de[id] = genre_ligne; courant = id; encours = 1; tiret_vu = 0 }
      next
    }
    # Message du test : la derniere ligne non vide de son rapport, entre la ligne de tirets sous son en-tete et la ligne suivante de signes egal ou de tirets.
    encours {
      if ($0 ~ /^-+$/ && length($0) >= 40 && !tiret_vu) { tiret_vu = 1; next }
      if ($0 ~ /^[=-]+$/ && length($0) >= 40) { encours = 0; next }
      if (tiret_vu && $0 ~ /[^ \t\r]/) { m = $0; gsub(/[\t\r]/, " ", m); message_de[courant] = m }
    }
    END { if (mauvais || nb == 0 || nb > 50) exit; s = ""; for (k = 1; k <= nb; k++) s = s (k > 1 ? " " : "") ordre[k]; print s; for (k = 1; k <= nb; k++) { m = message_de[ordre[k]]; m = remplacer(m, long_r, "<racine>"); m = remplacer(m, court_r, "<racine>"); print ordre[k] "\t" genre_de[ordre[k]] "\t" m } }')
  liste=${sortie_awk%%$'\n'*}
  genres=${sortie_awk#*$'\n'}
  [ -z "$liste" ] || echo "run_all : tests en échec : $1 : $liste"
  # test-strategy-push-inherited-red (D2) : quand le lanceur a reçu RUN_ALL_ECHECS_FICHIER (celui que le lancement avant poussée démarre pour sa phase produit ou sa relance, et lui seul : la variable est retirée de l'environnement avant toute suite, D8), les mêmes tests avec leur genre (echec|erreur) et leur message (racine de l'arbre remplacée par <racine>) y sont ajoutés ; aucune sortie ne change.
  if [ -n "$liste" ] && [ -n "$ECHECS_FICHIER" ]; then
    printf '%s\n' "$genres" | awk -F'\t' -v s="$1" '{ print s "\t" $1 "\t" $2 "\t" $3 }' >> "$ECHECS_FICHIER" 2>/dev/null
  fi
}

# Affiche la ligne de la suite d'indice $1 (sa suite et toutes les précédentes ont fini) et compte son résultat.
afficher_suite() {
  local i=$1 nom genre etiquette code delai_depasse debut fin n temps_unittest bilan reussis rates
  nom=${SU_NOM[$i]}; genre=${SU_GENRE[$i]}
  if [ "$genre" = python ]; then etiquette=$nom; elif [ "$genre" = npm ]; then etiquette="$nom (npm)"; else etiquette="$nom (shell)"; fi
  if [ "${SU_ABSENT[$i]}" = 1 ]; then
    if [ "$genre" = npm ]; then
      ligne "$etiquette" "?" "ÉCHEC : suite npm absente : $nom"
      echouees+=("$nom (suite npm absente)")
    else
      ligne "$etiquette" "?" "ÉCHEC : script listé mais absent : ${SU_CHEMIN[$i]}"
      garder_rouge "$etiquette" "script absent" ""
      echouees+=("$nom (${SU_CHEMIN[$i]} absent)")
    fi
    suites=$((suites + 1)); echecs=$((echecs + 1))
    return
  fi
  [ "$genre" != npm ] || npm_lancees=$((npm_lancees + 1))
  read -r code delai_depasse debut fin < "$RUN/fin.$i"
  MS=$(( fin - debut )); [ "$MS" -ge 0 ] || MS=0; DUREE_TXT=$(duree "$MS")
  sortie=$(cat "$RUN/sortie.$i")
  if [ "$delai_depasse" -eq 1 ]; then
    noter_suite "$nom" "$etiquette" "$genre" "délai" ""
    ligne "$etiquette" "?" "ÉCHEC : délai dépassé ($DELAI s) · $DUREE_TXT s"
    printf '%s\n' "$sortie" | tail -30 | sed 's/^/    /'
    garder_rouge "$etiquette" "ÉCHEC : délai dépassé ($DELAI s)" "$sortie"
    suites=$((suites + 1)); echecs=$((echecs + 1)); echouees+=("$nom (délai dépassé)")
    return
  fi
  if [ "$genre" = python ]; then
    n=$(printf '%s\n' "$sortie" | sed -n 's/^Ran \([0-9][0-9]*\) test.*/\1/p' | tail -1)
    temps_unittest=$(printf '%s\n' "$sortie" | sed -n 's/^Ran [0-9][0-9]* tests\{0,1\} in \([0-9][0-9]*\.[0-9]*\)s.*/\1/p' | tail -1)
    bilan=$(printf '%s\n' "$sortie" | tail -1)
    sautes_python=$((sautes_python + $(printf '%s\n' "$bilan" | sed -n 's/.*skipped=\([0-9][0-9]*\).*/\1/p' | tail -1 | grep . || echo 0)))
    suites=$((suites + 1)); total=$((total + ${n:-0}))
    if [ "$code" -eq 0 ] && [ -n "$n" ]; then
      noter_suite "$nom" "$etiquette" python ok "$temps_unittest"
      ligne "$etiquette" "$n" "$bilan · $DUREE_TXT s"
      [ "$BAVARD" -eq 1 ] && printf '%s\n' "$sortie"
    else
      noter_suite "$nom" "$etiquette" python "échec" "$temps_unittest"
      ligne "$etiquette" "${n:-?}" "ÉCHEC (code $code) : $bilan · $DUREE_TXT s"
      liste_echecs python "$sortie"
      ligne_tests_en_echec "$nom" "$sortie"
      printf '%s\n' "$sortie" | tail -30 | sed 's/^/    /'
      garder_rouge "$etiquette" "ÉCHEC (code $code)" "$sortie"
      echecs=$((echecs + 1)); echouees+=("$nom")
    fi
  else
    reussis=$(printf '%s\n' "$sortie" | LC_ALL=C sed -n 's/^\([0-9][0-9]*\) réussis, [0-9][0-9]* échec.*/\1/p' | tail -1)
    rates=$(printf '%s\n' "$sortie" | LC_ALL=C sed -n 's/^[0-9][0-9]* réussis, \([0-9][0-9]*\) échec.*/\1/p' | tail -1)
    n=$(( ${reussis:-0} + ${rates:-0} ))
    sautes_suite=$(printf '%s\n' "$sortie" | grep -c '^saut :')   # une ligne « saut : … » par branche sautée, comptée une fois (skips-visible, D1)
    if [ "$genre" = npm ]; then sautes_npm=$((sautes_npm + sautes_suite)); else sautes_shell=$((sautes_shell + sautes_suite)); fi   # les sauts npm à part (D9)
    mention_sauts=""; mention_sauts_echec=""
    if [ "$sautes_suite" -gt 0 ]; then mention_sauts=" (sautés=$sautes_suite)"; mention_sauts_echec=", sautés=$sautes_suite"; fi
    suites=$((suites + 1)); total=$((total + n))
    echec_nomme=""
    [ "$genre" != npm ] || echec_nomme=$(printf '%s\n' "$sortie" | LC_ALL=C sed -n 's/^échec nommé : //p' | head -1)   # suite npm : un contrôle a refusé de la lancer
    if [ -n "$echec_nomme" ]; then
      noter_suite "$nom" "$etiquette" "$genre" "échec" ""
      ligne "$etiquette" "?" "ÉCHEC : $echec_nomme · $DUREE_TXT s"
      printf '%s\n' "$sortie" | tail -30 | sed 's/^/    /'
      garder_rouge "$etiquette" "ÉCHEC : $echec_nomme" "$sortie"
      echecs=$((echecs + 1)); echouees+=("$nom")
    elif [ "$code" -eq 0 ] && [ -n "$reussis" ] && [ "${rates:-1}" -eq 0 ]; then
      noter_suite "$nom" "$etiquette" "$genre" ok ""
      ligne "$etiquette" "$n" "OK$mention_sauts · $DUREE_TXT s"
      [ "$BAVARD" -eq 1 ] && printf '%s\n' "$sortie"
    else
      noter_suite "$nom" "$etiquette" "$genre" "échec" ""
      ligne "$etiquette" "$n" "ÉCHEC (code $code, ${rates:-?} échec(s)$mention_sauts_echec) · $DUREE_TXT s"
      liste_echecs shell "$sortie"
      printf '%s\n' "$sortie" | tail -30 | sed 's/^/    /'
      garder_rouge "$etiquette" "ÉCHEC (code $code)" "$sortie"
      echecs=$((echecs + 1)); echouees+=("$nom")
    fi
  fi
}

# Une suite en série peut-elle partir maintenant ? (D2) Toujours quand plus rien ne tourne. Sinon seulement une entrée « chevauche », le
# chevauchement permis, au plus la moitié des tâches (au moins une) en cours, aucune d'elles en série ni dans SANS_CHEVAUCHEMENT. Que toutes les
# suites en parallèle aient démarré tient à l'ordre de départ : les suites en série sont à la fin, la boucle les atteint après la dernière.
serie_peut_partir() {   # indice
  local i=$1 k=0 j
  [ "${#RUNNING[@]}" -gt 0 ] || return 0
  [ "$CHEVAUCHEMENT" -eq 1 ] && [ "${SU_CHEV[$i]}" = 1 ] || return 1
  [ "${#RUNNING[@]}" -le "$MAX_CHEVAUCHEMENT" ] || return 1
  while [ "$k" -lt "${#RUNNING[@]}" ]; do
    j=${RUNNING[$k]}
    [ "${SU_SERIE[$j]}" = 0 ] || return 1
    [ "${SU_SANS[$j]}" = 0 ] || return 1
    k=$((k + 1))
  done
  return 0
}

# Scripts à bloc « # /// script » SUIVIS par Git (tools, tests, .claude/skills) : la sélection du conteneur (git archive de l'étape de préparation de
# ci/Dockerfile, ligne 53, qui est la SOURCE : elle construit l'image) et de la clé de l'image (tools/ci_local.sh, scripts_pep723). Un fichier non
# suivi n'entre ni dans l'image ni dans la clé ; hors dépôt Git (racine factice des tests), la liste est vide. Un test de tests/run_all compare les trois.
scripts_uv_suivis() {
  local f
  git ls-files -- 'tools/*.py' 'tests/*.py' '.claude/skills/*.py' 2>/dev/null | LC_ALL=C sort | while IFS= read -r f; do
    grep -q '^# /// script' "$f" 2>/dev/null && printf '%s\n' "$f"
  done
  return 0
}

# Préparation des environnements uv (R-20261101-104) : voir l'en-tête.
AVERT_PREP=""   # scripts dont la préparation a échoué (avertissement de la ligne TOTAL, R-20261101-106)
preparer_environnements_uv() {
  local script debut fin n=0 sortie_prep code=0 existait
  local scripts_uv=()
  while IFS= read -r script; do
    [ -n "$script" ] && scripts_uv+=("$script")
  done < <(scripts_uv_suivis)
  [ "${#scripts_uv[@]}" -gt 0 ] || return 0
  debut=$(horloge)
  for script in "${scripts_uv[@]}"; do
    existait=0; [ -e "$script.lock" ] && existait=1
    if [ "$existait" -eq 1 ]; then
      sortie_prep=$(uv sync --script "$script" --frozen 2>&1); code=$?
    else
      sortie_prep=$(uv sync --script "$script" 2>&1); code=$?
      rm -f "$script.lock" 2>/dev/null   # verrou créé par la préparation : retiré, l'arbre reste propre
    fi
    n=$((n + 1))
    if [ "$code" -ne 0 ]; then   # avertissement, pas un rouge : les autres scripts sont préparés, aucune suite n'est sautée
      AVERT_PREP="${AVERT_PREP:+$AVERT_PREP, }$script"
      echo "run_all : avertissement : préparation uv en échec : $script (code $code)"
      printf '%s\n' "$sortie_prep" | tail -10 | sed 's/^/    /'
    fi
  done
  fin=$(horloge)
  MS=$(( fin - debut )); [ "$MS" -ge 0 ] || MS=0
  if [ -n "$AVERT_PREP" ]; then
    noter_suite preparation "préparation uv" uv "échec" ""
  else
    noter_suite preparation "préparation uv" uv ok ""
  fi
  echo "run_all : environnements uv préparés : $n script(s) · $(duree "$MS") s"
}
if [ "$TACHES" -gt 1 ] && [ "$NB" -gt 1 ]; then preparer_environnements_uv; fi

# Boucle de planification : terminer, lancer, afficher dans l'ordre déclaré, attendre.
ETAT=()   # 0 à lancer, 1 en cours, 2 fini
i=0; while [ "$i" -lt "$NB" ]; do ETAT+=(0); i=$((i + 1)); done
prochain=0; affiche=0; nb_depart=${#DEPART[@]}
while [ "$affiche" -lt "$NB" ]; do
  restantes=(); k=0
  while [ "$k" -lt "${#RUNNING[@]}" ]; do
    i=${RUNNING[$k]}
    if [ -f "$RUN/fin.$i" ]; then ETAT[$i]=2; else restantes+=("$i"); fi
    k=$((k + 1))
  done
  RUNNING=(); k=0
  while [ "$k" -lt "${#restantes[@]}" ]; do RUNNING+=("${restantes[$k]}"); k=$((k + 1)); done
  while [ "$prochain" -lt "$nb_depart" ] && [ "${#RUNNING[@]}" -lt "$TACHES" ]; do
    i=${DEPART[$prochain]}
    # une suite en série tourne seule, sauf une entrée « chevauche » sous les quatre conditions de D2 (serie_peut_partir)
    if [ "$TACHES" -gt 1 ] && [ "${SU_SERIE[$i]}" = 1 ] && ! serie_peut_partir "$i"; then break; fi
    prochain=$((prochain + 1))
    if [ "${SU_ABSENT[$i]}" = 1 ]; then ETAT[$i]=2; continue; fi
    observer_concurrence
    demarrer_suite "$i"
    ETAT[$i]=1; RUNNING+=("$i")
  done
  while [ "$affiche" -lt "$NB" ] && [ "${ETAT[$affiche]}" = 2 ]; do
    afficher_suite "$affiche"
    affiche=$((affiche + 1))
  done
  [ "$affiche" -lt "$NB" ] || break
  if [ "$TACHES" -eq 1 ] && [ "${#RUNNING[@]}" -eq 1 ]; then
    { wait "${WRAP[${RUNNING[0]}]}"; } 2>/dev/null   # une seule tâche : pas de sondage, la suite finie réveille le lanceur
  else
    sleep 0.1
  fi
done

if [ "$suites" -gt 0 ]; then
  [ -z "$DUREES_PANNE" ] || echo "run_all : durées non enregistrées ($DUREES_PANNE)"
  echo "Suites les plus lentes :"
  printf '%s' "$LENTES" | sort -t $'\t' -k1,1nr -k2,2n | head -10 | while IFS=$'\t' read -r ms_lente rang_lente etiquette_lente; do
    printf '  %s s  %s\n' "$(duree "$ms_lente")" "$etiquette_lente"
  done
  # Repère (reduire-gestes-auteur-preuve-courte, D8) : une ligne par suite au-delà de la moitié du délai par défaut, quel que soit RUN_ALL_SUITE_TIMEOUT ;
  # jamais de changement de verdict ni de code. RUN_ALL_DELAI_DEFAUT : réservé aux tests (remplace le défaut de 900 s pour le calcul du repère).
  REPERE_S=$(( ${RUN_ALL_DELAI_DEFAUT-$DELAI_DEFAUT} / 2 ))
  printf '%s' "$LENTES" | sort -t $'\t' -k1,1nr -k2,2n | while IFS=$'\t' read -r ms_lente rang_lente etiquette_lente; do
    if [ -n "$ms_lente" ] && [ "$ms_lente" -gt $(( REPERE_S * 1000 )) ]; then
      printf 'Repère dépassé : %s · %s s (repère %s s)\n' "$etiquette_lente" "$(duree "$ms_lente")" "$REPERE_S"
    fi
  done
  if [ "$npm_lancees" -gt 0 ]; then   # la partie « suites npm » seulement si une suite npm a été lancée (D9) ; sinon la ligne d'avant
    echo "Tests sautés : $((sautes_python + sautes_shell + sautes_npm)) (suites Python $sautes_python, branches shell $sautes_shell, suites npm $sautes_npm)"
  else
    echo "Tests sautés : $((sautes_python + sautes_shell)) (suites Python $sautes_python, branches shell $sautes_shell)"
  fi
fi
echo
if [ "$suites" -eq 0 ]; then
  if [ "$SESSION_SPLIT" -eq 1 ]; then   # session (T2) : rien à lancer sur le Mac (tout est parti au conteneur, ou la liste Mac est vide) : la fin est celle du conteneur
    if [ "$SESSION_RIEN_ICI" -eq 1 ]; then echo "run_all : aucune suite propre au Mac à lancer ici"; else echo "run_all : aucune suite propre au Mac"; fi
    epilogue_session 0
  fi
  if [ "$CIBLE" -eq 0 ] && [ ${#NOMS[@]} -gt 0 ]; then   # des noms donnés, aucune suite : code 5 (change light-spec-finish, D11)
    echo "run_all : aucune suite ne correspond aux noms donnés (${NOMS[*]})"
    exit 5
  fi
  echo "Aucune suite trouvée (noms demandés : ${NOMS[*]:-aucun})"
  exit 2
fi
MS_TOTAL=$(( $(horloge) - DEBUT_TOTAL ))
DUREE_TOTALE=$(duree "$MS_TOTAL")
# Journal des runners complets (D4) : écrit après la ligne de total et avant la ligne d'empreinte ; une panne est dite une fois, sans chemin.
journal_du_lancement() {   # verdict : la ligne de journal, puis la phrase de panne éventuelle
  ecrire_journal "$1" "$(duree_point "$MS_TOTAL")"
  [ -z "$PANNE_JOURNAL" ] || echo "run_all : journal des runners complets non écrit ($PANNE_JOURNAL)"
  return 0
}
# Sortie des suites rouges gardée (R-20261101-01) : un fichier par passage rouge, les dix derniers au plus (les plus anciens effacés). Un échec
# d'écriture est dit en une ligne d'avertissement et ne change ni le code de sortie ni les empreintes.
ecrire_rouges() {
  [ -n "$ROUGES_DIR" ] && [ -n "$ROUGES_TEXTE" ] || return 0
  local fichier liste=() f n k=0 repli
  fichier="$ROUGES_DIR/rouge-${DATE_DEBUT//:/}-$$.txt"
  if ! ( umask 077; mkdir -p "$ROUGES_DIR" && printf 'run_all : sortie des suites rouges\nlancement : %s\nmode : %s\n\n%s' "$DATE_DEBUT" "$GENRE" "$ROUGES_TEXTE" > "$fichier" ) 2>/dev/null; then
    rm -f "$fichier" 2>/dev/null
    # Écriture refusée dans le dossier du compte (bac à sable, bash-sandbox-n2, tâche 9.4) : la même sortie va dans le dossier temporaire de la session, pour
    # qu'elle reste lisible pendant la session. Aucun signal du bac n'est lu : l'écriture refusée déclenche elle-même le repli. Ni le code ni les empreintes ne changent.
    # Le repli ne vaut que pour la destination venue du dossier de données (D10 ne vise que suites-rouges/ de ce dossier) : avec RUN_ALL_RED_DIR posée, rien
    # n'est écrit dans le dossier temporaire (revue 10.1 de K4, constat 6).
    if [ -n "${RUN_ALL_RED_DIR:-}" ]; then
      echo "run_all : sortie des suites rouges non gardée (écriture impossible)"
      return 0
    fi
    repli="${TMPDIR:-/tmp}/pmzilla-suites-rouges"
    fichier="$repli/rouge-${DATE_DEBUT//:/}-$$.txt"
    if ( umask 077; mkdir -p "$repli" && printf 'run_all : sortie des suites rouges\nlancement : %s\nmode : %s\n\n%s' "$DATE_DEBUT" "$GENRE" "$ROUGES_TEXTE" > "$fichier" ) 2>/dev/null; then
      echo "run_all : sortie des suites rouges non gardée (écriture impossible) ; copie dans le dossier temporaire de la session : pmzilla-suites-rouges/${fichier##*/}"
      for f in "$repli"/rouge-*.txt; do [ -f "$f" ] && liste+=("$f"); done
      n=${#liste[@]}
      while [ $((n - k)) -gt 10 ]; do rm -f "${liste[$k]}" 2>/dev/null; k=$((k + 1)); done
    else
      rm -f "$fichier" 2>/dev/null
      echo "run_all : sortie des suites rouges non gardée (écriture impossible)"
    fi
    return 0
  fi
  echo "run_all : sortie des suites rouges gardée : ${ROUGES_AFFICHE}${fichier##*/}"
  for f in "$ROUGES_DIR"/rouge-*.txt; do [ -f "$f" ] && liste+=("$f"); done
  n=${#liste[@]}
  while [ $((n - k)) -gt 10 ]; do rm -f "${liste[$k]}" 2>/dev/null; k=$((k + 1)); done
  return 0
}
# Avertissement de la préparation des environnements uv (R-20261101-106) : en fin de ligne TOTAL, vide sans échec de préparation.
SUFFIXE_PREP=""
[ -z "$AVERT_PREP" ] || SUFFIXE_PREP=" · avertissement : préparation uv en échec : $AVERT_PREP"
if [ "$echecs" -gt 0 ]; then
  echo "TOTAL : $total tests dans $suites suites · $echecs suite(s) en échec : ${echouees[*]} · durée totale $DUREE_TOTALE s$SUFFIXE_PREP"
  journal_du_lancement rouge
  ecrire_rouges
  [ "$SESSION_SPLIT" -eq 0 ] || epilogue_session 1   # session (T2) : puis le code 1
  exit 1
fi
echo "TOTAL : $total tests dans $suites suites · tous réussis · durée totale $DUREE_TOTALE s$SUFFIXE_PREP"
journal_du_lancement vert
if [ "$SESSION_SPLIT" -eq 1 ]; then
  epilogue_session 0   # session (T2) : plus d'empreinte ciblée, epilogue_session n'écrit rien ; le code seul ; jamais l'empreinte complète
elif [ "$ECRIRE_CIBLEE" -eq 1 ]; then
  :   # lancement ciblé : aucune empreinte écrite, le hook pre-commit ne lit plus de preuve
elif [ ${#NOMS[@]} -eq 0 ] && [ -z "$MODE" ] && [ -n "$EMPREINTE" ]; then
  arbre=$(git write-tree 2>/dev/null) && printf '%s\n' "$arbre" > "$EMPREINTE" && echo "Empreinte de l'index enregistrée : le hook pre-commit acceptera le commit de cet index."
fi
