# Handwriting to Font

Write the alphabet once on paper, take a photo and get a font of your own hand. Latin, Russian and Kazakh.

![A photo of a filled in sheet, then text typed in the same handwriting](docs/demo.gif)

1. **Open the PDF** and print the sheets you need: one for Latin, digits and signs, one for Russian and Kazakh.
2. Fill in the boxes with a dark pen and **open the photos**. Any phone will do, the sheet doesn't have to lie straight.
3. Try the font right on the page, give it a name and **download the .ttf**.

Small letters and digits have two boxes. Write each of them twice and the font takes turns, so the two "l" in "hello" are not copies of each other.

A letter that went wrong can be drawn again on the screen. With a stylus or a patient finger you can make the whole font that way, without a printer.

## The notebook

![A page of notes on squared paper with the settings next to it](docs/notebook.png)

Type or paste a text and it is written into a notebook in your hand, ready to print.

- **Squares, Lines, Slanted, Dots, Blank** - on a school notebook page (165 x 205 mm), A5 or A4
- **Left page, Right page, Both** - the red margin is always on the outer side, with Both the text goes from page to page
- **Heading, Underline, Second pen** - for the words you select. In the text they are `# `, `__words__` and `**words**`
- **Haste** - from very tidy to a bit untidy
- **Only ink** - leaves out the lines, to print on a real notebook page
- **Download PDF** - all pages in their real size. Print them at 100%, not "fit to page"

## Running it

You need Python 3.12+ and Node 20+.

```bash
cd frontend
npm install
npm run build

cd ../backend
pip install -e .
uvicorn handfont.app:app
```

Open http://localhost:8000. For frontend work, run `npm run dev` alongside.

There is also a command line version:

```bash
handwriting-to-font --sheets sheets.pdf
handwriting-to-font page1.jpg page2.jpg --name "Anna" -o anna.ttf
```

Tests: `pip install -e .[dev] && pytest` in `backend`, `npm test` in `frontend`.

## How it works

1. **Finding the sheet.** The black squares in the corners are ArUco markers. They tell which sheet it is, which way is up and how the camera was tilted. Three of them are enough.
2. **Flattening the paper.** Paper bends, and half a millimetre is enough to make letters jump up and down in the font. So the program looks for all 154 crossings of the printed grid, and a smooth surface laid through them shows how the paper is bent.
3. **Finding the ink.** The lines are printed pale on purpose. Where they are is known, so the program measures how dark they came out and takes only what is darker. A piece of ink belongs to the box that holds most of it, tails may cross the border.
4. **Drawing the outlines.** The edge is read from the shades of grey, which makes it finer than the pixels. Then Schneider's algorithm fits as few Bezier curves as possible, usually 10 to 25 in a letter.
5. **Spacing.** Every letter is cut into thin horizontal bands. The distance between two letters is an average over the bands where the narrow places count the most, and every pair is moved until it looks the same. What all pairs have in common becomes the margins of the letters, the rest becomes kerning.
6. **Taking turns.** A letter switches to its second version if the same one is among the four before it. This is an OpenType rule inside the font, no program has to know about it.

The notebook works in the browser. It asks the browser how wide the letters of the font are and how close they stand, so the spacing is the same as in any other program. Then it places every letter itself, a bit higher or lower, turned or larger, and lets the two versions take turns. The same text and settings always give the same page, until you ask for another try. The PDF stores the outline of each letter once and only points to it, a page is about 80 KB and sharp at any size.

The server keeps nothing. Your letters and notes are saved in your browser.

## Limits

- separate letters only, joined-up writing doesn't fit into boxes
- a pencil is usually too pale
- no accented letters like é or ü yet
- the notebook doesn't hyphenate, and it has no small digits for formulas like H2O
- photos up to 4 MB after the browser makes them smaller, the more pixels, the cleaner the curves
- browsers take turns by themselves, in Word you have to switch on "Use Contextual Alternates" in the font settings

The example handwriting is not real. `backend/tests/letters.py` describes the way of the pen for every letter, and `backend/tests/hand.py` writes them with a shaky hand on a sheet and "takes a photo" of it. That way the tests know the right answer. If a real photo of yours doesn't work, please open an issue with it.

The letters on the sheets are printed in [Inter](https://github.com/rsms/inter), the site uses [Geist](https://github.com/vercel/geist-font) and [Bodoni Moda](https://github.com/indestructible-type/Bodoni) (all OFL).
