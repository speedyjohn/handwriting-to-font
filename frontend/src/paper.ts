/** Pages of a notebook. Everything is in millimetres from the top left corner. */

export type Ruling = "squares" | "lines" | "slanted" | "dots" | "blank";
export type Format = "school" | "a5" | "a4";
export type Side = "left" | "right";

export interface Stroke {
  points: [number, number][];
  width: number;
  color: string;
}

export interface Paper {
  width: number;
  height: number;
  /** The printed lines. */
  strokes: Stroke[];
  /** Where letters stand, from top to bottom. */
  rows: number[];
  /** Where a row of text starts and how long it is. */
  start: number;
  length: number;
  /** The height of a small letter that suits these lines. */
  xHeight: number;
}

const SIZES: Record<Format, [number, number]> = { school: [165, 205], a5: [148, 210], a4: [210, 297] };
const CELL = 5;
/** The first line to write on, the distance to the next one, and what stays free at the bottom. */
const ROWS: Record<Ruling, [number, number, number]> = {
  squares: [10, CELL, 5],
  dots: [10, CELL, 5],
  lines: [20, 8, 9],
  blank: [20, 8, 9],
  slanted: [20, 12, 9],
};
/** Small letters fill the space between two close lines there. */
const BAND = 4;
const SLANT = Math.tan((25 * Math.PI) / 180);
const SLANT_STEP = 10;

const MARGIN = 20;
const SPINE_GAP = 7;
const EDGE_GAP = 8;

const PRINT = "#a9bfdc";
const RED = "#e58a94";

export interface PaperOptions {
  ruling: Ruling;
  format: Format;
  side: Side;
  margin: boolean;
  everySecond: boolean;
}

export function makePaper({ ruling, format, side, margin, everySecond }: PaperOptions): Paper {
  const [width, height] = SIZES[format];
  // Counted from the spine, so the two pages of a spread mirror each other.
  const fromSpine = (distance: number) => (side === "right" ? distance : width - distance);
  const marginAt = Math.floor((width - MARGIN) / CELL) * CELL;

  const [first, step, bottom] = ROWS[ruling];
  const lines = range(first, height - bottom, step);
  const strokes: Stroke[] = [];
  const line = (x1: number, y1: number, x2: number, y2: number, color = PRINT, thickness = 0.16) =>
    strokes.push({ points: [[x1, y1], [x2, y2]], width: thickness, color }); // prettier-ignore

  if (ruling === "squares") {
    for (const y of range(CELL, height - 1, CELL)) line(0, y, width, y);
    for (const x of range(CELL, width - 1, CELL)) line(fromSpine(x), 0, fromSpine(x), height);
  } else if (ruling === "dots") {
    for (const y of range(CELL, height - 1, CELL))
      for (const x of range(CELL, width - 1, CELL))
        line(fromSpine(x), y, fromSpine(x) + 0.01, y, "#93a5bd", 0.42);
  } else if (ruling !== "blank") {
    for (const y of lines) line(0, y, width, y);
  }
  if (ruling === "slanted") {
    for (const y of lines) line(0, y - BAND, width, y - BAND);
    const top = lines[0]! - BAND;
    const end = lines.at(-1)!;
    const lean = (end - top) * SLANT;
    for (const x of range(SLANT_STEP, width + lean, SLANT_STEP)) {
      // Each line leans to the right and is cut off at the edges of the page.
      const y1 = x > width ? top + (x - width) / SLANT : top;
      const y2 = x < lean ? top + x / SLANT : end;
      line(Math.min(x, width), y1, Math.max(x - lean, 0), y2);
    }
  }
  if (margin) line(fromSpine(marginAt), 0, fromSpine(marginAt), height, RED, 0.25);

  const outer = margin ? marginAt - 1.5 : width - EDGE_GAP;
  const pitch = everySecond ? step * 2 : step;
  return {
    width,
    height,
    strokes,
    rows: everySecond ? lines.filter((_, index) => index % 2 === 0) : lines,
    start: side === "right" ? SPINE_GAP : width - outer,
    length: outer - SPINE_GAP,
    xHeight: ruling === "slanted" ? BAND : Math.min(pitch * 0.42, 3.1),
  };
}

function range(from: number, to: number, step: number): number[] {
  return Array.from({ length: Math.floor((to - from) / step + 1e-6) + 1 }, (_, index) => from + index * step);
}
