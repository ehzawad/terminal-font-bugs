# macOS Terminal.app

    mac/install      # no administrator password needed
    mac/uninstall    # puts everything back

What `install` changes, all inside your home folder:

* `~/Library/Fonts/BanglaTerminal-Light.ttf`
* a Terminal profile named "<your profile> Bangla", a copy of yours plus the font, set as the default
* `~/.local/share/bangla-terminal/`: the private zsh, and a copy of your Terminal settings from before
* a few marked lines in `~/.zshenv` that move new Terminal windows into the private zsh

`/bin/zsh` is only read. Scripts, other terminal apps, tmux and `zsh -c` keep using it. After a macOS update the private copy is
rebuilt by itself; if that is not possible you get the normal shell. If a window ever fails to open, use Terminal's
Shell > New Command and run `/bin/zsh -f`, then `mac/uninstall`.

## What it cannot do

* Spacing is looser than in other apps for conjuncts: স্ত্রী takes four columns because the terminal says so.
* The joiner spelling of র‍্য (as in র‍্যাব) shows a code such as `<200d>` while you edit it in vim or at the prompt. Printed output is fine.
* A syllable at the right edge of the window can be split across two lines.
* Bold Bangla is drawn in the regular weight.
* Programs with their own idea of widths still misplace the cursor: Neovim, bash, nano, the Python prompt, and apps like Claude Code.
