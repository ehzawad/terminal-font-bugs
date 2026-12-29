# Ubuntu

![before and after](../docs/ubuntu-before-after.png)

Neovim in Ubuntu's terminal, with the word তোমার selected.

    sudo apt update && sudo apt upgrade     # the changed library has to fit the version on your machine
    ubuntu/install                          # asks for your password
    ubuntu/uninstall                        # takes it all away again

Then close all terminal windows and open a new one. There is nothing to set and no font to choose. All steps from the beginning are in the
[main README](../README.md#ubuntu).

Ready for Ubuntu 24.04, 26.04 and 26.10, on PCs and on ARM machines. Every terminal that uses Ubuntu's terminal library VTE gets the
fix. Tested: Ptyxis, GNOME Terminal, GNOME Console, Tilix, Terminator and Xfce Terminal. If you add another terminal later, run
`ubuntu/install` again. Not changed: Konsole, kitty, Alacritty, WezTerm, foot, the terminal in VS Code, and terminals installed as a
snap or flatpak, which bring their own library.

## What was wrong

A terminal gives every character a fixed number of columns, and programs rely on that to know where the cursor is.

1. **Drawing.** VTE draws every letter alone, with nothing but its own vowel signs, from the left edge of its column. But Bangla letters
   join: ন্ত is three characters and one shape. So joint letters fell apart into pieces with a hasanta, wide letters such as আ ran into
   the next one, narrow ones left holes, and the line along the top (মাত্রা) was broken everywhere.
2. **Counting.** Neovim 0.11 and newer gives a whole syllable one column, while the terminal and nearly all other programs give each
   letter one. So the cursor and highlights stood in the wrong place and editing left broken lines behind.

## The fix

* **The terminal draws whole words** (`vte/`). A word is shaped as a whole and drawn over the columns of its characters. It uses
  a font made for this (`../font/BanglaTerminal-Regular.ttf`, letters from Noto Sans Bengali, weight matched to Ubuntu Sans Mono) that
  keeps the letters nearly the same size everywhere and draws the top line through. Colours, highlights, underlines, the cursor and
  the mouse go by the place where the letters are drawn. Programs see no difference, and everything that is not Bangla looks exactly as
  before.
* **Neovim counts like the terminal** (`nvim/bangla-terminal.lua`). It corrects Neovim's table of characters in memory, for Bangla only,
  and only in terminals that count this way. Vim needs nothing, and neither does the older Neovim of Ubuntu 24.04.

## What `install` changes

* `/usr/local/lib/<machine>/libvte-2.91*.so.0`: Ubuntu's terminal library, compiled from Ubuntu's source with the changes in `vte/`.
  Programs find it before the original in `/usr/lib`, which stays as it is
* `/usr/local/share/bangla-terminal/`: the font and two small scripts, one for updates and one for the shells
* `/etc/dpkg/dpkg.cfg.d/bangla-terminal`: tells dpkg, which apt uses, to run the first script after every change of packages
* `/usr/local/share/nvim/site/plugin/bangla-terminal.lua` and the same file in `~/.local/share/nvim/site/plugin/`, because plugin
  managers such as lazy.nvim read only the second place
* one line at the end of `~/.bashrc` and `~/.zshrc`, if you have them: it reads the second script, for zsh and for `ls`, see below

**When Ubuntu updates its terminal library**, the script removes our copy. So the terminal keeps starting and gets every fix that Ubuntu
publishes, but Bangla looks as before until you get the matching library: pull this branch, or compile it with `ubuntu/build`, then run
`ubuntu/install` again.

**On a server** only the parts for Neovim and the shells get installed. Bangla is drawn by the terminal you sit at. Neovim asks that
terminal for its name, also through ssh; if it cannot tell (for example behind a tmux on another computer), put `LC_BANGLA_TERMINAL=1`
into the environment there, or `vim.g.bangla_terminal = true` into Neovim's `init.lua`. The Mac's own Terminal does not say its name:
put `export LC_BANGLA_TERMINAL=1` into `~/.zshrc` on the Mac, ssh takes it along.

## Shells and other programs

| | |
|---|---|
| Vim, nano, less, tmux, git, grep, column | count like the terminal, nothing to do. One exception: in tmux a letter right after an invisible joiner loses its column, as in উত্‍সব, the old spelling of উৎসব |
| zsh | showed signs as codes, ক<09c1> for কু, and Ctrl-R wrote over the command line. `install` switches both off |
| `ls` in 26.04 and 26.10 | gives া and ৗ no column, so lists of Bangla names were crooked. `install` makes `ls` mean the older `ls`, which Ubuntu still ships as `gnuls` |
| bash | right while you type, correct and look through old commands with the arrow keys. Two faults of its own, in every terminal: a sign can be missing on the screen, after a change in the middle of a command of several rows (about 2 changes in 100) and in a command that Ctrl-R has found (in 26.04 about 1 search in 4); and Ctrl-R writes over its own prompt if the line already holds text that is not English. The command itself is always right, and Ctrl-L draws it again. `bash/` holds a tested patch; Ubuntu's bash stays as it is, so that it keeps getting security updates |
| Python 3.13 and newer | its new prompt gives some signs too many columns. `export PYTHON_BASIC_REPL=1` in `~/.bashrc` brings the older prompt back, which counts right but has no colours |
| git | shows Bangla file names as numbers until you say `git config --global core.quotePath false` |

## What it cannot do

* Words do not fit their columns: রাষ্ট্রপতি gets eight and fills a good six, আজ gets two and would need more than three. The letters still
  have nearly the same size everywhere (in ordinary text 97 of 100 are 1.03 to 1.16 times as wide as in print), and the spaces between
  words take the difference, as in a justified newspaper column. One word in ten has more than a whole column to spare. Beside a quote
  mark, a bracket or a slash, and at the start of a line in front of a colon or comma, this room looks like a blank that somebody typed.
* A few short words get so little room that their letters are narrower: in the middle of a line 0.76 times as wide as in print in আজ, 0.86
  times in আর and আলো. A tight word may also hang over about a quarter column into the blank on each side. The cursor on such a blank is
  a little narrower.
* The columns of a joint letter share its drawing: in ন্ত the cursor marks the left or the right half.
* The last word of a line moves to the cursor while you type behind it, and back to its place when the cursor leaves.
* Bold and italic are made from the regular weight.
* A word of more than 24 columns is spaced in two or more pieces, whose letters can differ a little in width. Its top line stays whole in
  real words written together (none of 6,000 chains of 20 to 60 columns broke). In a chain of the same syllable it can break:
  after 84 columns in হাহাহা…, sooner with joint letters (ন্ত্র nine times).
* A word that the edge of the window cuts in two is drawn as two words.
* The font knows about 900 joint letters: all those in 120,000 words, and more. One that is missing is drawn with a visible hasanta, and so
  are পঙ্ক্তি and উদ্গ্রীব, because Noto Sans Bengali draws them that way.
* With a font whose rows are low, such as DejaVu Sans Mono, the tip of the tallest signs (ষ্ট্রূ) may reach a pixel into the next row.
* Vim, and Neovim in Ubuntu 24.04, show the invisible joiner in a word such as র‍্যাব as `<200d>`. Vim has no setting that helps. Neovim can
  hide it, at a price: see the head of `nvim/bangla-terminal.lua`. Newer Neovim, nano and printed text are fine.
* In Neovim h, l, x and backspace go letter by letter, as in Vim, no longer by whole syllables. Neovim 0.10, which no Ubuntu above has, is
  left as it is.
* It takes about 20 MB of memory.

## Building it yourself

    ubuntu/build 26.04                      # in a Docker container; without a release: for this machine's
    ubuntu/build --here                     # without Docker, on this machine; installs about 300 packages
    ubuntu/build --for arm64 26.04          # for ARM machines, on a PC

It takes Ubuntu's own source package, adds the changes in `vte/` and writes to `lib/`. The same version gives the same files, byte for
byte, so you can check the ones in this repository. The changes are there for VTE 0.76 and 0.84; for a version in between or after them
it tries the nearest older one.

The font comes from `../font/build.py`, which needs Python 3, HarfBuzz and the variable Noto Sans Bengali font:

    font/build.py --vte --src 'NotoSansBengali[wdth,wght].ttf' --weight 420 --stem 78 --head 70 --tall 1.13 --style Regular --usweight 400 \
        --top 1000 --bottom -262 --asc 1037 --desc -287 font/BanglaTerminal-Regular.ttf

## Tests

`ubuntu/tests/run` starts a container for each release and runs everything in about 3 minutes; the first time it also has to build the test
machines:

* `install_test`: install, updates by apt and dpkg, uninstall without a trace, a stop at every step, a full disk
* `unchanged`: other scripts, emoji, lines and colours look exactly as with Ubuntu's own library, pixel by pixel
* `redraw`: after each of thousands of small random changes the window looks as if everything had been drawn anew; links, underlines,
  lists, tables and scrolling
* `fuzz`: random text and control sequences do not stop it, apart from a fault in the scroll buffer that Ubuntu's own library has too
* `desktop`: real terminals on a Wayland desktop, with text typed into Vim and Neovim
* `nvim_test.py`, `programs`: random edits in Neovim, zsh, Vim and nano, searches in the history of zsh, and lists of Bangla file names; the
  screen has to show what the program holds

`font_check.py` compares 120,000 words with the letters of Noto Sans Bengali. It needs the map that `font/build.py --map` writes.

## Licences

Everything here is under the MIT licence (`../LICENSE`), except for the parts that belong to other projects:

| files | licence |
|---|---|
| `lib/`, `vte/`: VTE, the terminal library of the GNOME project, and the changes to it | LGPL, version 3 or later, with small parts under permissive licences such as MIT |
| `bash/`: patches for bash | GPL, version 3 or later, like bash itself |
| `../font/*.ttf`: derived from Noto Sans Bengali | SIL Open Font License (`../font/OFL.txt`) |

The changes to VTE and bash were made in December 2026. Copyright (c) 2026 ehzawad, under the licences in the table.

`licences/` holds the texts of the LGPL and the GPL, Ubuntu's lists of who holds the copyright in VTE, and in `notices.txt` the notices
that those lists leave out.

The libraries in `lib/` are not Ubuntu's own: they contain these changes. Their source is Ubuntu's source package
[vte2.91](https://launchpad.net/ubuntu/+source/vte2.91) in the version that the folder is named after, together with the files in `vte/`;
`ubuntu/build` puts the two together.
