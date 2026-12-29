// The closed list of the screens of the front (need 370, design DD10): the address fragment chooses one (`ecranDuHash` of Application.ts). Exported so that the end-to-end
// walk of every screen can fail naming a screen it did not reach. This module imports nothing; the type `Ecran` of Application.ts is derived from it, so a new screen is
// added here and nowhere else. Order: the one of the type before this list.
export const ECRANS = ["squelette", "tableau", "conviction", "publishedSheets", "fiches", "fiche", "comptes", "bigRoom", "reglages", "organisation", "petitsNombres", "reach"] as const;
