// The big room model of an organisation (BR25, BR26, BR28, BR33): the closed schema, checked by one pure function. The model is a data file of the deployment
// configuration; it holds no person, no address and no free text: every label is a variant listed in both catalogues, every calendar an opaque code, every
// date a date. A fault is a position (a path of keys), never a value of the file.
import { estDateValide } from "./dates.ts";

export const CODE_MODELE_INVALIDE = "BIG_ROOM_MODEL_INVALID";

export interface CataloguesModele {
  en: Readonly<Record<string, string>>;
  fr: Readonly<Record<string, string>>;
}
export type VerdictModele = { ok: true } | { ok: false; code: typeof CODE_MODELE_INVALIDE; positions: string[] };

// Words of a named scaling framework withdrawn from the label variants (R-20261202-26): refused as a variant even when a catalogue lists them.
const VARIANTES_RETIREES: readonly string[] = ["increment", "tribe"];
const NOTIONS_DE_LABEL = ["cycle", "iteration", "level2", "level3"] as const;
const NOTIONS_OBLIGATOIRES = ["cycle", "iteration", "level2"] as const;
export const ROLES_DU_MODELE = ["organiser", "sponsor", "productLead", "groupRepresentative", "teamBacklogLead", "teamFacilitator", "teamMember", "siteLead", "crossCuttingExpert"] as const;
const ROLES = ROLES_DU_MODELE;
const ROLES_OBLIGATOIRES = ROLES.slice(0, 7);
const JOURS_DE_SEMAINE = ["monday", "tuesday", "wednesday", "thursday", "friday"] as const;
const JOURS_ANCRAGE = [...JOURS_DE_SEMAINE, "saturday", "sunday"] as const;
const NECESSITES = ["mandatory", "recommended"] as const;
const MOTIF_VARIANTE = /^[A-Za-z][A-Za-z0-9]{0,40}$/;
const MOTIF_CODE_CALENDRIER = /^[a-z0-9][a-z0-9-]{0,31}$/;
const MOTIF_FUSEAU = /^[A-Za-z][A-Za-z0-9_+-]*(?:\/[A-Za-z0-9_+-]+){0,2}$/;
const MOTIF_HEURE = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
const MODES_EVENEMENT = ["onSite", "remote", "hybrid"] as const;
const REGLES_DE_JEU = ["roam", "voteOfConfidence", "refusedDependency", "escalation", "netCapacity"] as const;
const PUBLICS_SESSION = ["all", "level2", "level3", ...ROLES_DU_MODELE] as const;
const MOTIF_NOM_DE_CLE = /^[A-Za-z][A-Za-z0-9]{0,40}$/;

type Objet = Record<string, unknown>;
const estObjet = (v: unknown): v is Objet => v !== null && typeof v === "object" && !Array.isArray(v);
const entierDans = (v: unknown, min: number, max: number): boolean => typeof v === "number" && Number.isInteger(v) && v >= min && v <= max;

