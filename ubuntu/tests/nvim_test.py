#!/usr/bin/env python3
"""Does Neovim count Bangla the way the terminal does?   usage: nvim_test.py [--file bangla-terminal.lua] [--words words.txt] [PART ...]

Parts (all of them if none is named). They work with the Neovim that is installed, 0.9.5, 0.11 and 0.12 were tried:
  widths  every Bangla character and more than 5,000 words: strdisplaywidth must be what the terminal gives them
  others  every other character, and samples of other scripts, must be measured as before
  edit    random editing on a pseudo-terminal: after every step the screen of a small model of the terminal must show what Neovim
          holds, and its cursor must stand where Neovim's cursor is
  shell   the same for Neovim's own terminal window, with a shell in it
  start   what the file adds to the start of Neovim
  safe    when the file switches itself on and off, also in the middle of work, and what it does when something is not as expected
The model of the terminal follows the rule of VTE: marks above and below a letter (Mn) and joiners take no column and stay with the
character before them, every other Bangla character takes one.
--without leaves the file out, to compare. --vte plays everything that Neovim wrote to a real VTE too (needs xvfb and python3-gi)."""
import argparse, base64, collections, concurrent.futures, fcntl, json, os, pty, random, re, select, shutil, signal, socket, statistics, struct, subprocess, sys, tempfile, termios, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
NOWHERE = '/no/such/directory'                          # instead of /usr/local/share and /usr/share: a copy of the file that is installed there must not disturb
WORDS = ('আমার সোনার বাংলা আমি তোমায় ভালোবাসি স্ত্রী ক্ষমা রাষ্ট্রপতি স্বাধীনতা কে কি কেন কৃষ্ণচূড়া কর্তৃপক্ষ আর্থিক দুঃখ চাঁদ হ্যাঁ বিশ্ববিদ্যালয় '
         'আস্সালামুলাইকুম পৌঁছে খুঁজে ১২৩ ৪র্থ র\u200d্যাব উদ্\u200cযাপন ড়াঢ়ায় ok vim word 漢字').split()
CONSONANTS, SIGNS = 'কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহ', 'ািীুূৃেৈোৌ'
LETTERS = list('কখগতনপবমরলশসহষযৎঅআই') + list(SIGNS) * 2 + ['্'] * 5 + ['ঁ', 'ং', 'ঃ', '়', '\u200d', '\u200c', '।', ' ', 'x', ',']
BANGLA = [c for c in [*range(0x980, 0xa00), 0x964, 0x965, 0x200c, 0x200d] if unicodedata.category(chr(c)) != 'Cn']


def columns(c):
    """columns of one character in VTE"""
    k = unicodedata.category(c)
    return 0 if k in ('Mn', 'Me') or k == 'Cf' and c != '\xad' else 2 if unicodedata.east_asian_width(c) in 'WF' else 1


def cells(s, nine=False):
    """the cells of a line: each is a character with its marks; the second half of a wide character is empty. nine: Neovim 0.9"""
    out = []; alone = False                                                 # alone: only a joiner so far, and marks
    for c in s:
        n = columns(c)
        if n: out += [c] + [''] * (n - 1); alone = False
        elif alone: pass                                                    # Neovim does not show the marks behind it, in no script
        elif out: out[-1 if out[-1] else -2] += c
        elif unicodedata.category(c) == 'Cf' and not nine: out += '<%04x>' % ord(c); alone = True      # a joiner at the start of a line
        else: out.append(' ' + c)                                           # Neovim puts a mark that has no letter on a blank
    return out


