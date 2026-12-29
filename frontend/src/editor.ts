import { traceDrawing, type Glyph } from "./api";
import { describe } from "./chart";
import type { Hand } from "./hand";
import { Pad } from "./pad";
import { toPath } from "./shape";
import { BASELINE, BOXES, keyOf, SIDE, X_HEIGHT, type Box } from "./sheets";

const byId = <T extends Element>(id: string) => document.getElementById(id) as unknown as T;

/** Shows one letter up close and lets draw it again. */
export class Editor {
  onChange = (): void => undefined;
  onClose: ((box: Box) => void) | null = null;
  private dialog = byId<HTMLDialogElement>("editor");
  private pad = new Pad(byId<HTMLCanvasElement>("ink"));
  private shape = byId<SVGElement>("shape");
  private keep = byId<HTMLButtonElement>("keep");
  private removal = byId<HTMLButtonElement>("remove");
  private box: Box = BOXES[0]!;
  private removed: Glyph | null = null;
  private busy = false;

  constructor(private hand: Hand) {
    this.pad.onChange = () => this.show();
    byId("close").addEventListener("click", () => this.dialog.close());
    byId("previous").addEventListener("click", () => this.step(-1));
    byId("next").addEventListener("click", () => this.step(1));
    this.keep.addEventListener("click", () => void this.save());
    this.removal.addEventListener("click", () => this.remove());
    this.dialog.addEventListener("close", () => this.onClose?.(this.box));
    this.dialog.addEventListener("click", (event) => {
      if (event.target === this.dialog) this.dialog.close();
    });
    // Saving disables its button and the focus is gone, so the whole page listens.
    document.addEventListener("keydown", (event) => {
      if (!this.dialog.open) return;
      if (event.key === "ArrowLeft") this.step(-1);
      if (event.key === "ArrowRight") this.step(1);
    });
  }

  open(box: Box): void {
    this.box = box;
    this.removed = null;
    this.pad.pen = this.hand.pen;
    this.pad.clear();
    if (!this.dialog.open) this.dialog.showModal();
  }

  private step(by: number): void {
    if (this.busy) return;
    const index = BOXES.findIndex((box) => keyOf(box) === keyOf(this.box));
    this.open(BOXES[(index + by + BOXES.length) % BOXES.length]!);
  }

  private show(): void {
    const glyph = this.hand.get(this.box);
    const drawn = !this.pad.isEmpty;
    byId("editor-title").textContent = describe(this.box);
    this.shape.innerHTML =
      `<path class="guide" d="M0 ${BASELINE}H${SIDE}M0 ${BASELINE - X_HEIGHT}H${SIDE}" />` +
      `<path class="${drawn ? "ghost" : "glyph"}" d="${glyph ? toPath(glyph.outlines) : ""}" />`;
    this.say(
      drawn
        ? "Save it, or clear it and try again."
        : glyph
          ? "Draw over it to replace it."
          : "Not written yet. Draw it here, standing on the lower line.",
    );
    this.keep.disabled = !drawn;
    this.removal.textContent = drawn ? "Clear" : this.removed ? "Put it back" : "Remove";
    this.removal.disabled = !drawn && !glyph && !this.removed;
  }

  private remove(): void {
    if (this.busy) return;
    if (!this.pad.isEmpty) {
      this.pad.clear();
      return;
    }
    if (this.removed) {
      this.hand.put(this.removed);
      this.removed = null;
    } else {
      this.removed = this.hand.get(this.box) ?? null;
      this.hand.remove(this.box);
    }
    this.show();
    this.onChange();
  }

  private async save(): Promise<void> {
    if (this.busy) return;
    this.busy = this.keep.disabled = true;
    const { box } = this;
    try {
      const outlines = await traceDrawing(await this.pad.picture());
      this.hand.put({ ...box, outlines });
      this.busy = false;
      this.onChange();
      this.step(1);
    } catch (error) {
      this.busy = this.keep.disabled = false;
      this.say((error as Error).message);
    }
  }

  private say(message: string): void {
    byId("editor-message").textContent = message;
  }
}