export function validerModele(modele: unknown, catalogues: CataloguesModele): VerdictModele {
  const fautes = new Set<string>();
  const faute = (position: string): void => {
    fautes.add(position === "" ? "(root)" : position);
  };
  const chemin = (parent: string, cle: string): string => (parent === "" ? cle : `${parent}.${cle}`);

  // A closed record: a key outside the list is a fault at that key (its name only when it is a plain identifier, never an arbitrary text).
  const fermer = (o: Objet, permises: readonly string[], position: string, obligatoires: readonly string[] = permises): void => {
    for (const cle of Object.keys(o)) if (!permises.includes(cle)) faute(chemin(position, MOTIF_NOM_DE_CLE.test(cle) ? cle : "(key)"));
    for (const cle of obligatoires) if (!Object.hasOwn(o, cle)) faute(chemin(position, cle));
  };
  const objet = (v: unknown, position: string): Objet | null => {
    if (estObjet(v)) return v;
    faute(position);
    return null;
  };
  const variante = (notion: string, v: unknown, position: string): void => {
    const cle = `bigRoom.label.${notion}.${String(v)}`;
    const listee = (c: Readonly<Record<string, string>>): boolean => Object.hasOwn(c, cle) && typeof c[cle] === "string" && c[cle]!.trim() !== "";
    if (typeof v !== "string" || !MOTIF_VARIANTE.test(v) || VARIANTES_RETIREES.includes(v) || !listee(catalogues.en) || !listee(catalogues.fr)) faute(position);
  };
  const critereListe = (code: string): boolean => {
    const cle = `bigRoom.doc.criterion.${code}`;
    const listee = (c: Readonly<Record<string, string>>): boolean => Object.hasOwn(c, cle) && typeof c[cle] === "string" && c[cle]!.trim() !== "";
    return listee(catalogues.en) && listee(catalogues.fr);
  };
  const booleen = (v: unknown, position: string): void => {
    if (typeof v !== "boolean") faute(position);
  };

  // An e-mail-shaped value (or any "@") anywhere in the file is a fault at its position.
  const chercherAdresses = (v: unknown, position: string): void => {
    if (typeof v === "string") {
      if (v.includes("@")) faute(position);
    } else if (Array.isArray(v)) {
      v.forEach((x, k) => chercherAdresses(x, chemin(position, String(k))));
    } else if (estObjet(v)) {
      for (const [cle, x] of Object.entries(v)) chercherAdresses(x, chemin(position, MOTIF_NOM_DE_CLE.test(cle) ? cle : "(key)"));
    }
  };

  const racine = objet(modele, "");
  if (racine === null) return { ok: false, code: CODE_MODELE_INVALIDE, positions: [...fautes] };
  chercherAdresses(racine, "");
  fermer(racine, ["levels", "groups", "labels", "cadence", "timeZone", "calendars", "leavePeriods", "roles", "milestones", "syncs", "event", "readiness"], "", ["levels", "groups", "labels", "cadence", "timeZone", "calendars", "leavePeriods", "roles", "milestones", "syncs"]);

  // Levels: one to three (BR28).
  if (Object.hasOwn(racine, "levels") && !entierDans(racine.levels, 1, 3)) faute("levels");
  const niveaux = typeof racine.levels === "number" ? racine.levels : 0;

  // Groups: a count per level, never a name (BR26, BR28).
  if (Object.hasOwn(racine, "groups")) {
    const g = objet(racine.groups, "groups");
    if (g !== null) {
      fermer(g, ["level3"], "groups");
      if (Object.hasOwn(g, "level3") && !entierDans(g.level3, 0, 1000)) faute("groups.level3");
    }
  }

  // Labels: one variant of the catalogues per notion (BR26).
  if (Object.hasOwn(racine, "labels")) {
    const l = objet(racine.labels, "labels");
    if (l !== null) {
      fermer(l, NOTIONS_DE_LABEL, "labels", NOTIONS_OBLIGATOIRES);
      for (const notion of NOTIONS_DE_LABEL) if (Object.hasOwn(l, notion)) variante(notion, l[notion], `labels.${notion}`);
    }
  }

  // Cadence (BR27): the iterations of each cycle, the transition iterations, the event week; no default.
  if (Object.hasOwn(racine, "cadence")) {
    const k = objet(racine.cadence, "cadence");
    if (k !== null) {
      fermer(k, ["iterationsPerCycle", "transitionIterations", "eventWeekWithoutIteration"], "cadence");
      const cycles = k.iterationsPerCycle;
      if (Object.hasOwn(k, "iterationsPerCycle") && !(Array.isArray(cycles) && cycles.length >= 1 && cycles.length <= 12 && cycles.every((n) => entierDans(n, 1, 60)))) faute("cadence.iterationsPerCycle");
      if (Object.hasOwn(k, "transitionIterations") && !entierDans(k.transitionIterations, 0, 12)) faute("cadence.transitionIterations");
      if (Object.hasOwn(k, "eventWeekWithoutIteration")) booleen(k.eventWeekWithoutIteration, "cadence.eventWeekWithoutIteration");
    }
  }

  // Time zone: an IANA identifier, required, no default (BR35).
  if (Object.hasOwn(racine, "timeZone")) {
    let connu = false;
    if (typeof racine.timeZone === "string" && MOTIF_FUSEAU.test(racine.timeZone)) {
      try {
        new Intl.DateTimeFormat("en", { timeZone: racine.timeZone });
        connu = true;
      } catch {
        connu = false;
      }
    }
    if (!connu) faute("timeZone");
  }

  // Calendars: opaque codes of the holiday data file (BR9, BR25).
  if (Object.hasOwn(racine, "calendars")) {
    const cal = objet(racine.calendars, "calendars");
    if (cal !== null) {
      fermer(cal, ["organiser", "group"], "calendars", ["organiser"]);
      for (const cle of ["organiser", "group"]) if (Object.hasOwn(cal, cle) && !(typeof cal[cle] === "string" && MOTIF_CODE_CALENDRIER.test(cal[cle] as string))) faute(`calendars.${cle}`);
    }
  }

  // Leave periods: date ranges (BR25).
  if (Object.hasOwn(racine, "leavePeriods")) {
    const periodes = racine.leavePeriods;
    if (!Array.isArray(periodes) || periodes.length > 100) {
      faute("leavePeriods");
    } else {
      periodes.forEach((p, k) => {
        const position = `leavePeriods.${k}`;
        const o = objet(p, position);
        if (o === null) return;
        fermer(o, ["from", "to"], position);
        if (Object.hasOwn(o, "from") && !estDateValide(o.from)) faute(`${position}.from`);
        if (Object.hasOwn(o, "to") && !estDateValide(o.to)) faute(`${position}.to`);
        if (estDateValide(o.from) && estDateValide(o.to) && o.to < o.from) faute(position);
      });
    }
  }

  // Roles: active or not, one label variant, nothing else (BR28).
  if (Object.hasOwn(racine, "roles")) {
    const r = objet(racine.roles, "roles");
    if (r !== null) {
      fermer(r, ROLES, "roles", ROLES_OBLIGATOIRES);
      for (const role of ROLES) {
        if (!Object.hasOwn(r, role)) continue;
        const position = `roles.${role}`;
        const o = objet(r[role], position);
        if (o === null) continue;
        fermer(o, ["active", "label"], position);
        if (Object.hasOwn(o, "active")) booleen(o.active, `${position}.active`);
        if (Object.hasOwn(o, "label")) variante(role, o.label, `${position}.label`);
      }
    }
  }

  // Milestones (BR29): a label variant, a carrier role, an offset in calendar days, an optional anchor weekday, mandatory or recommended.
  if (Object.hasOwn(racine, "milestones")) {
    const jalons = racine.milestones;
    if (!Array.isArray(jalons) || jalons.length > 50) {
      faute("milestones");
    } else {
      jalons.forEach((j, k) => {
        const position = `milestones.${k}`;
        const o = objet(j, position);
        if (o === null) return;
        fermer(o, ["label", "role", "offsetDays", "anchor", "necessity"], position);
        if (Object.hasOwn(o, "label")) variante("milestone", o.label, `${position}.label`);
        if (Object.hasOwn(o, "role") && !(typeof o.role === "string" && (ROLES as readonly string[]).includes(o.role))) faute(`${position}.role`);
        if (Object.hasOwn(o, "offsetDays") && !entierDans(o.offsetDays, 0, 365)) faute(`${position}.offsetDays`);
        if (Object.hasOwn(o, "anchor") && o.anchor !== null && !(typeof o.anchor === "string" && (JOURS_ANCRAGE as readonly string[]).includes(o.anchor))) faute(`${position}.anchor`);
        if (Object.hasOwn(o, "necessity") && !(typeof o.necessity === "string" && (NECESSITES as readonly string[]).includes(o.necessity))) faute(`${position}.necessity`);
      });
    }
  }

  // Syncs (BR33): the group syncs and the Program Sync; no count of groups makes the model invalid (a single group is a warning of the routes).
  if (Object.hasOwn(racine, "syncs")) {
    const s = objet(racine.syncs, "syncs");
    if (s !== null) {
      fermer(s, ["group", "groupLevel3", "program"], "syncs", ["group", "program"]);
      // A group sync of level 3 needs three levels, whether it is active or not (BR33).
      if (Object.hasOwn(s, "groupLevel3") && niveaux < 3) faute("syncs.groupLevel3");
      for (const type of ["group", "groupLevel3", "program"] as const) {
        if (!Object.hasOwn(s, type)) continue;
        const position = `syncs.${type}`;
        const o = objet(s[type], position);
        if (o === null) continue;
        fermer(o, ["active", "weekday", "weekOfIteration", "durationMinutes", "firstDurationMinutes"], position);
        if (Object.hasOwn(o, "active")) booleen(o.active, `${position}.active`);
        if (Object.hasOwn(o, "weekday") && !(typeof o.weekday === "string" && (JOURS_DE_SEMAINE as readonly string[]).includes(o.weekday))) faute(`${position}.weekday`);
        if (Object.hasOwn(o, "weekOfIteration") && !entierDans(o.weekOfIteration, 1, 6)) faute(`${position}.weekOfIteration`);
        for (const cle of ["durationMinutes", "firstDurationMinutes"]) if (Object.hasOwn(o, cle) && !entierDans(o[cle], 1, 480)) faute(`${position}.${cle}`);
      }
    }
  }
  // The nominal days of one iteration place the level-2 group sync before the level-3 one, and the level-3 one before the Program Sync (BR33).
  if (niveaux === 3 && estObjet(racine.syncs)) {
    const jour = (cle: string): number | null => {
      const o = (racine.syncs as Objet)[cle];
      if (!estObjet(o) || o.active !== true || !entierDans(o.weekOfIteration, 1, 6) || typeof o.weekday !== "string") return null;
      const k = (JOURS_DE_SEMAINE as readonly string[]).indexOf(o.weekday);
      return k < 0 ? null : (o.weekOfIteration as number) * 7 + k;
    };
    const [n2, n3, p] = [jour("group"), jour("groupLevel3"), jour("program")];
    if (n3 !== null && ((n2 !== null && n2 >= n3) || (p !== null && n3 >= p))) faute("syncs.groupLevel3");
  }

  // The event agenda (BR30), optional: one to three days, a start time and an end of day, a mode, the rules of play kept, and the session templates of each day.
  // A session type is a variant listed in both catalogues (key bigRoom.doc.session.<type>), never a text; a duration is a number of minutes.
  if (Object.hasOwn(racine, "event")) {
    const e = objet(racine.event, "event");
    if (e !== null) {
      fermer(e, ["days", "startTime", "endOfDay", "mode", "sessions", "rulesOfPlay"], "event", ["days", "startTime", "endOfDay", "mode", "sessions"]);
      if (Object.hasOwn(e, "days") && !entierDans(e.days, 1, 3)) faute("event.days");
      for (const cle of ["startTime", "endOfDay"]) if (Object.hasOwn(e, cle) && !(typeof e[cle] === "string" && MOTIF_HEURE.test(e[cle] as string))) faute(`event.${cle}`);
      if (Object.hasOwn(e, "mode") && !(typeof e.mode === "string" && (MODES_EVENEMENT as readonly string[]).includes(e.mode))) faute("event.mode");
      if (Object.hasOwn(e, "rulesOfPlay") && !(Array.isArray(e.rulesOfPlay) && e.rulesOfPlay.length <= REGLES_DE_JEU.length && e.rulesOfPlay.every((r) => typeof r === "string" && (REGLES_DE_JEU as readonly string[]).includes(r)))) faute("event.rulesOfPlay");
      if (Object.hasOwn(e, "sessions")) {
        const jours = e.sessions;
        if (!Array.isArray(jours) || jours.length < 1 || jours.length > 3 || (entierDans(e.days, 1, 3) && jours.length !== e.days)) {
          faute("event.sessions");
        } else {
          jours.forEach((jour, d) => {
            const position = `event.sessions.${d}`;
            if (!Array.isArray(jour) || jour.length > 30) {
              faute(position);
              return;
            }
            jour.forEach((s, k) => {
              const p = `${position}.${k}`;
              const o = objet(s, p);
              if (o === null) return;
              fermer(o, ["session", "minutes", "role", "audience", "perGroup"], p);
              if (Object.hasOwn(o, "session")) {
                const cle = `bigRoom.doc.session.${String(o.session)}`;
                const listee = (c: Readonly<Record<string, string>>): boolean => Object.hasOwn(c, cle) && typeof c[cle] === "string" && c[cle]!.trim() !== "";
                if (typeof o.session !== "string" || !MOTIF_VARIANTE.test(o.session) || !listee(catalogues.en) || !listee(catalogues.fr)) faute(`${p}.session`);
              }
              if (Object.hasOwn(o, "minutes") && !entierDans(o.minutes, 1, 480)) faute(`${p}.minutes`);
              if (Object.hasOwn(o, "role") && !(typeof o.role === "string" && (ROLES as readonly string[]).includes(o.role))) faute(`${p}.role`);
              if (Object.hasOwn(o, "audience") && !(Array.isArray(o.audience) && o.audience.length >= 1 && o.audience.length <= 12 && o.audience.every((a) => typeof a === "string" && (PUBLICS_SESSION as readonly string[]).includes(a)))) faute(`${p}.audience`);
              if (Object.hasOwn(o, "perGroup")) booleen(o.perGroup, `${p}.perGroup`);
            });
          });
        }
      }
    }
  }
  // The readiness criteria of the group checklist (BR34), optional: codes of criteria, whose texts are the catalogues'.
  if (Object.hasOwn(racine, "readiness")) {
    const r = objet(racine.readiness, "readiness");
    if (r !== null) {
      fermer(r, ["criteria"], "readiness");
      if (Object.hasOwn(r, "criteria") && !(Array.isArray(r.criteria) && r.criteria.length <= 30 && r.criteria.every((c) => typeof c === "string" && MOTIF_VARIANTE.test(c) && critereListe(c)))) faute("readiness.criteria");
    }
  }

  return fautes.size === 0 ? { ok: true } : { ok: false, code: CODE_MODELE_INVALIDE, positions: [...fautes].sort() };
}
