import type { Hand } from "./hand";
import { FontMetrics, type Metrics } from "./metrics";
import { plainText } from "./note";
import type { Format, Ruling } from "./paper";
import { paint } from "./paint";
import { makePdf } from "./pdf";
import { saveFile } from "./save";
import { missingFrom } from "./specimen";
import { write, type Page, type WritingOptions } from "./writing";

const STORE = "handwriting-to-font/notebook";
const DPI = 300;
const NOTES = {
  en: `# Photosynthesis

__Photosynthesis__ is how plants turn light into food.

**6CO2 + 6H2O = C6H12O6 + 6O2**

1. Light stage: in the thylakoids. Water is split, oxygen is let go.
2. Dark stage: in the stroma. Carbon dioxide becomes glucose.

**Important:** chlorophyll takes in red and blue light and reflects green, that is why leaves are green.`,
  ru: `# Фотосинтез

__Фотосинтез__ - процесс, при котором растения превращают энергию света в энергию химических связей.

**6CO2 + 6H2O = C6H12O6 + 6O2**

1. Световая фаза: в тилакоидах. Вода расщепляется, выделяется кислород.
2. Темновая фаза: в строме. Углекислый газ превращается в глюкозу.

**Важно:** хлорофилл поглощает красный и синий свет, а зелёный отражает, поэтому листья зелёные.`,
};

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** The second screen: a text written into a notebook with the letters of the hand. */
export class Notebook {
  private form = byId<HTMLFormElement>("notes");
  private note = byId<HTMLTextAreaElement>("note");
  private sheets = byId("pages");
  private metrics: Metrics | null = null;
  private pages: Page[] = [];
  private current = 0;
  private seed = 1;
  private frame = 0;

  constructor(private hand: Hand) {
    this.note.value = NOTES[/^(ru|kk)/.test(navigator.language) ? "ru" : "en"];
    this.restore();
    this.form.addEventListener("input", (event) => {
      const field = event.target as HTMLInputElement;
      // People skip a row of squares, but not a line.
      if (field.name === "ruling")
        this.form.querySelector<HTMLInputElement>("[name=every-second]")!.checked =
          field.value === "squares" || field.value === "dots";
      this.changed();
    });
    this.form.addEventListener("submit", (event) => {
      event.preventDefault();
      this.savePdf();
    });
    byId("picture").addEventListener("click", () => void this.savePictures());
    byId("again").addEventListener("click", () => {
      this.seed++;
      this.changed();
    });
    byId("back").addEventListener("click", () => this.turn(-1));
    byId("forward").addEventListener("click", () => this.turn(1));
    for (const button of this.form.querySelectorAll<HTMLButtonElement>("[data-mark]"))
      button.addEventListener("click", () => this.mark(button.dataset.mark!));
    new ResizeObserver(() => this.plan()).observe(this.sheets);
  }

  /** Takes the letters of the font with this name, or puts the pen away if there is none. */
  wear(family: string | null): void {
    this.metrics = family ? new FontMetrics(this.hand, family) : null;
    this.plan();
  }

  private get options(): WritingOptions & { onlyInk: boolean } {
    const data = new FormData(this.form);
    const value = (name: string) => String(data.get(name));
    return {
      ruling: value("ruling") as Ruling,
      format: value("format") as Format,
      side: value("side") as WritingOptions["side"],
      margin: data.has("margin"),
      everySecond: data.has("every-second"),
      onlyInk: data.has("only-ink"),
      ink: value("ink"),
      second: value("second"),
      size: Number(value("letter-size")) / 100,
      haste: Number(value("haste")) / 100,
      // The sheets have small letters 5 mm tall.
      pen: this.hand.pen / 5,
      seed: this.seed,
    };
  }

  private get perView(): number {
    return this.options.side === "both" ? 2 : 1;
  }

  private changed(): void {
    this.save();
    this.plan();
  }

  private plan(): void {
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(() => this.show());
  }

