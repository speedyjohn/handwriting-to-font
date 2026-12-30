import type { Glyph, Reading } from "./api";
import { BOXES, keyOf, type Box } from "./sheets";

const STORE = "handwriting-to-font";

interface Saved {
  pen: number;
  name: string;
  glyphs: Glyph[];
  photos: (string | null)[];
}

/** Everything written so far. It starts with the example, which gives way to the first sheet of the visitor. */
export class Hand {
  isExample = true;
  pen = 0.7;
  name = "";
  /** Small pictures of the photos the letters come from, one for each sheet. */
  photos: (string | null)[] = [null, null];
  private glyphs = new Map<string, Glyph>();

  get all(): Glyph[] {
    return BOXES.flatMap((box) => this.get(box) ?? []);
  }

  get(box: Box): Glyph | undefined {
    return this.glyphs.get(keyOf(box));
  }

  has(char: string): boolean {
    return this.glyphs.has(char + 0) || this.glyphs.has(char + 1);
  }

  versions(char: string): Glyph[] {
    return [0, 1].flatMap((version) => this.get({ char, version }) ?? []);
  }

  showExample({ pen, glyphs }: Pick<Saved, "pen" | "glyphs">): void {
    this.clear();
    this.isExample = true;
    this.pen = pen;
    this.photos = ["/example/thumb-1.jpg", "/example/thumb-2.jpg"];
    this.fill(glyphs);
    forget();
  }

  startOwn(): void {
    if (this.isExample) this.clear();
    this.isExample = false;
  }

  add(reading: Reading, photo: string): void {
    this.startOwn();
    this.pen = reading.pen;
    this.photos[reading.sheet] = photo;
    this.fill(reading.glyphs);
    this.save();
  }

  put(glyph: Glyph): void {
    this.fill([glyph]);
    this.save();
  }

  remove(box: Box): void {
    this.glyphs.delete(keyOf(box));
    this.save();
  }

  rename(name: string): void {
    this.name = name;
    this.save();
  }

  /** Brings back what was made in this browser before. */
  restore(): boolean {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE) ?? "null") as Saved | null;
      if (!saved?.glyphs.length) return false;
      this.clear();
      this.fill(saved.glyphs);
      this.pen = saved.pen;
      this.name = saved.name;
      this.photos = saved.photos;
      this.isExample = false;
      return true;
    } catch {
      return false;
    }
  }

  private fill(glyphs: Glyph[]): void {
    for (const glyph of glyphs) this.glyphs.set(keyOf(glyph), glyph);
  }

  private clear(): void {
    this.glyphs.clear();
    this.photos = [null, null];
    this.name = "";
  }

  private save(): void {
    if (this.isExample) return;
    const saved: Saved = { pen: this.pen, name: this.name, glyphs: this.all, photos: this.photos };
    try {
      localStorage.setItem(STORE, JSON.stringify(saved));
    } catch {
      // Private windows have no storage. Everything still works until the page is closed.
    }
  }
}

function forget(): void {
  try {
    localStorage.removeItem(STORE);
  } catch {
    // Nothing was stored then.
  }
}
