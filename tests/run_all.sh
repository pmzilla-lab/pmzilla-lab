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
#     bash tests/run_all.sh --mac       les suites de tests/suites_mac.txt et de tests/suites_both.txt, chacune une fois (passe Mac)
#     bash tests/run_all.sh --avant-poussee  lancement AVANT POUSSÉE (change test-strategy-simple-push, design D2 et D3 ; R-20261216-14, -16) : forme nue, seule (tout autre argument : code 2).
#                                     Natif, aussi en session (aucun appel du conteneur), sur une branche de travail au worktree propre, plage main...HEAD. D'abord les gardes des données réelles (jamais
#                                     coupées) : toujours secret_scan et identifiants_personnels, les trois du masquage quand la plage touche un chemin du masquage (classeur tools/voie_protegee.py), voie_protegee et migrations_groupees
#                                     quand le sélecteur les nomme (toutes quand il exige l'exécution complète) ; puis les suites EXIGÉES du produit (celles que tools/select_suites.py --range choisit ; sous son code 3, la liste des suites touchées lue sur sa sortie standard ; toutes les suites du produit seulement quand la liste est douteuse), les quatre protectrices de tests/suites_protectrices.txt (sous le code 0 comme sous le code 3, R-20261220-31) et les suites du plancher : chacune une fois, en entier, jamais coupées ; aucune autre suite du produit n'est lancée
#                                     (test-strategy-fill-removal, R-20261223-50 ; les autres attendent la passe complète suivante sur main). La porte est rouge si une suite exigée n'a pas tourné en entier. RUN_ALL_PLAFOND_S (480 s par défaut) ne borne plus que la relance des suites rouges sur la base, au temps qui reste sous ce plafond depuis le départ (aucune relance quand il est consommé). Quand la plage touche la liste du masquage, la porte
#                                     (python3 -I tools/porte_masquage.py verifier <branche> --json) donne le champ masquage {etat, sommet, raisons} ; tout état autre que « conforme » est rouge.
#                                     Le relevé <dossier de données du compte>/ci/avant-poussee/<arbre>.json (format, arbre, base, debut, duree_s, gardes, produit, masquage, verdict) est écrit par cette seule commande,
#                                     d'un bloc, lisible du seul propriétaire, vert ou rouge ; pas de relevé (« run_all : relevé avant poussée non écrit (arbre non propre ou changé pendant le lancement) »,
#                                     code 1) quand l'arbre de HEAD ou le worktree a changé. Codes : 0 relevé vert, 1 rouge ou non écrit, 2 usage ou worktree sale, 4 gel, 7 prérequis du lancement non reconstruit (change test-strategy-run-prerequisites : Python du worktree, Node de .node-version, node_modules, image du conteneur de l'arbre quand la plage touche le masquage ; chacun est contrôlé en tête, après les refus qui protègent les données réelles (codes 3, 6, 4, 2) et avant le sélecteur, les gardes, tout dossier temporaire et tout relevé, et reconstruit s'il manque, sans relance ; seul ce lancement lance « npm ci --no-audit --no-fund », jamais npm install, sans npm-shrinkwrap.json et avec package.json, package-lock.json et .npmrc identiques à ceux de origin/main ; le code 7 n'est rendu que si une reconstruction échoue, avec sa cause ; aucune suite lancée, aucun relevé écrit ; une ligne par prérequis dans journal/prerequis-avant-poussee.tsv). Les suites tournent par ce lanceur,
#                                     Phase « base » (test-strategy-run-db-suites), après les exigées et le plancher, jamais coupée : tous les tests de base TOUCHÉS, suite choisie ou non,
#                                     (tools/select_suites.py --range … --base-tests) sont joués par tools/dbtest.sh sur la base jetable ; sélection douteuse : toute sa liste par défaut. Un test sauté faute de
#                                     base, ou non lancé, est « non joué » : relevé rouge, jamais hérité de main. Les tests de base non touchés sont laissés à la nuit.
#                                     Sur la base jetable seule, « <suite npm>--<fichier> » lance ce seul fichier de <dossier>/server/test/db/ (ailleurs : nom inconnu, code 5).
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
# Codes de sortie : 0 tout vert, 1 une suite en échec, 2 usage, aucune suite trouvée sans nom donné, ou moteur introuvable, illisible ou incomplet (« run_all : moteur introuvable ou illisible (suite_engine.sh) »), ou réglage du moteur absent ou invalide (« suite_engine : réglage absent|invalide : <nom> »), 4 fin de branche en cours (gel),
# 5 des noms de suites donnés dont aucun ne correspond à une suite (« run_all : aucune suite ne correspond aux noms donnés (<noms>) » : aucune
# suite lancée, aucune empreinte ni durée écrite ; deux noms dont un existe lancent celui-là ; --staged garde son code 2, le sélecteur décide),
# 6 lancement refusé dans une session Claude Code (voir ci-dessous : lancement complet, --branch et --portable compris, la preuve passe par le conteneur), 7 lancement complet ou lancement avant poussée arrêté avant la première suite : Node ou node_modules
# de Mothra à mettre en conformité (voir « Suites npm » ci-dessous ; installation.md dit quand lancer npm ci) ; pour le lancement avant poussée, un prérequis non reconstruit (voir le code 7 ci-dessus),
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
# Lanceur simple (test-strategy-workshop-launcher, D6) : sans moteur voisin, sans workshop.version et sans RUN_ALL_MOTEUR (absente ou vide), les suites passent une à la fois, par ce fichier
# seul. Aucune option (code 2), --avant-poussee refusé (code 2) ; ni relevé, ni empreinte, ni journal, ni durées, ni délai par suite. Base visée autre que la base de test : code 3, comme
# avant une poussée. Sans DBTEST_PORT, PMZILLA_LAB_DB_* et MOTHRA_DB_* sont retirées à toutes les suites. L'un des trois présent mais inutilisable : code 2, jamais ce repli.
# Moteur : celui de la version que nomme workshop.version (dossier workshop-versions du lab), sans repli, son contenu comparé à la ligne de tests/laid_copies/laid_files.tsv ; sans cette ligne, tools/suite_engine.sh à côté du lanceur, à défaut le fichier nommé par RUN_ALL_MOTEUR (copie du lanceur seul) ; le chemin trouvé est exporté aux
# suites et aux relances du lanceur. Version sans VERSION : son numéro est lu dans tests/laid_copies/version_number.tsv ; VERSION présent et différent : code 2. Avec --avant-poussee, la valeur reçue est ignorée. Cherché juste après le gel : aucun moteur lisible, code 2, rien n'est
# lancé, conteneur compris. Chargé plus loin : en erreur ou privé d'une de ses fonctions, code 2, sans empreinte ni durée ; en session, les suites du
# conteneur ont alors pu tourner ; avec --avant-poussee, le parent ne charge pas le moteur : ses relances rendent 2 et il rend un relevé rouge, code 1.
# Délai par suite : RUN_ALL_SUITE_TIMEOUT (secondes entières, défaut 1200). Une suite plus longue est arrêtée avec ses processus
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
DEPS="${RUN_ALL_DEPS---with numpy==2.5.4 --with httpx==0.28.1 --with pyyaml==6.0.3 --with requests==2.34.2 --with feedparser==6.0.14 --with trafilatura==2.3.1 --with beautifulsoup4==4.15.0 --with markdownify==1.2.3 --with "psycopg[binary]==3.3.8" --with jsonschema==4.26.0}"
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
# Lanceur simple (test-strategy-workshop-launcher, D6) : choisi ici, avant la garde de la base, qu'il passe à chaque lancement. Un fichier présent, même illisible ou en lien cassé, l'écarte :
# la recherche du moteur, plus loin, juge ce fichier et refuse (code 2). Remplace : rien. Retrait : permanent (édition publique).
SIMPLE=0
if [ "$AVANT" -eq 0 ] && [ -z "${RUN_ALL_MOTEUR:-}" ] \
   && [ ! -e "$LANCEUR_DIR/../tools/suite_engine.sh" ] && [ ! -L "$LANCEUR_DIR/../tools/suite_engine.sh" ] \
   && [ ! -e "$LANCEUR_DIR/../workshop.version" ] && [ ! -L "$LANCEUR_DIR/../workshop.version" ]; then
  SIMPLE=1
  for argument in "$@"; do
    case "$argument" in
      -*) echo "run_all : lanceur simple (sans moteur ni version nommée) : aucune option admise ($argument)"; exit 2 ;;
    esac
  done
