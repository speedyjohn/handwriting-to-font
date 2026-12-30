import type { Stroke } from "./paper";
import type { Outline } from "./shape";
import type { Page } from "./writing";

const POINTS_PER_MM = 72 / 25.4;

/** A PDF in the real size of the notebook. Every letter is stored once and only placed on the pages. */
export function makePdf(pages: Page[], withPaper: boolean): string {
  const objects: string[] = ["<< /Type /Catalog /Pages 2 0 R >>", ""];
  const add = (object: string) => objects.push(object);
  const stream = (entries: string, data: string) =>
    add(`<< ${entries} /Length ${data.length} >>\nstream\n${data}\nendstream`);

  const letters = new Map<string, number>();
  for (const { form } of pages.flatMap((page) => page.letters))
    if (!letters.has(form.key)) {
      const box = "/BBox [-9000 -9000 9000 9000]";
      letters.set(form.key, stream(`/Type /XObject /Subtype /Form ${box}`, outline(form.outlines)));
    }
  const names = [...letters.values()].map((id) => `/G${id} ${id} 0 R`).join(" ");

  const kids = pages.map((page) => {
    const { width, height, strokes } = page.paper;
    const content = [
      `${POINTS_PER_MM.toFixed(5)} 0 0 ${(-POINTS_PER_MM).toFixed(5)} 0 ${pt(height)} cm 1 J 1 j`,
      ...(withPaper ? strokes : []).map(draw),
      ...page.strokes.map(draw),
      ...page.letters.map(({ form, color, matrix }) => {
        const place = matrix.map((value, index) => value.toFixed(index < 4 ? 7 : 3)).join(" ");
        return `q ${rgb(color)} rg ${place} cm /G${letters.get(form.key)!} Do Q`;
      }),
    ].join("\n");
    const id = stream("", content);
    return add(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pt(width)} ${pt(height)}] ` +
        `/Resources << /XObject << ${names} >> >> /Contents ${id} 0 R >>`,
    );
  });
  objects[1] = `<< /Type /Pages /Kids [${kids.map((id) => `${id} 0 R`).join(" ")}] /Count ${kids.length} >>`;
  return assemble(objects);
}

function assemble(objects: string[]): string {
  let file = "%PDF-1.4\n";
  const offsets = objects.map((object, index) => {
    const offset = file.length;
    file += `${index + 1} 0 obj\n${object}\nendobj\n`;
    return `${String(offset).padStart(10, "0")} 00000 n \n`;
  });
  const table = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.join("")}`;
  const trailer = `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${file.length}\n%%EOF\n`;
  return file + table + trailer;
}

function outline(outlines: Outline[]): string {
  return outlines
    .map((numbers) => {
      const at = (index: number) =>
        `${numbers[index % numbers.length]!} ${-numbers[(index + 1) % numbers.length]!}`;
      let path = `${at(0)} m`;
      for (let index = 0; index < numbers.length; index += 6)
        path += ` ${at(index + 2)} ${at(index + 4)} ${at(index + 6)} c`;
      return `${path} h`;
    })
    .join("\n")
    .concat(" f");
}

function draw({ points, width, color }: Stroke): string {
  const path = points.map(([x, y], index) => `${x.toFixed(3)} ${y.toFixed(3)} ${index ? "l" : "m"}`);
  return `${rgb(color)} RG ${width.toFixed(3)} w ${path.join(" ")} S`;
}

const pt = (mm: number) => (mm * POINTS_PER_MM).toFixed(3);
const rgb = (color: string) =>
  [1, 3, 5].map((at) => (parseInt(color.slice(at, at + 2), 16) / 255).toFixed(3)).join(" ");