class Screen:
    """a small terminal: as much of xterm's language as Neovim writes, and the answers of VTE to Neovim's questions"""
    CSI = re.compile(r'\x1b\[([?>=<!]?)([0-9;:]*)([ -/]*)([@-~])')
    STR = re.compile(r'\x1b([\]P_^])(.*?)(?:\x07|\x1b\\)', re.S)
    ESC = re.compile(r'\x1b(?:[()*+#%][ -~]|[^\[\]P_^()*+#%])')

    def __init__(s, rows, cols, name='VTE(8400)'):
        s.R, s.C, s.name = rows, cols, name             # name: what it says when it is asked for its name; None: nothing
        s.reply = b''; s.asked = 0; s.hold = False; s.held = b''; s.pend = b''; s.log = bytearray(); s.unknown = set(); s.reset()

    def reset(s):
        s.g = [[' '] * s.C for _ in range(s.R)]; s.r = s.c = 0; s.top, s.bot, s.left, s.right = 0, s.R - 1, 0, s.C - 1
        s.wrap = False; s.lr = False; s.last = ' '; s.saved = (0, 0)

    def feed(s, b):
        s.log += b; b = s.pend + b; s.pend = b''
        try: x = b.decode()
        except UnicodeDecodeError as e: s.pend = b[e.start:]; x = b[:e.start].decode()
        i = 0
        while i < len(x):
            ch = x[i]
            if ch == '\x1b':
                m = s.CSI.match(x, i)
                if m: s.csi(m[1], [int(v.split(':')[0] or 0) for v in m[2].split(';')], m[3], m[4]); i = m.end(); continue
                m = s.STR.match(x, i)
                if m: s.string(m[1], m[2]); i = m.end(); continue
                m = s.ESC.match(x, i)
                if m: s.escape(m[0][1]); i = m.end(); continue
                s.pend = x[i:].encode() + s.pend; return
            i += 1
            if ch == '\r': s.c = 0; s.wrap = False
            elif ch == '\n': s.down()
            elif ch == '\b': s.c = max(0, s.c - 1); s.wrap = False
            elif ch == '\t': s.c = min(s.C - 1, (s.c // 8 + 1) * 8)
            elif ch >= ' ' and ch != '\x7f': s.put(ch)

    def put(s, ch):
        n = columns(ch)
        if n == 0:
            c = s.c if s.wrap else s.c - 1
            if c >= 0:
                if s.g[s.r][c] == '' and c: c -= 1
                s.g[s.r][c] += ch
            return
        if s.wrap or s.c + n > s.C: s.c = 0; s.wrap = False; s.down()
        s.blank(s.r, s.c, s.c + n); row = s.g[s.r]; row[s.c] = ch
        if n == 2: row[s.c + 1] = ''
        s.last = ch; s.c += n
        if s.c >= s.C: s.c = s.C - 1; s.wrap = True

    def blank(s, r, a, b):
        """make cells a to b empty; half of a wide character goes with the other half"""
        row = s.g[r]; b = min(b, s.C)
        if a < b:
            if row[a] == '' and a: row[a - 1] = ' '
            if b < s.C and row[b] == '': row[b] = ' '
            row[a:b] = [' '] * (b - a)

    def down(s):
        s.wrap = False
        if s.r == s.bot: s.scroll(s.top, 1)
        else: s.r = min(s.R - 1, s.r + 1)

    def scroll(s, at, n):
        """n > 0: take n lines out at row `at` and pull up; n < 0: push down. Only between the margins."""
        lo, hi = s.left, s.right + 1
        for _ in range(min(abs(n), s.R)):
            for r in range(at, s.bot) if n > 0 else range(s.bot, at, -1): s.g[r][lo:hi] = s.g[r + (1 if n > 0 else -1)][lo:hi]
            s.g[s.bot if n > 0 else at][lo:hi] = [' '] * (hi - lo)

    def escape(s, e):
        if e == 'M':
            if s.r == s.top: s.scroll(s.top, -1)
            else: s.r = max(0, s.r - 1)
        elif e == 'D': s.down()
        elif e == 'E': s.down(); s.c = 0
        elif e == '7': s.saved = (s.r, s.c)
        elif e == '8': s.r, s.c = s.saved
        elif e == 'c': s.reset()

    def csi(s, p, n, q, f):
        a = n[0] or 1; b = n[1] if len(n) > 1 else 0
        if p == '?' and q == '$' and f == 'p': s.reply += b'\x1b[?%d;%d$y' % (n[0], {69: 2, 2026: 4, 2027: 4, 2031: 2, 2048: 4}.get(n[0], 0)); return
        if p == '>' and f == 'q':
            s.asked += 1; x = b'\x1bP>|' + s.name.encode() + b'\x1b\\' if s.name else b''
            if s.hold: s.held += x
            else: s.reply += x
            return
        if p == '?' and f in 'hl':
            for v in n:
                if v == 69: s.lr = f == 'h'; s.left, s.right = 0, s.C - 1
                elif v == 1049: s.reset()
            return
        if p or q:
            if f not in 'mupqt': s.unknown.add(p + q + f)
            return
        if f in 'ABCDEFGHde`fZa': s.wrap = False
        if f == 'c': s.reply += b'\x1b[?61;1;21;22;28c'
        elif f == 'n': s.reply += b'\x1b[0n' if n[0] == 5 else b'\x1b[%d;%dR' % (s.r + 1, s.c + 1)
        elif f == 'r': s.top = a - 1; s.bot = (b or s.R) - 1; s.r = s.c = 0; s.wrap = False
        elif f == 's' and s.lr: s.left = a - 1; s.right = (b or s.C) - 1; s.r = s.c = 0; s.wrap = False
        elif f in 'LM':
            if s.top <= s.r <= s.bot: s.scroll(s.r, a if f == 'M' else -a); s.c = s.left; s.wrap = False
        elif f in 'ST': s.scroll(s.top, a if f == 'S' else -a)
        elif f == 'C': s.c = min(s.C - 1, s.c + a)
        elif f == 'D': s.c = max(0, s.c - a)
        elif f == 'A': s.r = max(0, s.r - a)
        elif f == 'B': s.r = min(s.R - 1, s.r + a)
        elif f == 'G': s.c = min(s.C, a) - 1
        elif f == 'd': s.r = min(s.R, a) - 1
        elif f in 'Hf': s.r = min(s.R, a) - 1; s.c = min(s.C, b or 1) - 1
        elif f == 'K': s.blank(s.r, *{0: (s.c, s.C), 1: (0, s.c + 1), 2: (0, s.C)}[n[0]])
        elif f == 'J':
            if n[0] == 0: s.blank(s.r, s.c, s.C)
            elif n[0] == 1: s.blank(s.r, 0, s.c + 1)
            for r in {0: range(s.r + 1, s.R), 1: range(s.r)}.get(n[0], range(s.R)): s.blank(r, 0, s.C)
        elif f == 'X': s.blank(s.r, s.c, s.c + a)
        elif f == 'P': row = s.g[s.r]; s.blank(s.r, s.c, s.c + a); del row[s.c:s.c + a]; row += [' '] * (s.C - len(row))
        elif f == '@': row = s.g[s.r]; row[s.c:s.c] = [' '] * a; del row[s.C:]
        elif f == 'b':
            for _ in range(a): s.put(s.last)
        elif f not in 'mhlqtg': s.unknown.add(f)

    def string(s, kind, x):
        if kind == ']' and x.startswith('11;?'): s.reply += b'\x1b]11;rgb:ffff/ffff/ffff\x1b\\'
        elif kind == 'P' and x.startswith('$q'): s.reply += b'\x1bP1$r0;4:3m\x1b\\'
        elif kind == 'P' and x.startswith('+q'): s.reply += b'\x1bP0+r\x1b\\'


def pack(v):
    """the little of msgpack that a request needs"""
    if isinstance(v, int): return struct.pack('>BI', 0xce, v)
    if isinstance(v, str): b = v.encode(); return struct.pack('>BI', 0xdb, len(b)) + b
    if isinstance(v, dict): return b'\x80'                                  # only the empty one is needed
    return struct.pack('>BI', 0xdd, len(v)) + b''.join(map(pack, v))


def unpack(b, i=0):
    t = b[i]; i += 1
    def take(f): n = struct.calcsize(f); return struct.unpack(f, b[i:i + n])[0], i + n
    if t < 0x80: return t, i
    if t >= 0xe0: return t - 256, i
    if t in (0xc0, 0xc2, 0xc3): return {0xc0: None, 0xc2: False, 0xc3: True}[t], i
    if 0xca <= t <= 0xd3: return take('>' + 'fdBHIQbhiq'[t - 0xca])
    if 0x80 <= t < 0xa0 or t >= 0xdc:                                       # a list, or a map as a flat list
        if t < 0xa0: n = t & 15
        else: n, i = take('>H' if t in (0xdc, 0xde) else '>I')
        out = []
        for _ in range(n * 2 if t < 0x90 or t >= 0xde else n): v, i = unpack(b, i); out.append(v)
        return out, i
    if t in (0xc7, 0xc8, 0xd4, 0xd5, 0xd6, 0xd7, 0xd8):                     # numbers of buffers and windows: not needed
        if t >= 0xd4: n = 1 << t - 0xd4
        else: n, i = take('>B' if t == 0xc7 else '>H')
        return None, i + 1 + n
    if 0xa0 <= t < 0xc0: n = t & 31
    else: n, i = take({0xd9: '>B', 0xc4: '>B', 0xda: '>H', 0xc5: '>H'}.get(t, '>I'))
    if len(b) < i + n: raise IndexError
    return b[i:i + n].decode('utf-8', 'replace'), i + n


STATE = r'''
function _G.S()
  local f, a, R, C = vim.fn, vim.api, vim.o.lines, vim.o.columns
  local g, x = {}, f.screenstring
  for r = 1, R do local t = {}; for c = 1, C do t[c] = x(r, c) end; g[r] = table.concat(t, '\1') end
  local w, v, p = f.getwininfo(f.win_getid())[1], f.winsaveview(), a.nvim_win_get_cursor(0)
  return vim.json.encode { grid = g, row = f.screenrow(), col = f.screencol(), mode = a.nvim_get_mode().mode, lines = a.nvim_buf_get_lines(0, 0, -1, false),
    lnum = p[1], byte = p[2], top = v.topline, left = v.leftcol, skip = v.skipcol or 0, winrow = w.winrow, wincol = w.wincol, width = w.width, height = w.height, off = w.textoff,
    wrap = vim.wo.wrap, plain = not (vim.wo.list or vim.wo.linebreak), pum = f.pumvisible(), kind = vim.bo.buftype,
    nine = f.has('nvim-0.10') == 0, hidden = f.has('nvim-0.11') == 0 and a.nvim_get_mode().mode == 't' }
end
'''


class Nvim:
    """Neovim on a pseudo-terminal whose screen is a Screen, and a second connection to ask Neovim itself"""
    def __init__(s, rows=20, cols=60, env=None, args=(), init='', name='VTE(8400)', file=None, exe='nvim', hold=False, screen=True):
        s.dir = tempfile.mkdtemp(prefix='nvt'); s.scr = Screen(rows, cols, name); s.scr.hold = hold; s.n = 0; s.sock = s.dir + '/s'
        site = s.dir + '/data/nvim/site/plugin'; os.makedirs(site); os.makedirs(s.dir + '/config/nvim')
        if file: shutil.copy(file, site + '/bangla-terminal.lua')
        open(s.dir + '/config/nvim/init.lua', 'w').write('vim.o.swapfile=false; vim.o.shada=""; vim.o.ttimeoutlen=1; vim.o.timeoutlen=200; vim.o.shortmess="aoOtTIcCFWs"; vim.o.laststatus=2; vim.o.more=false\n' + init)
        s.env = {'HOME': s.dir, 'PATH': os.environ['PATH'], 'LANG': 'C.UTF-8', 'TERM': 'xterm-256color', 'COLORTERM': 'truecolor', 'VTE_VERSION': '8400', 'SHELL': '/bin/bash', 'XDG_CONFIG_HOME': s.dir + '/config',
                 'XDG_DATA_HOME': s.dir + '/data', 'XDG_STATE_HOME': s.dir + '/state', 'XDG_CACHE_HOME': s.dir + '/cache', 'XDG_RUNTIME_DIR': s.dir, 'XDG_DATA_DIRS': NOWHERE, 'VIMRUNTIME': os.environ.get('VIMRUNTIME'), **(env or {})}
        s.env = {k: v for k, v in s.env.items() if v is not None}; s.io = None; cmd = [exe, '--listen', s.sock, *args]
        if screen:
            s.pid, s.fd = pty.fork()
            if s.pid == 0:
                try: fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0)); os.chdir(s.dir); os.execvpe(exe, cmd, s.env)
                finally: os._exit(127)
        else: s.pid = subprocess.Popen(cmd, env=s.env, cwd=s.dir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid; s.fd = os.open('/dev/null', os.O_RDWR)
        end = time.time() + 15
        while time.time() < end and s.io is None:
            s.pump(.02, .1)
            try: q = socket.socket(socket.AF_UNIX); q.connect(s.sock); s.io = q
            except OSError: q.close()
        assert s.io, 'Neovim did not start: ' + repr(bytes(s.scr.log[-300:]))
        s.lua(STATE); s.pump(.05, 1)

    def pump(s, quiet=.006, limit=.5):
        """read what Neovim writes until nothing came for `quiet` seconds"""
        end = time.time() + limit; last = time.time()
        while time.time() < end and time.time() - last < quiet:
            if select.select([s.fd], [], [], quiet / 3)[0]:
                try: b = os.read(s.fd, 65536)
                except OSError: return
                if not b: time.sleep(quiet / 3); continue
                s.scr.feed(b); last = time.time()
                if s.scr.reply: os.write(s.fd, s.scr.reply); s.scr.reply = b''

    def call(s, method, *a, limit=8):
        s.n += 1; s.io.sendall(pack([0, s.n, method, list(a)])); buf = b''; end = time.time() + limit
        while True:
            if select.select([s.io], [], [], .002)[0]: buf += s.io.recv(1 << 20)
            else: s.pump(.001, .01)
            while buf:
                try: v, i = unpack(buf)
                except (IndexError, struct.error): break
                buf = buf[i:]
                if v[0] == 1 and v[1] == s.n:
                    if v[2]: raise RuntimeError(v[2])
                    return v[3]
            if time.time() > end: raise TimeoutError(method)

    def lua(s, code): return s.call('nvim_exec_lua', code, [])
    def keys(s, k): os.write(s.fd, k.encode())
    def state(s): return json.loads(s.lua('return S()'))
    def width(s, x): return s.call('nvim_strwidth', x)
    def answer(s): s.scr.hold = False; os.write(s.fd, s.scr.held); s.scr.held = b''

    def close(s):
        try: os.kill(s.pid, signal.SIGTERM); s.pump(.05, .2); os.kill(s.pid, signal.SIGKILL)
        except OSError: pass
        try: os.waitpid(s.pid, 0)
        except OSError: pass
        s.io.close(); os.close(s.fd); shutil.rmtree(s.dir, ignore_errors=True)


def wrong(scr, st):
    """what is wrong on the screen: None, or a sentence"""
    # 1. every cell of Neovim's own picture of the screen, with status lines, menus and all windows
    for r, line in enumerate(st['grid']):
        want = line.split('\1')
        for i, x in enumerate(want):                    # half of a wide character that sticks out from under a menu is drawn as a blank
            if x == '' and (i == 0 or columns(want[i - 1][:1] or ' ') < 2) or x and columns(x[0]) == 2 and want[i + 1:i + 2] != ['']: want[i] = ' '
        if want != scr.g[r]:
            if st['nine'] and any(x and columns(x[0]) == 0 for x in want): return 'stray'      # Neovim 0.9 puts a mark that has no letter into a cell of its own
            c = next(i for i in range(scr.C) if want[i] != scr.g[r][i])
            return f'row {r + 1} column {c + 1}\n      Neovim   {"".join(want).rstrip()!r}\n      terminal {"".join(scr.g[r]).rstrip()!r}'
    if (scr.r, scr.c) != (st['row'] - 1, st['col'] - 1) and not st['hidden']: return f'cursor in row {scr.r + 1} column {scr.c + 1}, Neovim says {st["row"]}, {st["col"]}'
    # 2. the same from the text alone: what the lines of the current window must look like by the rule, and where the cursor must be
    if st['pum'] or not st['plain'] or st['kind'] or st['skip'] or st['mode'][0] not in 'nivV\x16R': return None
    x, w, r = st['wincol'] - 1 + st['off'], st['width'] - st['off'], st['winrow'] - 1; bottom = r + st['height']; cur = None
    for n in range(st['top'], len(st['lines']) + 1):
        line = st['lines'][n - 1]; row = cells(line, st['nine']); joiner = ', which holds a joiner' if '\u200c' in line or '\u200d' in line else ''
        if st['nine'] and line[:1] in ('\u200c', '\u200d'): return None     # 0.9 draws a joiner at the start of a line on a blank but counts <200d>
        if '\ufffd' in line: return None                                    # half a character, <e0><a5>: Neovim cuts one when it repeats an insert in block mode
        if n == st['lnum']:
            at = len(cells(line.encode()[:st['byte']].decode(), st['nine'])); rest = line.encode()[st['byte']:].decode()
            if at and rest and columns(rest[0]) == 0: at -= 1               # between a letter and its mark: Neovim stands on the letter
        if '' in row and st['wrap']: return None                            # a wide character that does not fit at the edge moves on: not checked here
        parts = [row[i:i + w] for i in range(0, max(1, len(row)), w)] if st['wrap'] else [row[st['left']:st['left'] + w]]
        if r + len(parts) > bottom: break
        if n == st['lnum']: cur = (r + at // w, x + at % w) if st['wrap'] else (r, x + at - st['left'])
        for part in parts:
            got = scr.g[r][x:x + w]
            if part and columns(part[-1][:1] or ' ') == 2: part[-1] = '>'   # only half of a wide character fits
            if '' not in part[:1] and ''.join(got).rstrip() != ''.join(part).rstrip(): return f'line {n} of the text{joiner}\n      text     {"".join(part)!r}\n      terminal {"".join(got).rstrip()!r}'
            r += 1
    if cur and cur[0] < bottom and cur != (scr.r, scr.c): return f'cursor in row {scr.r + 1} column {scr.c + 1}, by the rule {cur[0] + 1}, {cur[1] + 1}'
    return None


ARROW = {'left': '\x1bOD', 'right': '\x1bOC', 'up': '\x1bOA', 'down': '\x1bOB', 'home': '\x1bOH', 'end': '\x1bOF', 'del': '\x1b[3~'}


class Fuzz:
    """random work in one Neovim; late: Neovim learns only after some steps in which terminal it is, as through a slow ssh"""
    def __init__(s, seed, A, words, late):
        s.rnd = random.Random(seed); s.words = words; s.kinds = {}; s.late = s.rnd.randint(1, 12) if late else 0; r = s.rnd.choice; onoff = ['true', 'false']
        s.v = Nvim(*r([(20, 60), (16, 44), (24, 80)]), file=None if A.without else A.file, exe=A.nvim, env={'VTE_VERSION': None} if late else {}, hold=late, init=f'vim.o.wrap={r(onoff)}; vim.o.number={r(onoff)}\n' + asked(A))
        s.bad = []; s.steps = s.stray = 0; s.hist = []; s.marks = []; s.limit = .06 if A.without else .35

    def word(s): return s.rnd.choice(WORDS if s.rnd.random() < .5 else s.words)

    def choose(s, st):
        """the next keys and a name for them, from the mode Neovim is in"""
        r, m = s.rnd, st['mode']; pick = r.choice
        if m[0] in 'iR':
            if st['pum'] == 1: return pick([('\x0e', 'menu'), ('\x10', 'menu'), ('\x19', 'menu'), ('\x05', 'menu'), (pick(LETTERS), 'letter')])
            x = r.random()
            if x < .30: return s.word() + pick([' ', ' ', ', ', '। ']), 'word'
            if x < .48: return pick(LETTERS), 'letter'
            if x < .66: return ARROW[pick(['left'] * 5 + ['right'] * 3 + ['up', 'down', 'home', 'end'])], 'arrow'
            if x < .78: return pick(['\x7f'] * 5 + [ARROW['del'], '\x17']), 'backspace'
            if x < .84: return '\r', 'enter'
            if x < .90: return pick(['\x0e', '\x10']), 'menu'
            return '\x1b', 'escape'
        if m[0] in 'vV\x16':
            x = r.random()
            if x < .6: return pick(['l', 'h', 'w', 'e', 'b', 'j', 'k', '$', '0', 'o', 'iw', ARROW['right'], ARROW['left']]), 'visual'
            if x < .7: return '\x1b', 'escape'
            return pick(['d', 'y', 'c', '~', 'x', 'rক', 'p', 'I', 'A'] if m[0] == '\x16' else ['d', 'y', 'c', '~', 'x', 'rক', 'p']), 'visual'
        if m[0] != 'n' or m[:2] == 'no': return '\x1b', 'escape'
        x = r.random()
        if x < .24: return pick(['h', 'l', 'h', 'l', 'j', 'k', 'w', 'b', 'e', '0', '$', 'gg', 'G', 'ge', 'f' + pick(LETTERS[:15]), ARROW['left'], ARROW['right'], ARROW['up'], ARROW['down']]), 'move'
        if x < .42: return pick(['i', 'a', 'a', 'A', 'I', 'o', 'O']), 'insert'
        if x < .58: return pick(['x', 'x', 'X', 'dw', 'db', 'diw', 'D', 'dd', 'J', 'rক', 'yiwP', 'yyp', 'p', '3x', '.', '~']), 'delete'
        if x < .65: return pick(['ciw', 'cw', 'C', 's', 'S']) + s.word(), 'change'
        if x < .72: return pick(['u', 'u', '\x12']), 'undo'
        if x < .78: return pick(['v', 'v', 'V', '\x16']), 'visual'
        if x < .82: return ':%ss/%s/%s/%s\r' % (pick(['', '%']), pick('কবরতসাি'), pick(['ক্ষ', 'কা', 'x', '', 'স্ত্রী', 'ো']), pick(['', 'g'])), 'substitute'
        if x < .87: return pick(['/', '?']) + pick([s.word(), pick('কবরতস'), pick('ািীেো')]) + '\r', 'search'
        if x < .90: return pick(['n', 'N', '*', ':noh\r']), 'search'
        if x < .94: return pick([':set wrap!\r', ':set number!\r', ':set relativenumber!\r', ':set list!\r', ':set linebreak!\r', ':set cursorline!\r', 'zl', 'zh', 'zL', 'zH', '\x05', '\x19', 'zz', 'zt', '\x0c']), 'view'
        if x < .98: return pick([':split\r', ':vsplit\r', '\x17w', '\x17w', '\x17c', ':only\r', ':new\r']), 'windows'
        return pick([':echo "%s %s"\r', ':file %s%s\r']) % (s.word(), s.word()), 'command line'

    def settle(s):
        """the state of Neovim and what is wrong on the screen; gives Neovim time to finish"""
        end = time.time() + (0 if s.late else s.limit); s.v.pump(.012, .4)
        while True:
            m = s.v.call('nvim_get_mode')
            if m[m.index('blocking') + 1]: s.v.keys('\r' if m[m.index('mode') + 1][0] == 'r' else '\x1b'); s.v.pump(.02, .3); continue
            st = s.v.state(); s.v.pump(.003, .1); bad = wrong(s.v.scr, st)
            if not bad or bad == 'stray' or time.time() > end: return st, bad
            s.v.pump(.01, .05)

    def run(s, rounds):
        st, bad = s.settle()
        while s.steps < rounds:
            if s.steps % 60 == 0 or len(st['lines']) > 60:                  # a new text now and then, with long lines
                s.v.keys('\x1b'); s.v.pump(.01)
                text = json.dumps([' '.join(s.word() for _ in range(s.rnd.randint(0, 22))) for _ in range(s.rnd.randint(1, 12))])
                s.v.lua('vim.cmd("silent! only | %%bwipe! | enew!"); vim.api.nvim_buf_set_lines(0, 0, -1, false, vim.json.decode(%s)); vim.cmd("normal! gg")' % json.dumps(text)); st, bad = s.settle()
            if s.late and s.steps == s.late: s.v.answer(); s.v.pump(.05, .5)
            if s.late and s.steps >= s.late and is_on(s.v): s.v.pump(.03, .3); s.late = 0      # it waits while a menu is open
            k, kind = s.choose(st); s.hist.append(k); s.v.keys(k)
            if k == '\x1b': s.v.pump(.02)
            last = bad; st, bad = s.settle(); s.steps += 1
            if s.late: continue                                             # before the answer the screen cannot be right
            t = s.kinds.setdefault(kind, [0, 0]); t[0] += 1
            if s.steps % 10 == 0: s.marks.append((len(s.v.scr.log), [''.join(r).rstrip() for r in s.v.scr.g], s.v.scr.r, s.v.scr.c))
            if bad and 'stray' in (bad, last): s.stray += 1                 # also what such a menu leaves behind when it closes
            elif bad: t[1] += 1; s.bad.append((s.steps, s.hist[-4:], bad))
            if bad: s.v.lua('vim.cmd("mode")'); s.v.pump(.01, .2)
        if s.late: s.bad.append((s.steps, [], 'Neovim did not switch after the answer of the terminal')); s.kinds.setdefault('answer', [1, 1])
        return s

    def result(s):
        s.v.close(); return dict(bad=s.bad, stray=s.stray, kinds=s.kinds, unknown=sorted(s.v.scr.unknown), log=bytes(s.v.scr.log), marks=s.marks, size=(s.v.scr.R, s.v.scr.C))


def one_edit(j): return Fuzz(*j[:4]).run(j[4]).result()


def edit(A, words, pool):
    n = max(1, A.edits // 8); jobs = [(A.seed * 100 + i, A, words, i % 4 == 3 and not old(A) and not A.without, n + 12) for i in range(8)]
    R = list(pool.map(one_edit, jobs)); kinds = {}
    for r in R:
        for k, v in r['kinds'].items(): t = kinds.setdefault(k, [0, 0]); t[0] += v[0]; t[1] += v[1]
    steps, bad, stray = sum(t[0] for t in kinds.values()), sum(t[1] for t in kinds.values()), sum(r['stray'] for r in R)
    why = collections.Counter('the text is not what Neovim holds' if b[2].startswith('row') else 'only the cursor stands wrong' if b[2].startswith('cursor') else 'only that a joiner takes 6 columns, <200d>' if 'holds a joiner' in b[2] else 'other' for r in R for b in r['bad'])
    say('edit', bad == 0, f'{steps} steps, {bad} left the screen wrong ({100 * bad / steps:.1f}%)' + ''.join(f'; {v} times {k}' for k, v in why.most_common()) + (f'; {stray} times a menu showed a word that begins with a mark (a fault of Neovim 0.9 itself, with other scripts too)' if stray else ''))
    print('        wrong/all: ' + ', '.join(f'{k} {v[1]}/{v[0]}' for k, v in sorted(kinds.items())))
    for r, j in zip(R, jobs):
        if r['unknown']: print('        the model does not know', r['unknown'])
        for b in r['bad'][:1 if A.without else 3]: print(f'   seed {j[0]} step {b[0]} after {b[1]!r}: {b[2]}')
    if A.vte:
        f = tempfile.mktemp('.json'); json.dump([dict(size=r['size'], marks=r['marks'], log=base64.b64encode(r['log']).decode()) for r in R], open(f, 'w'))
        p = subprocess.run(['xvfb-run', '-a', sys.executable, os.path.abspath(__file__), '--replay', f], capture_output=True, text=True); os.remove(f)
        say('vte', p.returncode == 0, p.stdout.strip() or p.stderr[-600:])


def replay(f):
    """feed what Neovim wrote to a real VTE and compare its rows and its cursor column with those of the model"""
    os.environ.update(GDK_BACKEND='x11', NO_AT_BRIDGE='1', GTK_A11Y='none')
    import gi
    gi.require_version('Gtk', '3.0'); gi.require_version('Vte', '2.91')
    from gi.repository import Gtk, Vte, GLib
    Gtk.init([]); main = GLib.MainContext.default(); total = bad = 0
    def spin(t):
        done = []; GLib.timeout_add(int(t * 1000), lambda: done.append(1) and False)
        while not done: main.iteration(True)
    for j in json.load(open(f)):
        rows, cols = j['size']; win = Gtk.Window(); t = Vte.Terminal(); t.set_size(cols, rows); t.set_scrollback_lines(0); win.add(t); win.show_all(); spin(.1)
        log = base64.b64decode(j['log']); at = 0; text = getattr(t, 'get_text_range_format', None)
        def row(r): return ((text(Vte.Format.TEXT, r, 0, r, cols) if text else t.get_text_range(r, 0, r, cols, None))[0] or '').rstrip()
        for end, want, r, c in j['marks']:
            t.feed(log[at:end]); at = end; total += 1
            for _ in range(20):
                spin(.012); x, y = t.get_cursor_position(); got = [row(y - r + i) for i in range(rows)]
                if got == want and min(x, cols - 1) == c: break
            else:
                bad += 1
                if bad < 4: print('cursor', x, 'model', c, *[f'\n  row {i}\n    VTE   {got[i]!r}\n    model {want[i]!r}' for i in range(rows) if got[i] != want[i]][:2])
        win.destroy()
    print(f'VTE {Vte.get_major_version()}.{Vte.get_minor_version()}.{Vte.get_micro_version()}: {total} pictures compared, {bad} differ from the model'); sys.exit(bad > 0)


def one_stream(j):
    """random bytes for a terminal, given to Neovim's terminal window and to the model: both must end with the same lines"""
    seed, A, words, n = j; r = random.Random(seed); v = Nvim(20, 60, file=None if A.without else A.file, exe=A.nvim); m = Screen(16, 50); bad = []
    v.lua('vim.cmd("enew"); B = vim.api.nvim_get_current_buf(); vim.api.nvim_open_win(vim.api.nvim_create_buf(false, true), true, {relative="editor", row=0, col=0, width=50, height=16}); B = vim.api.nvim_get_current_buf(); T = vim.api.nvim_open_term(B, {})')
    for i in range(n):
        k = r.random()
        if k < .45: x = r.choice(WORDS if r.random() < .5 else words) + ' '
        elif k < .60: x = '\x1b[%d;%dH' % (r.randint(1, 16), r.randint(1, 50))
        elif k < .75: x = r.choice(['\x1b[%dD', '\x1b[%dC', '\x1b[%dG']) % r.randint(1, 9) + r.choice(['ক', 'কা', 'x', 'ক্ষ', 'ো'])
        elif k < .85: x = r.choice(['\x1b[K', '\x1b[2K', '\x1b[1K', '\x1b[3X', '\x1b[2P', '\x1b[2@'])
        elif k < .95: x = '\r\n'
        else: x = r.choice(['\x1b[2J', '\x1b[M\r', '\x1b[L\r'])                         # \r: terminals differ in where these leave the cursor
        # not compared: what is left of a wide character that was cut in half, and a mark at the left edge
        x = x.replace('漢字', 'ok'); m.feed(x.encode()); v.lua('vim.api.nvim_chan_send(T, vim.json.decode(%s))' % json.dumps(json.dumps(x)))
        want = [''.join(w).rstrip() for w in m.g]; got = []; end = time.time() + (.1 if A.without else .5)
        while got != want and time.time() < end:                            # Neovim brings the text of the window up to date a little later
            v.pump(.004, .1); got = [g.rstrip() for g in json.loads(v.lua('return vim.json.encode(vim.api.nvim_buf_get_lines(B, 0, -1, false))'))][-16:]; got += [''] * (16 - len(got))
        if got != want:
            l = next(i for i in range(16) if got[i] != want[i]); bad.append(f'after {x!r}: line {l + 1}\n      by the rule {want[l]!r}\n      Neovim      {got[l]!r}')
            m.reset(); v.lua('vim.api.nvim_chan_send(T, "\\27c\\27[3J")'); v.pump(.02, .1)
    v.close(); return n, bad


class Direct:
    """bash on a pseudo-terminal of its own, without Neovim"""
    def __init__(s, rows, cols):
        s.scr = Screen(rows, cols); s.pid, s.fd = pty.fork()
        if s.pid == 0:
            try: fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0)); os.execvpe('bash', ['bash', '--norc', '--noprofile'], dict(HOME='/tmp', PATH=os.environ['PATH'], LANG='C.UTF-8', TERM='xterm-256color', HISTFILE=''))
            finally: os._exit(127)
    pump, keys = Nvim.pump, Nvim.keys
    def close(s): os.kill(s.pid, signal.SIGKILL); os.waitpid(s.pid, 0); os.close(s.fd)


def one_shell(j):
    """bash in a terminal window: after every key the line and the cursor must be where the same bash puts them without Neovim.
    Left out: a mark that bash sends alone after moving the cursor. Neovim's terminal window puts it into a wrong place, é (e and an
    accent) as well as কু, in every version and also without the file. bash sends one too if it gets a word in pieces, which happens now
    and then on a busy machine. So a line that differs is drawn again as a whole (Ctrl-L), and then it has to be right."""
    seed, A, words, n = j; again = 0; r = random.Random(seed); v = Nvim(20, 78, file=None if A.without else A.file, exe=A.nvim, env={'HISTFILE': ''}, init=asked(A)); d = Direct(18, 78); bad = []; line = []; at = 0
    v.keys(':terminal bash --norc --noprofile\r'); v.pump(.3, 2); v.keys('i')
    for t in (v, d): t.keys("PS1='$ '; clear\r"); t.pump(.2, 1)
    def shown(t): return ''.join(t.scr.g[d.scr.r]).rstrip()
    def cursor():                                                           # Neovim 0.9 hides the cursor there and colours a cell instead
        if not old(A): return v.scr.c
        c = v.lua('local t = {}; for i = 1, 78 do t[i] = vim.fn.screenattr(%d, i) end; return t' % (d.scr.r + 1)); return next((i for i, x in enumerate(c) if x != c[0]), -1)
    for i in range(n):
        k = r.random(); before = ''.join(line); new = line[:]; to = at
        if len(line) > 50: x = '\x15\x0b'; new = []; to = 0
        elif k < .5:
            x = r.choice(WORDS if r.random() < .5 else words).replace('漢字', 'ok') + r.choice(['', ' ']); c = cells(x); new[at:at] = c; to += len(c)
            if at < len(line) and c != list(x): continue
        elif k < .7 and at: x = '\x1b[D'; to -= 1
        elif k < .8 and at < len(line): x = '\x1b[C'; to += 1
        elif at: x = '\x7f'; to -= 1; del new[to]
        else: continue
        after = ''.join(new); same = len(os.path.commonprefix([before, after]))
        if at < len(line) and after[same:] and columns(after[same]) == 0: continue
        line, at = new, to
        for t in (d, v): t.keys(x)
        d.pump(.012, .2); end = time.time() + (.1 if A.without else .5); ok = False
        while not ok and time.time() < end: v.pump(.012, .2); ok = shown(v) == shown(d) and cursor() == d.scr.c; d.pump(.001, .01)
        w = wrong(v.scr, v.state())
        if not ok and not w:
            again += 1; end = time.time() + 1
            for t in (d, v): t.keys('\x0c'); t.pump(.05, .3)
            while not ok and time.time() < end: v.pump(.012, .2); ok = shown(v) == shown(d) and cursor() == d.scr.c; d.pump(.001, .01)
            w = wrong(v.scr, v.state())
        if not ok or w:
            bad.append(w or f'after {x!r}\n      without Neovim {shown(d)!r}, cursor {d.scr.c}\n      in Neovim      {shown(v)!r}, cursor {cursor()}'); line = []; at = 0
            for t in (v, d): t.keys('\x15\x0b\x0c'); t.pump(.1, .3)
    v.close(); d.close(); return n, bad, again


def shell(A, words, pool):
    if not old(A):                                                          # in 0.9 the terminal window is made by a library that has its own rule
        R = list(pool.map(one_stream, [(A.seed * 100 + i, A, words, 200) for i in range(4)])); n = sum(r[0] for r in R); bad = sum((r[1] for r in R), [])
        say('shell', not bad, f'a program that places the cursor: {n} steps, {len(bad)} times the terminal window was not what the rule gives'); [print('   ' + b) for b in bad[:2]]
    R = list(pool.map(one_shell, [(A.seed * 100 + i, A, words, 100) for i in range(4)])); n = sum(r[0] for r in R); bad = sum((r[1] for r in R), [])
    again = sum(r[2] for r in R) - len(bad); say('shell', not bad and again * 50 <= n, f'bash: {n} steps, {len(bad)} wrong' + (f', {again} right only when drawn again' if again > 0 else '')); [print('   ' + b) for b in bad[:2]]


def ask(A, code, file=True, pre='vim.g.bangla_terminal = true', args=()):
    """run Lua code in a Neovim without a screen and return what it returns; pre: Lua before the plugins are loaded"""
    d = tempfile.mkdtemp(prefix='nvt'); os.makedirs(d + '/data/nvim/site/plugin'); f = d + '/out'
    if file: shutil.copy(A.file if file is True else file, d + '/data/nvim/site/plugin/bangla-terminal.lua')
    open(d + '/x.lua', 'w').write('local f = function()\n' + code + f'\nend\nlocal ok, r = pcall(f)\nlocal h = io.open("{f}", "w"); h:write(vim.json.encode({{ ok, r, vim.v.errmsg, vim.fn.execute("messages") }})); h:close()\nvim.cmd("qa!")')
    p = subprocess.run([A.nvim, '--headless', '--cmd', 'lua ' + pre, *args, '-c', 'luafile ' + d + '/x.lua'], env=dict(os.environ, HOME=d, XDG_CONFIG_HOME=d + '/config', XDG_DATA_HOME=d + '/data', XDG_STATE_HOME=d + '/state', XDG_DATA_DIRS=NOWHERE), capture_output=True, text=True, timeout=120)
    if not os.path.exists(f): shutil.rmtree(d); return False, f'Neovim ended with {p.returncode}: {p.stderr[-300:]}', '', ''
    r = json.load(open(f)); shutil.rmtree(d); return r


def widths(A, words, pool):
    r = random.Random(7); made = [''.join(r.choice(CONSONANTS) + ''.join(r.choice(['্', '্\u200d', '্\u200c', '\u200d্']) + r.choice(CONSONANTS) for _ in range(r.choice([0, 0, 0, 1, 1, 2]))) + r.choice([*SIGNS, '', '']) + r.choice(['', '', '', 'ঁ', 'ং', 'ঃ']) for _ in range(r.randint(1, 5))) for _ in range(1500)]
    alone = [chr(c) for c in BANGLA if columns(chr(c))]; after = ['ক' + chr(c) for c in BANGLA]; L = alone + after + WORDS + words + made; f = tempfile.mktemp(); open(f, 'w').write('\n'.join(L))
    ok, got, err, _ = ask(A, f'local t = {{}}; for l in io.lines("{f}") do t[#t + 1] = vim.fn.strdisplaywidth(l) end; return t', not A.without); os.remove(f)
    if not ok: return say('widths', False, got)
    n = len(alone) + len(after); bad = [(i < n, x, sum(map(columns, x)), g) for i, (x, g) in enumerate(zip(L, got)) if sum(map(columns, x)) != g]; first = sum(b[0] for b in bad)
    say('widths', not bad and len(got) == len(L), f'{len(BANGLA)} characters: {first} wrong, {len(L) - n} words: {len(bad) - first} wrong' + (', for example ' + ', '.join(f'{x!r} {g} instead of {w}' for _, x, w, g in bad[:3] + bad[-3:]) if bad else ''))


SAMPLES = {'Latin': 'e\u0301 naïve ß ﬁ', 'CJK': '漢字かなカナ한국어', 'emoji': '😀 👍🏽 ❤️ 1️⃣', 'family': '👨\u200d👩\u200d👧', 'flags': '🇧🇩🇺🇳', 'Arabic': 'العربيّة', 'Persian joiner': 'می\u200cخواهم', 'Devanagari': 'क्षत्रिय हिन्दी', 'Devanagari joiner': 'क्\u200dष',
           'Tamil': 'தமிழ் நிலா', 'Thai': 'กำลังที่', 'Sinhala joiner': 'ශ්\u200dරී', 'Hangul letters': '각', 'Hebrew': 'שָׁלוֹם'}


def others(A, words, pool):
    ok, r, err, _ = ask(A, r'''
      local w, ch = vim.api.nvim_strwidth, vim.fn.nr2char
      local function scan(f)
        local p = 'a'
        for c = 0x20, 0x10ffff do
          if c < 0xd800 or c > 0xdfff then local x = ch(c); f(c, w(x) + 100 * w('a' .. x) + 10000 * w(p .. x)); p = x end
        end
      end
      local before, changed, S, one, two = {}, {}, vim.json.decode(%s), {}, {}
      vim.g.bangla_terminal = false
      scan(function(c, n) before[c] = n end); for k, s in pairs(S) do one[k] = w(s) end
      vim.g.bangla_terminal = true
      scan(function(c, n) if before[c] ~= n then changed[#changed + 1] = c end end); for k, s in pairs(S) do two[k] = w(s) end
      return { changed, one, two }''' % json.dumps(json.dumps(SAMPLES)), pre='vim.g.x = 1')
    if not ok: return say('others', False, r)
    changed, one, two = r; allowed = {0x200c, 0x200d, 0x200e, 0x1a5f, 0x1a60} if old(A) else set(range(0x980, 0xa01)); moved = {k: (one[k], two[k]) for k in SAMPLES if one[k] != two[k]}
    rule = all(two[k] == sum(map(columns, SAMPLES[k])) for k in moved); fine = set(changed) <= allowed and (rule and all('\u200c' in SAMPLES[k] or '\u200d' in SAMPLES[k] for k in moved) if old(A) else not moved)
    say('others', fine and bool(changed), f'all 1,112,000 characters measured before and after: {len(changed)} changed' + (', only ' + ' '.join('%04X' % c for c in changed) if len(changed) < 9 else ', all between %04X and %04X' % (min(changed), max(changed))) +
        f'; {len(SAMPLES)} samples of other scripts: ' + ('unchanged' if not moved else 'changed ' + ', '.join(f'{k} {a} to {b}' for k, (a, b) in moved.items()) + (', which is the rule of the terminal' if rule else '')))


def start(A, words, pool):
    d = tempfile.mkdtemp(prefix='nvt'); T = {True: [], False: []}; S = []
    for x in ('with', 'without'): os.makedirs(f'{d}/{x}/nvim/site/plugin')
    shutil.copy(A.file, d + '/with/nvim/site/plugin/')
    for i in range(40):
        for w in (True, False):
            e = dict(os.environ, XDG_DATA_HOME=d + ('/with' if w else '/without'), XDG_CONFIG_HOME=d + '/c', XDG_STATE_HOME=d + '/s', XDG_DATA_DIRS=NOWHERE); a = time.perf_counter()
            subprocess.run([A.nvim, '--headless', '--startuptime', d + '/t', '--cmd', 'lua vim.g.bangla_terminal = true', '+qa'], env=e, capture_output=True); T[w].append(time.perf_counter() - a)
        S += [float(m[1]) for m in re.finditer(r'^\S+\s+(\S+).*sourcing \S*bangla-terminal\.lua', open(d + '/t').read(), re.M)]; os.remove(d + '/t')
    shutil.rmtree(d); a, b = (1000 * statistics.median(T[k]) for k in (True, False)); say('start', S and statistics.median(S) < 5, f'the file takes {statistics.median(S):.1f} ms; the whole start {b:.1f} ms without and {a:.1f} ms with it (middle of 40)' if S else 'the file was not loaded')


#        what                                                        environment                                                           name of the terminal     on? (0.9: never by itself)
CASES = [('VTE',                                                     {},                                                                   'VTE(8400)',             1),
         ('VTE through ssh',                                         {'VTE_VERSION': None},                                                'VTE(7600)',             1),
         ('GNOME Console',                                           {'TERM_PROGRAM': 'kgx'},                                              'VTE(8400)',             1),
         ('xterm',                                                   {'VTE_VERSION': None, 'TERM': 'xterm'},                               'XTerm(407)',            1),
         ('urxvt',                                                   {'VTE_VERSION': None, 'TERM': 'rxvt-unicode-256color'},               None,                    1),
         ('tmux on this computer',                                   {'VTE_VERSION': None, 'TERM': 'tmux-256color', 'TERM_PROGRAM': 'tmux', 'TMUX': '/tmp/t,1,0'}, 'tmux 3.6', 1),
         ('screen on this computer',                                 {'VTE_VERSION': None, 'TERM': 'screen.xterm-256color', 'STY': '1.a'}, None,                    1),
         ('tmux on another computer',                                {'VTE_VERSION': None, 'TERM': 'tmux-256color'},                       'tmux 3.6',              0),
         ('the same with LC_BANGLA_TERMINAL=1',                      {'VTE_VERSION': None, 'TERM': 'tmux-256color', 'LC_BANGLA_TERMINAL': '1'}, 'tmux 3.6',         1),
         ('a terminal that says no name',                            {'VTE_VERSION': None},                                                None,                    0),
         ('the same with LC_BANGLA_TERMINAL=1',                      {'VTE_VERSION': None, 'LC_BANGLA_TERMINAL': '1'},                     None,                    1),
         ('kitty',                                                   {'VTE_VERSION': None, 'TERM': 'xterm-kitty'},                         'kitty(0.45.0)',         0),
         ('Ghostty, started from GNOME Terminal',                    {'TERM': 'xterm-ghostty', 'TERM_PROGRAM': 'ghostty'},                 'ghostty 1.3.0',         0),
         ('WezTerm, started from GNOME Terminal',                    {'TERM_PROGRAM': 'WezTerm'},                                          'WezTerm 20240203',      0),
         ('Konsole, started from GNOME Terminal',                    {},                                                                   'Konsole 25.12.3',       0),
         ('kitty with LC_BANGLA_TERMINAL=1',                         {'VTE_VERSION': None, 'TERM': 'xterm-kitty', 'LC_BANGLA_TERMINAL': '1'}, 'kitty(0.45.0)',      0),
         ('the same, and the computer does not know kitty',          {'VTE_VERSION': None, 'TERM': 'xterm-kitty', 'LC_BANGLA_TERMINAL': '1', 'TERMINFO_DIRS': NOWHERE}, 'kitty(0.45.0)', 0),
         ('Ghostty with LC_BANGLA_TERMINAL=1, not known',            {'VTE_VERSION': None, 'TERM': 'xterm-ghostty', 'LC_BANGLA_TERMINAL': '1', 'TERMINFO_DIRS': NOWHERE}, 'ghostty 1.3.0', 0),
         ('foot',                                                    {'VTE_VERSION': None, 'TERM': 'foot'},                                'foot(1.24.0)',          0),
         ('foot with LC_BANGLA_TERMINAL=1',                          {'VTE_VERSION': None, 'TERM': 'foot', 'LC_BANGLA_TERMINAL': '1'},     'foot(1.24.0)',          0),
         ('WezTerm with its own TERM and LC_BANGLA_TERMINAL=1',      {'VTE_VERSION': None, 'TERM': 'wezterm', 'LC_BANGLA_TERMINAL': '1'},  'WezTerm 20240203',      0),
         ('VTE with TERM=gnome-256color',                            {'TERM': 'gnome-256color'},                                           'VTE(8400)',             1),
         ('the same through ssh',                                    {'VTE_VERSION': None, 'TERM': 'gnome-256color'},                      'VTE(8400)',             1),
         ('the text console with LC_BANGLA_TERMINAL=1',              {'VTE_VERSION': None, 'TERM': 'linux', 'LC_BANGLA_TERMINAL': '1'},    None,                    1)]


def is_on(v): return v.width('র\u200d্যাব') == 4                              # Neovim's own way: 2 columns in 0.11, 10 in 0.9


def one_case(j):
    A, (what, env, name, want) = j; v = Nvim(env=env, name=name, file=A.file, exe=A.nvim); v.pump(.1, .5); on = is_on(v); v.close(); return on == bool(want and not old(A)), f'{what}: {"on" if on else "off"}'


def switch(A):
    """vim.g.bangla_terminal while Neovim runs: the screen must be right each time"""
    v = Nvim(file=A.file, exe=A.nvim); v.lua('vim.api.nvim_buf_set_lines(0, 0, -1, false, {"আমার সোনার বাংলা র\u200d্যাব ক্ষমা", "স্ত্রী x"}); vim.cmd("normal! gg$")'); out = [is_on(v)]
    for k in (':let g:bangla_terminal = v:false\r', ':lua vim.g.bangla_terminal = true\r', ':let g:bangla_terminal = 0\r', ':unlet g:bangla_terminal\r'): v.keys(k); v.pump(.1, .6); out.append(is_on(v))
    if old(A): v.keys(':let g:bangla_terminal = 1\r'); v.pump(.1, .6)        # off, it shows the joiner as <200d>
    st = v.state(); w = wrong(v.scr, st); v.close(); by_itself = not old(A); return out == [by_itself, False, True, False, by_itself] and not w, f'switched while Neovim runs: {["off", "on"][out[0]]}, then ' + ' '.join(['off', 'on'][x] for x in out[1:]) + (f', the screen is wrong: {w}' if w else '')


def window(A):
    """a Neovim without a screen, then the window of a graphical front end is attached to it"""
    v = Nvim(file=A.file, exe=A.nvim, args=['--headless'], screen=False); out = [is_on(v)]; v.call('nvim_ui_attach', 60, 20, {}); out.append(is_on(v)); v.call('nvim_ui_detach'); v.close()
    return out == [False, False], f'without a screen: {["off", "on"][out[0]]}, in a graphical front end: {["off", "on"][out[1]]}'


def inside(A):
    """Neovim in a terminal window of Neovim must do as the outer one does, whatever the environment says"""
    out = []; T = [({'VTE_VERSION': None}, 'VTE(8400)', '', True), ({'VTE_VERSION': None}, 'VTE(8400)', 'vim.g.bangla_terminal = false\n', False)]
    T += [({}, 'Konsole 25.12.3', '', False), ({'VTE_VERSION': None, 'LC_BANGLA_TERMINAL': '1'}, 'kitty(0.45.0)', '', False)]      # Konsole started from GNOME Terminal; kitty with the variable
    for env, name, init, want in T:
        v = Nvim(file=A.file, exe=A.nvim, env=env, name=name, init=init); v.pump(.1, .5); f = v.dir + '/inner'; open(v.dir + '/config/nvim/init.lua', 'w').write('vim.o.swapfile=false')
        open(v.dir + '/i.lua', 'w').write(f'vim.defer_fn(function() vim.fn.writefile({{ tostring(vim.fn.strdisplaywidth("র\u200d্যাব") == 4) }}, "{f}"); vim.cmd("qa!") end, 700)'); v.keys(f':terminal {A.nvim} -S {v.dir}/i.lua\r'); end = time.time() + 6
        while time.time() < end and not os.path.exists(f): v.pump(.05, .1)
        time.sleep(.05); out.append((want, is_on(v), os.path.exists(f) and open(f).read().strip() == 'true')); v.close()
    return all(w == a == b for w, a, b in out), 'Neovim inside Neovim: ' + ', '.join(f'outer {["off", "on"][a]} inner {["off", "on"][b]}' for _, a, b in out)


def damaged(A):
    """copies of the file that meet something unexpected must leave Neovim as it was and say nothing"""
    s = open(A.file, encoding='utf-8').read(); out = []; ok = True; code = 'return { vim.fn.strdisplaywidth("ক্ষা"), vim.fn.strdisplaywidth("র\u200d্যাব"), vim.fn.strdisplaywidth("বাংলা") }'; normal = ask(A, code, False)[1]
    for what, a, b in (('memory that cannot be written', '__asm__("mprotect")', '__asm__("close")'), ('a function that is missing', '__asm__("memmem")', '__asm__("no_such_thing")'), ('no /proc', '/proc/self/maps', '/no/such/file'), ('other rights', "['r--p'] = 1, ['r-xp'] = 5", "['rw-p'] = 1"),
                       ('another table', '{ 0x9fe, 0x9fe }' if old(A) else '[0x995] = 0x81', '{ 0x9ff, 0x9ff }' if old(A) else '[0x995] = 0x82'), ('a wrong result', "nvim_strwidth('ক্ষ্যা') == 4", "nvim_strwidth('ক্ষ্যা') == 5")):
        assert s.count(a) == 1, a; f = tempfile.mktemp('.lua'); open(f, 'w', encoding='utf-8').write(s.replace(a, b)); r = ask(A, code, f); os.remove(f)
        if not r[0] or r[1] != normal or r[2] or r[3].strip(): ok = False; out.append(f'{what}: {r}')
    r = ask(A, code, True, args=['--clean'])
    if r[1] != normal: ok = False; out.append(f'--clean without the file in a system directory: {r}')
    return ok, 'damaged copies of the file, memory that cannot be written: nothing happens' if ok else '; '.join(out)


def system(A):
    """--clean leaves the directories of the user out, but a file for everybody is loaded"""
    d = tempfile.mkdtemp(prefix='nvt'); os.makedirs(d + '/nvim/site/plugin'); shutil.copy(A.file, d + '/nvim/site/plugin/')
    v = Nvim(exe=A.nvim, args=['--clean'], env={'XDG_DATA_DIRS': d}); v.pump(.1, .5); on = is_on(v); v.close(); shutil.rmtree(d); return on != old(A), f'--clean with the file in a system directory: {["off", "on"][on]}'


# The answer of the terminal comes over a slow line while somebody works. What is typed before it comes:
FLOAT = ':lua local b = vim.api.nvim_create_buf(false, true); vim.api.nvim_buf_set_lines(b, 0, -1, false, {"আমার সোনার বাংলা আমি তোমায় ভালোবাসি স্ত্রী ক্ষমা"}); vim.api.nvim_open_win(b, false, {relative="editor", row=12, col=30, width=30, height=3})\r'
MOMENTS = {'nothing': [], 'insert': ['A'], 'half a command': [':echo "বাংলা ক্ষমা'], 'half a search': ['/ক্ষ'], 'a completion menu': ['jA ক্', '\x0e', '\x0e'], 'a command menu': [':e \t'], 'a selection': ['vjll'], 'half an operator': ['2d'],
           'replace': ['Rক'], 'a message': [':echo "ক্ষমা স্ত্রী"\r'], 'a long message': [':for i in range(6) | echo "ক্ষমা স্ত্রী" i | endfor\r'], 'a shell': [':terminal bash --norc\r', 'iecho স্ত্রী ক্ষমা\r'], 'a floating window': [FLOAT],
           'everything deleted': ['ggdG'], 'split windows': [':vsplit\r', ':split\r'], 'long lines cut off': [':set nowrap\r', '40zl']}


def one_moment(j):
    A, what = j; v = Nvim(20, 60, file=A.file, exe=A.nvim, env={'VTE_VERSION': None}, hold=True); [open(f'{v.dir}/{n}.txt', 'w').close() for n in ('ক্ষমা', 'স্ত্রী')]
    text = json.dumps(['আমার সোনার বাংলা, আমি তোমায় ভালোবাসি। স্ত্রী ক্ষমা রাষ্ট্রপতি স্বাধীনতা', 'ক্ষমা ক্ষতি ক্ষেত্র ক্ষীণ ক্ষুধা', 'plain', 'র\u200d্যাব উদ্\u200cযাপন'] + [f'কর্তৃপক্ষ {i}' for i in range(30)])
    v.lua('vim.api.nvim_buf_set_lines(0, 0, -1, false, vim.json.decode(%s)); vim.cmd("normal! gg")' % json.dumps(text)); v.pump(.03, .3)
    for k in MOMENTS[what]: v.keys(k); v.pump(.08, .5)
    v.answer(); v.pump(.1, 1); m = v.call('nvim_get_mode')
    if m[m.index('blocking') + 1]: v.keys('\r'); v.pump(.1, .5)
    if v.state()['pum']: v.keys('\x05' if 'completion' in what else '\x1b'); v.pump(.35, 1)      # it waits until the menu is closed
    st = v.state(); st['plain'] &= 'floating' not in what; w = wrong(v.scr, st); on = is_on(v)
    if w and st['mode'][0] == 'c' and v.scr.r == 19 and w.endswith(f', {v.scr.c + 1}'): w = None    # Neovim counts the rows of the command line from 1
    v.close(); return on and not w, f'the terminal answers late, during {what}: {"on" if on else "off"}' + (f', the screen is wrong: {w}' if w else '')


def quiet(A):
    """nobody has typed and there is no Bangla: a late answer must not clear the screen, the first message stays"""
    v = Nvim(file=A.file, exe=A.nvim, env={'VTE_VERSION': None}, hold=True, args=['-c', 'echo "first message"']); n = len(v.scr.log); v.answer(); v.pump(.1, 1); ok = is_on(v) and b'\x1b[2J' not in v.scr.log[n:] and ''.join(v.scr.g[-1]).startswith('first message')
    v.close(); return ok, 'a late answer without any Bangla on the screen: ' + ('nothing is drawn again' if ok else 'the screen was cleared')


def one_safe(j): return j[1](j[0])


def safe(A, words, pool):
    R = [pool.submit(one_case, (A, c)) for c in CASES] + [pool.submit(one_safe, (A, f)) for f in (switch, window, damaged, system)]
    if not old(A): R += [pool.submit(one_safe, (A, f)) for f in (inside, quiet)] + [pool.submit(one_moment, (A, m)) for m in MOMENTS]      # 0.9 does not ask the terminal
    for r in R: ok, text = r.result(); say('safe', ok, text)


def old(A): return A.version < (0, 11)


def asked(A): return 'vim.g.bangla_terminal = true\n' if old(A) else ''     # 0.9 does nothing by itself; what the file does there is tested all the same


failed = []
def say(part, ok, text): print(f'{part:7} {"ok   " if ok else "WRONG"} {text}', flush=True); ok or failed.append(part)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('part', nargs='*'); ap.add_argument('--file', default=HERE + '/bangla-terminal.lua'); ap.add_argument('--words', default=HERE + '/words.txt')
    ap.add_argument('--nvim', default='nvim', help='the Neovim to test'); ap.add_argument('--without', action='store_true'); ap.add_argument('--edits', type=int, default=1600); ap.add_argument('--seed', type=int, default=1); ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--vte', action='store_true'); ap.add_argument('--replay', help=argparse.SUPPRESS)
    A = ap.parse_args()
    if A.replay: replay(A.replay)
    v = subprocess.run([A.nvim, '--version'], capture_output=True, text=True).stdout.split()[1]; A.version = tuple(int(x) for x in re.findall(r'\d+', v)[:3]); words = [w for w in open(A.words, encoding='utf-8').read().split('\n') if w and columns(w[0])]; T = time.time()
    print(f'Neovim {v}, ' + ('without the file' if A.without else os.path.basename(A.file)))
    with concurrent.futures.ProcessPoolExecutor(A.jobs) as pool:
        for p in A.part or ['widths', 'edit', 'shell'] + ([] if A.without else ['others', 'start', 'safe']):
            t = time.time(); {'widths': widths, 'others': others, 'edit': edit, 'shell': shell, 'start': start, 'safe': safe}[p](A, words, pool)
            if os.environ.get('TIMES'): print(f'        ({p}: {time.time() - t:.1f} s)')
    print(f'{time.time() - T:.0f} seconds, ' + ('everything right' if not failed else 'WRONG: ' + ' '.join(sorted(set(failed))))); sys.exit(bool(failed))
