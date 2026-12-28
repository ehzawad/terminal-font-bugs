-- bangla-terminal.lua: makes Neovim count the columns of Bangla text the way the terminal does.
--
-- GNOME Terminal, Ptyxis and the other terminals made with VTE give a column to every Bangla letter and to every vowel sign that
-- stands beside a letter: কা is 2 columns, ক্ষ is 2, ক্ষা is 3. Marks above and below a letter take none, invisible joiners neither.
-- Neovim 0.11 and newer gives a whole syllable one column (কা 1, ক্ষা 1). So the cursor stands in the wrong place and editing leaves
-- broken lines behind.
--
-- Neovim has no setting for this. It reads the kind of each character from a table in its memory (libutf8proc). This file corrects the
-- Bangla part of that table in the running Neovim. No file on the disk changes, no other script changes, and if anything is not exactly
-- as expected, nothing is done at all.
--
-- Install: copy it to ~/.local/share/nvim/site/plugin/ (for you) or /usr/local/share/nvim/site/plugin/ (for everybody).
-- It switches itself on where the terminal counts like this: VTE, xterm, urxvt, st, and tmux or screen on this computer. (Only the
-- screen 5 of Ubuntu 26.10 gives marks a column too, in every program.) Neovim's own way stays in other terminals and in the windows of
-- graphical front ends. ":echo strdisplaywidth('ক্ষা')" shows 3 when it is on and 1 when it is off.
-- To decide yourself, write one of these into ~/.config/nvim/init.lua, or type it after a colon (":lua vim.g ...") to try it:
--     vim.g.bangla_terminal = true         on, wherever Neovim runs
--     vim.g.bangla_terminal = false        off
-- Some terminals count like this but do not say their name, such as macOS Terminal. And tmux and screen are not trusted when they run on
-- another computer or when Neovim is started with sudo. For these put LC_BANGLA_TERMINAL=1 into the environment of the shell. It travels
-- through ssh and sudo. A terminal that says another name, such as kitty, keeps Neovim's own way.
--
-- Neovim 0.9 (Ubuntu 24.04) counts every letter and sign right, so there this file does nothing until you switch it on as above. All that
-- is missing is this: like Vim, 0.9 shows an invisible joiner as <200d>, for example in র‍্যাব. Switched on, the file hides joiners there, at a
-- price. In every script a joiner then becomes a part of the letter before it, as a mark is: x deletes both, and :%s/JOINER//g with the
-- typed character deletes the letter too! (With its number, :%s/\%u200c//g, only the joiner goes.) And on a line that begins with a
-- joiner the cursor stands five columns too far to the right.

if vim.g.loaded_bangla_terminal or not jit or jit.os ~= 'Linux' then return end
vim.g.loaded_bangla_terminal = true
local api = vim.api
local ffi, C

---------------------------------------------------------------- 1. the correction

local function address(p) return tonumber(ffi.cast('uintptr_t', p)) end

-- First and last address of the piece of memory around p, and its rights in the language of mprotect. Only a piece that belongs to a
-- program file and cannot be written will do. (On ARM the tables stand in one piece with the program code: r-xp.)
local function data(p)
  local a = address(p)
  for line in io.lines('/proc/self/maps') do
    local from, to, access = line:match('^(%x+)%-(%x+) (%S+) %x+ %S+ %d+ +/')
    if from then
      from, to = tonumber(from, 16), tonumber(to, 16)
      if a >= from and a < to then
        return from, to, ({ ['r--p'] = 1, ['r-xp'] = 5 })[access]
      end
    end
  end
end

-- The address of the only place between from and to that holds these bytes, on an even border of `step`
local function find(bytes, from, to, step)
  local p = C.bangla_memmem(ffi.cast('void *', from), to - from, bytes, #bytes)
  if p == nil then return end
  local a = address(p)
  if a % step ~= 0 or C.bangla_memmem(ffi.cast('void *', a + 1), to - a - 1, bytes, #bytes) ~= nil then return end
  return a
end

-- Neovim 0.11 and newer. utf8proc has a record of 24 bytes for each kind of character and a table that says which record belongs to
-- which character. Byte 21 of a record says whether the character begins a new cell: 1 = it always does. Vowel signs and consonants
-- have other values there. The table entries of Bangla are pointed to a record that is the same except for this byte. A few Bangla
-- characters (ে ো ৌ ড় ঢ় য়) have a record that nobody else uses; there the byte itself is changed.
local function from_utf8proc()
  local record = C.bangla_record
  local first = record(-1)
  local function number(c) return tonumber(record(c) - first) / 24 end
  for c, byte in pairs { [0x0d] = 2, [0x41] = 1, [0x985] = 1, [0x995] = 0x81, [0x9be] = 0xc5, [0x9bf] = 0x0c, [0x9c1] = 0xc5,
    [0x9cd] = 0x45, [0x102b] = 1, [0x200d] = 0xce, [0xac00] = 9, [0x1f600] = 0x13 } do
    if record(c)[21] ~= byte or number(c) % 1 ~= 0 then return end        -- not the records this file knows
  end
  local from, to, rights = data(first)
  if not rights then return end
  local old, new, list = ffi.new('uint16_t[128]'), ffi.new('uint16_t[128]'), { rights = rights }
  for i = 0, 127 do
    local r = record(0x980 + i)
    old[i] = number(0x980 + i)
    new[i] = old[i]
    if r[21] ~= 1 and (r[0] == 5 or r[0] == 7) then                         -- 5: letter, 7: sign with a column of its own (Mc)
      if r[8] + r[9] ~= 510 or r[18] + r[19] % 4 * 256 ~= 1023 then        -- it can be taken apart or put together: its own record
        list[#list + 1] = { address(r) + 21, ffi.string(r + 21, 1), '\1' }
      else
        local like = r[0] == 5 and 0x985 or 0x102b                          -- অ, and a Myanmar sign that begins a cell
        for k = 0, 23 do
          -- the highest bit of byte 19 only says that ে + া can be joined to ো, which Neovim never does
          local a, b = r[k], record(like)[k]
          if k ~= 21 and (k == 19 and a % 128 ~= b % 128 or k ~= 19 and a ~= b) then return end
        end
        new[i] = number(like)
      end
    end
  end
  local at = find(ffi.string(old, 256), from, to, 2)
  if not at then return end
  list[#list + 1] = { at, ffi.string(old, 256), ffi.string(new, 256) }
  return list
end

-- Neovim 0.9 has a sorted table of the marks that take no column: first and last character of each group. The Bangla marks are in it,
-- the joiners U+200C and U+200D are not. Two neighbours in the table, 1A58-1A5E and 1A60, have nothing but an unused number between
-- them, so they can be one group. That makes room for the joiners.
local function from_neovim()
  local from, to, rights = data(C.bangla_anchor)
  if not rights then return end
  local row = ffi.typeof('struct { int64_t first, last; }')
  local rows = ffi.typeof('$[?]', row)
  local bangla = rows(6, { { 0x981, 0x981 }, { 0x9bc, 0x9bc }, { 0x9c1, 0x9c4 }, { 0x9cd, 0x9cd }, { 0x9e2, 0x9e3 }, { 0x9fe, 0x9fe } })
  local at = find(ffi.string(bangla, 96), from, to, 8)
  if not at then return end
  local t = ffi.cast(ffi.typeof('$ *', row), at)
  local pair, i = nil, 5
  while t[i].first < 0x200c do
    if t[i + 1].first <= t[i].last or i > 400 then return end
    if t[i].last == 0x1a5e and t[i + 1].first == 0x1a60 then pair = i end
    i = i + 1
  end
  if not pair or t[i - 1].last >= 0x200c or t[i].first <= 0x200d then return end
  local n = i - pair
  local new = rows(n)
  for k = 1, n - 2 do new[k] = t[pair + k + 1] end
  new[0].first, new[0].last = t[pair].first, t[pair + 1].last
  new[n - 1].first, new[n - 1].last = 0x200c, 0x200d
  return { rights = rights, { address(t + pair), ffi.string(t + pair, n * 16), ffi.string(new, n * 16) } }
end

local function prepare()
  ffi = require('ffi')
  if not ffi.abi('64bit') or not ffi.abi('le') then return end
  ffi.cdef [[
    const uint8_t *bangla_record(int32_t) __asm__("utf8proc_get_property");
    extern const uint8_t bangla_anchor[256] __asm__("utf8len_tab");
    void *bangla_memmem(const void *, size_t, const void *, size_t) __asm__("memmem");
    int bangla_mprotect(void *, size_t, int) __asm__("mprotect");
    int bangla_pagesize(void) __asm__("getpagesize");
  ]]
  C = ffi.C
  if vim.fn.has('nvim-0.11') == 1 then return from_utf8proc() end
  if vim.fn.has('nvim-0.10') == 0 then return from_neovim() end
end

-- Write the new bytes (which = 3) or the old ones (which = 2). Each page is writable only for that moment.
local function write(list, which)
  local size = C.bangla_pagesize()
  for _, p in ipairs(list) do
    local page = ffi.cast('void *', p[1] - p[1] % size)
    local length = p[1] % size + #p[2]
    if C.bangla_mprotect(page, length, list.rights + 2) ~= 0 then return false end
    ffi.copy(ffi.cast('void *', p[1]), p[which], #p[which])
    C.bangla_mprotect(page, length, list.rights)
  end
  return true
end

-- Ask Neovim itself: does it now count every Bangla character by the rule, and everything else as before?
local others = 'aéßक्षिநிกำ한漢ي😀🇧🇩'
local function right(before)
  local mark = {}
  for _, c in ipairs { 0x981, 0x9bc, 0x9c1, 0x9c2, 0x9c3, 0x9c4, 0x9cd, 0x9e2, 0x9e3, 0x9fe, 0x200c, 0x200d } do mark[c] = true end
  local function ok(c) return api.nvim_strwidth('ক' .. vim.fn.nr2char(c)) == (mark[c] and 1 or 2) end
  for c = 0x981, 0x9fe do if not ok(c) then return false end end
  return ok(0x200c) and ok(0x200d) and api.nvim_strwidth('ক্ষ্যা') == 4 and api.nvim_strwidth(others) == before
end

-- Measure and draw everything again. If the terminal has shown Bangla before Neovim counted right, it can hold remains that Neovim does
-- not know of. Then the screen is cleared first, twice, because during the first time a floating window still has its old picture.
local typed              -- has a key been pressed?
local function repaint()
  if vim.fn.has('nvim-0.11') == 0 then vim.cmd('let &ambiwidth = &ambiwidth') return end
  vim.fn.setcellwidths(vim.fn.getcellwidths())
  local bangla = typed
  for row = 1, vim.o.lines do
    for column = 1, bangla and 0 or vim.o.columns do
      if vim.fn.screenstring(row, column):find('\224[\166\167]') then bangla = true break end       -- the first two bytes of Bangla
    end
  end
  if bangla then vim.cmd('mode') vim.cmd('mode') end
end

local list, on           -- list: what has to be written; false when this Neovim cannot be corrected
local said = vim.env.LC_BANGLA_TERMINAL
local function set(want)
  if want == (on or false) or list == false then return end
  if not list then
    local ok, found = pcall(prepare)
    list = ok and found or false
    if not list then return end
  end
  local before = api.nvim_strwidth(others)
  local ok = write(list, want and 3 or 2) and (not want or right(before))
  if not ok then write(list, 2); list = false end
  on = ok and want
  vim.env.LC_BANGLA_TERMINAL = on and '1' or nil                            -- for a Neovim in a terminal window of this one
  if vim.v.vim_did_enter == 1 and #api.nvim_list_uis() > 0 then repaint() end
end

---------------------------------------------------------------- 2. in which terminal

local name               -- what the terminal says about itself, for example "VTE(8400)" or "tmux 3.6"
local function terminal()
  local window = name and name:find('^libvterm')                            -- a terminal window of another Neovim, or of Vim
  if window and vim.env.NVIM then return said == '1' end                    -- do as that Neovim does
  if name and not window and not name:find('^tmux') then
    return name:find('^VTE%(') ~= nil or name:find('^XTerm%(') ~= nil
  end
  if said then return said == '1' end
  -- No name, or none that helps. The environment is there at once, but it does not travel through ssh, and a terminal that was
  -- started from another one can carry the variables of the first. A tmux on another computer may count in another way.
  local e = vim.env
  local term, program = e.TERM or '', e.TERM_PROGRAM or ''
  local xterm = term == 'xterm' or term == 'xterm-256color'
  if (e.TMUX or e.STY) and (term:find('^tmux') or term:find('^screen') or xterm and program == 'tmux') then return true end
  if term:find('^rxvt%-unicode') or term:find('^st%-') then return true end
  local vte = xterm or term:find('^vte') ~= nil or term:find('^gnome') ~= nil
  return e.VTE_VERSION ~= nil and vte and (program == '' or program == 'kgx')             -- kgx: GNOME Console
end

local decide
function decide()
  if vim.fn.pumvisible() == 1 then vim.defer_fn(function() pcall(decide) end, 200) return end        -- an open menu is not drawn again: wait
  local want = vim.g.bangla_terminal
  if want == nil then
    local uis = api.nvim_list_uis()
    want = #uis > 0 and vim.fn.has('nvim-0.11') == 1                         -- 0.9 waits until it is asked, see above
    for _, ui in ipairs(uis) do want = want and ui.stdout_tty == true end
    want = want and terminal()
  end
  set(want ~= false and want ~= 0)
end

---------------------------------------------------------------- 3. when

-- Terminals that know the question for their name. Others could show it as text. For the terminal in which Neovim was started TERM counts:
-- Neovim's own word for it (term_name) is "builtin_xterm" for kitty and Ghostty on a computer that has no description of them.
local function knows(ui)
  local term = (ui.chan == 1 and vim.env.TERM or ui.term_name or ''):gsub('^builtin_', '')
  for _, t in ipairs { 'xterm', 'vte', 'gnome', 'kitty', 'ghostty', 'foot', 'wezterm', 'contour', 'konsole', 'mlterm' } do
    if term:find('^' .. t) then return true end
  end
end

local asked = {}
local function look()
  local uis = api.nvim_list_uis()
  if #uis == 0 then name, asked = nil, {} end
  pcall(decide)
  if vim.g.bangla_terminal ~= nil or vim.fn.has('nvim-0.11') == 0 then return end
  for _, ui in ipairs(uis) do
    if ui.stdout_tty and not asked[ui.chan] and knows(ui) and (ui.chan == 1 or api.nvim_ui_send) then
      asked[ui.chan] = true
      -- "What is your name?" (XTVERSION). The answer comes as the event TermResponse, nobody waits for it.
      if api.nvim_ui_send then api.nvim_ui_send('\27[>0q') else io.stdout:write('\27[>0q') end
    end
  end
end

local keys
keys = vim.on_key(function() typed = true; vim.on_key(nil, keys) end)
local group = api.nvim_create_augroup('bangla_terminal', {})
api.nvim_create_autocmd({ 'UIEnter', 'UILeave' }, { group = group, callback = look })
api.nvim_create_autocmd('User', { group = group, pattern = 'BanglaTerminal', callback = look })
api.nvim_create_autocmd('TermResponse', { group = group, callback = function()
  local answer = vim.v.termresponse:match('^\27P>|([^\27]*)')
  if answer then name = answer; pcall(decide) end
end })
vim.cmd([[call dictwatcheradd(g:, 'bangla_terminal', {-> nvim_exec_autocmds('User', {'pattern': 'BanglaTerminal'})})]])
look()
