import "@fontsource-variable/bodoni-moda/opsz.css";
import "@fontsource-variable/geist";
import "./style.css";
import { buildFont, readSheet, type Glyph } from "./api";
import { Chart } from "./chart";
import { Editor } from "./editor";
import { Hand } from "./hand";
import { Notebook } from "./notebook";
import { readPhoto } from "./photo";
import { saveFile } from "./save";
import { BOXES, SHEETS } from "./sheets";
import { SAMPLES, Specimen } from "./specimen";

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const text = byId<HTMLTextAreaElement>("text");
const size = byId<HTMLInputElement>("size");
const gap = byId<HTMLInputElement>("gap");
const name = byId<HTMLInputElement>("name");
const files = byId<HTMLInputElement>("files");
const save = byId<HTMLButtonElement>("save");
const open = byId<HTMLButtonElement>("open");

const hand = new Hand();
const specimen = new Specimen(text, byId("missing"));
const notebook = new Notebook(hand);
const editor = new Editor(hand);
const chart = new Chart(byId("chart"), (box) => editor.open(box));

let request = new AbortController();
let reading = false;

function say(figure: string, message: string): void {
  byId("figure").textContent = figure;
  byId("message").textContent = message;
}

function sayWhatIsThere(note = ""): void {
  const count = hand.all.length;
  const figure = `${count} ${count === 1 ? "glyph" : "glyphs"}`;
  if (hand.isExample) say(figure, "This hand is only an example. Yours takes two sheets of paper and a pen.");
  else if (count === 0) say("No glyphs yet", "Open a photo of a sheet, or draw the first letter.");
  else say(figure, note || "Your own hand. It stays in this browser until you go back to the example.");
}

/** Shows the letters and asks the server for a font of them. */
async function refresh(note = ""): Promise<void> {
  chart.show(hand);
  specimen.check(hand);
  showSheets();
  document.body.classList.toggle("own", !hand.isExample);
  byId("reset").hidden = hand.isExample;
  save.disabled = hand.all.length === 0;
  sayWhatIsThere(note);

  request.abort();
  request = new AbortController();
  const { signal } = request;
  if (!hand.all.length) {
    specimen.undress();
    notebook.wear(null);
    return;
  }
  try {
    const data = await buildFont("Preview", Number(gap.value), hand.all, signal);
    if (signal.aborted) return;
    await specimen.wear(data);
    notebook.wear(specimen.family);
  } catch (error) {
    if (!signal.aborted) say("No preview", (error as Error).message);
  }
}

function showSheets(): void {
  byId("sheets").replaceChildren(
    ...SHEETS.map((sheet, index) => {
      const figure = document.createElement("figure");
      const written = sheet.boxes.filter((box) => hand.get(box)).length;
      const thumb = hand.photos[index];
      figure.innerHTML = `${thumb ? `<img alt="" width="45" height="60" />` : "<i></i>"}<figcaption></figcaption>`;
      figure.querySelector("img")?.setAttribute("src", thumb!);
      figure.querySelector("figcaption")!.textContent =
        `Sheet ${index + 1}: ${written} of ${sheet.boxes.length}`;
      if (!hand.isExample || !thumb) return figure;
      const link = document.createElement("a");
      link.href = `/example/sheet-${index + 1}.jpg`;
      link.target = "_blank";
      link.title = `The photo of sheet ${index + 1}`;
      link.append(figure);
      return link;
    }),
  );
}

async function read(photos: File[]): Promise<void> {
  if (reading || !photos.length) return;
  reading = open.disabled = true;
  const notes: string[] = [];
  let found = 0;
  for (const [index, file] of photos.entries()) {
    say("Reading", photos.length > 1 ? `Photo ${index + 1} of ${photos.length}.` : "Looking for letters.");
    try {
      const photo = await readPhoto(file);
      const sheet = await readSheet(photo.file);
      hand.add(sheet, photo.thumb);
      found += sheet.glyphs.length;
      notes.push(`Sheet ${sheet.sheet + 1}: ${sheet.glyphs.length} of ${sheet.boxes} boxes.`);
    } catch (error) {
      notes.push(photos.length > 1 ? `${file.name}: ${(error as Error).message}` : (error as Error).message);
    }
  }
  reading = open.disabled = false;
  const note = notes.join(" ");
  if (found) await refresh(note);
  else say("Not read", note);
}

