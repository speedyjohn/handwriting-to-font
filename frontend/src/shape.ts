import { BASELINE } from "./sheets";

/** x and y of a point, of its two handles, of the next point and so on. In font units, y up. */
export type Outline = number[];

/** An SVG path inside a box, where y points down from its top. */
export function toPath(outlines: Outline[]): string {
  return outlines
    .map((numbers) => {
      const at = (index: number) =>
        `${numbers[index % numbers.length]} ${BASELINE - numbers[(index + 1) % numbers.length]!}`;
      let path = `M${at(0)}`;
      for (let index = 0; index < numbers.length; index += 6)
        path += `C${at(index + 2)} ${at(index + 4)} ${at(index + 6)}`;
      return path + "Z";
    })
    .join("");
}
