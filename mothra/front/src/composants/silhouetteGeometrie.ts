// The geometry of the mark of the PMZilla Lab logo (mothra-pmzilla-identity I6, I13): the five bars, the body, the eye and the dot, in the
// coordinates of the supplied logo (its mark group), with no colour and no unit. Read by the `Silhouette` component and by the icon generator;
// the colours come from the role tokens at the place of use.
// Replaces: nothing. Removal: permanent while the mark is drawn by the front.
export interface Barre {
  x: number;
  y: number;
  largeur: number;
  hauteur: number;
  rayon: number;
}

// The box of the drawing: x, y, width, height of the SVG view box.
export const BOITE = { x: 4, y: 28, largeur: 120, hauteur: 94 } as const;

export const BARRES: readonly Barre[] = [
  { x: 30, y: 86, largeur: 8, hauteur: 32, rayon: 1.5 },
  { x: 41, y: 74, largeur: 8, hauteur: 44, rayon: 1.5 },
  { x: 52, y: 62, largeur: 8, hauteur: 56, rayon: 1.5 },
  { x: 63, y: 50, largeur: 8, hauteur: 68, rayon: 1.5 },
  { x: 74, y: 36, largeur: 8, hauteur: 82, rayon: 1.5 },
];

// A path as segments, a command letter and its numbers, written out as the SVG path data.
type Segment = readonly [string, ...number[]];

export function tracer(segments: readonly Segment[]): string {
  return segments.map((segment) => segment.join(" ")).join(" ");
}

export const CORPS = tracer([
  ["M", 6, 114],
  ["C", 30, 111, 46, 100, 58, 82],
  ["C", 66, 68, 70, 54, 76, 44],
  ["C", 81, 35, 89, 30, 99, 30],
  ["C", 110, 30, 119, 35, 121, 44],
  ["C", 122, 51, 117, 55, 109, 55],
  ["C", 103, 55, 99, 58, 99, 64],
  ["C", 101, 76, 111, 88, 109, 101],
  ["C", 108, 108, 110, 112, 114, 115],
  ["L", 114, 120],
  ["L", 84, 120],
  ["C", 60, 120, 30, 120, 6, 118],
  ["Z"],
]);

export const OEIL = tracer([
  ["M", 98, 70],
  ["C", 106, 69, 113, 73, 113, 78],
  ["C", 113, 82, 108, 82, 106, 79],
  ["C", 104, 77, 101, 77, 98, 79],
  ["Z"],
]);

export const POINT = { cx: 105, cy: 40, r: 2.8 } as const;
