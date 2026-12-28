" Installed by mac/install, removed by mac/uninstall.
" In a Bangla word a letter can stand a little beside the columns it is counted in. Vim marks selected and found text by
" changing the colour of the letters too, and then the part of a letter that stands outside the box has the colour of the
" window and cannot be seen. Here the mark changes only the background.
if has('gui_running') || $TERM_PROGRAM !=# 'Apple_Terminal' | finish | endif
let s:mine = {}

function! s:Mark(group, dark, light) abort
  let [id, mode] = [synIDtrans(hlID(a:group)), &termguicolors ? 'gui' : 'cterm']
  let own = has_key(s:mine, a:group) && synIDattr(id, 'bg', mode) ==? s:mine[a:group][mode]
  if !own && synIDattr(id, 'reverse', mode) !=# '1' && synIDattr(id, 'fg', mode) ==# '' | return | endif      " your colour scheme already does it
  let [index, rgb] = &background ==# 'dark' ? a:dark : a:light
  execute 'highlight' a:group 'cterm=NONE ctermfg=NONE ctermbg=' . index 'gui=NONE guifg=NONE guibg=' . rgb
  let s:mine[a:group] = {'cterm': index, 'gui': rgb}
endfunction

function! s:Marks() abort
  call s:Mark('Visual', [239, '#4e4e4e'], [252, '#d0d0d0'])
  call s:Mark('Search', [58, '#5f5f00'], [228, '#ffff87'])
  call s:Mark('IncSearch', [94, '#875f00'], [222, '#ffd787'])
  call s:Mark('CurSearch', [94, '#875f00'], [222, '#ffd787'])
endfunction

augroup bangla_terminal
  autocmd!
  autocmd ColorScheme,VimEnter * call s:Marks()
  autocmd OptionSet background,termguicolors call s:Marks()
  if exists('##TermResponseAll') | execute 'autocmd TermResponseAll background call s:Marks()' | endif      " Terminal has told vim whether the window is dark
augroup END
call s:Marks()
