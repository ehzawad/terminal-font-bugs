# Bangla in the terminal

![before and after](docs/before-after.png)

## What was wrong

A terminal is a grid. Every character gets a fixed number of columns, and programs rely on that to know where the cursor is.
Bangla does not work that way: `কে` is stored as ক + ে but drawn with ে first, `স্ত্রী` is seven characters drawn as one shape,
and letters have very different widths. Apps with free layout (Safari, Notes, an Apple Watch) place the finished shapes
wherever they fit. A terminal cannot, so two things break:

1. **Drawing.** macOS Terminal lets the system shape the text, then forces the pieces back onto the grid by counting the
   characters behind each piece. When a vowel is drawn before its consonant, that count runs backwards: some letters are
   counted twice, others not at all. Result: gaps, overlaps and text that drifts to the right.
2. **Counting.** Terminal gives vowel signs such as া ি ে one column each. The zsh that ships with macOS thinks they take none,
   so the cursor at the prompt drifts to the left and editing corrupts the line. vim counts the same way as Terminal.

## The fix

* **A font made for the grid** (`font/`). Every syllable is a single glyph drawn to fill exactly the columns the terminal
  gives it, so there is nothing left to reorder or misplace. Based on Noto Sans Bengali. Your own font stays in use for
  everything that is not Bangla.
* **A shell that counts the same way** (branch `macos`). A private copy of zsh with ten vowel signs and the two joiners corrected.

| branch | what it holds |
|---|---|
| `main` | the font, its generator, tests |
| `macos` | installer for macOS Terminal.app: `mac/install`, undo with `mac/uninstall` |

## Rebuilding the font

`font/build.py OUT.ttf` needs Python 3, HarfBuzz (`brew install harfbuzz`) and the variable Noto Sans Bengali font in
`~/Library/Fonts`. `--cell` is the column width of your terminal font in thousandths of its size (SF Mono: 618).

## Tests

* `tests/gridcheck.swift FONT TEXT...` lays text out the way Terminal does and reports anything off the grid or split.
* `tests/termsim.swift OUT.png SIZE TEXT [FONT]` draws text the way Terminal does.
* `tests/edit_fuzz.py zsh|vim ROUNDS SEED PROGRAM` applies random edits and checks that the screen shows what the program holds.

The font is under the SIL Open Font License (`font/OFL.txt`).