fi
# Lancement avant poussée : la valeur reçue de RUN_ALL_MOTEUR est écartée dès que le mode est connu, pour que ni ce lanceur ni ses enfants ne la suivent.
[ "$AVANT" -eq 0 ] || unset RUN_ALL_MOTEUR
# Garde de la base du lancement avant poussée (test-strategy-simple-push, tâche 2.11 ; décision de l'auteur du 16/12 08:54) : après les refus d'usage, avant tout autre refus et toute suite, le lanceur
# refuse (code 3) quand une base est visée (DBTEST_PORT non vide) et que ce n'est pas la base de test : règle unique de tools/db.py (base_jetable_refusee, verifier_url), appliquée aussi hors session.
# Base de test : DBTEST_PORT de forme décimale simple (1 à 65535, sans zéro en tête), différent de 5432, PMZILLA_LAB_DB_PORT égal à lui, et PMZILLA_LAB_DB_URL, si elle est posée, sur ce même port.
# Constat d'audit Q1 (décision de l'auteur du 17/12) : l'URL ne porte aucun paramètre de destination (port, host, hostaddr, service : libpq s'y connecte malgré l'adresse), et DBTEST_PORT vide avec une URL posée est refusé.
# DBTEST_PORT absente ou vide sans PMZILLA_LAB_DB_URL : aucune base visée, la passe continue. Remplace : rien. Retrait : avec le lancement natif avant poussée.
# Lanceur simple : même garde à chaque lancement ; en session, DBTEST_PORT posée garde son refus d'aujourd'hui (code 6, plus loin, avant toute suite).
if { [ "$AVANT" -eq 1 ] || { [ "$SIMPLE" -eq 1 ] && { [ -z "${CLAUDECODE+x}" ] || [ -z "${DBTEST_PORT:-}" ]; }; }; } && { [ -n "${DBTEST_PORT:-}" ] || [ -n "${PMZILLA_LAB_DB_URL:-}" ]; }; then
  base_refusee=0
  case "${DBTEST_PORT:-}" in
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
DELAI_DEFAUT=1200   # délai par suite par défaut (relevé de 900 à 1200 le 20/12 : outils_figes mesurée à 762-808 s à une ou deux places ; jamais coupé sans mesure)
REPERE_LENTEUR=450   # repère de lenteur de la sortie, fixe et sans lien avec le délai (reduire-gestes-auteur-preuve-courte, D8) : une suite au-delà revient au découpage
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
# Suites jouées aux deux endroits (change test-strategy-mac-part, design D1) : lues par --mac seul, qui les joue avec celles du Mac ; --portable, le découpage de session et l'exécution
# complète n'en lisent rien, elles restent au conteneur. Remplace : le rejeu de ces suites après le verdict de la passe. Retrait : avec la liste, quand elle est vide.
LISTE_BOTH=()
if [ "$MODE" = mac ]; then
  if [ ! -r tests/suites_both.txt ]; then
    echo "run_all : liste des suites jouées aux deux endroits illisible (tests/suites_both.txt)"
    exit 2
  fi
  while IFS= read -r entree || [ -n "$entree" ]; do
    entree=${entree%%#*}; entree=${entree//[[:space:]]/}
    [ -n "$entree" ] && LISTE_BOTH+=("$entree")
  done < tests/suites_both.txt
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

# Moteur du lanceur, recherche : après les refus 3, 4 et 6 donnés jusqu'ici, avant avant_poussee et tout appel du conteneur. Le chemin trouvé n'est plus
# recherché ; il est exporté pour les suites qui copient run_all.sh seul. Avec --avant-poussee, RUN_ALL_MOTEUR a été retirée plus haut.
if [ "$SIMPLE" -eq 1 ]; then
  engine_file=""; TACHES=1; unset RUN_ALL_MOTEUR
  echo "run_all : lanceur simple, une suite à la fois (ni relevé ni empreinte)"
else
  engine_file=""; engine_used=""; engine_commit=""
  if [ -e "$LANCEUR_DIR/../workshop.version" ] || [ -L "$LANCEUR_DIR/../workshop.version" ]; then
    # Version nommée d'abord : ligne mal formée, version ou moteur absents, code 2, jamais de repli sur la copie voisine ni sur la variable. PMZILLA_LAB_WORKSPACE et
    # les variables de Git de l'appelant ne déplacent pas le dossier des versions.
    engine_commit=$(cat "$LANCEUR_DIR/../workshop.version" 2>/dev/null) || engine_commit=""
    if ( LC_ALL=C; [[ "$engine_commit" =~ ^[0-9a-f]{40}$ ]] ); then
      engine_lab=$( ( unset PMZILLA_LAB_WORKSPACE GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE; . "$LANCEUR_DIR/../tools/lab_paths.sh" 2>/dev/null && lab_paths_init 2>/dev/null \
        && printf '%s' "$LAB_FOLDER" ) ) || engine_lab=""
      if [ -n "$engine_lab" ]; then
        engine_file="$engine_lab/workshop-versions/$engine_commit/tools/suite_engine.sh"
        engine_number=$(head -n 1 "$engine_lab/workshop-versions/$engine_commit/VERSION" 2>/dev/null) || engine_number=""
        # Numéro épinglé pour ce commit : il fait foi quand VERSION est absent (le conteneur ne reçoit que tools/) ; un VERSION présent qui dit autre chose, code 2. Retrait : quand VERSION voyage avec tools/.
        engine_pinned=$(LC_ALL=C awk -F'\t' -v c="$engine_commit" '$2 == c { print $1 }' "$LANCEUR_DIR/laid_copies/version_number.tsv" 2>/dev/null) || engine_pinned=""
        if [ -n "$engine_pinned" ]; then
          if [ ! -e "$engine_lab/workshop-versions/$engine_commit/VERSION" ] && [ ! -L "$engine_lab/workshop-versions/$engine_commit/VERSION" ]; then engine_number=$engine_pinned
          elif [ "$engine_number" != "$engine_pinned" ]; then
            echo "run_all : numéro de la version installée différent du numéro épinglé (tests/laid_copies/version_number.tsv)"
            exit 2
          fi
        fi
        if ( LC_ALL=C; [[ "$engine_number" =~ ^[0-9]+(\.[0-9]+)*$ ]] ); then engine_used="version $engine_number ($engine_commit)"; else engine_used="version $engine_commit"; fi
      fi
    fi
  elif [ -r "$LANCEUR_DIR/../tools/suite_engine.sh" ]; then
    engine_file="$LANCEUR_DIR/../tools/suite_engine.sh"; engine_used="copie de l'arbre"
  elif [ -n "${RUN_ALL_MOTEUR:-}" ]; then
    engine_file=$RUN_ALL_MOTEUR; engine_used="RUN_ALL_MOTEUR ($RUN_ALL_MOTEUR)"
  fi
  if [ -z "$engine_file" ] || [ ! -f "$engine_file" ] || [ ! -r "$engine_file" ]; then
    echo "run_all : moteur introuvable ou illisible (suite_engine.sh)"
    exit 2
  fi
  # Contenu du moteur installé : son empreinte Git est celle que nomme la liste des fichiers posés ; ligne absente, double ou différente, code 2. Sans ce contrôle, un moteur
  # modifié hors du dépôt pourrait rendre un vert à tort. Remplace : rien. Retrait : permanent tant que le moteur vient de la version installée.
  if [ "$engine_used" != "copie de l'arbre" ] && [ -n "$engine_commit" ]; then
    engine_expected=$(LC_ALL=C awk -F'\t' '$1 == "tools/suite_engine.sh" { print $3 }' "$LANCEUR_DIR/laid_copies/laid_files.tsv" 2>/dev/null) || engine_expected=""
    engine_actual=$(unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE; git hash-object --no-filters -- "$engine_file" 2>/dev/null) || engine_actual=""
    if [ -z "$engine_expected" ] || [ "$engine_expected" != "$engine_actual" ]; then
      echo "run_all : moteur de la version nommée différent de la liste des fichiers posés (tests/laid_copies/laid_files.tsv)"
      exit 2
    fi
  fi
  export RUN_ALL_MOTEUR="$engine_file"
  echo "run_all : moteur : $engine_used"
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
categorie_plage() {   # « hors-sensible » (le classeur rend 0 pour main...HEAD) ou « sensible » (1, 4 ou toute autre réponse, plage ou classeur illisible : le doute est sensible, même sens que touche_masquage) ; écrit dans le relevé (R-20261221-54 (2))
  [ "$PLAGE_ILLISIBLE" -eq 0 ] || { echo sensible; return; }
  if (cd "$RACINE" && python3 -I "$LANCEUR_DIR/../tools/voie_protegee.py" main...HEAD --json >/dev/null 2>&1); then echo hors-sensible; else echo sensible; fi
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
# Défini ici, avant son premier appel (le contrôle du Python des prérequis, revue d'Argus B3) ; le reste de sa description est plus bas.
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
# Prérequis du lancement avant poussée (test-strategy-run-prerequisites, design D1 à D7 ; R-20261220-144, -145) : en tête du lancement, après les refus qui protègent les données réelles
# (codes 3, 6, 4, 2 ; les suites de garde, elles, tournent après les reconstructions) et avant le sélecteur, toute suite, tout dossier temporaire du lancement et tout relevé, quatre prérequis sont contrôlés dans cet ordre : le Python du worktree
# (.python-version), le Node attendu (<dossier npm>/.node-version), node_modules contre package-lock.json, et, quand la plage touche le masquage, l'image du conteneur pour l'arbre.
# Ce qui manque est reconstruit par le lancement lui-même (uv python install, fnm install, npm ci --no-audit --no-fund sous les conditions de tools/npm_ci_conditions.py, tools/ci_local.sh build),
# puis contrôlé de nouveau ; un arbre conforme ne reconstruit rien. Échec seulement si la reconstruction échoue : code 7, le prérequis et la cause, aucune suite, aucun relevé.
# Une ligne par prérequis et par lancement est ajoutée à <données>/journal/prerequis-avant-poussee.tsv (instant de départ, prérequis, état, secondes ; ni chemin, ni branche, ni commande).
# Variables pour les tests, sur une racine injectée (RUN_ALL_ROOT) seulement : RUN_ALL_DELAI_PREREQUIS (secondes, remplace chaque borne), RUN_ALL_WORKTREES (dossier des worktrees pour npm_ci_conditions).
# Remplace : controle_npm_avant_poussee (refus de code 7 sans reconstruction, test-strategy-run-npm-precheck). Retrait : avec le tronc direct.
PREREQ_PRESENTS=""; PREREQ_RECONSTRUIT=0; PREREQ_JOURNAL_DIT=0; PREREQ_DEBUT=""; PREREQ_DONNEES=""; PREREQ_TMP=""; PREREQ_TROUVE=""; PREREQ_REFUS=""
PREREQ_PY_BORNE='import os, signal, subprocess, sys
delai, sortie = int(sys.argv[1]), sys.argv[2]
env = {k: v for k, v in os.environ.items() if not k.lower().startswith("npm_config_")}
with open(sortie, "wb") as f:
    p = subprocess.Popen(sys.argv[3:], stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    try:
        code = p.wait(timeout=delai)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        open(sortie + ".delai", "w").close()
        sys.exit(124)
sys.exit(code if code >= 0 else 128 - code)'
PREREQ_PY_VERIF='import sys
try:
    sys.path.insert(0, sys.argv[1])
    import npm_ci_conditions as n
except Exception:
    print("module\tnpm_ci_conditions illisible")
    sys.exit(0)
try:
    lignes = [code + "\t" + n.phrase(code, chemin) for code, chemin in n.verifier(sys.argv[2], sys.argv[3] or None)]
except Exception:
    print("impossible\tvérification impossible")
    sys.exit(0)
print("\n".join(lignes) if lignes else "ok")'
prerequis_borne() {   # défaut en secondes ; sur une racine injectée, RUN_ALL_DELAI_PREREQUIS le remplace
  local borne=$1
  if [ -n "${RUN_ALL_ROOT+x}" ]; then
    case "${RUN_ALL_DELAI_PREREQUIS:-}" in ''|*[!0-9]*|0*) ;; *) borne=$RUN_ALL_DELAI_PREREQUIS ;; esac
  fi
  printf '%s' "$borne"
}
prerequis_journal() {   # prérequis état secondes ; un échec d'écriture est dit une fois et ne change aucun code
  local dossier="$PREREQ_DONNEES/journal"
  if ! { mkdir -p "$dossier" 2>/dev/null && printf '%s\t%s\t%s\t%s\n' "$PREREQ_DEBUT" "$1" "$2" "$3" >> "$dossier/prerequis-avant-poussee.tsv" 2>/dev/null; }; then
    if [ "$PREREQ_JOURNAL_DIT" -eq 0 ]; then echo "run_all : journal des prérequis non écrit (écriture impossible)"; PREREQ_JOURNAL_DIT=1; fi
  fi
}
prerequis_present() {   # prérequis début
  PREREQ_PRESENTS="${PREREQ_PRESENTS:+$PREREQ_PRESENTS, }$1"
  prerequis_journal "$1" present $((SECONDS - $2))
}
prerequis_absent() {   # prérequis cause commande
  echo "run_all : --avant-poussee : prérequis $1 absent ($2) : reconstruction : $3"
}
prerequis_reconstruit() {   # prérequis début
  PREREQ_RECONSTRUIT=1
  echo "run_all : --avant-poussee : prérequis $1 reconstruit en $((SECONDS - $2)) s"
  prerequis_journal "$1" reconstruit $((SECONDS - $2))
}
prerequis_echec() {   # prérequis début cause [fichier de sortie de la commande] : code 7, rien n'a tourné
  local ligne
  prerequis_journal "$1" echec $((SECONDS - $2))
  echo "run_all : --avant-poussee : prérequis $1 non reconstruit : $3"
  if [ -n "${4:-}" ] && [ -s "$4" ]; then
    tail -n 20 "$4" | while IFS= read -r ligne; do
      case "$ligne" in *[![:space:]]*) printf '  %s\n' "$ligne" ;; esac
    done
  fi
  echo "run_all : aucune suite lancée, aucun relevé écrit"
  rm -rf "$PREREQ_TMP"
  exit 7
}
prerequis_executer() {   # prérequis début borne dossier texte commande… : la commande bornée (son groupe de processus est arrêté au délai), échec nommé avec la fin de sa sortie
  local nom=$1 debut=$2 borne=$3 rep=$4 texte=$5 sortie code
  shift 5
  sortie="$PREREQ_TMP/$nom.out"
  rm -f "$sortie.delai"
  ( cd "$rep" && python3 -I -B -c "$PREREQ_PY_BORNE" "$borne" "$sortie" "$@" ); code=$?
  # le délai est dit par le fichier marqueur du relais, jamais par le code 124, que la commande peut rendre elle-même (revue d'Argus B6)
  if [ -e "$sortie.delai" ]; then prerequis_echec "$nom" "$debut" "délai dépassé ($borne s)" "$sortie"; fi
  case "$code" in
    0) return 0 ;;
    *) prerequis_echec "$nom" "$debut" "$texte en échec (code $code$(prerequis_cause_ci "$nom" "$code"))" "$sortie" ;;
  esac
}
prerequis_cause_ci() {   # image code : la cause des codes 8 et 9 de tools/ci_local.sh (place libre de la machine Colima, profil Colima absent), sinon rien
  [ "$1" = image ] || return 0
  case "$2" in
    8) printf ' : place libre insuffisante dans la machine Colima' ;;
    9) printf ' : aucun profil Colima' ;;
  esac
}
prerequis_python_trouve() {   # le Python du worktree (uv python find) a la version majeure.mineure de .python-version
  local brut v
  PREREQ_TROUVE=""; PREREQ_REFUS=""
  brut=$(cd "$RACINE" 2>/dev/null && uv python find 2>/dev/null) || brut=""
  case "$brut" in /*) ;; *) return 1 ;; esac
  [ -x "$brut" ] || return 1
  v=$("$brut" --version 2>/dev/null | awk '{ print $2; exit }')
  v=$(printf '%s' "$v" | cut -d. -f1,2)
  PREREQ_TROUVE=$v
  [ -n "$v" ] && [ "$v" = "$1" ] || return 1
  # D2 : l'interpréteur doit aussi être accepté par fournir_mothra_python (revue d'Argus B3) ; même condition d'activation que son appel plus loin
  if [ -z "${RUN_ALL_ROOT+x}" ] || [ -n "${RUN_ALL_FOURNIR_MOTHRA_PYTHON:-}" ]; then
    if ! fournir_mothra_python; then PREREQ_REFUS=$MOTHRA_PYTHON_ERREUR; return 1; fi
  fi
}
prerequis_python() {
  local attendu debut=$SECONDS
  [ -r "$RACINE/.python-version" ] || return 0
  if [ -z "${RUN_ALL_ROOT+x}" ] && [ "$(uname -s)" = Linux ]; then return 0; fi   # le conteneur a son interpréteur d'image (fournir_mothra_python)
  attendu=$(tr -d '[:space:]' < "$RACINE/.python-version"); attendu=${attendu#v}
  attendu=$(printf '%s' "$attendu" | cut -d. -f1,2)
  if prerequis_python_trouve "$attendu"; then prerequis_present python "$debut"; return 0; fi
  if [ -n "$PREREQ_REFUS" ]; then prerequis_absent python "interpréteur refusé : $PREREQ_REFUS" "uv python install"
  else prerequis_absent python "Python ${PREREQ_TROUVE:-introuvable} au lieu de $attendu, fixé par .python-version" "uv python install"; fi
  command -v uv >/dev/null 2>&1 || prerequis_echec python "$debut" "uv introuvable"
  prerequis_executer python "$debut" "$(prerequis_borne 300)" "$RACINE" "uv python install" uv python install
  prerequis_python_trouve "$attendu" || prerequis_echec python "$debut" "toujours absent après reconstruction${PREREQ_REFUS:+ (interpréteur refusé : $PREREQ_REFUS)}"
  prerequis_reconstruit python "$debut"
}
prerequis_node() {
  local i=0 dossier attendu actuel debut=$SECONDS vu=0 refait=0 bin borne
  while [ "$i" -lt "${#NPM_DOSSIER[@]}" ]; do
    dossier=${NPM_DOSSIER[$i]}; i=$((i + 1))
    [ -d "$dossier" ] || continue
    vu=1
    attendu=$(tr -d '[:space:]' < "$dossier/.node-version" 2>/dev/null); attendu=${attendu#v}
    [ -n "$attendu" ] || prerequis_echec node "$debut" "$dossier/.node-version absent ou vide"
    actuel=$(node --version 2>/dev/null | tr -d '[:space:]'); actuel=${actuel#v}
    [ "$actuel" != "$attendu" ] || continue
    prerequis_absent node "Node ${actuel:-introuvable} au lieu de $attendu, fixé par $dossier/.node-version" "fnm install $attendu"
    command -v fnm >/dev/null 2>&1 || prerequis_echec node "$debut" "fnm introuvable"
    borne=$(prerequis_borne 300)
    prerequis_executer node "$debut" "$borne" "$RACINE" "fnm install" fnm install "$attendu"
    prerequis_executer node "$debut" "$borne" "$RACINE" "fnm exec" fnm exec --using "$attendu" -- sh -c 'dirname "$(command -v node)"'
    bin=$(tail -n 1 "$PREREQ_TMP/node.out")
    case "$bin" in /*) PATH="$bin:$PATH"; export PATH ;; *) prerequis_echec node "$debut" "toujours absent après reconstruction" "$PREREQ_TMP/node.out" ;; esac
    actuel=$(node --version 2>/dev/null | tr -d '[:space:]'); actuel=${actuel#v}
    [ "$actuel" = "$attendu" ] || prerequis_echec node "$debut" "toujours absent après reconstruction"
    refait=1
  done
  [ "$vu" -eq 1 ] || return 0
  if [ "$refait" -eq 1 ]; then prerequis_reconstruit node "$debut"; else prerequis_present node "$debut"; fi
}
prerequis_node_modules() {
  local i=0 dossier debut=$SECONDS vu=0 refait=0 ecart verif code_v phrases worktrees="" ligne
  [ -z "${RUN_ALL_ROOT+x}" ] || worktrees=${RUN_ALL_WORKTREES:-}
  while [ "$i" -lt "${#NPM_DOSSIER[@]}" ]; do
    dossier=${NPM_DOSSIER[$i]}; i=$((i + 1))
    [ -d "$dossier" ] || continue
    vu=1
    ecart=$(python3 -I -B "$LANCEUR_DIR/../tools/npm_lock_check.py" "$dossier" 2>&1) && continue
    # npm ci installe depuis npm-shrinkwrap.json avant package-lock.json et verifier ne le compare pas : refus ici, avant tout appel à npm (revue d'Argus B1)
    if [ -e "$dossier/npm-shrinkwrap.json" ]; then
      prerequis_echec node_modules "$debut" "conditions de npm ci non remplies : npm-shrinkwrap.json présent : $dossier/npm-shrinkwrap.json"
    fi
    verif=$(python3 -I -B -c "$PREREQ_PY_VERIF" "$LANCEUR_DIR/../tools" "$RACINE/$dossier" "$worktrees" 2>/dev/null); code_v=$?
    # échec fermé (revue d'Argus B2) : npm ci n'est admis que sur un code 0 et la ligne exacte « ok » ; une sortie vide ou un code non nul refuse
    if [ "$code_v" -ne 0 ] || [ -z "$verif" ]; then
      prerequis_echec node_modules "$debut" "conditions de npm ci non remplies : vérification impossible"
    fi
    if [ "$verif" != ok ]; then
      case "$verif" in
        worktree"$(printf '\t')"*|module"$(printf '\t')"*)   # pas un worktree lié, ou conditions illisibles : npm ci n'est pas admis ici, la commande est donnée comme avant (code 7)
          echo "run_all : --avant-poussee : dépendances npm à mettre en conformité (node_modules absent ou différent du verrou : $dossier)"
          if [ -d "$dossier/node_modules" ] && [ -n "$ecart" ]; then echo "  $ecart"; fi
          echo "run_all : lancer : cd $RACINE/$dossier && npm ci --no-audit --no-fund"
          prerequis_journal node_modules echec $((SECONDS - debut))
          echo "run_all : aucune suite lancée, aucun relevé écrit"
          rm -rf "$PREREQ_TMP"
          exit 7 ;;
      esac
      phrases=""
      while IFS= read -r ligne; do phrases="${phrases:+$phrases; }${ligne#*$(printf '\t')}"; done <<< "$verif"
      prerequis_echec node_modules "$debut" "conditions de npm ci non remplies : $phrases"
    fi
    prerequis_absent node_modules "node_modules absent ou différent du verrou : $dossier" "npm ci --no-audit --no-fund"
    prerequis_executer node_modules "$debut" "$(prerequis_borne 600)" "$RACINE/$dossier" "npm ci" npm ci --no-audit --no-fund
    python3 -I -B "$LANCEUR_DIR/../tools/npm_lock_check.py" "$dossier" >/dev/null 2>&1 || prerequis_echec node_modules "$debut" "toujours absent après reconstruction"
    refait=1
  done
  [ "$vu" -eq 1 ] || return 0
  if [ "$refait" -eq 1 ]; then prerequis_reconstruit node_modules "$debut"; else prerequis_present node_modules "$debut"; fi
}
prerequis_cle() {   # tools/ci_local.sh cle borné à 30 s : PREREQ_CODE_CLE, la sortie dans $PREREQ_TMP/image.out
  rm -f "$PREREQ_TMP/image.out.delai"
  ( cd "$RACINE" && python3 -I -B -c "$PREREQ_PY_BORNE" 30 "$PREREQ_TMP/image.out" bash tools/ci_local.sh cle ); PREREQ_CODE_CLE=$?
  [ ! -e "$PREREQ_TMP/image.out.delai" ] || PREREQ_CODE_CLE=delai
}
prerequis_image() {
  local debut=$SECONDS arbre contenu cle12="" motif='([0-9a-f]{12})'
  touche_masquage || return 0
  prerequis_cle
  case "$PREREQ_CODE_CLE" in
    0) prerequis_present image "$debut"; return 0 ;;
    3) prerequis_echec image "$debut" "Docker ne répond pas" "$PREREQ_TMP/image.out" ;;
    5) ;;
    delai) prerequis_echec image "$debut" "délai dépassé (30 s)" ;;
    *) prerequis_echec image "$debut" "bash tools/ci_local.sh cle en échec (code $PREREQ_CODE_CLE$(prerequis_cause_ci image "$PREREQ_CODE_CLE"))" "$PREREQ_TMP/image.out" ;;
  esac
  arbre=$(git rev-parse 'HEAD^{tree}' 2>/dev/null) || arbre=""
  contenu=$(cat "$PREREQ_TMP/image.out" 2>/dev/null)
  if [[ $contenu =~ $motif ]]; then cle12=${BASH_REMATCH[1]}; fi
  prerequis_absent image "image de la clé $cle12 absente pour l'arbre ${arbre:0:12}" "bash tools/ci_local.sh build"
  prerequis_executer image "$debut" "$(prerequis_borne 1800)" "$RACINE" "bash tools/ci_local.sh build" bash tools/ci_local.sh build
  prerequis_cle
  [ "$PREREQ_CODE_CLE" -eq 0 ] || prerequis_echec image "$debut" "toujours absent après reconstruction"
  prerequis_reconstruit image "$debut"
}
prerequis_avant_poussee() {   # dossier de données
  PREREQ_DONNEES=$1; PREREQ_PRESENTS=""; PREREQ_RECONSTRUIT=0; PREREQ_JOURNAL_DIT=0
  PREREQ_DEBUT=$(TZ=Europe/Paris date +%Y-%m-%dT%H:%M:%S)
  PREREQ_TMP=$(mktemp -d "${TMPDIR:-/tmp}/pmzilla-prerequis.XXXXXX") || { echo "run_all : dossier temporaire impossible"; exit 2; }
  prerequis_python
  prerequis_node
  prerequis_node_modules
  prerequis_image
  if [ "$PREREQ_RECONSTRUIT" -eq 0 ] && [ -n "$PREREQ_PRESENTS" ]; then echo "run_all : --avant-poussee : prérequis présents : $PREREQ_PRESENTS"; fi
  rm -rf "$PREREQ_TMP"
}
# Phase `base` of the pre-push run (change test-strategy-run-db-suites, design D2, D3, D5): every touched database test, its suite chosen or not, is played by tools/dbtest.sh on the
# throwaway database, never cut. A test skipped for want of a database, or not launched, is « non joué »: red record. A red is never inherited from main (rouge_dur).
# Called by avant_poussee only; reads and writes its variables. A doubtful selection plays the whole default list of tools/dbtest.sh. Replaces: the green verdict of a run
# whose touched database tests were skipped. Removal: with the pre-push run.
database_phase() {
  local script="$LANCEUR_DIR/../tools/dbtest.sh" line="" answer name suite other doubt=0 code_b=0 expected played skipped
  local default=() touched=() kept=() chosen=() left="" said=""
  if [ -f "$script" ]; then line=$(sed -n 's/^SUITES_PAR_DEFAUT=(\([^)]*\)).*/\1/p' "$script" | head -1); fi
  read -r -a default <<< "$line"
  if [ ${#default[@]} -eq 0 ]; then
    git cat-file -e main:tools/dbtest.sh 2>/dev/null || return 0   # no throwaway database in this repository
    echo "run_all : non joué : tests de base : liste de tools/dbtest.sh illisible"
    verdict=rouge; rouge_dur=1; return 0
  fi
  if [ "$complet" -eq 1 ] && [ "$code3_valide" -eq 0 ]; then doubt=1
  elif answer=$(python3 "$LANCEUR_DIR/../tools/select_suites.py" --range main...HEAD --root "$RACINE" --base-tests); then
    while IFS= read -r name; do
      [ -n "$name" ] || continue
      [[ "$name" =~ ^[A-Za-z0-9_]+(--[A-Za-z0-9_-]+)?$ ]] || { doubt=1; break; }
      touched+=("$name")
    done <<< "$answer"
  else doubt=1
  fi
  chosen=(${gardes_a[@]+"${gardes_a[@]}"} ${exigees_lancees[@]+"${exigees_lancees[@]}"} ${socle_lancees[@]+"${socle_lancees[@]}"})
  # every touched name is played, its suite chosen by the range selection or not: a touched database test is never dropped in silence
  if [ "$doubt" -eq 1 ]; then kept=("${default[@]}")
  else kept=(${touched[@]+"${touched[@]}"})
  fi
  for suite in "${default[@]}"; do
    case " ${kept[*]-} " in *" $suite "*) continue ;; esac
    for other in ${chosen[@]+"${chosen[@]}"}; do [ "$suite" != "$other" ] || { left="${left:+$left, }$suite"; break; }; done
  done
  for name in ${kept[@]+"${kept[@]}"}; do said="${said:+$said, }$name"; done
  echo "run_all : tests de base touchés : ${said:-aucun}"
  [ -z "$left" ] || echo "run_all : tests de base non touchés, laissés à la nuit : $left"
  [ ${#kept[@]} -gt 0 ] || return 0
  env -u CLAUDECODE -u DBTEST_RUN_ALL RUN_ALL_DUREES_SUITES_FICHIER="$tmp/durees-suites.tsv" RUN_ALL_PHASE=base bash "$script" "${kept[@]}" 2>&1 | tee "$tmp/base.out"; code_b=${PIPESTATUS[0]}
  [ "$code_b" -eq 0 ] || { verdict=rouge; rouge_dur=1; }
  for name in "${kept[@]}"; do
    suite=${name%%--*}; expected=0
    for other in "${kept[@]}"; do [ "${other%%--*}" != "$suite" ] || expected=$((expected + 1)); done
    played=$(awk -F'\t' -v s="$suite" '$1 == s && $2 == "base" { n++ } END { print n + 0 }' "$tmp/durees-suites.tsv" 2>/dev/null)
    if [ "${played:-0}" -lt "$expected" ]; then
      echo "run_all : non joué : $name : base jetable non démarrée (code $code_b)"
      verdict=rouge; rouge_dur=1; continue
    fi
    skipped=$(awk -v p="run_all : sauts faute de base : $name : " 'index($0, p) == 1 { n += substr($0, length(p) + 1) } END { print n + 0 }' "$tmp/base.out")
    if [ "$skipped" -gt 0 ]; then
      echo "run_all : non joué : $name : $skipped test(s) sauté(s) faute de base"
      verdict=rouge; rouge_dur=1
    fi
  done
}

# Preuve des appels de l'atelier (décision de l'auteur du 27/12, point 1), seulement quand workshop.version nomme une version (engine_commit) : la recherche des suites que le sélecteur a
# réellement chargée (chemin écrit par lui-même, SELECT_SUITES_SEARCH_PROOF) doit être celle de cette version, sinon le relevé est rouge. Remplace : rien. Retrait : avec workshop.version.
search_proof_line() {   # fichier de preuve : 0 prouvé ou aucune version nommée, 1 non prouvé
  [ -n "$engine_commit" ] || return 0
  local loaded="" head="run_all : recherche des suites : version ${engine_number:-inconnue}, commit $engine_commit"
  loaded=$(cat "$1" 2>/dev/null) || loaded=""
  if [ -z "$loaded" ]; then echo "$head : APPEL NON PROUVÉ : le sélecteur n'a chargé aucune recherche"; return 1; fi
  if ! [ "$loaded" -ef "$engine_lab/workshop-versions/$engine_commit/tools/suite_search.py" ]; then
    echo "$head : APPEL NON PROUVÉ : autre fichier chargé ($loaded)"; return 1
  fi
  echo "$head, fichier $loaded"
}
# La dérive des specifications, par l'outil de la même version, sur l'arbre poussé : une ligne, jamais dans le verdict. Même lecture que pm_drift_line (tools/portables_mac.sh) : seule la dernière
# ligne de l'outil, d'accord avec son code, vaut un calcul abouti. Arrêté à DRIFT_MAX_SECONDS. Remplace : rien. Retrait : avec workshop.version.
push_drift_line() {   # toujours 0
  [ -n "$engine_commit" ] || return 0
  local DRIFT_MAX_SECONDS=30 tool out rc last count="" head="run_all : dérive des specifications : version ${engine_number:-inconnue}, commit $engine_commit"
  tool="$engine_lab/workshop-versions/$engine_commit/tools/spec_drift.py"
  if [ ! -f "$tool" ]; then echo "$head : APPEL NON PROUVÉ : outil absent de la version"; return 0; fi
  out=$(cd "$RACINE" && python3 -I -c 'import os, signal, sys; signal.alarm(int(sys.argv[1])); os.execvp(sys.argv[2], sys.argv[2:])' \
    "$DRIFT_MAX_SECONDS" python3 -I -B -X utf8 "$tool" check </dev/null 2>/dev/null); rc=$?
  last=${out##*$'\n'}
  case "$rc:$last" in
    "0:spec_drift : aucun écart dans les parties lues") count=0 ;;
    "1:spec_drift : "*" écart(s)") count=${last#spec_drift : }; count=${count% écart(s)}; case "$count" in ''|0*|*[!0-9]*) count="" ;; esac ;;
  esac
  if [ -n "$count" ]; then echo "$head : écarts : $count"
  elif [ "$rc" -eq 142 ]; then echo "$head : APPEL NON PROUVÉ : durée maximale dépassée ($DRIFT_MAX_SECONDS s)"
  else echo "$head : APPEL NON PROUVÉ : contrôle sans résultat lisible (code $rc)"; fi
  return 0
}
avant_poussee() {
  local rouges_suites=() n_herites=0 n_nouveaux=0 rouge_dur=0 n_liste
  local branche etat_depart code_etat plafond donnees maison depart debut_iso arbre_depart base_commune brut nom_garde nom_suite selection code_sel complet=0
  local gardes_a=() gardes_codes="" lancees=() sortie_porte code_porte etat_porte="" masq_json="" verdict=vert
  local code_g code_p code_s arbre_fin etat_fin code_etat_fin dossier_releves fichier_releve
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
  prerequis_avant_poussee "$donnees"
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
  # Les suites : le sélecteur sur la plage ; code 3 ou échec : toutes les gardes tournent ; sous le code 3 d'une liste valide, les suites exigées sont celles de la liste, sinon toutes les suites du produit.
  # Code 3 (test-strategy-code3-touched-first, D2) : la liste du sélecteur se lit sur sa sortie standard seule ; l'erreur standard est imprimée, jamais lue.
  selection=$(SELECT_SUITES_SEARCH_PROOF="$tmp/search_loaded" python3 "$LANCEUR_DIR/../tools/select_suites.py" --range main...HEAD --root "$RACINE" 2> "$tmp/selection.err"); code_sel=$?
  printf '%s\n' "$selection"
  [ ! -s "$tmp/selection.err" ] || cat "$tmp/selection.err"
  search_proof_line "$tmp/search_loaded" || verdict=rouge
  local noms_selection=() code3_valide=0
  if [ "$code_sel" -eq 0 ] || [ "$code_sel" -eq 3 ]; then
    while IFS= read -r nom_suite; do [ -n "$nom_suite" ] && noms_selection+=("$nom_suite"); done < <(printf '%s\n' "$selection" | sed -n 's/^select_suites : \([^ ]*\) : .*/\1/p')
  fi
  if [ "$code_sel" -ne 0 ]; then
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
  echo "run_all : --avant-poussee : ${#gardes_a[@]} garde(s) des données réelles : ${gardes_a[*]:-aucune}"
  if [ ${#gardes_a[@]} -gt 0 ]; then
    env -u CLAUDECODE RUN_ALL_DUREES_SUITES_FICHIER="$tmp/durees-suites.tsv" RUN_ALL_PHASE=gardes bash "$LANCEUR_DIR/${0##*/}" "${gardes_a[@]}" > "$tmp/gardes.out" 2>&1; code_g=$?
    cat "$tmp/gardes.out"
    for nom_garde in "${gardes_a[@]}"; do
      code_p=$(code_de_garde "$nom_garde" "$tmp/gardes.out" "$code_g")
      gardes_codes="${gardes_codes:+$gardes_codes,}$nom_garde:$code_p"
      [ "$code_p" -eq 0 ] || verdict=rouge
    done
  fi
  # La plage de la branche, commit par commit (secrets, noms, identifiants), avant la poussée (décision de l'auteur du 23/12 : mesuré sous 10 s, 1 à 3 s pour 7 à 29 commits,
  # 14 s pour 47). Tout code non nul (trouvaille, liste indisponible, plage illisible) rend rouge, sauf 124 : au-delà de SCAN_LIMIT_S l'outil est arrêté (son groupe), sans rouge,
  # et la plage est notée pour la passe (tools/portables_mac.sh) ; une note impossible rend rouge. Remplace : rien. Retrait : avec l'outil.
  if [ -f "$LANCEUR_DIR/../tools/range_scan.py" ]; then
    local SCAN_LIMIT_S=10
    python3 -I -c '
import os, signal, subprocess, sys
process = subprocess.Popen(sys.argv[2:], start_new_session=True)
try:
    code = process.wait(timeout=int(sys.argv[1]))
except subprocess.TimeoutExpired:
    os.killpg(process.pid, signal.SIGKILL)
    process.wait()
    sys.exit(124)
sys.exit(code if code >= 0 else 1)
' "$SCAN_LIMIT_S" python3 -I "$LANCEUR_DIR/../tools/range_scan.py" HEAD --repo "$RACINE"; code_p=$?
    if [ "$code_p" -eq 124 ]; then
      if mkdir -p "$donnees/ci" 2>/dev/null && printf '%s\t%s\t%s\n' "$(git rev-parse refs/remotes/origin/main)" "$(git rev-parse HEAD)" "$branche" >> "$donnees/ci/range_scan-pending.tsv"; then
        echo "run_all : range_scan arrêté au-delà de $SCAN_LIMIT_S s : sans rouge, la passe le joue"
      else
        echo "run_all : range_scan arrêté au-delà de $SCAN_LIMIT_S s et plage impossible à noter pour la passe"
        verdict=rouge
      fi
    elif [ "$code_p" -ne 0 ]; then verdict=rouge
    fi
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
  # (b) Les suites du produit (test-strategy-fill-removal) : les suites EXIGÉES (celles du sélecteur, sous le code 3 la liste des suites touchées ; toutes en exécution complète), les protectrices et le plancher, chacune en entier après les gardes ;
  # aucune autre suite du produit n'est lancée ; la porte est rouge si une suite exigée n'a pas tourné en entier. Jamais une garde ici.
  local tout=() exigees=() exigees_lancees=()
  for dossier in tests/*/; do
    ls "$dossier"test_*.py >/dev/null 2>&1 || continue
    tout+=("$(basename "$dossier")")
  done
  for nom_suite in ${SHELL_NOM[@]+"${SHELL_NOM[@]}"} ${NPM_NOM[@]+"${NPM_NOM[@]}"}; do tout+=("$nom_suite"); done
  # Code 3 (D3) : la liste n'est crue que si elle passe les contrôles, dans l'ordre du tableau du design (un seul constat, le premier cas qui tient) ; sinon l'exécution complète.
  # La liste des protectrices (design D7) : union du sommet (HEAD, obligatoire) et de la base (main, facultative) ; code 1 : absente ou illisible au sommet. Remplit protectrices.
  local protectrices=() nom_prot
  lire_protectrices() {
    local texte_base texte_sommet ligne
    texte_sommet=$(git cat-file blob "HEAD:tests/suites_protectrices.txt" 2>/dev/null) || return 1
    texte_base=$(git cat-file blob "main:tests/suites_protectrices.txt" 2>/dev/null) || texte_base=""
    while IFS= read -r ligne || [ -n "$ligne" ]; do
      nom_prot=${ligne%%#*}; nom_prot=${nom_prot%%:*}; nom_prot=${nom_prot//[[:space:]]/}
      [ -z "$nom_prot" ] || protectrices+=("$nom_prot")
    done <<< "$texte_sommet
$texte_base"
  }
  if [ "$code_sel" -eq 3 ]; then
    local cause_doute="" lue_prot trouvee
    if ! printf '%s\n' "$selection" | grep -q '^select_suites : exécution complète requise : '; then
      cause_doute="code 3 sans ligne d'exécution complète"
    fi
    if [ -z "$cause_doute" ]; then
      for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do
        trouvee=0
        for nom_suite in ${noms_selection[@]+"${noms_selection[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || trouvee=1; done
        [ "$trouvee" -eq 1 ] || { cause_doute="code 3 : garde absente de la liste : $nom_garde"; break; }
      done
    fi
    if [ -z "$cause_doute" ]; then
      # D7 : absente ou illisible au sommet : le nom du fichier.
      if lire_protectrices; then
        for nom_prot in ${protectrices[@]+"${protectrices[@]}"}; do
          lue_prot=0; trouvee=0
          for nom_suite in ${noms_selection[@]+"${noms_selection[@]}"}; do [ "$nom_suite" != "$nom_prot" ] || trouvee=1; done
          for nom_suite in ${tout[@]+"${tout[@]}"}; do [ "$nom_suite" != "$nom_prot" ] || lue_prot=1; done
          if [ "$trouvee" -eq 0 ] || [ "$lue_prot" -eq 0 ]; then cause_doute="code 3 : suite protectrice absente de la liste : $nom_prot"; break; fi
        done
      else
        cause_doute="code 3 : suite protectrice absente de la liste : suites_protectrices.txt"
      fi
    fi
    if [ -z "$cause_doute" ]; then
      for nom_suite in ${noms_selection[@]+"${noms_selection[@]}"}; do
        lue_prot=0
        for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"} ${tout[@]+"${tout[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || lue_prot=1; done
        [ "$lue_prot" -eq 1 ] || { cause_doute="code 3 : suite inconnue dans la liste : $nom_suite"; break; }
      done
    fi
    if [ -n "$cause_doute" ]; then echo "run_all : $cause_doute : exécution complète"; else code3_valide=1; fi
  fi
  if [ "$complet" -eq 1 ] && [ "$code3_valide" -eq 0 ]; then exigees=(${tout[@]+"${tout[@]}"}); else exigees=(${noms_selection[@]+"${noms_selection[@]}"}); fi
  # Sous le code 0, les protectrices s'ajoutent aux exigées (test-strategy-fill-removal, D1) ; liste illisible au sommet ou nom sans suite : toutes les suites du produit.
  if [ "$code_sel" -eq 0 ]; then
    local protectrice_introuvable="" connue
    if lire_protectrices; then
      for nom_prot in ${protectrices[@]+"${protectrices[@]}"}; do
        connue=0
        for nom_suite in ${tout[@]+"${tout[@]}"}; do [ "$nom_suite" != "$nom_prot" ] || connue=1; done
        [ "$connue" -eq 1 ] || { protectrice_introuvable=$nom_prot; break; }
      done
    else
      protectrice_introuvable=suites_protectrices.txt
    fi
    if [ -n "$protectrice_introuvable" ]; then
      echo "run_all : suite protectrice introuvable : $protectrice_introuvable : exécution complète"
      exigees=(${tout[@]+"${tout[@]}"})
    else
      exigees+=(${protectrices[@]+"${protectrices[@]}"})
    fi
  fi
  : > "$tmp/exigees"
  for nom_suite in ${exigees[@]+"${exigees[@]}"}; do
    voulue=1
    for nom_garde in ${toutes_gardes[@]+"${toutes_gardes[@]}"}; do [ "$nom_suite" != "$nom_garde" ] || voulue=0; done
    grep -qx -- "$nom_suite" "$tmp/exigees" 2>/dev/null && voulue=0
    [ "$voulue" -eq 0 ] || { printf '%s\n' "$nom_suite" >> "$tmp/exigees"; exigees_lancees+=("$nom_suite"); }
  done
  if [ "$code3_valide" -eq 1 ]; then
    local liste_mode=""
    for nom_suite in ${exigees_lancees[@]+"${exigees_lancees[@]}"}; do liste_mode="${liste_mode:+$liste_mode, }$nom_suite"; done
    echo "run_all : code 3 : ${#exigees_lancees[@]} suite(s) touchée(s) exigée(s) : ${liste_mode:-aucune}"
  fi
  # Le plancher (test-strategy-escapes, design D3) : sous le code 0 du sélecteur et sous une liste valide du code 3, les suites du plancher effectif absentes de la sélection s'ajoutent aux exigées (jamais coupées, après les gardes) ; sous une réponse douteuse
  # (exécution complète), rien (tout est exigé) ; `echappements.py socle` absent ou en échec : la liste entière de main (fermé par défaut). Une suite du plancher rouge alors que le sélecteur ne l'avait pas choisie est une prise (<donnees>/echappements/socle.tsv).
  local socle_lancees=() socle_noms=() socle_calcule=0 socle_texte="" socle_json="" socle_nom socle_liste=""
  if [ "$complet" -eq 0 ] || [ "$code3_valide" -eq 1 ]; then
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
    # Les balayages du dépôt entier (dont UnSeulEcrivain) tournent à chaque poussée (R-20261221-54 (2), B1 d'Argus) : jamais retirés par le plancher calculé (sans mesure, 14 jours, budget, calcul impossible), jamais reportés par le sélecteur ; un balayage rouge rend la poussée rouge.
    case " ${socle_noms[*]-} " in *" run_all_balayages "*) ;; *) socle_noms+=("run_all_balayages") ;; esac
    case " ${socle_noms[*]-} " in *" laid_copies "*) ;; *) socle_noms+=("laid_copies") ;; esac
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
  lancees=(${exigees_lancees[@]+"${exigees_lancees[@]}"} ${socle_lancees[@]+"${socle_lancees[@]}"})
  : > "$tmp/echecs.branche"; : > "$tmp/heritees.tsv"; : > "$tmp/produit.out"
  code_p=0
  # Les suites exigées d'abord, puis le plancher ; une exigée rouge passe par la relance sur la base (rouge hérité ou nouveau).
  if [ ${#exigees_lancees[@]} -gt 0 ]; then
    env -u CLAUDECODE RUN_ALL_DUREES_SUITES_FICHIER="$tmp/durees-suites.tsv" RUN_ALL_PHASE=exigees RUN_ALL_ECHECS_FICHIER="$tmp/echecs.branche" bash "$LANCEUR_DIR/${0##*/}" "${exigees_lancees[@]}" 2>&1 | tee -a "$tmp/produit.out"; code_e=${PIPESTATUS[0]}
    [ "$code_e" -eq 0 ] || { code_p=$code_e; echo "run_all : une suite exigée n'a pas tourné en entier ou est rouge : porte rouge"; }
  fi
  for nom_suite in ${socle_lancees[@]+"${socle_lancees[@]}"}; do   # une suite à la fois : la prise nomme la suite rouge
    env -u CLAUDECODE RUN_ALL_DUREES_SUITES_FICHIER="$tmp/durees-suites.tsv" RUN_ALL_PHASE=exigees bash "$LANCEUR_DIR/${0##*/}" "$nom_suite" 2>&1 | tee -a "$tmp/produit.out"; code_s=${PIPESTATUS[0]}   # sortie dans produit.out : une suite du plancher verte n'y est jamais comptée rouge ; code_p (exigée) n'est jamais écrasé
    if [ "$code_s" -ne 0 ]; then
      verdict=rouge; echo "run_all : une suite du plancher est rouge : $nom_suite (prise)"
      # la ligne du jour (socle.tsv, trois colonnes) et sa jumelle datée à la seconde (socle-instants.tsv, instant ISO de Paris avec décalage) : la prise n'est dite qu'à un seul rapport du matin
      ( mkdir -p "$donnees/echappements" && instant_prise=$(TZ=Europe/Paris date +%Y-%m-%dT%H:%M:%S%z) && instant_prise="${instant_prise:0:22}:${instant_prise:22}" \
        && printf '%s\t%s\t%s\n' "${instant_prise:0:10}" "$nom_suite" "${arbre_depart:0:12}" >> "$donnees/echappements/socle.tsv" \
        && printf '%s\t%s\t%s\n' "$instant_prise" "$nom_suite" "${arbre_depart:0:12}" >> "$donnees/echappements/socle-instants.tsv" ) 2>/dev/null || true
    fi
  done
  database_phase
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
  push_drift_line
  # Le relevé : écrit ici et seulement ici, d'un bloc, lisible du seul propriétaire ; rien quand l'arbre de HEAD ou le worktree a changé depuis le départ.
  arbre_fin=$(git rev-parse 'HEAD^{tree}' 2>/dev/null) || arbre_fin=""
  etat_fin=$(git status --porcelain 2>/dev/null); code_etat_fin=$?
  if [ "$arbre_fin" != "$arbre_depart" ] || [ "$code_etat_fin" -ne 0 ] || [ -n "$etat_fin" ]; then
    echo "run_all : relevé avant poussée non écrit (arbre non propre ou changé pendant le lancement)"
    exit 1
  fi
  dossier_releves="$donnees/ci/avant-poussee"
  fichier_releve="$dossier_releves/$arbre_depart.json"
  local liste_lancees
  liste_lancees=$(IFS=,; printf '%s' "${lancees[*]-}")
  if ( umask 077; mkdir -p "$dossier_releves" \
       && python3 -I -c '
import json, sys
a = sys.argv[1:]
def liste(t):
    return [x for x in t.split(",") if x]
gardes = [{"suite": s, "code": int(c)} for s, c in (x.rsplit(":", 1) for x in liste(a[5]))]
masquage = None if a[7] == "" else json.loads(a[7])
heritees = []
for ligne in open(a[8], encoding="utf-8").read().splitlines():
    suite, test, genre = ligne.split("\t")
    if not heritees or heritees[-1]["suite"] != suite:
        heritees.append({"suite": suite, "tests": []})
    heritees[-1]["tests"].append({"test": test, "genre": genre})
print(json.dumps({"format": 2, "arbre": a[0], "base": a[1], "debut": a[2], "duree_s": int(a[3]), "gardes": gardes,
                  "produit": {"lancees": liste(a[6]), "coupees": []}, "masquage": masquage, "heritees": heritees, "verdict": a[4],
                  "branche": a[9], "categorie": a[10]}, ensure_ascii=False, indent=2))
' "$arbre_depart" "$base_commune" "$debut_iso" "$(( $(date +%s) - depart ))" "$verdict" "$gardes_codes" "$liste_lancees" "$masq_json" "$tmp/heritees.tsv" "$branche" "$(categorie_plage)" > "$dossier_releves/.$arbre_depart.json.tmp.$$" ) 2>/dev/null \
     && mv "$dossier_releves/.$arbre_depart.json.tmp.$$" "$fichier_releve" 2>/dev/null; then
    # Durées par suite (mesure seulement) : ci/avant-poussee-suites/<arbre>.json (dossier voisin : celui du relevé ne contient que <arbre>.json), écrit après le relevé, vert ou rouge ; une panne d'écriture ne change ni le relevé ni le code.
    local dossier_suites="$donnees/ci/avant-poussee-suites" dossier_suites_tmp
    dossier_suites_tmp="$donnees/ci/avant-poussee-suites/.$arbre_depart.json.tmp.$$"
    ( umask 077; mkdir -p "$dossier_suites" && python3 -I -c '
import json, sys, time
arbre, source = sys.argv[1:3]
suites = []
for ligne in open(source, encoding="utf-8").read().splitlines():
    suite, phase, debut, secondes, code = ligne.split("\t")
    suites.append({"suite": suite, "phase": phase, "debut": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(debut))), "duree_s": float(secondes), "code": int(code)})
print(json.dumps({"format": 1, "arbre": arbre, "suites": suites}, ensure_ascii=False, indent=2))
' "$arbre_depart" "$tmp/durees-suites.tsv" > "$dossier_suites_tmp" \
      && mv "$dossier_suites_tmp" "$dossier_suites/$arbre_depart.json" ) 2>/dev/null || rm -f "$dossier_suites_tmp" 2>/dev/null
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
# seul ce lanceur-ci (celui que avant_poussee ou sa relance a démarré) y écrit, par failed_tests_line.
ECHECS_FICHIER=${RUN_ALL_ECHECS_FICHIER:-}
unset RUN_ALL_ECHECS_FICHIER

# Durée de chaque suite dans le relevé avant poussée (run-all-suite-durations, mesure seulement : ni seuil, ni coupure, ni changement d'ordre) : le lancement avant poussée donne à
# chacun des lanceurs qu'il démarre un fichier (RUN_ALL_DUREES_SUITES_FICHIER) et sa phase (RUN_ALL_PHASE : gardes ou exigees) ; noter_suite y ajoute une ligne
# « suite<TAB>phase<TAB>début (secondes depuis 1970)<TAB>secondes<TAB>code » ; les deux variables sont lues ici une fois puis retirées de l'environnement, donc de toute suite.
DUREES_SUITES_FICHIER=${RUN_ALL_DUREES_SUITES_FICHIER:-}
PHASE_SUITES=${RUN_ALL_PHASE:-}
unset RUN_ALL_DUREES_SUITES_FICHIER RUN_ALL_PHASE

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

# Lanceur simple (D6) : hors base jetable, les variables de connexion de Mothra sont retirées à toutes les suites, pas seulement à la suite npm.
if [ "$SIMPLE" -eq 1 ] && [ -z "${DBTEST_PORT:-}" ]; then
  while IFS= read -r nom_variable; do
    [ -n "$nom_variable" ] && RETRAIT+=(-u "$nom_variable")
  done < <(compgen -e MOTHRA_DB_)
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
  ci_local_base:shell        # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; attentes bornées sur de vrais processus de fond ; cas d'interruption (kill -INT puis une seconde)
  ci_local_e2e:shell         # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; attentes de la file
  ci_local_index:shell       # séparée de ci_local (R-20261204-16) : même faux Docker et même disposition temporaire du dossier de données du laboratoire ; places typées tenues par de vrais processus, cle en dernier
  run_worktree:shell         # fenêtres de 10 s sans pid lues sur l'horloge réelle
  post-commit:shell          # sondage borné du fichier d'appels : 30 tours de 0,1 s
)

# Le découpage des suites shell en morceaux parallèles (R-139 : tableau MORCEAUX, morceaux_de, SU_MORC, afficher_morceaux, option --chunks de tools/suite_order.py) est retiré
# avec la seule suite qui l'utilisait, finish_branch (B9, finish-single-b7-b9, décisions de l'auteur R-20261105-32 Q2 (b) et R-20261105-33 Q2 bis (a)). Chaque suite
# tourne sans FINISH_MORCEAU : le lanceur retire la variable de l'appelant avec les réglages du moteur. Remplace : ce découpage ; retrait : permanent.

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

# One test file of the npm suite (change test-strategy-run-db-suites, design D4): the files of <folder>/server/test/db named by « <suite>--<file> », one per line. Only on the throwaway
# database (DBTEST_PORT): elsewhere the name stays unknown (code 5). Replaces: nothing.
npm_files() {   # suite folder
  local n file LC_ALL=C
  [ -n "${DBTEST_PORT:-}" ] || return 0
  voulue "$1" && return 0
  for n in ${NOMS[@]+"${NOMS[@]}"}; do
    case "$n" in "$1"--*) file=${n#"$1"--}; [[ "$file" =~ ^[A-Za-z0-9_-]+$ ]] && [ -f "$2/server/test/db/$file.test.ts" ] && printf '%s\n' "$file" ;; esac
  done
  return 0
}

# Phase `base` (same change, D3): each skip for want of a database is counted and said under the requested name, for the pre-push run that started this launcher.
say_database_skips() {   # suite genre output
  local n asked="$1" count pattern
  for n in ${NOMS[@]+"${NOMS[@]}"}; do case "$n" in "$1"--*) asked=$n; break ;; esac; done
  if [ "$2" = python ]; then pattern="skipped ['\"].*(base jetable absente|pas de base jetable)"
  else pattern='[^[:space:]].*# (SKIP )?[^#]*(base jetable absente|pas de base jetable)'; fi
  count=$(printf '%s\n' "$3" | LC_ALL=C grep -cE "$pattern")
  [ "$count" -eq 0 ] || echo "run_all : sauts faute de base : $asked : $count"
}

SAUTEES_MAC=()
retenue() {   # nom genre : la suite est-elle lancée selon --portable / --mac ? (sans option, toujours) ; note les suites sautées
  local entree dans=1
  [ -z "$MODE" ] && [ "$FILTRE_MAC" -eq 0 ] && return 0
  for entree in ${LISTE_MAC[@]+"${LISTE_MAC[@]}"}; do [ "$entree" = "$1:$2" ] && dans=0; done
  if [ "$FILTRE_MAC" -eq 1 ]; then return $dans; fi   # T2 : toute la passe Mac d'un --staged complet de session, sans l'empreinte Mac
  if [ "$MODE" = mac ]; then
    for entree in ${LISTE_BOTH[@]+"${LISTE_BOTH[@]}"}; do [ "$entree" = "$1:$2" ] && dans=0; done
    return $dans
  fi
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
  voulue "$nom" || [ -n "$(npm_files "$nom" "$dossier")" ] || continue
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

# Réglages du moteur (ce qui appartient à ce lanceur), aucun exporté. Ils sont d'abord retirés : une valeur laissée dans l'environnement de l'appelant
# ne tient pas lieu d'une ligne oubliée, et un lanceur démarré par une suite n'hérite de rien. FINISH_MORCEAU de l'appelant : retiré, aucune suite ne le reçoit.
unset ENGINE_LABEL ENGINE_OVERLAP_VARIABLE ENGINE_ORDER_TOOL ENGINE_PYTHON_PATH ENGINE_SKIP_PHASE ENGINE_SKIP_REPORT \
  ENGINE_COUNT_LINE ENGINE_FAILURE_LINE ENGINE_SKIP_LINE ENGINE_NAMED_FAILURE FINISH_MORCEAU
ENGINE_LABEL=run_all
ENGINE_OVERLAP_VARIABLE=RUN_ALL_OVERLAP
ENGINE_ORDER_TOOL="$LANCEUR_DIR/../tools/suite_order.py"
ENGINE_PYTHON_PATH="$RACINE/tools"
ENGINE_SKIP_PHASE=base
ENGINE_SKIP_REPORT=say_database_skips
ENGINE_COUNT_LINE='^\([0-9][0-9]*\) réussis, \([0-9][0-9]*\) échec.*'
ENGINE_FAILURE_LINE='^(ECHEC|ÉCHEC|not ok)'
ENGINE_SKIP_LINE='^saut :'
ENGINE_NAMED_FAILURE='^échec nommé : '

# Fonctions du lanceur simple, à la place de celles du moteur : même noms pour ce que le reste du lanceur appelle, une suite à la fois dans l'ordre déclaré.
define_simple_launcher() {
  simple_pid=""
  prepare_overlap() { :; }
  order_starts() { :; }
  observer_concurrence() { :; }
  prepare_uv_environments() { :; }
  horloge() { printf '%s' "$(( $(date +%s) * 1000 ))"; }
  duree() { printf '%d,%d' $(( $1 / 1000 )) $(( ($1 % 1000) / 100 )); }
  duree_point() { printf '%d.%d' $(( $1 / 1000 )) $(( ($1 % 1000) / 100 )); }
  arreter_suites() { [ -z "$simple_pid" ] || kill -TERM -- "-$simple_pid" >/dev/null 2>&1; }
  interrompre() {   # signal
    trap '' INT TERM
    arreter_suites
    rm -rf "$RUN"
    trap - EXIT; trap - "$1"
    kill -s "$1" $$
  }
  simple_count() {   # text sed-pattern group: last matching count, digits only, 9 at most ; empty when unreadable
    local value
    value=$(printf '%s\n' "$1" | LC_ALL=C sed -n "s/$2/\\$3/p" | tail -1)
    case "$value" in ''|*[!0123456789]*|??????????*) return 0 ;; esac
    printf '%s' "$((10#$value))"
  }
  simple_start() {   # index: the suite in its own process group, output in $RUN/sortie.<index>
    local i=$1 test_ids word
    mkdir "$RUN/tmp.$i"
    set -m
    if [ "${SU_GENRE[$i]}" = python ]; then
      test_ids=$(ids_de_suite "${SU_NOM[$i]}")
      if [ -n "$test_ids" ]; then
        # shellcheck disable=SC2086
        env ${RETRAIT[@]+"${RETRAIT[@]}"} PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" PYTHONPATH="${SU_CHEMIN[$i]}:$RACINE/tools${PYTHONPATH:+:$PYTHONPATH}" \
          uv run $DEPS python -W ignore -m unittest $test_ids >"$RUN/sortie.$i" 2>&1 &
      else
        # shellcheck disable=SC2086
        env ${RETRAIT[@]+"${RETRAIT[@]}"} PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" \
          uv run $DEPS python -W ignore -m unittest discover -s "${SU_CHEMIN[$i]}" >"$RUN/sortie.$i" 2>&1 &
      fi
    elif [ "${SU_GENRE[$i]}" = npm ]; then
      (
        for word in ${RETRAIT[@]+"${RETRAIT[@]}"}; do [ "$word" = -u ] || unset -v "$word" || exit 1; done
        lancer_corps_npm
      ) >"$RUN/sortie.$i" 2>&1 &
    else
      env ${RETRAIT[@]+"${RETRAIT[@]}"} PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" \
        "${SU_INTERP[$i]}" "${SU_CHEMIN[$i]}" >"$RUN/sortie.$i" 2>&1 &
    fi
    simple_pid=$!
    set +m
  }
  boucle_des_suites() {
    local label code output passed failed count skipped verdict start_ms
    shown=0
    while [ "$shown" -lt "$NB" ]; do
      i=$shown
      label=${SU_NOM[$i]}
      [ "${SU_GENRE[$i]}" = python ] || label="$label (${SU_GENRE[$i]})"
      if [ "${SU_ABSENT[$i]}" = 1 ]; then
        printf "%-22s %5s tests · %s\n" "$label" "?" "ÉCHEC : suite absente : ${SU_CHEMIN[$i]}"
        suites=$((suites + 1)); echecs=$((echecs + 1)); echouees+=("$label (absente)")
        shown=$((shown + 1)); continue
      fi
      [ "${SU_GENRE[$i]}" != npm ] || npm_lancees=$((npm_lancees + 1))
      start_ms=$(horloge)
      simple_start "$i"
      { wait "$simple_pid"; code=$?; } 2>/dev/null
      kill -KILL -- "-$simple_pid" >/dev/null 2>&1   # descendants left behind by the suite
      simple_pid=""
      MS=$(( $(horloge) - start_ms )); [ "$MS" -ge 0 ] || MS=0
      LENTES="$LENTES$MS"$'\t'"$i"$'\t'"$label"$'\n'
      output=$(cat "$RUN/sortie.$i" 2>/dev/null)
      if [ "${SU_GENRE[$i]}" = python ]; then
        passed=$(simple_count "$output" '^Ran \([0-9][0-9]*\) test.*' 1); failed=0; [ "$code" -eq 0 ] || failed=1
        skipped=$(simple_count "$output" '^OK (.*skipped=\([0-9][0-9]*\).*' 1); sautes_python=$((sautes_python + ${skipped:-0}))
      else
        passed=$(simple_count "$output" "$ENGINE_COUNT_LINE" 1); failed=$(simple_count "$output" "$ENGINE_COUNT_LINE" 2)
        skipped=$(printf '%s\n' "$output" | grep -c -e "$ENGINE_SKIP_LINE")
        if [ "${SU_GENRE[$i]}" = npm ]; then sautes_npm=$((sautes_npm + skipped)); else sautes_shell=$((sautes_shell + skipped)); fi
      fi
      count=${passed:-0}; [ "${SU_GENRE[$i]}" = python ] || count=$((count + ${failed:-0}))
      suites=$((suites + 1)); total=$((total + count))
      # Green only with code 0, a readable count, no failure and at least one test run.
      if [ "$code" -eq 0 ] && [ -n "$passed" ] && [ "${failed:-1}" -eq 0 ] && [ "$count" -gt 0 ]; then
        printf "%-22s %5s tests · %s\n" "$label" "$count" "OK · $(duree "$MS") s"
      else
        verdict="ÉCHEC (code $code)"
        [ "$count" -gt 0 ] || verdict="$verdict : aucun test compté"
        printf "%-22s %5s tests · %s\n" "$label" "$count" "$verdict · $(duree "$MS") s"
        printf '%s\n' "$output" | tail -30 | sed 's/^/    /'
        echecs=$((echecs + 1)); echouees+=("$label")
      fi
      shown=$((shown + 1))
    done
  }
}

# Moteur du lanceur, chargement : ici, dans ce processus (il ne définit que des fonctions), depuis le chemin trouvé après le gel.
# Les fonctions du moteur sont d'abord retirées : une fonction exportée dans l'environnement ne tient pas lieu d'une fonction absente du fichier.
engine_functions="engine_refuse_setting engine_is_word engine_is_identifier engine_setting_usable engine_check_settings descend_de_ce_lanceur observer_concurrence arreter_suites interrompre ligne garder_rouge horloge duree duree_point noter_suite
  start_suite list_failures failed_tests_line show_suite serie_peut_partir prepare_uv_environments prepare_overlap
  order_starts boucle_des_suites"
unset -f $engine_functions
engine_loaded=0
if [ "$SIMPLE" -eq 1 ]; then
  define_simple_launcher
  engine_loaded=1
elif [ -r "$engine_file" ] && . "$engine_file"; then
  engine_loaded=1
  for function_name in $engine_functions; do declare -F "$function_name" >/dev/null || engine_loaded=0; done
fi
if [ "$engine_loaded" -eq 0 ]; then
  echo "run_all : moteur introuvable ou illisible (suite_engine.sh)"
  exit 2
fi

# Mode de chevauchement de chaque suite (D2) : SU_CHEV vaut 1 pour une entrée en série de mode « chevauche », SU_SANS 1 pour une suite de la liste
# SANS_CHEVAUCHEMENT. RUN_ALL_OVERLAP=0 coupe le chevauchement ; toute autre valeur, ou aucune, le laisse.
SU_CHEV=(); SU_SANS=()
prepare_overlap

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
if [ "$SIMPLE" -eq 1 ]; then JOURNAL_COMPLETS=""; EMPREINTE=""; fi   # lanceur simple : ni journal, ni empreinte (l'empreinte précédente a déjà été retirée)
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

order_starts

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

trap 'rm -rf "$RUN"; presence_retirer' EXIT
trap 'interrompre INT' INT
trap 'interrompre TERM' TERM

total=0; ignores=0; suites=0; echecs=0; echouees=(); sautes_python=0; sautes_shell=0; sautes_npm=0; npm_lancees=0

# Sortie des suites rouges gardée (R-20261101-01, Q136 (a)) : le texte de chaque suite rouge est accumulé ici, puis écrit une fois en fin de passage
# rouge (ecrire_rouges). Aucune valeur sensible n'est ajoutée : la sortie que la suite a produite, sous son nom, son verdict, la date et le mode.
ROUGES_TEXTE=""

DEBUT_TOTAL=$(horloge)
DATE_DEBUT=$(date +%Y-%m-%dT%H:%M:%S)
IDENTIFIANT="$DATE_DEBUT-$$"
if [ "$SESSION_SPLIT" -eq 1 ]; then GENRE="filtré"; [ "$CIBLE" -eq 0 ] || GENRE="ciblé"   # session (T2) : jamais « complet » (ni journal des runners complets)
elif [ "$CIBLE" -eq 1 ] && [ "$ECRIRE_CIBLEE" -eq 1 ]; then GENRE="ciblé"; elif [ ${#NOMS[@]} -eq 0 ] && [ -z "$MODE" ]; then GENRE="complet"; else GENRE="filtré"; fi
POSTE="espace"
if [ "$(cd "$(git rev-parse --git-dir 2>/dev/null)" 2>/dev/null && pwd -P)" != "$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P)" ]; then POSTE="worktree"; fi
presence_creer "$GENRE"   # ce lancement est présent pour les lancements complets en cours (D4), jusqu'à sa sortie
LENTES=""; RANG=0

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
  local file files=()
  while IFS= read -r file; do [ -z "$file" ] || files+=("test/db/$file.test.ts"); done < <(npm_files "$nom" "$dossier")
  if [ ${#files[@]} -gt 0 ]; then ( cd -P "$dossier/server" && node --test --test-concurrency=1 "${files[@]}" ) 2>&1 | tee "$sortie_npm"
  else ( cd "$dossier" && npm test ) 2>&1 | tee "$sortie_npm"; fi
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

lancer_corps_npm() {
        for mot_retrait in ${RETRAIT[@]+"${RETRAIT[@]}"}; do [ "$mot_retrait" = -u ] || unset "$mot_retrait"; done
        # Les variables de connexion du serveur de Mothra (MOTHRA_DB_*) ne passent, comme celles du lab, que dans le passage de la base jetable.
        if [ -z "${DBTEST_PORT:-}" ]; then
          for mot_retrait in $(compgen -e MOTHRA_DB_); do unset "$mot_retrait"; done
        fi
        unset FINISH_MORCEAU
        export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$RUN/tmp.$i" npm_config_offline=true npm_config_audit=false npm_config_fund=false \
               npm_config_update_notifier=false npm_config_progress=false NO_COLOR=1 NODE_DISABLE_COLORS=1
        corps_suite_npm "${SU_CHEMIN[$i]}" "${SU_NOM[$i]}"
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
if [ "$TACHES" -gt 1 ] && [ "$NB" -gt 1 ]; then prepare_uv_environments; fi

boucle_des_suites

# A display loop dropped part way (an arithmetic error discards the whole while) must not end green: every suite not displayed is a failure.
if [ "$shown" -lt "$NB" ]; then
  arreter_suites
  while [ "$shown" -lt "$NB" ]; do
    echo "run_all : ÉCHEC : suite jamais affichée : ${SU_NOM[$shown]}"
    echouees+=("${SU_NOM[$shown]} (jamais affichée)")
    suites=$((suites + 1)); echecs=$((echecs + 1)); shown=$((shown + 1))
  done
fi

# Chaque suite retenue doit avoir été comptée : un moteur qui en oublie une ne finit jamais vert (D5, étape 3b).
if ! [ "$suites" -eq "$NB" ] 2>/dev/null; then
  echo "run_all : ÉCHEC : $suites suite(s) comptée(s) pour $NB demandée(s)"
  echouees+=("suites non comptées"); echecs=$((echecs + 1))
  if ! [ "$suites" -gt 0 ] 2>/dev/null; then exit 1; fi
fi

if [ "$suites" -gt 0 ]; then
  [ -z "$DUREES_PANNE" ] || echo "run_all : durées non enregistrées ($DUREES_PANNE)"
  echo "Suites les plus lentes :"
  printf '%s' "$LENTES" | sort -t $'\t' -k1,1nr -k2,2n | head -10 | while IFS=$'\t' read -r ms_lente rang_lente etiquette_lente; do
    printf '  %s s  %s\n' "$(duree "$ms_lente")" "$etiquette_lente"
  done
  # Repère (reduire-gestes-auteur-preuve-courte, D8) : une ligne par suite au-delà de REPERE_LENTEUR (450 s, fixe), quel que soit RUN_ALL_SUITE_TIMEOUT ;
  # jamais de changement de verdict ni de code. RUN_ALL_DELAI_DEFAUT : réservé aux tests (le repère devient la moitié de la valeur donnée) ; sans lui, le repère est REPERE_LENTEUR (450 s).
  if [ -n "${RUN_ALL_DELAI_DEFAUT-}" ]; then REPERE_S=$(( RUN_ALL_DELAI_DEFAUT / 2 )); else REPERE_S=$REPERE_LENTEUR; fi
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
