// The calendar files of the event (BR31): RFC 5545 with METHOD:PUBLISH, composed in the organiser's browser and offered as a download, never sent. The file
// holds no ATTENDEE, no address, no URL, no person, no team and no time-zone definition: the times are written in UTC from the IANA zone of the model. The
// recipients are named by role, in text, in the description. The UID derives from the release identifier, the kind and the rank of the occurrence, the
// SEQUENCE counts the dated changes of the event date, so that a new import updates an occurrence. A pure function: no clock is read (the stamp is derived
// from the event date). Lines are not folded (RFC 5545 section 3.1 asks for it as a recommendation only).
import { JOUR_MS, enDate, enMs } from "./dates.ts";
import { lire, libelleAudience, libelleJalon, libelleNecessite, libelleRaison, libelleRole, libelleSession, libelleSynchro } from "./catalogue-documents.ts";
import type { CatalogueDocument } from "./catalogue-documents.ts";
import type { DonneesDocuments } from "./documents.ts";

export const FICHIERS_ICS = ["invitations", "annual-calendar"] as const;
export type FichierIcs = (typeof FICHIERS_ICS)[number];

export const CODE_FUSEAU_INCONNU = "TIME_ZONE_UNSUPPORTED";

// The error of a composition that cannot be made because the date library of the running environment does not know the zone of the model (the server knows it,
// the browser may not). A typed error with a code, never the raw RangeError of the date library.
export class ErreurFuseauInconnu extends Error {
  readonly code = CODE_FUSEAU_INCONNU;
  constructor(fuseau: string) {
    super(CODE_FUSEAU_INCONNU);
    this.name = "ErreurFuseauInconnu";
    this.cause = fuseau;
  }
}

function verifierFuseau(fuseau: string): void {
  try {
    new Intl.DateTimeFormat("en-US", { timeZone: fuseau });
  } catch {
    throw new ErreurFuseauInconnu(fuseau);
  }
}

const FIN_DE_LIGNE = "\r\n";
const echapper = (t: string): string => t.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r\n|\r|\n/g, "\\n");

// The offset of a zone from UTC at an instant, in milliseconds.
function decalage(fuseau: string, instant: number): number {
  const parties = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", { timeZone: fuseau, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" })
      .formatToParts(new Date(instant))
      .map((p) => [p.type, p.value]),
  );
  const local = Date.UTC(Number(parties.year), Number(parties.month) - 1, Number(parties.day), Number(parties.hour), Number(parties.minute), Number(parties.second));
  return local - Math.floor(instant / 1000) * 1000;
}

// The instant of a local date and time of a zone, in UTC milliseconds (the offset is read twice, so a day of a clock change is right).
function enInstant(date: string, heure: string, fuseau: string): number {
  const [h, m] = heure.split(":").map(Number);
  const local = enMs(date) + ((h ?? 0) * 60 + (m ?? 0)) * 60_000;
  return local - decalage(fuseau, local - decalage(fuseau, local));
}
const formatUtc = (ms: number): string => new Date(ms).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
const formatJour = (date: string): string => date.replace(/-/g, "");

interface Occurrence {
  uid: string;
  debut: string;
  fin: string;
  resume: string;
  description: string;
  annulee: boolean;
}

function evenement(o: Occurrence, donnees: DonneesDocuments, organisateur: string): string[] {
  return [
    "BEGIN:VEVENT",
    "UID:" + o.uid,
    "DTSTAMP:" + formatJour(donnees.eventDate ?? "1970-01-01") + "T000000Z",
    "SEQUENCE:" + String(donnees.sequence),
    o.debut,
    o.fin,
    "SUMMARY:" + echapper(o.resume),
    "DESCRIPTION:" + echapper(o.description),
    organisateur,
    "STATUS:" + (o.annulee ? "CANCELLED" : "CONFIRMED"),
    "END:VEVENT",
  ];
}

// The URN of a release (BR31): a UUID identifier is kept; any other identifier (the integer of the storage) gives a UUID derived from it by four seeded 32-bit
// hashes, so that the same release always gives the same value (no clock, no randomness).
const MOTIF_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export function uuidDeRelease(id: string): string {
  if (MOTIF_UUID.test(id)) return id.toLowerCase();
  const mots: string[] = [];
  for (let graine = 1; graine <= 4; graine++) {
    let h = (0x811c9dc5 ^ (graine * 0x9e3779b1)) >>> 0;
    for (const c of "mothra-release:" + String(graine) + ":" + id) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193) >>> 0;
    h = Math.imul(h ^ (h >>> 15), 0x85ebca6b) >>> 0;
    h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35) >>> 0;
    mots.push(((h ^ (h >>> 16)) >>> 0).toString(16).padStart(8, "0"));
  }
  const hex = mots.join("");
  return hex.slice(0, 8) + "-" + hex.slice(8, 12) + "-4" + hex.slice(13, 16) + "-" + "89ab"[parseInt(hex[16]!, 16) % 4] + hex.slice(17, 20) + "-" + hex.slice(20, 32);
}

