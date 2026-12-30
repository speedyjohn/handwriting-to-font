import type { Stroke } from "./paper";
import { toPath } from "./shape";
import type { Page } from "./writing";

const paths = new WeakMap<object, Path2D>();

/** Draws a page on a canvas that has its proportions. */
export function paint(canvas: HTMLCanvasElement, page: Page, width: number, withPaper: boolean): void {
  const { paper } = page;
  canvas.width = Math.round(width);
  canvas.height = Math.round((width * paper.height) / paper.width);
  const context = canvas.getContext("2d")!;
  const scale = canvas.width / paper.width;
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.lineCap = context.lineJoin = "round";
  context.setTransform(scale, 0, 0, scale, 0, 0);
  if (withPaper) for (const stroke of paper.strokes) draw(context, stroke);
  for (const stroke of page.strokes) draw(context, stroke);
  for (const { form, color, matrix } of page.letters) {
    let path = paths.get(form.outlines);
    if (!path) paths.set(form.outlines, (path = new Path2D(toPath(form.outlines, 0))));
    context.setTransform(scale, 0, 0, scale, 0, 0);
    context.transform(...matrix);
    context.fillStyle = color;
    context.fill(path);
  }
}

function draw(context: CanvasRenderingContext2D, { points, width, color }: Stroke): void {
  context.beginPath();
  for (const point of points) context.lineTo(...point);
  context.lineWidth = width;
  context.strokeStyle = color;
  context.stroke();
}
