import type { Form, Metrics } from "./metrics";
import { parseNote, type Line, type Sign } from "./note";
import { makePaper, type Paper, type PaperOptions, type Side, type Stroke } from "./paper";

export interface WritingOptions extends Omit<PaperOptions, "side"> {
  side: Side | "both";
  ink: string;
  second: string;
  /** 1 is what suits the lines. */
  size: number;
  /** From 0, like a font, to 1, in a great hurry. */
  haste: number;
  /** The width of the pen as a share of the height of a small letter. */
  pen: number;
  seed: number;
}

export interface Letter {
  form: Form;
  color: string;
  /** From font units with y down to millimetres on the page, in the order of canvas and PDF. */
  matrix: [number, number, number, number, number, number];
}

export interface Page {
  side: Side;
  paper: Paper;
  letters: Letter[];
  /** Lines drawn by hand under words. */
  strokes: Stroke[];
}

interface Placed {
  sign: Sign;
  form: Form | undefined;
  x: number;
  width: number;
}

interface Word {
  before: number;
  letters: Placed[];
  width: number;
}

/** Writes a text into a notebook. The same options and seed always give the same pages. */
export function write(text: string, options: WritingOptions, metrics: Metrics): Page[] {
  const papers = {
    left: makePaper({ ...options, side: "left" }),
    right: makePaper({ ...options, side: "right" }),
  };
  const { rows, length } = papers.left;
  const xHeight = papers.left.xHeight * options.size;
  const scale = xHeight / metrics.xHeight;
  const random = makeRandom(options.seed);
  const pages: Page[] = [];
  let row = rows.length;

  const nextRow = (placed: Placed[], width: number, heading: boolean) => {
    if (row >= rows.length) {
      const side = options.side === "both" ? (pages.length % 2 ? "right" : "left") : options.side;
      pages.push({ side, paper: papers[side], letters: [], strokes: [] });
      row = 0;
    }
    const page = pages.at(-1)!;
    const indent = heading ? Math.max(0, (length - width) / 2) : random() * options.haste * 1.2;
    drawRow(page, placed, page.paper.start + indent, rows[row++]!, { ...options, scale, xHeight }, random);
  };

  for (const line of parseNote(text)) {
    let placed: Placed[] = [];
    let x = 0;
    for (const word of makeWords(line, metrics, scale, length, options.haste, random)) {
      if (placed.length && x + word.before + word.width > length) {
        nextRow(placed, x, line.heading);
        placed = [];
        x = 0;
      } else x += word.before;
      for (const letter of word.letters) placed.push({ ...letter, x: x + letter.x });
      x += word.width;
    }
    nextRow(placed, x, line.heading);
  }
  return pages;
}

function makeWords(
  line: Line,
  metrics: Metrics,
  scale: number,
  length: number,
  haste: number,
  random: () => number,
): Word[] {
  const words: Word[] = [];
  const last = new Map<string, number>();
  let word: Word = { before: 0, letters: [], width: 0 };
  let previous = "";
  const finish = () => {
    if (word.letters.length) words.push(word);
    word = { before: 0, letters: [], width: 0 };
    previous = "";
  };
  for (const sign of line.signs) {
    if (!sign.char.trim()) {
      if (word.letters.length) finish();
      word.before += metrics.space * scale * (1 + (random() - 0.4) * haste * 0.7);
      continue;
    }
    const forms = metrics.forms(sign.char);
    // Letters take turns, so the same shape never comes twice in a row.
    const turn = last.has(sign.char) ? last.get(sign.char)! + 1 : Math.floor(random() * 2);
    last.set(sign.char, turn);
    const form = forms[turn % (forms.length || 1)];
    const width = (form?.advance ?? metrics.space * 1.5) * scale;
    const kerning = previous ? metrics.kerning(previous, sign.char) * scale : 0;
    // A word longer than a row goes on in the next one.
    if (word.letters.length && word.width + kerning + width > length) finish();
    else word.width += kerning;
    word.letters.push({ sign, form, x: word.width, width });
    word.width += width;
    previous = sign.char;
  }
  finish();
  return words;
}

/** A pen leaves less ink where it is pressed less. */
function fade(color: string, amount: number): string {
  const parts = [1, 3, 5].map((at) => {
    const value = parseInt(color.slice(at, at + 2), 16);
    return Math.round(value + (255 - value) * amount)
      .toString(16)
      .padStart(2, "0");
  });
  return `#${parts.join("")}`;
}

interface RowOptions extends WritingOptions {
  scale: number;
  xHeight: number;
}

function drawRow(
  page: Page,
  placed: Placed[],
  start: number,
  baseline: number,
  { scale, xHeight, haste, ink, second, pen, ruling }: RowOptions,
  random: () => number,
): void {
  const wobble = (size: number) => (random() + random() - 1) * size * haste;
  // Without lines to follow, rows go up or down.
  const slope = wobble(ruling === "blank" ? 0.022 : 0.005);
  let drift = wobble(0.12 * xHeight);
  let lightness = 0.12 * haste;
  const colorOf = (sign: Sign) => (sign.second ? second : ink);

  for (const { sign, form, x } of placed) {
    drift = drift * 0.8 + wobble(0.17 * xHeight);
    lightness = Math.min(Math.max(lightness * 0.8 + 0.03 * haste + wobble(0.16), 0), 0.35);
    if (!form) continue;
    const angle = slope + wobble(0.09);
    const size = scale * (1 + wobble(0.17));
    const lean = wobble(0.16);
    const [cos, sin] = [Math.cos(angle) * size, Math.sin(angle) * size];
    const middle = start + x + (form.shift + form.middle) * scale + wobble(0.03 * xHeight);
    const foot = baseline + x * slope + drift;
    page.letters.push({
      form,
      color: fade(colorOf(sign), lightness),
      matrix: [cos, sin, -lean * size - sin, cos, middle - cos * form.middle, foot - sin * form.middle],
    });
  }

  for (let index = 0; index < placed.length; index++) {
    const first = placed[index]!;
    if (!first.sign.underline) continue;
    while (placed[index + 1]?.sign.underline && placed[index + 1]!.sign.second === first.sign.second) index++;
    const from = start + first.x;
    const to = start + placed[index]!.x + placed[index]!.width;
    const steps = Math.max(2, Math.round((to - from) / 12));
    const below = baseline + 0.36 * xHeight;
    page.strokes.push({
      points: Array.from({ length: steps + 1 }, (_, step) => {
        const x = from + ((to - from) * step) / steps;
        return [x, below + (x - start) * slope + wobble(0.09 * xHeight)];
      }),
      width: pen * xHeight,
      color: colorOf(first.sign),
    });
  }
}

/** Mulberry32, a small generator that can be started again from the same place. */
function makeRandom(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let value = Math.imul(state ^ (state >>> 15), 1 | state);
    value = (value + Math.imul(value ^ (value >>> 7), 61 | value)) ^ value;
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}
