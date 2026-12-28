# macOS Terminal.app

    mac/install      # no administrator password needed
    mac/uninstall    # puts everything back; only a copy of your earlier Terminal settings stays

All steps from the beginning are in the [main README](../README.md#mac).

After pulling a newer version run `mac/install` again. Windows that are open change to the new font too; nothing has to be quit. (A new
window appears for a moment: that is how Terminal takes in a profile.) Text size, colours and title of each window stay.

What `install` changes, all inside your home folder:

* `~/Library/Fonts/BanglaTerminal-Light-….ttf`. Every version has a name of its own, because a running Terminal never looks again for a font
  it knows; earlier versions are removed
* a Terminal profile named "<your profile> Bangla", a copy of yours plus the font, used for new windows and at startup. An update keeps
  what you have changed in it, and also brings the new font to copies you have made of it. If one of those copies is your default or
  startup profile, it stays so
* `~/.local/share/bangla-terminal/`: the private zsh, a copy of your Terminal settings from before, and the names of the profiles
  that `uninstall` has to bring back or remove
* a few marked lines in `~/.zshenv` that move new Terminal windows into the private zsh
* `~/.vim/pack/bangla-terminal/`: one file that makes vim mark selected and found text by its background only. Vim's own colours
  would hide parts of letters. Colour schemes that already do this keep their colours

`/bin/zsh` is only read. Scripts, other terminal apps, tmux, screen, `zsh -c` and a `zsh` typed by hand keep using it. After a macOS
update the private copy is rebuilt by itself; if that is not possible you get the normal shell. If a window ever fails to open, use
Terminal's Shell > New Command and run `/bin/zsh -f`, then `mac/uninstall`.

## What it cannot do

* The limits that come from the grid are listed in the main README.
* The joiner spelling of র‍্য (as in র‍্যাব) shows a code such as `<200d>` while you edit it in vim or at the prompt. Printed output is fine.
* A syllable at the right edge of the window can be split across two lines.
* Programs that count Bangla differently still misplace the cursor. Measured: Neovim 0.13 and bash. Use vim and zsh.
