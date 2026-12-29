import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import type { Glyph } from "./api";
import { toPath } from "./shape";
import { BOXES, keyOf, SHEETS } from "./sheets";
import { missingFrom, SAMPLES } from "./specimen";

const example = JSON.parse(readFileSync("public/example/hand.json", "utf8")) as { glyphs: Glyph[] };

test("the sheets are the same as on the server", () => {
  expect(SHEETS.map((sheet) => sheet.boxes.length)).toEqual([130, 130]);
  expect(BOXES.map(keyOf)).toEqual(example.glyphs.map(keyOf));
});

test("samples only use letters from the sheets", () => {
  const chars = new Set(BOXES.map((box) => box.char));
  for (const sample of Object.values(SAMPLES))
    expect(missingFrom(sample, (char) => chars.has(char))).toEqual([]);
});

test("missing letters are listed once, typographic signs count as plain ones", () => {
  const has = (char: string) => "dont'".includes(char);
  expect(missingFrom("don\u2019t zoom, zoom", has)).toEqual(["z", "m", ","]);
});

test("an outline becomes a closed path with y down", () => {
  const outline = [0, 0, 0, 100, 0, 200, 0, 300, 50, 300, 50, 0];
  expect(toPath([outline])).toBe("M0 1225C0 1125 0 1025 0 925C50 925 50 1225 0 1225Z");
});
