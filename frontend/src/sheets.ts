/** The printed sheets, the same as in backend/handfont/layout.py. */

export interface Box {
  char: string;
  version: number;
}

/** Font units in the side of a box, and from its top to the line the letters stand on. */
export const SIDE = 1662.5;
export const BASELINE = 1225;
export const X_HEIGHT = 437.5;
/** In millimetres. */
export const CELL = 19;

const LATIN = "abcdefghijklmnopqrstuvwxyz";
const CYRILLIC = "абвгдеёжзийклмнопрстуфхцчшщъыьэюяәғқңөұүһі";
const DIGITS = "0123456789";
const SIGNS = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~";
const TWICE = new Set(LATIN + CYRILLIC + DIGITS);

const boxes = (chars: string): Box[] =>
  [...chars].flatMap((char) =>
    TWICE.has(char)
      ? [
          { char, version: 0 },
          { char, version: 1 },
        ]
      : [{ char, version: 0 }],
  );

export const SHEETS = [
  {
    title: "Latin letters, digits and signs",
    boxes: boxes(LATIN + LATIN.toUpperCase() + DIGITS + SIGNS),
  },
  {
    title: "Russian and Kazakh letters",
    boxes: boxes(CYRILLIC + CYRILLIC.toUpperCase() + "₸№«»"),
  },
];

export const BOXES = SHEETS.flatMap((sheet) => sheet.boxes);

export const keyOf = ({ char, version }: Box) => char + version;