async function showExample(): Promise<void> {
  try {
    const [letters, font] = await Promise.all([fetch("/example/hand.json"), fetch("/example/hand.ttf")]);
    hand.showExample((await letters.json()) as { pen: number; glyphs: Glyph[] });
    request.abort();
    gap.value = "0";
    showGap();
    chart.show(hand);
    specimen.check(hand);
    showSheets();
    name.value = "";
    document.body.classList.remove("own");
    byId("reset").hidden = true;
    save.disabled = false;
    sayWhatIsThere();
    await specimen.wear(await font.arrayBuffer());
    notebook.wear(specimen.family);
  } catch {
    say("No example", "Could not load it. Check your connection and reload the page.");
  }
}

function showSize(): void {
  byId("size-text").textContent = `${size.value} px`;
  specimen.resize(Number(size.value));
}

function showGap(): void {
  const value = Number(gap.value);
  byId("gap-text").textContent = value > 0 ? `+${value}` : String(value);
}

async function download(): Promise<void> {
  const title = name.value.trim() || (hand.isExample ? "Example Hand" : "My Hand");
  save.disabled = true;
  try {
    const data = await buildFont(title, Number(gap.value), hand.all);
    saveFile(data, "font/ttf", `${title}.ttf`);
    say("Saved", "Open the file to install it, or go on to the notebook and write with it right here.");
  } catch (error) {
    say("Not saved", (error as Error).message);
  }
  save.disabled = false;
}

/** The address says which screen is open, so the back button works. */
function showScreen(): void {
  const screen = location.hash === "#notebook" ? "notebook" : "font";
  for (const part of document.querySelectorAll<HTMLElement>("[data-screen]"))
    part.hidden = part.dataset.screen !== screen;
  for (const link of document.querySelectorAll<HTMLAnchorElement>("nav a"))
    link.ariaCurrent = link.hash === `#${screen}` ? "page" : null;
  scrollTo(0, 0);
}

for (const button of document.querySelectorAll<HTMLButtonElement>("[data-sample]"))
  button.addEventListener("click", () => {
    text.value = SAMPLES[button.dataset.sample!]!;
    text.scrollTop = 0;
    specimen.check(hand);
  });
text.addEventListener("input", () => specimen.check(hand));
size.addEventListener("input", showSize);
gap.addEventListener("input", showGap);
gap.addEventListener("change", () => void refresh());
name.addEventListener("change", () => hand.rename(name.value));

open.addEventListener("click", () => files.click());
files.addEventListener("change", () => {
  void read([...(files.files ?? [])]);
  files.value = "";
});
byId("draw").addEventListener("click", () => {
  if (hand.isExample) {
    hand.startOwn();
    void refresh();
  }
  editor.open(BOXES.find((box) => !hand.get(box)) ?? BOXES[0]!);
});
byId("reset").addEventListener("click", () => {
  if (confirm("Your letters will be removed from this browser. Go back to the example?")) void showExample();
});
byId("panel").addEventListener("submit", (event) => {
  event.preventDefault();
  void download();
});

editor.onChange = () => void refresh();
editor.onClose = (box) => chart.focus(box);

document.addEventListener("dragover", (event) => event.preventDefault());
document.addEventListener("drop", (event) => {
  event.preventDefault();
  void read([...(event.dataTransfer?.files ?? [])]);
});
document.addEventListener("paste", (event) => {
  if (event.clipboardData?.files.length) void read([...event.clipboardData.files]);
});

addEventListener("hashchange", showScreen);
showScreen();
text.value = SAMPLES.en!;
size.value = String(Math.round(Math.min(92, Math.max(40, innerWidth / 14))));
showSize();
showGap();
if (hand.restore()) {
  name.value = hand.name;
  void refresh();
} else void showExample();