export function composerIcs(donnees: DonneesDocuments, catalogue: CatalogueDocument, fichier: FichierIcs = "invitations"): string {
  verifierFuseau(donnees.timeZone);
  const id = uuidDeRelease(donnees.release.id);
  const nomOrganisateur = libelleRole(catalogue, "organiser").replace(/"/g, "");
  const organisateur = "ORGANIZER;CN=" + (/[,;:]/.test(nomOrganisateur) ? '"' + nomOrganisateur + '"' : nomOrganisateur) + ":urn:uuid:" + id;
  const destinataires = (codes: readonly string[]): string => lire(catalogue, "bigRoom.doc.recipients") + ": " + codes.map((c) => libelleAudience(catalogue, c)).join(", ");
  const jourEntier = (date: string): Pick<Occurrence, "debut" | "fin"> => ({
    debut: "DTSTART;VALUE=DATE:" + formatJour(date),
    fin: "DTEND;VALUE=DATE:" + formatJour(enDate(enMs(date) + JOUR_MS)),
  });
  const horaire = (date: string, debut: string, fin: number | string): Pick<Occurrence, "debut" | "fin"> => {
    const instantDebut = enInstant(date, debut, donnees.timeZone);
    const instantFin = typeof fin === "number" ? instantDebut + fin * 60_000 : enInstant(date, fin, donnees.timeZone);
    return { debut: "DTSTART:" + formatUtc(instantDebut), fin: "DTEND:" + formatUtc(instantFin) };
  };

  const jours: Occurrence[] = [];
  donnees.agenda.days.forEach((jour, rang) => {
    const premiere = jour.sessions[0];
    const derniere = jour.sessions[jour.sessions.length - 1];
    if (jour.date === undefined || premiere === undefined || derniere === undefined) return;
    const publics = [...new Set(jour.sessions.flatMap((s) => s.audience))];
    const lignes = jour.sessions.map((s) => s.start + "-" + s.end + " " + libelleSession(catalogue, s.session));
    jours.push({
      uid: id + "-day-" + String(rang + 1),
      ...horaire(jour.date, premiere.start, derniere.end),
      resume: lire(catalogue, "bigRoom.doc.purpose.day"),
      description: [lire(catalogue, "bigRoom.doc.purpose.day"), destinataires(publics), ...lignes].join("\n"),
      annulee: false,
    });
  });

  const synchros: Occurrence[] = [];
  donnees.syncs.forEach((s, rang) => {
    if (s.date === null) return;
    const raison = s.code === undefined || s.code === null ? [] : [libelleRaison(catalogue, s.code)];
    const libelle = libelleSynchro(catalogue, s.kind, s.level);
    synchros.push({
      uid: id + "-sync-" + String(rang + 1),
      ...(s.start === null || s.minutes === null ? jourEntier(s.date) : horaire(s.date, s.start, s.minutes)),
      resume: libelle,
      description: [libelle, destinataires(donnees.roles), ...raison].join("\n"),
      annulee: s.code !== undefined && s.code !== null && s.code.startsWith("sync_cancelled"),
    });
  });

  const evenements: Occurrence[] = [...jours, ...synchros];
  if (fichier === "invitations") {
    if (donnees.readiness.date !== null) {
      const porteur = donnees.milestones.find((m) => m.milestone === "readinessReview")?.role ?? "organiser";
      const libelle = libelleJalon(catalogue, "readinessReview");
      evenements.push({
        uid: id + "-readiness",
        ...jourEntier(donnees.readiness.date),
        resume: libelle,
        description: [libelle, destinataires([porteur, "level2"])].join("\n"),
        annulee: false,
      });
    }
  } else {
    donnees.milestones.forEach((m, rang) => {
      if (m.date === null) return;
      const libelle = libelleJalon(catalogue, m.milestone);
      evenements.push({
        uid: id + "-milestone-" + String(rang + 1),
        ...jourEntier(m.date),
        resume: libelle,
        description: [libelle, destinataires([m.role]), libelleNecessite(catalogue, m.necessity)].join("\n"),
        annulee: false,
      });
    });
  }

  const lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Mothra//Big room planning//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"];
  for (const o of evenements) lignes.push(...evenement(o, donnees, organisateur));
  lignes.push("END:VCALENDAR");
  return lignes.join(FIN_DE_LIGNE) + FIN_DE_LIGNE;
}
