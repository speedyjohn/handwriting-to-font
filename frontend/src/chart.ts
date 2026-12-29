import type { Hand } from "./hand";
import { toPath } from "./shape";
import { keyOf, SHEETS, SIDE, type Box } from "./sheets";

/** All the boxes of the sheets with what was written in them. */
export class Chart {
  private cells = new Map<string, HTMLButtonElement>();

  constructor(root: HTMLElement, onChoose: (box: Box) => void) {
    for (const sheet of SHEETS) {
      const grid = document.createElement("div");
      grid.className = "grid";
      grid.role = "group";
      grid.ariaLabel = sheet.title;
      for (const box of sheet.boxes) {
        const cell = document.createElement("button");
        cell.type = "button";
        cell.innerHTML = `<span></span><svg viewBox="0 0 ${SIDE} ${SIDE}" aria-hidden="true"><path /></svg>`;
        cell.firstElementChild!.textContent = box.char;
        cell.addEventListener("click", () => onChoose(box));
        this.cells.set(keyOf(box), cell);
        grid.append(cell);
      }
      root.append(grid);
    }
  }

  show(hand: Hand): void {
    for (const sheet of SHEETS)
      for (const box of sheet.boxes) {
        const cell = this.cells.get(keyOf(box))!;
        const glyph = hand.get(box);
        cell.classList.toggle("empty", !glyph);
        cell.ariaLabel = `${describe(box)}${glyph ? "" : ", not written yet"}`;
        cell.querySelector("path")!.setAttribute("d", glyph ? toPath(glyph.outlines) : "");
      }
  }

  focus(box: Box): void {
    this.cells.get(keyOf(box))!.focus();
  }
}

export function describe({ char, version }: Box): string {
  const kind = /\p{Lu}/u.test(char) ? "Capital " : /\p{L}/u.test(char) ? "Letter " : "";
  return `${kind}${char}${version ? ", second version" : ""}`;
}
