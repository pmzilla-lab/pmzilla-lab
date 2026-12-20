import type { IntlShape } from "react-intl";

import { cleErreur } from "../api/vue.ts";

// The catalogue keys of the big room planning that are chosen from a code or a function (mothra-bigroom-release-calendar, tasks 3.7 and 3.13). The six
// calendar codes of the design, each with its label; the two functions that carry a label of their own (the organiser has none: its single label is the
// organiser role of the model, BR28). Unknown codes fall back to the internal error of the application (`cleErreur`), never a raw code.
export const CLES_ERREUR_CALENDRIER: Readonly<Record<string, string>> = Object.freeze({
  RELEASE_DATES_INVALID: "bigRoom.error.RELEASE_DATES_INVALID",
  ITERATION_DATES_INVALID: "bigRoom.error.ITERATION_DATES_INVALID",
  ITERATION_OUTSIDE_RELEASE: "bigRoom.error.ITERATION_OUTSIDE_RELEASE",
  CALENDAR_OVERLAP: "bigRoom.error.CALENDAR_OVERLAP",
  CALENDAR_GAP: "bigRoom.error.CALENDAR_GAP",
  RELEASE_UNKNOWN: "bigRoom.error.RELEASE_UNKNOWN",
  RELEASE_START_NO_FRIDAY: "bigRoom.error.RELEASE_START_NO_FRIDAY",
  RELEASE_COVERAGE_FIXED: "bigRoom.error.RELEASE_COVERAGE_FIXED",
  // Raised by the page itself, before any request: a release date left empty, and a release too short for one whole iteration.
  RELEASE_DATES_MISSING: "bigRoom.error.RELEASE_DATES_MISSING",
  PROPOSAL_EMPTY: "bigRoom.error.PROPOSAL_EMPTY",
  // The codes of the organisation page and of the named release (need 1b).
  RELEASE_PRODUCTS_MIXED: "bigRoom.error.RELEASE_PRODUCTS_MIXED",
  RELEASE_OUTSIDE_SCOPE: "bigRoom.error.RELEASE_OUTSIDE_SCOPE",
  PRODUCT_UNKNOWN: "bigRoom.error.PRODUCT_UNKNOWN",
  PRODUCT_NAME_EXISTS: "bigRoom.error.PRODUCT_NAME_EXISTS",
  TEAM_UNKNOWN: "bigRoom.error.TEAM_UNKNOWN",
  // The two codes of the generic model (BR25): an invalid model file, and a release that has no copied model before its first event date.
  BIG_ROOM_MODEL_INVALID: "bigRoom.error.BIG_ROOM_MODEL_INVALID",
  BIG_ROOM_RELEASE_WITHOUT_MODEL: "bigRoom.error.BIG_ROOM_RELEASE_WITHOUT_MODEL",
  // A calendar file whose time zone the browser does not know (a front code, no HTTP status).
  TIME_ZONE_UNSUPPORTED: "bigRoom.doc.timeZoneUnsupported",
});

// The warning codes of an event date and the reason codes of a placement (BR27, BR29, BR33), each with its catalogue key; a code the front does not know is
// not shown as a raw text.
export const CLES_AVERTISSEMENT: Readonly<Record<string, string>> = Object.freeze({
  event_on_holiday: "bigRoom.warning.event_on_holiday",
  event_in_leave_period: "bigRoom.warning.event_in_leave_period",
  holiday_calendar_missing: "bigRoom.warning.holiday_calendar_missing",
  program_sync_single_group: "bigRoom.warning.program_sync_single_group",
});
export const CLES_RAISON: Readonly<Record<string, string>> = Object.freeze({
  milestone_unplaceable: "bigRoom.reason.milestone_unplaceable",
  sync_moved_holiday: "bigRoom.reason.sync_moved_holiday",
  sync_cancelled_leave: "bigRoom.reason.sync_cancelled_leave",
  sync_cancelled_no_working_day: "bigRoom.reason.sync_cancelled_no_working_day",
});
export const CLES_SYNCHRO: Readonly<Record<string, string>> = Object.freeze({ group: "bigRoom.sync.group", program: "bigRoom.sync.program" });
export const CLES_NECESSITE: Readonly<Record<string, string>> = Object.freeze({ mandatory: "bigRoom.necessity.mandatory", recommended: "bigRoom.necessity.recommended" });

