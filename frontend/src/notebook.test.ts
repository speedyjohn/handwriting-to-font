import { expect, test } from "vitest";
import type { Metrics } from "./metrics";
import { parseNote, plainText } from "./note";
import { makePaper, type PaperOptions, type Ruling } from "./paper";
import { makePdf } from "./pdf";
import { write, type WritingOptions } from "./writing";

const square = [
  1000, 0, 1000, 100, 1000, 200, 1000, 400, 1100, 400, 1200, 400, 1400, 400, 1400, 200, 1400, 100,
];
const metrics: Metrics = {
  space: 300,
  xHeight: 400,
  forms: (char) =>
    char === "?"
      ? []
      : [0, 1].map((version) => ({
          key: char + version,
          outlines: [square],
          shift: -1000,
          middle: 1200,
          advance: 500,
        })),
  kerning: () => 0,
};
const paper: PaperOptions = {
  ruling: "squares",
  format: "school",
  side: "right",
  margin: true,
  everySecond: false,
};
const options: WritingOptions = {
  ...paper, side: "right", ink: "#0000ff", second: "#ff0000", size: 1, haste: 0.5, pen: 0.14, seed: 1,
}; // prettier-ignore

test("marks make headings, lines under words and a second colour", () => {
  const [heading, line] = parseNote("# One\na **b __c__** d");
  expect(heading!.heading).toBe(true);
  expect(line!.signs.filter((sign) => sign.second).map((sign) => sign.char)).toEqual(["b", " ", "c"]);
  expect(line!.signs.filter((sign) => sign.underline).map((sign) => sign.char)).toEqual(["c"]);
});

test("marks without a pair stay in the text", () => {
  expect(plainText("2 ** 3, __init, #tag")).toBe("2 ** 3, __init, #tag");
});

test("the margin is on the outer side and the pages of a spread mirror each other", () => {
  const right = makePaper(paper);
  const left = makePaper({ ...paper, side: "left" });
  expect(right.strokes.at(-1)!.points[0]![0]).toBe(145);
  expect(left.strokes.at(-1)!.points[0]![0]).toBe(20);
  expect(left.length).toBe(right.length);
  expect(left.start).toBeGreaterThan(20);
});

test("nothing is printed outside of any page", () => {
  for (const ruling of ["squares", "lines", "slanted", "dots", "blank"] as Ruling[])
    for (const format of ["school", "a5", "a4"] as const)
      for (const side of ["left", "right"] as const) {
        const { width, height, strokes, rows } = makePaper({ ...paper, ruling, format, side });
        for (const [x, y] of strokes.flatMap((stroke) => stroke.points)) {
          expect(x).toBeGreaterThanOrEqual(0);
          expect(x).toBeLessThanOrEqual(width + 0.02);
          expect(y).toBeGreaterThanOrEqual(0);
          expect(y).toBeLessThanOrEqual(height);
        }
        expect(rows.at(-1)).toBeLessThan(height);
      }
});

test("a long text keeps every letter, inside the rows, on alternating pages", () => {
  const text = "word another ".repeat(600) + "x".repeat(300);
  const pages = write(text, { ...options, side: "both" }, metrics);
  expect(pages.length).toBeGreaterThan(2);
  expect(pages.slice(0, 3).map((page) => page.side)).toEqual(["left", "right", "left"]);
  expect(pages.flatMap((page) => page.letters)).toHaveLength(text.replaceAll(" ", "").length);
  for (const page of pages)
    for (const { matrix, form } of page.letters) {
      const middle = matrix[4] + matrix[0] * form.middle;
      expect(middle).toBeGreaterThan(page.paper.start);
      expect(middle).toBeLessThan(page.paper.start + page.paper.length);
    }
});

test("a hurried letter stays where a calm one would stand", () => {
  const middles = (haste: number) =>
    write("abcdefgh", { ...options, haste }, metrics)[0]!.letters.map(({ matrix, form }) => ({
      x: matrix[4] + matrix[0] * form.middle,
      y: matrix[5] + matrix[1] * form.middle,
    }));
  const calm = middles(0);
  middles(1).forEach(({ x, y }, index) => {
    // The whole row may start up to 1.2 mm later.
    expect(x - calm[index]!.x).toBeGreaterThan(-0.2);
    expect(x - calm[index]!.x).toBeLessThan(1.4);
    expect(Math.abs(y - calm[index]!.y)).toBeLessThan(2);
  });
});

test("a pen in a hurry gets lighter in places, but never pale", () => {
  const colors = (haste: number) => {
    const { letters } = write("abc ".repeat(80), { ...options, haste }, metrics)[0]!;
    return letters.map(({ color }) => parseInt(color.slice(1, 3), 16));
  };
  expect(new Set(colors(0))).toEqual(new Set([0]));
  expect(new Set(colors(1)).size).toBeGreaterThan(5);
  expect(Math.max(...colors(1))).toBeLessThan(100);
});

test("the same letter takes turns and a missing one is left blank", () => {
  const keys = write("aa?a", options, metrics)[0]!.letters.map((letter) => letter.form.key);
  expect(keys).toHaveLength(3);
  expect(keys[0]).not.toBe(keys[1]);
  expect(keys[1]).not.toBe(keys[2]);
});

test("without haste letters stand exactly on the line, and a seed repeats itself", () => {
  const calm = write("abc", { ...options, haste: 0 }, metrics)[0]!;
  for (const { matrix } of calm.letters) expect(matrix[5]).toBe(calm.paper.rows[0]);
  expect(write("abc", options, metrics)).toEqual(write("abc", options, metrics));
  expect(write("abc", { ...options, seed: 2 }, metrics)).not.toEqual(write("abc", options, metrics));
});

test("the PDF has real sizes, right offsets and no lines when only ink is wanted", () => {
  const pages = write("# a\nb", options, metrics);
  const pdf = makePdf(pages, true);
  expect(pdf).toContain("/MediaBox [0 0 467.717 581.102]");
  const start = Number(/startxref\n(\d+)/.exec(pdf)![1]);
  const offsets = [...pdf.slice(start).matchAll(/^(\d{10}) 00000 n/gm)].map((found) => Number(found[1]));
  offsets.forEach((offset, index) => expect(pdf.slice(offset)).toMatch(new RegExp(`^${index + 1} 0 obj`)));
  expect(makePdf(pages, false).length).toBeLessThan(pdf.length);
});
