import { toBlob } from "./photo";
import { CELL } from "./sheets";

type Point = [x: number, y: number];

/** One box to draw a letter in with a mouse, a finger or a stylus. */
export class Pad {
  /** In millimetres. */
  pen = 0.7;
  onChange = (): void => undefined;
  private context: CanvasRenderingContext2D;
  private last: Point = [0, 0];
  private middle: Point = [0, 0];
  private drawing = false;
  isEmpty = true;

  constructor(private canvas: HTMLCanvasElement) {
    this.context = canvas.getContext("2d")!;
    this.context.lineCap = "round";
    this.context.lineJoin = "round";
    canvas.addEventListener("pointerdown", (event) => this.start(event));
    canvas.addEventListener("pointermove", (event) => this.move(event));
    for (const type of ["pointerup", "pointercancel"] as const)
      canvas.addEventListener(type, () => (this.drawing = false));
  }

  clear(): void {
    this.context.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.isEmpty = true;
    this.onChange();
  }

  /** Black on white, as the server wants it. */
  async picture(): Promise<Blob> {
    const paper = document.createElement("canvas");
    paper.width = this.canvas.width;
    paper.height = this.canvas.height;
    const context = paper.getContext("2d")!;
    context.fillStyle = "#fff";
    context.fillRect(0, 0, paper.width, paper.height);
    context.drawImage(this.canvas, 0, 0);
    return toBlob(paper, "image/png");
  }

  private start(event: PointerEvent): void {
    if (event.button !== 0 || this.drawing) return;
    this.canvas.setPointerCapture(event.pointerId);
    this.drawing = true;
    this.last = this.middle = this.place(event);
    this.line(this.last);
    if (this.isEmpty) {
      this.isEmpty = false;
      this.onChange();
    }
  }

  private move(event: PointerEvent): void {
    if (!this.drawing) return;
    // Browsers join fast moves into one event, the points in between make the curve smooth.
    const events = event.getCoalescedEvents?.() ?? [];
    for (const step of events.length ? events : [event]) this.line(this.place(step));
  }

  private line(to: Point): void {
    const middle: Point = [(this.last[0] + to[0]) / 2, (this.last[1] + to[1]) / 2];
    this.context.lineWidth = (this.pen / CELL) * this.canvas.width;
    this.context.beginPath();
    this.context.moveTo(...this.middle);
    this.context.quadraticCurveTo(...this.last, ...middle);
    this.context.stroke();
    this.last = to;
    this.middle = middle;
  }

  private place(event: PointerEvent): Point {
    const { left, top, width, height } = this.canvas.getBoundingClientRect();
    return [
      ((event.clientX - left) / width) * this.canvas.width,
      ((event.clientY - top) / height) * this.canvas.height,
    ];
  }
}
