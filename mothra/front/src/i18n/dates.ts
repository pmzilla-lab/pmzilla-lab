// The two written forms of a date (R-1108), both in the language of the screen: short in a table or on the lines of a list, long in a sentence.
// No other form is shown. A day is read in UTC, so that no time zone shifts it; a value that is not a date is shown as received.
// Replaces: the format written again at each place, and the dates shown as received. Removal: permanent while the front shows dates.
import type { IntlShape } from "react-intl";

function format(intl: IntlShape, iso: string, dateStyle: "medium" | "long"): string {
  return Number.isNaN(new Date(iso).getTime()) ? iso : intl.formatDate(iso, { dateStyle, timeZone: "UTC" });
}

export function shortDate(intl: IntlShape, iso: string): string {
  return format(intl, iso, "medium");
}

export function longDate(intl: IntlShape, iso: string): string {
  return format(intl, iso, "long");
}
