# Bangla in the terminal

![before and after](docs/before-after.png)

**[See how it breaks and how it was fixed](https://ehzawad.github.io/terminal-font-bugs/)**, with words that you can switch between before and after.

## Install

| You use | What to install |
|---|---|
| Terminal on a **Mac** | branch `macos`, see [Mac](#mac) |
| a terminal on **Ubuntu** 24.04, 26.04 or 26.10 | branch `ubuntu`, see [Ubuntu](#ubuntu) |
| iTerm2 on a Mac | nothing. Turn on Settings > General > Experimental > "Draw Devanagari and similar scripts at their natural width" |

You do not need branch `main`. It only holds the font, its source and its tests.

### Mac

1. Open Terminal and type these three lines:

   ```sh
   git clone --depth 1 -b macos https://github.com/ehzawad/terminal-font-bugs.git
   cd terminal-font-bugs
   mac/install
   ```

   If macOS offers to install the command line developer tools, accept, wait until that is done, and start again with the first line.
2. A new Terminal window opens. Use this one, or any window you open from now on. In windows that were open before, the letters are right
   too, but the cursor can still be in the wrong place while you type.
3. To check, type `echo 'আমার সোনার বাংলা, আমি তোমায় ভালোবাসি।'` there. It should look like the first line under "After" in the picture.

It needs no password and changes nothing outside your home folder. This is what you get:

* the font "Bangla Terminal"
* a Terminal profile "<your profile> Bangla": a copy of your own with this font. New windows use it from now on
* a private copy of zsh that counts Bangla letters the way Terminal does, and a few lines in `~/.zshenv` that start it
* one file for vim, so that selected text stays readable

Tested on macOS 27.3 with an Apple chip. The details are in
[`mac/README.md`](https://github.com/ehzawad/terminal-font-bugs/blob/macos/mac/README.md).

### Ubuntu

1. Open a terminal and type these five lines. They ask for your password.

   ```sh
   sudo apt update && sudo apt upgrade
   sudo apt install git
   git clone --depth 1 -b ubuntu https://github.com/ehzawad/terminal-font-bugs.git
   cd terminal-font-bugs
   ubuntu/install
   ```

   Do not leave out the first line: the new terminal library has to fit the version on your machine.
2. Close all terminal windows and open a new one.
3. To check, type `echo 'আমার সোনার বাংলা, আমি তোমায় ভালোবাসি।'` there. The words should be whole, with an unbroken line along the top.

This is what you get:

* Ubuntu's own terminal library (VTE) with the changes for Bangla, in `/usr/local/lib`. The original stays in its place
* the font "Bangla Terminal". There is nothing to choose, the library finds it
* one file that makes Neovim count Bangla letters the way the terminal does
* one line in `~/.bashrc` and `~/.zshrc`, if you have these files
* a small script that takes the changed library out again when Ubuntu updates its own, so that your terminal always starts

It works in Ptyxis, GNOME Terminal, GNOME Console, Tilix, Terminator and Xfce Terminal, on PCs and on ARM machines. It does not work in
Konsole, kitty, Alacritty, WezTerm, foot and VS Code, nor in terminals installed as a snap or flatpak. The details are in
[`ubuntu/README.md`](https://github.com/ehzawad/terminal-font-bugs/blob/ubuntu/ubuntu/README.md).

### Update or remove

Keep the folder `terminal-font-bugs`. In this folder, type:

| | Mac | Ubuntu |
|---|---|---|
| get the newest version | `git pull && mac/install` | `git pull && ubuntu/install` |
| remove everything | `mac/uninstall` | `ubuntu/uninstall` |

## What was wrong

The page [ehzawad.github.io/terminal-font-bugs](https://ehzawad.github.io/terminal-font-bugs/) shows the problem, the cause and both
fixes step by step. Here is the short version.

A terminal is a grid. Every character gets a fixed number of columns, and programs rely on that to know where the cursor is.
That suits English: one letter, one column, and it never moves or changes its shape. Arabic letters do change their shape, but
each keeps a column and its place in the row, so most of it survives (in the picture only the first letter of the row is lost).
Bangla and Hindi do not work that way: `কে` is stored as ক + ে but drawn with ে first, `স্ত্রী` is six characters drawn as one
shape, and letters have very different widths.

![the same text in the same fonts, on the grid and without it](docs/grid-or-font.png)

So it is not the font that is wrong: the same text in the same fonts is right as soon as the grid is gone. Apps with free layout
(Safari, Notes, an Apple Watch) ask the font how wide each shape is and put the next one right behind it. A terminal cannot, so
two things break:

1. **Drawing.** macOS Terminal lets the system shape the text, then forces the pieces back onto the grid by counting the
   characters behind each piece. When a vowel is drawn before its consonant, that count runs backwards: some letters are
   counted twice, others not at all. Result: gaps, overlaps and text that drifts to the right.
2. **Counting.** Terminal gives vowel signs such as া ি ে one column each. The zsh that ships with macOS thinks they take none,
   so the cursor at the prompt drifts to the left and editing corrupts the line. vim counts the same way as Terminal.

## The fix

* **A font that lays out whole words** (`font/`). Terminal's own drawing cannot be changed, so the font does the arithmetic of the
  grid in advance. It adds up how many columns a word gets and how wide its letters really are, sets them as close to their width
  in print as it can, spaces them evenly, and draws the top line (মাত্রা) through without a break. Every column still belongs to
  the character the terminal expects there, so the cursor, selections, colours and underlines stay where they should. All of this
  happens inside the font, in Apple's `morx` state machines. The letters come from Noto Sans Bengali. Your own font stays in use
  for everything that is not Bangla.
* **A shell that counts the same way** (branch `macos`). A private copy of zsh with ten signs (ং ঃ া ি ী ে ৈ ো ৌ ৗ) and the two
  joiners corrected.

| branch | what it holds |
|---|---|
| `main` | the font, its generator, tests, and the [page](https://ehzawad.github.io/terminal-font-bugs/) that explains it all (`docs`) |
| `macos` | installer for macOS Terminal.app: `mac/install`, undo with `mac/uninstall` |
| `ubuntu` | installer for Ubuntu's terminals and Neovim: `ubuntu/install`, undo with `ubuntu/uninstall` |

This page is about the Mac. Ubuntu's terminals have the same grid, but their source code is open, so there the terminal itself draws
whole words; `ubuntu/README.md` on that branch tells the rest.

## What a font cannot change

* Words do not fit their columns: যান্ত্রিক gets seven and needs about four, আজ gets two and needs three. The font keeps the
  letters nearly the same size everywhere (in ordinary text 98 of 100 are 1.02 to 1.16 times as wide as in print) and lets the
  space between words vary instead, as a justified newspaper column does.
* Most of the room that a word does not need stands in front of it, so that a comma or question mark stands close behind it (the
  font cannot see them: they come from your other font). The price: a word full of joint letters, such as রাষ্ট্র, begins a line
  a good two columns further to the right, and stands as far from an opening quote or bracket. The few words with even more room,
  such as স্বরাষ্ট্রমন্ত্রী and স্বাস্থ্যকেন্দ্রে, keep part of it behind them.
* A few short words get so little room that their letters are narrower all the same: 0.7 times as wide as in print in আজ and আলু,
  0.86 times in আর and আলো. Such words also reach up to a third of a column into the space in front of them. The font cannot see
  what stands there, so they run into a hyphen, an opening quote mark or an = right in front of them (জল-ফল).
* A suffix stands right behind its number (৪র্থ, ১০টি), so its room goes behind it: a comma or full stop there is half a column to
  almost a whole one away.
* A letter does not always stand in the column it is counted in. In ordinary text it is a third of a column away on average and in
  99 of 100 cases less than one and a half, so a highlight or the cursor box inside a word may sit a little next to its letter.
* Programs that swap text and background colour can hide what stands outside the coloured box: letters at the edge of a highlight
  inside a word, or the left edge of a word that reaches into the space in front of it. `mac/install` takes care of vim. For search
  hits in `less`, use `export LESS='--use-color -DSy'`.
* A highlight that begins or ends between a letter and a vowel sign with a column of its own (কি, কো, কা) takes the whole syllable
  along with the part behind it.
* If the last syllable of a row is a single letter with a sign that has no column of its own (শু, শিশু, দিক্), a highlight or
  underline that ends there misses the last column.
* Terminal rounds its column to whole points. The font is made for the exact width of SF Mono, so gaps inside a word can differ by
  about a point at sizes where the rounding is large (12, 14 and 17 points). Menlo, Monaco and Courier New are a little narrower and
  work too, with the least even gaps at 14 points. Below 10 points the top line shows small breaks.
* Words of more than 24 columns are spaced in two or more pieces. In very long words the top line can break: rarely in real words
  written together (7 of 6,000 chains of 20 to 60 columns), in হাহাহা… from the 22nd হা on, and sooner in a chain of one wide joint
  letter (স্ত্রী five times).
* ো and ৌ stored as two separate signs (ে + া) leave one empty column behind them. Every common keyboard types them as one, but macOS
  apps store the names of files that way. `ls | iconv -f UTF-8-MAC -t UTF-8` joins them again.
* The wrong order া + ে, which old web text is full of, is drawn like ো, as Chrome and Firefox do. macOS's own apps show a dotted circle.
* The font knows a fixed list of about 900 joint letters: all those in 120,000 words of macOS's own word list, and more. One that is
  missing is drawn with a visible hasanta.

## Other terminals

Every terminal places letters with code of its own, so there is no fix that works in all of them. `BanglaTerminal-Light.ttf` does
the arithmetic of macOS Terminal.app; elsewhere it would only be wrong in a different way.

* **iTerm2** has a switch for this, which is off at first (tested with 3.7.11): Settings > General > Experimental > "Draw
  Devanagari and similar scripts at their natural width". Bangla then looks as in print, without this font. Letters right in front
  of a question mark or a closing bracket can still be a little off.
* **Ubuntu's terminals** are open source, so there the terminal itself is fixed: see branch `ubuntu`.

## Rebuilding the font

`font/build.py OUT.ttf` needs macOS, Python 3, HarfBuzz (`brew install harfbuzz`) and the variable Noto Sans Bengali font in
`~/Library/Fonts`. It takes less than a minute and 800 MB of memory. `--cell` is the column width of your terminal font in
thousandths of its size (SF Mono: 618). `--aim` is the letter width that every word tries to get, `--inner` sets how much room goes
between the parts of a syllable, `--after` and `--front` how much may stay behind a word and in front of it, and `--hang` how far a
tight word may reach into the space in front of it. `font/need.py` measures how far letters have to move in a list of words; the
tables in `build.py` that limit this come from it. `--vte` makes the font for the changed terminal library on branch `ubuntu`,
which places the words itself.

Every build for the Mac carries eight digits of its own in its PostScript name (`BanglaTerminal-Light-f3b9a434`). A program that
runs keeps a font it has loaded and never looks for a newer one of the same name; with a new name `mac/install` can bring it into
an open Terminal.

## Tests

`tests/run` compiles five small Swift tools, builds the font under a test name and runs everything, in a minute or two. The parts:

* `tests/check.py` lays text out by Terminal's own rules and checks that every letter is the one Noto Sans Bengali draws, that
  nothing leaves the grid, that highlights cover the right columns, and that every word has one letter width, even gaps, an
  unbroken top line and little room behind it. `--points` does the same on columns as wide as Terminal makes them at a given
  text size.
* `tests/lexicon.swift` collects about 120,000 words from the list macOS takes its typing suggestions from, so that the font is also
  tested on words nobody here chose.
* `tests/shapes.py` lays every letter over the one in print: nothing misplaced, nothing missing, no hole in the top line.
* `tests/fuzz.py` checks words that are half typed, cut off, recoloured, repeated, random or next to digits; `tests/ink.py` looks for
  letters that touch where print keeps them apart; `tests/minimize.py` shortens a failing string; `tests/trace.py` shows what became
  of a word.
* `tests/sheet.swift` draws text as normal apps do and as Terminal does, one above the other; `tests/picture.swift` draws the first
  picture on this page.
* `tests/words.swift` reads Bangla text from the language files that come with macOS, as test text; `tests/words.txt` holds single
  words from there.
* On branch `macos`: `tests/edit_fuzz.py zsh|vim ROUNDS SEED PROGRAM` applies random edits and checks that the screen shows what the
  program holds, `tests/hook_test.py` checks which windows get the private zsh, and `tests/install_test.py` installs and uninstalls on
  imaginary Macs in a throw-away folder.

## Licence

The code is under the MIT licence (`LICENSE`). Fonts are not: the ones in `font/`, any that `font/build.py` makes, and
the letter shapes in `docs/letters.js` are derived from Noto Sans Bengali and stay under the SIL Open Font License
(`font/OFL.txt`), as that licence demands. On branch `ubuntu`, the
terminal library VTE and the changes to VTE and bash stay under the licences of those projects; `ubuntu/README.md` there lists them.
