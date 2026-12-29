// The threshold mentions of a sheet answer, settled at each reading (mothra-explanation-thresholds D7, R-1109). Nothing stored changes.
import type { Seuil } from "@mothra/contract";

interface MentionBody {
  thresholds?: Seuil[];
  method?: { thresholds: Seuil[] };
  criterion?: { setAfterReading: boolean };
}

interface HistoryEntry {
  code: string;
  setOn: string;
}

const thresholdsOf = (body: MentionBody): Seuil[] | undefined => body.method?.thresholds ?? body.thresholds;

function withThresholds<B extends object>(body: B, thresholds: Seuil[]): B {
  const { method } = body as MentionBody;
  return method === undefined ? { ...body, thresholds } : { ...body, method: { ...method, thresholds } };
}

// A sheet published before the rule: a threshold fixed on or after the creation day with no stored mention had no value before that day.
export function addFirstSetMentions<B extends object>(body: B, history: readonly HistoryEntry[], createdOn: string | null): B {
  const thresholds = thresholdsOf(body as MentionBody);
  if (thresholds === undefined || createdOn === null) return body;
  return withThresholds(
    body,
    thresholds.map((threshold) => {
      if (threshold.modifiedAfterReading !== undefined || threshold.firstSetAfterReading !== undefined || threshold.fixedOn < createdOn) return threshold;
      const [firstSetOn] = history.filter((h) => h.code === threshold.code && h.setOn >= createdOn).map((h) => h.setOn).sort();
      return firstSetOn === undefined ? threshold : { ...threshold, firstSetAfterReading: { firstSetOn } };
    }),
  );
}

// A masked verdict, reason, cell or label. With masking on, a team coverage under its threshold may be a masked one: counted as masked.
function holdsMasked(value: unknown, maskingOn: boolean): boolean {
  if (typeof value === "string") return value === "masked" || value.endsWith("_masked") || value === "masked_totals" || (maskingOn && value === "defects_team_coverage_insufficient");
  return typeof value === "object" && value !== null && Object.values(value).some((v) => holdsMasked(v, maskingOn));
}

// Beside something masked, a former value or a date would hint at the hidden side: no mention is sent. A sheet with a method face, which
// states when its thresholds were fixed, then says only that one was fixed after the reading.
export function withholdMentions<B extends object>(body: B, maskingOn: boolean): B {
  const { criterion, method } = body as MentionBody;
  const thresholds = thresholdsOf(body as MentionBody) ?? [];
  const mentioned = thresholds.some((t) => t.modifiedAfterReading !== undefined || t.firstSetAfterReading !== undefined);
  if ((!mentioned && criterion?.setAfterReading !== true) || !holdsMasked(body, maskingOn)) return body;
  const plain = withThresholds(
    body,
    thresholds.map(({ modifiedAfterReading: _, firstSetAfterReading: __, ...threshold }) => threshold),
  );
  return {
    ...plain,
    ...(criterion === undefined ? {} : { criterion: { ...criterion, setAfterReading: false } }),
    ...(method === undefined ? {} : { method: { ...(plain as MentionBody).method, thresholdFixedAfterReading: true } }),
  };
}
