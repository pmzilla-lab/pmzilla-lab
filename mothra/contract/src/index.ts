// Public entry of the contract package: what the server and the front may import by `@mothra/contract`.
// The generator (generer.ts) is an author's command, not part of the public surface.
export { REAL_DATA_PUBLISHED_ONLY_KINDS, REAL_DATA_SHEET_KINDS } from "./real-data-sheet-kinds.ts";
export { daysBetween, sheetsToReview } from "./to-review.ts";
export type { SheetToReview } from "./to-review.ts";
export { backlogAgeAnswer, shareState, sizeState } from "./backlog.ts";
export type { BacklogAgeAnswer, BacklogCell, BacklogPoint } from "./backlog.ts";
export { corpsBacklog } from "./corps-fiche.ts";
export { BACKLOG_SHARE_STATES, BACKLOG_SIZE_STATES, CONTEST_CLOSING_CAUSES, CONTEST_REASONS, CONTEST_TEXT_MAX_LENGTH } from "./listes-fiche.ts";
export type { BacklogShareState, BacklogSizeState, ContestClosingCause, ContestReason } from "./listes-fiche.ts";
export type { BacklogFigures, Contest } from "./fiche.ts";
export { SchemaContestRequest } from "./fiche-schema.ts";
export { SchemaCellule, cellule } from "./cellule.ts";
export type { Cellule } from "./cellule.ts";
export { SEUIL_MAX, SEUIL_MIN, SEUIL_PROPOSE } from "./reglage-petits-nombres.ts";
export type { LireSeuil, ReglagePetitsNombres } from "./reglage-petits-nombres.ts";
export { FINGERPRINT_MASKED, appliquerRegle, hideSubtractions, masquerCorps, resolveMaskedVerdict } from "./regle-petits-nombres.ts";
export type { LigneDeVue } from "./regle-petits-nombres.ts";
export { TOTALS } from "./regle-petits-nombres.ts";
export { tailleEchantillonH1 } from "./taille-echantillon.ts";
export type { GenreEchantillon } from "./taille-echantillon.ts";
export {
  MOTIF_IDENTIFIANT_EQUIPE,
  SchemaFiltres,
  TRIMESTRES_RETENUS,
  identifiantEquipe,
  scopeFiche,
  verifierFiltres,
} from "./filtres.ts";
export { totalDePlage } from "./masquage-totaux.ts";
export type { CodeFiltre, Filtres, OptionsFiltres, PeriodeCompte, Portee, ResultatFiltres } from "./filtres.ts";
export { SchemaReponseVue, SchemaValeurDeLigne, estReponseVue, schemaReponseDeVue } from "./reponse.ts";
export type { GenreDeLigne, LigneReponse, ReponseVue, ValeurSimple } from "./reponse.ts";
export {
  SchemaBrouillon,
  SchemaDemandeFiche,
  SchemaLigneTrimestre,
  SchemaMesure,
  SchemaPointSansDonnees,
  SchemaPointTrimestre,
  SchemaReponseLeadCycle,
  SchemaSerieEquipe,
} from "./lead-cycle.ts";
export type {
  Brouillon,
  DemandeFiche,
  LigneTrimestre,
  Mesure,
  PointSansDonnees,
  PointTrimestre,
  ReponseLeadCycle,
  SerieEquipe,
} from "./lead-cycle.ts";
export { servirCorps, servirPanneau, servirTableau, servirVue } from "./servir.ts";
export type { ModeDonnees } from "./servir.ts";
export { partsDAttente } from "./parts-attente.ts";
export type { BarreAttente, EntreePartsDAttente, PartsDAttente, RepereAttente } from "./parts-attente.ts";
export {
  CODES_PANNEAUX,
  HYPOTHESES_PANNEAUX,
  MENTIONS_PANNEAUX,
  PorteeProduitRefusee,
  SchemaPanneauBlockedShare,
  SchemaPanneauCorrectionShare,
  SchemaPanneauDefectsInout,
  SchemaPanneauStoriesInout,
  panneauBlockedShare,
  panneauCorrectionShare,
  panneauDefectsInout,
  panneauStoriesInout,
} from "./panneaux.ts";
export { partDeDebitEnCorrection } from "./masquage-totaux-pur.ts";
export type {
  CodePanneau,
  EntreeBloque,
  EntreeFlux,
  GroupeType,
  PanneauBlockedShare,
  PanneauComplet,
  PanneauCorrectionShare,
  PanneauDefectsInout,
  PanneauStoriesInout,
} from "./panneaux.ts";
export type {
  CelluleMasqueeContrat,
  CorpsFiche,
  EtatEtDatePublication,
  EtatDeLaFiche,
  MethodeFiche,
  Part,
  PointDeFiche,
  RapportsH1,
  RapportsTrimestre,
  StatistiquesP85,
  ReponseFiche,
  ResultatAction,
  Seuil,
  TexteLibre,
  Trimestre,
} from "./fiche.ts";
export { BORNES_SEUILS, codeDeSeuilConnu, couplesIncoherents, seuilDansLesBornes } from "./bornes-seuils.ts";
export { ETIQUETTE_ANNEE_GROUPEE, completerFenetre, estPointSansDonnees, tableauLeadCycle } from "./lead-cycle.ts";
export {
  GraphiqueInconnu,
  PorteeNonServie,
  SeuilsIncoherents,
  SeuilsNonFixes,
  TOUS_LES_CODES_SEUILS,
  corpsDepuisVues,
  lireSeuils,
  verifierCreation,
} from "./corps-fiche.ts";
export type { CorpsDepuisVues, EntreeCorps, EntreeHistorique, VuesDeLaFiche } from "./corps-fiche.ts";
export {
  ANNEE_GROUPEE,
  CODES_JEU_DE_DONNEES,
  CODES_LIMITES,
  CONSTATS_DE_VERDICT,
  ETATS_COUVERTURE,
  POSITIONS_DEBIT,
  CODES_SEUILS,
  SHEET_CHARTS,
  METHODES,
  RAISONS_EXPLICATION,
  ROLE_AUTEUR,
  codeMesure,
  codesRequis,
  isSheetChart,
  lireCodeMesure,
} from "./listes-fiche.ts";
export { CONVICTION_CRITERIA, CONVICTION_HYPOTHESES, CRITERION_KINDS, VERDICT_RULE, criterionOfSheet } from "./criterion.ts";
export type { CriterionOfSheet } from "./criterion.ts";
export { KIND_GOUVERNANCE, corpsGouvernance, verdictGouvernance } from "./corps-gouvernance.ts";
export { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours, verdictAgeTravailEnCours } from "./corps-age-travail-en-cours.ts";
export type { CorpsAgeTravailEnCours, EntreeAgeTravailEnCours, MonthEndAge, EntreeVerdictAgeTravailEnCours, ResultatVerdictAgeTravailEnCours, VerdictAgeTravailEnCours } from "./corps-age-travail-en-cours.ts";
export { KIND_WIP_CYCLE_TIME, wipCycleTimeBody } from "./wip-cycle-time.ts";
export type { WipCycleTimeBody, WipCycleTimeBodyInput, WipCycleTimeMonth } from "./wip-cycle-time.ts";
export type { EntreeGouvernance, EntreeVerdictGouvernance, ResultatVerdictGouvernance, VerdictGouvernance } from "./corps-gouvernance.ts";
export type { ExplicationGouvernanceFiche, GouvernanceFiche, PartEcartee, PointGouvernance } from "./fiche.ts";
export { porteeDeScope } from "./equipe.ts";
export type { CodeJeuDeDonnees, CodeLimite, CodeMethode, SheetChart } from "./listes-fiche.ts";
export { celluleDe, mesureDeStatistique } from "./lecture-vue.ts";
export {
  dateDonneesAdmise,
  dernierTrimestreClos,
  decalerTrimestres,
  debutTrimestreContenant,
  etiquetteTrimestre,
  fenetreConforme,
  fenetreTroisTrimestres,
  fichePerimee,
  trimestreDe,
} from "./trimestres.ts";
export type { ExplicationFiche, GraphiqueFiche } from "./fiche.ts";
export { SchemaVues } from "./vues.ts";
export type { Contrat, Vue } from "./vues.ts";
export { RefusContrat, chargerContrat, lireContrat, validerContrat, vueAcceptee } from "./chargeur.ts";
export type { CodeRefus } from "./chargeur.ts";
export {
  attachmentSignal,
  constatsFinaux,
  echantillonSuffisant,
  h1Evaluer,
  h1Verdict,
  h2Verdict,
  h5Evaluer,
  h5Verdict,
  linkColour,
  litLeDebit,
  coverageState,
  referenceH5,
  thresholdModifiedAfterReading,
  throughputPositions,
  twoThresholds,
  unplannedWorkExplanation,
  verdictFinal,
} from "./verdict.ts";
export type {
  ConfigEchantillon,
  ConfigH5,
  ConstatDeVerdict,
  EntreeSeuil,
  EtatCouverture,
  EtatExplication,
  EtatLien,
  EtatSignal,
  H2Input,
  ExclusionsH5,
  Explication,
  FeuilleLien,
  LienId,
  MotifH1,
  MotifH5,
  MotifSignal,
  PositionDebit,
  RaisonVerdict,
  ResultatLien,
  TrimestreH5,
  Verdict,
  VerdictOuEchantillon,
} from "./verdict.ts";
export { chargerCasVerdict, jouerCasVerdict } from "./parite-verdict.ts";
export type { CasVerdict } from "./parite-verdict.ts";
export {
  NOM_PRODUIT_LONGUEUR_MAX,
  NOM_RELEASE_LONGUEUR_MAX,
  TEXTE_LONGUEUR_MAX,
  ligneCorrespond,
  lireNoms,
  motifsDeNoms,
  verifierNomLibre,
  verifierTexteEcrit,
} from "./texte.ts";
export type { RaisonTexte, ResultatTexte } from "./texte.ts";
export { estDistinctif, nomsDistinctifsDeLExtrait } from "./noms.ts";
export {
  MOTIF_IDENTIFIANT_COMPTE,
  SchemaChangementRoles,
  SchemaCompte,
  SchemaCompteSupprime,
  SchemaCreationCompte,
  SchemaListeComptes,
  identifiantRefuseParLaForme,
} from "./comptes.ts";
export {
  QUESTIONS_DE_DIRECTION,
  SchemaQuestionDeDirection,
  SchemaModificationFiche,
  SchemaReviewRequest,
  SchemaCreationFiche,
  SchemaEntreeSeuil,
  SchemaEtatDeListe,
  SchemaFicheSansCorps,
  SchemaListeFiches,
  SchemaReponseFiche,
  SchemaReponseSeuils,
  SchemaSeuilEnregistre,
  SchemaTexteLibre,
  SchemaNomRefuse,
  SchemaTexteRefuse,
} from "./fiche-schema.ts";
export type { CreationFiche, EntreeSeuilRequete, EtatDeListe, FicheSansCorps, ModificationFiche, NomRefuse, QuestionDeDirection, ReviewRequest, TexteRefuse } from "./fiche-schema.ts";
