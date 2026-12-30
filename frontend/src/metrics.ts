import type { Hand } from "./hand";
import type { Outline } from "./shape";
import { X_HEIGHT } from "./sheets";
import { PLAIN } from "./specimen";

/** One of the ways a letter was written. Everything is in font units. */
export interface Form {
  key: string;
  outlines: Outline[];
  /** From where it was drawn to where it stands in the font. */
  shift: number;
  /** The middle of the letter, where it was drawn. It turns around this point. */
  middle: number;
  advance: number;
}

/** What writing needs to know about a font. */
export interface Metrics {
  space: number;
  xHeight: number;
  forms(char: string): Form[];
  kerning(first: string, second: string): number;
}

/** Letters with flat or round tops, all as tall as an x. */
const LOW = "acemnorsuvwxzагежзиклмнопрстухчшыэя";

/** Asks the browser how it sets the font, so the notebook has the same spacing as any other program. */
export class FontMetrics implements Metrics {
  readonly space: number;
  readonly xHeight: number;
  private context = document.createElement("canvas").getContext("2d")!;
  private known = new Map<string, Form[]>();
  private pairs = new Map<string, number>();

  constructor(
    private hand: Hand,
    family: string,
  ) {
    this.context.font = `1000px "${family}"`;
    this.space = this.measure(" ").width;
    const tops = [...LOW]
      .flatMap((char) => hand.versions(char).map(({ outlines }) => bounds(outlines).top))
      .sort((a, b) => a - b);
    this.xHeight = Math.max(tops[tops.length >> 1] ?? X_HEIGHT, X_HEIGHT / 3);
  }

  forms(sign: string): Form[] {
    const char = PLAIN[sign] ?? sign;
    let forms = this.known.get(char);
    if (!forms) this.known.set(char, (forms = this.look(char)));
    return forms;
  }

  kerning(first: string, second: string): number {
    const pair = (PLAIN[first] ?? first) + (PLAIN[second] ?? second);
    let value = this.pairs.get(pair);
    if (value === undefined) {
      value = this.measure(pair, "normal").width - this.measure(pair).width;
      this.pairs.set(pair, value);
    }
    return value;
  }

  private look(char: string): Form[] {
    const alone = this.measure(char);
    return this.hand.versions(char).map(({ version, outlines }, index) => {
      const { left, right } = bounds(outlines);
      const key = char + version;
      const middle = (left + right) / 2;
      if (index === 0)
        return { key, outlines, shift: -alone.actualBoundingBoxLeft - left, middle, advance: alone.width };
      // The font shows its second version only next to the first one.
      const both = this.measure(char + char);
      const shift = both.actualBoundingBoxRight - alone.width - right;
      return { key, outlines, shift, middle, advance: both.width - alone.width };
    });
  }

  private measure(text: string, kerning: CanvasFontKerning = "none"): TextMetrics {
    this.context.fontKerning = kerning;
    return this.context.measureText(text);
  }
}

export function bounds(outlines: Outline[]): { left: number; right: number; top: number } {
  let [left, right, top] = [Infinity, -Infinity, -Infinity];
  for (const line of outlines)
    for (let start = 0; start < line.length; start += 6)
      for (let t = 0; t < 1; t += 1 / 16) {
        const at = (axis: number) => {
          const [a, b, c, d] = [0, 2, 4, 6].map((step) => line[(start + step + axis) % line.length]!);
          const s = 1 - t;
          return s ** 3 * a! + 3 * s * s * t * b! + 3 * s * t * t * c! + t ** 3 * d!;
        };
        left = Math.min(left, at(0));
        right = Math.max(right, at(0));
        top = Math.max(top, at(1));
      }
  return { left, right, top };
}