// The label variants of the big room model (BR26): the closed list of the catalogue keys, by notion then by variant. The model names a variant by its code;
// the page reads the key here, never builds one from a text of the model.
export const CLES_ETIQUETTES: Readonly<Record<string, Readonly<Record<string, string>>>> = Object.freeze({
  cycle: Object.freeze({ cycle: "bigRoom.label.cycle.cycle", quarter: "bigRoom.label.cycle.quarter", period: "bigRoom.label.cycle.period" }),
  iteration: Object.freeze({ iteration: "bigRoom.label.iteration.iteration", sprint: "bigRoom.label.iteration.sprint" }),
  level2: Object.freeze({ group: "bigRoom.label.level2.group", domain: "bigRoom.label.level2.domain", valueStream: "bigRoom.label.level2.valueStream" }),
  level3: Object.freeze({ domain: "bigRoom.label.level3.domain", valueStream: "bigRoom.label.level3.valueStream" }),
  organiser: Object.freeze({ organiser: "bigRoom.label.organiser.organiser" }),
  sponsor: Object.freeze({ sponsor: "bigRoom.label.sponsor.sponsor" }),
  productLead: Object.freeze({ productLead: "bigRoom.label.productLead.productLead" }),
  groupRepresentative: Object.freeze({ groupRepresentative: "bigRoom.label.groupRepresentative.groupRepresentative" }),
  teamBacklogLead: Object.freeze({ teamBacklogLead: "bigRoom.label.teamBacklogLead.teamBacklogLead" }),
  teamFacilitator: Object.freeze({ teamFacilitator: "bigRoom.label.teamFacilitator.teamFacilitator" }),
  teamMember: Object.freeze({ teamMember: "bigRoom.label.teamMember.teamMember" }),
  siteLead: Object.freeze({ siteLead: "bigRoom.label.siteLead.siteLead" }),
  crossCuttingExpert: Object.freeze({ crossCuttingExpert: "bigRoom.label.crossCuttingExpert.crossCuttingExpert" }),
  milestone: Object.freeze({ announcement: "bigRoom.label.milestone.announcement", rankedList: "bigRoom.label.milestone.rankedList", lowerItems: "bigRoom.label.milestone.lowerItems", netCapacity: "bigRoom.label.milestone.netCapacity", cutLine: "bigRoom.label.milestone.cutLine", readinessReview: "bigRoom.label.milestone.readinessReview" }),
});

// The key of a variant, or the internal error of the application for a notion or a variant the front does not list (never a raw code).
export function cleEtiquette(notion: string, variante: string): string | undefined {
  return Object.hasOwn(CLES_ETIQUETTES, notion) && Object.hasOwn(CLES_ETIQUETTES[notion]!, variante) ? CLES_ETIQUETTES[notion]![variante] : undefined;
}

// The refusals that concern the iterations: the page ties them to the iteration fields (aria-describedby), the contract giving a code only.
export const CODES_ITERATIONS: readonly string[] = Object.freeze(["ITERATION_DATES_INVALID", "ITERATION_OUTSIDE_RELEASE", "CALENDAR_OVERLAP", "CALENDAR_GAP"]);

// The reasons of a refused free name (`TEXT_REFUSED`, ADR 0011): the labels are those of the written text of the sheets, which have the same four reasons.
export const CLES_RAISON_NOM: Readonly<Record<string, string>> = Object.freeze({
  ticket_key: "fiche.textRefused.ticket_key",
  email: "fiche.textRefused.email",
  sensitive_name: "fiche.textRefused.sensitive_name",
  too_long: "fiche.textRefused.too_long",
});

// The text of a refusal of the organisation page or of a release write: the label of a refused name by its reason (with the count and the limit of a length),
// otherwise the label of the code; an unknown code is the internal error, never a raw code.
export function messageDuRefus(intl: IntlShape, refus: { code: string; reason?: string; count?: number; limit?: number }): string {
  if (refus.code === "TEXT_REFUSED" && refus.reason !== undefined && Object.hasOwn(CLES_RAISON_NOM, refus.reason)) {
    return intl.formatMessage({ id: CLES_RAISON_NOM[refus.reason]! }, { count: String(refus.count ?? ""), max: String(refus.limit ?? "") });
  }
  return intl.formatMessage({ id: Object.hasOwn(CLES_ERREUR_CALENDRIER, refus.code) ? CLES_ERREUR_CALENDRIER[refus.code]! : cleErreur(refus.code) });
}

export const CLES_FONCTIONS = Object.freeze({
  teamReferent: "bigRoom.function.teamReferent",
  reader: "bigRoom.function.reader",
});