  private show(): void {
    if (this.form.hidden) return;
    const { options, perView } = this;
    byId("letter-size-text").textContent = `${Math.round(options.size * 100)}%`;
    byId("haste-text").textContent = `${Math.round(options.haste * 100)}%`;
    const text = plainText(this.note.value);
    const absent = missingFrom(text, (char) => this.hand.has(char));
    byId("note-missing").hidden = !this.metrics || !absent.length;
    byId("note-missing").textContent =
      `Not in your handwriting yet, left blank: ${absent.slice(0, 24).join(" ")}`;

    this.pages = this.metrics ? write(this.note.value, options, this.metrics) : [];
    byId("no-letters").hidden = !!this.metrics;
    byId<HTMLButtonElement>("save-pdf").disabled = !this.pages.length;
    byId<HTMLButtonElement>("picture").disabled = !this.pages.length;

    this.current = Math.min(this.current, Math.max(0, this.pages.length - 1));
    this.current -= this.current % perView;
    const shown = this.pages.slice(this.current, this.current + perView);
    // An open notebook has two pages, even if nothing is written on the second one.
    if (shown.length && shown.length < perView)
      shown.push(...write("", { ...options, side: "right" }, this.metrics!));
    this.sheets.classList.toggle("spread", perView === 2);
    this.sheets.replaceChildren(
      ...shown.map((page, index) => {
        const canvas = document.createElement("canvas");
        canvas.className = page.side;
        canvas.style.aspectRatio = `${page.paper.width} / ${page.paper.height}`;
        canvas.role = "img";
        canvas.ariaLabel = `Page ${this.current + index + 1}`;
        return canvas;
      }),
    );
    for (const [index, canvas] of [...this.sheets.querySelectorAll("canvas")].entries())
      paint(
        canvas,
        shown[index]!,
        canvas.clientWidth * Math.min(devicePixelRatio * 1.25, 3),
        !options.onlyInk,
      );

    const last = Math.min(this.current + perView, this.pages.length);
    const which = perView === 2 && last > this.current + 1 ? `${this.current + 1} and ${last}` : `${last}`;
    byId("page-number").textContent = this.pages.length ? `Page ${which} of ${this.pages.length}` : "";
    byId<HTMLButtonElement>("back").disabled = this.current === 0;
    byId<HTMLButtonElement>("forward").disabled = last >= this.pages.length;
  }

  private turn(direction: number): void {
    this.current += direction * this.perView;
    this.show();
  }

  /** Puts marks around the selected words, or takes them away. */
  private mark(mark: string): void {
    const { value, selectionStart: from, selectionEnd: to } = this.note;
    this.note.focus();
    if (mark === "# ") {
      const start = value.lastIndexOf("\n", from - 1) + 1;
      const isHeading = value.startsWith(mark, start);
      this.note.setRangeText(isHeading ? "" : mark, start, isHeading ? start + 2 : start, "end");
    } else {
      const words = value.slice(from, to);
      const marked = value.slice(from - 2, from) === mark && value.slice(to, to + 2) === mark;
      if (marked) this.note.setRangeText(words, from - 2, to + 2, "select");
      else {
        this.note.setRangeText(mark + words + mark, from, to, "end");
        this.note.setSelectionRange(from + 2, to + 2);
      }
    }
    this.changed();
  }

  private savePdf(): void {
    if (this.pages.length)
      saveFile(makePdf(this.pages, !this.options.onlyInk), "application/pdf", "Notes.pdf");
  }

  private async savePictures(): Promise<void> {
    const { onlyInk } = this.options;
    for (const [index, page] of this.pages.slice(this.current, this.current + this.perView).entries()) {
      const canvas = document.createElement("canvas");
      paint(canvas, page, (page.paper.width / 25.4) * DPI, !onlyInk);
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve));
      if (blob) saveFile(blob, "image/png", `Notes, page ${this.current + index + 1}.png`);
    }
  }

  private save(): void {
    const settings = Object.fromEntries(new FormData(this.form));
    try {
      localStorage.setItem(STORE, JSON.stringify({ seed: this.seed, settings }));
    } catch {
      // Private windows have no storage.
    }
  }

  private restore(): void {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE) ?? "null") as {
        seed: number;
        settings: Record<string, string>;
      } | null;
      if (!saved) return;
      this.seed = saved.seed;
      for (const field of this.form.elements) {
        if (field instanceof HTMLInputElement && field.type === "checkbox")
          field.checked = field.name in saved.settings;
        else if (field instanceof HTMLInputElement && field.type === "radio") {
          // A choice that no longer exists leaves the usual one.
          if (saved.settings[field.name] === field.value) field.checked = true;
        } else if (
          field instanceof HTMLInputElement ||
          field instanceof HTMLTextAreaElement ||
          field instanceof HTMLSelectElement
        )
          field.value = saved.settings[field.name] ?? field.value;
      }
    } catch {
      // Then it starts with the example.
    }
  }
}
