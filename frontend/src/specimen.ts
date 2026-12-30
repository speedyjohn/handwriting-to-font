import type { Hand } from "./hand";

export const SAMPLES: Record<string, string> = {
  en: "The quick brown fox jumps over the lazy dog, and no two balloons look the same.",
  ru: "Съешь же ещё этих мягких французских булок, да выпей чаю.",
  kk: "Ғылым таппай мақтанба, орын таппай баптанба, құмарланып шаттанба, ойнап босқа күлуге.",
};

const LINE = 1.5;
const PLAIN_FACE = '"Geist Variable", sans-serif';

/** The text set in the handwriting, on lines like in an exercise book. */
export class Specimen {
  private face: FontFace | null = null;
  private count = 0;

  constructor(
    private text: HTMLTextAreaElement,
    private missing: HTMLElement,
  ) {}

  /** The name of the font on the page, if there is one. */
  get family(): string | null {
    return this.face?.family ?? null;
  }

  async wear(data: ArrayBuffer): Promise<void> {
    // A new name every time, browsers keep the old letters otherwise.
    const face = new FontFace(`hand-${++this.count}`, data);
    await face.load();
    document.fonts.add(face);
    this.text.style.fontFamily = `"${face.family}", ${PLAIN_FACE}`;
    if (this.face) document.fonts.delete(this.face);
    this.face = face;
    this.rule();
  }

  /** Back to an ordinary font, when nothing is written yet. */
  undress(): void {
    if (this.face) document.fonts.delete(this.face);
    this.face = null;
    this.text.style.fontFamily = PLAIN_FACE;
    this.rule();
  }

  resize(size: number): void {
    this.text.style.fontSize = `${size}px`;
    this.rule();
  }

  /** Puts the ruled lines exactly under the letters, wherever the font has its baseline. */
  private rule(): void {
    const size = parseFloat(this.text.style.fontSize);
    const context = document.createElement("canvas").getContext("2d")!;
    context.font = `${size}px ${this.text.style.fontFamily || "sans-serif"}`;
    const { fontBoundingBoxAscent: up, fontBoundingBoxDescent: down } = context.measureText("x");
    const line = Math.round(size * LINE);
    this.text.style.lineHeight = `${line}px`;
    this.text.style.setProperty("--line", `${line}px`);
    this.text.style.setProperty("--base", `${Math.round((line - up - down) / 2 + up)}px`);
    this.text.style.setProperty("--x-height", `${Math.round(size * 0.4375)}px`);
  }

  check(hand: Hand): void {
    const absent = missingFrom(this.text.value, (char) => hand.has(char));
    this.missing.hidden = absent.length === 0;
    this.missing.textContent = `Not written yet: ${absent.slice(0, 24).join(" ")}${absent.length > 24 ? " ..." : ""}`;
  }
}

/** Signs that programs put in on their own look like the plain ones on the sheet. */
export const PLAIN: Record<string, string> = {
  "\u2018": "'",
  "\u2019": "'",
  "\u201c": '"',
  "\u201d": '"',
  "\u201e": '"',
  "\u2010": "-",
  "\u2011": "-",
  "\u2013": "-",
  "\u2014": "-",
  "\u2212": "-",
};

export function missingFrom(text: string, has: (char: string) => boolean): string[] {
  const chars = [...new Set(text)].filter((char) => char.trim());
  return chars.filter((char) => !has(PLAIN[char] ?? char));
}
