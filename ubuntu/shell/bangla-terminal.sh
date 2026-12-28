# bangla-terminal.sh   Bangla in bash and zsh. "install" puts this into /usr/local/share/bangla-terminal and adds one line to ~/.bashrc and ~/.zshrc that reads it.
if [ -n "${ZSH_VERSION-}" ]; then
    # zsh shows the Bangla signs that take no column as codes, for example ক<09c1> for কু. This shows the signs themselves.
    setopt combining_chars
    # In a history search (Ctrl-R, and / or ? in vi mode) zsh counts these signs as one column each, and then it writes over letters of the command line. So the
    # command line is drawn again after every key of Ctrl-R and at the end of every search. If the search text is too long for one row, zsh also miscounts the
    # rows, and drawing again would write over the rows above. Then it waits for the end.
    _bangla_failed=0                                                    # letters that were typed after the last one that was found
    _bangla_redraw() { zle redisplay; }
    _bangla_redraw_key() {
        typeset -g _bangla_failed=$(( ISEARCHMATCH_ACTIVE ? 0 : _bangla_failed + 1 ))
        if (( ISEARCHMATCH_END - ISEARCHMATCH_START + _bangla_failed + (ISEARCHMATCH_ACTIVE ? 15 : 23) <= COLUMNS )); then zle redisplay; fi
    }
    _bangla_vi_back() { zle .vi-history-search-backward; local r=$?; zle redisplay; return $r; }
    _bangla_vi_fwd() { zle .vi-history-search-forward; local r=$?; zle redisplay; return $r; }
    autoload -Uz add-zle-hook-widget
    add-zle-hook-widget isearch-update _bangla_redraw_key; add-zle-hook-widget isearch-exit _bangla_redraw
    zle -N vi-history-search-backward _bangla_vi_back; zle -N vi-history-search-forward _bangla_vi_fwd
fi
# The new ls of Ubuntu 26.04 gives the signs া and ৗ no column, so lists of Bangla names are crooked. The older ls is still there, as "gnuls", and counts right.
if command -v gnuls > /dev/null; then
    _bangla_ls=$(alias ls 2> /dev/null)
    case $_bangla_ls in
        "") alias ls=gnuls;;
        *"ls='ls "*) eval "alias ls='gnuls ${_bangla_ls#*"ls='ls "}";;      # keep its options; an alias for another program stays as it is
    esac
    unset _bangla_ls
fi
:
