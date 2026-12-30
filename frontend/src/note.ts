/** The text of a note: "# " starts a heading, __this__ is underlined and **this** takes the second pen. */

export interface Sign {
  char: string;
  second: boolean;
  underline: boolean;
}

export interface Line {
  heading: boolean;
  signs: Sign[];
}

const MARKED = /\*\*(?=\S)(.+?)\*\*|__(?=\S)(.+?)__/su;

export function parseNote(text: string): Line[] {
  return text
    .trimEnd()
    .replaceAll("\t", "    ")
    .split(/\r?\n/)
    .map((line) => {
      const heading = /^#\s+(?=\S)/.exec(line)?.[0];
      return { heading: !!heading, signs: parse(line.slice(heading?.length ?? 0), false, !!heading) };
    });
}

function parse(text: string, second: boolean, underline: boolean): Sign[] {
  const found = MARKED.exec(text);
  if (!found) return [...text].map((char) => ({ char, second, underline }));
  const [whole, colored, underlined] = found;
  return [
    ...parse(text.slice(0, found.index), second, underline),
    ...parse(colored ?? underlined!, second || !!colored, underline || !!underlined),
    ...parse(text.slice(found.index + whole.length), second, underline),
  ];
}

export const plainText = (text: string): string =>
  parseNote(text)
    .map((line) => line.signs.map((sign) => sign.char).join(""))
    .join("\n");
