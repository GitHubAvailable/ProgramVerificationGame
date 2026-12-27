"""Reading the game the way the Game Server does, for the scripts in test/.

* Level sources: each level's reference proof, its hints, and which hints a player sees. The
  Game Server reads a player's proof state only at the boundaries of the top-level steps,
  where a step is a line together with the lines indented below it, so a hint deeper than the
  start of a step only appears to a player who writes those tactics unindented.
* Game data: the worlds in order, the levels, and the inventory a player has in each level,
  from the build's output in `.lake/gamedata` (run `lake build` first).
* Translations: the Game Server looks a text up in `.i18n/<lang>/Game.po` with its code spans
  and LaTeX replaced by `§0`, `§1`, …, as `extract_code_blocks` does here.
"""
import glob, json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMEDATA = os.path.join(REPO, '.lake', 'gamedata')

sys.path.insert(0, os.path.join(REPO, '.i18n', 'tools'))
from check_i18n import parse_po  # noqa: E402

HINT_RE = re.compile(r'Hint\s*(\((?P<opts>[^)]*)\))?\s*"(?P<text>(?:[^"\\]|\\.)*)"', re.S)


# ---------------------------------------------------------------------------------------------
# Level sources

def level_files():
    return sorted(glob.glob(os.path.join(REPO, 'Game', 'Levels', '*', 'L*.lean')))


def proof_of(src):
    """The `Statement` head, its proof, and the number of lines before the proof."""
    m = re.search(r'^Statement\b(?P<head>.*?):=\s*by\s*\n(?P<proof>.*?)(?=^\S|\Z)', src, re.S | re.M)
    return m.group('head'), m.group('proof'), src.count('\n', 0, m.start('proof'))


def items_of(proof):
    """Split a proof into ('hint', col, line, hidden, text, on_bullet) and ('tac', col, line, text)."""
    items, pos = [], 0
    line_of = lambda i: proof.count('\n', 0, i) + 1
    def add_tactics(chunk, start):
        offset = start
        for raw in chunk.split('\n'):
            if raw.strip() and raw.strip() != '·':
                col = len(raw) - len(raw.lstrip())
                items.append(('tac', col, line_of(offset), raw.strip()))
            offset += len(raw) + 1
    for h in HINT_RE.finditer(proof):
        add_tactics(proof[pos:h.start()], pos)
        line_start = proof.rfind('\n', 0, h.start()) + 1
        prefix = proof[line_start:h.start()]
        col = len(prefix) - len(prefix.lstrip())  # the column of the `·`, if there is one
        hidden = bool(h.group('opts') and re.search(r'hidden\s*:=\s*true', h.group('opts')))
        items.append(('hint', col, line_of(h.start()), hidden, h.group('text'), prefix.strip() == '·'))
        pos = h.end()
    add_tactics(proof[pos:], pos)
    return items


def level_items(path):
    """The items of a level's proof, with line numbers counted in the whole file."""
    _, proof, offset = proof_of(open(path, encoding='utf-8').read())
    return [it[:2] + (it[2] + offset,) + it[3:] for it in items_of(proof)]


def walk(items):
    """Where each hint is shown.

    Returns (reach, starts): `reach[i]` is (reachable, step_head) for the hint `items[i]`,
    where `reachable` says whether a player who nests their proof sees it, and `step_head` is
    the index of the top-level step it belongs to. `starts[head]` lists the hidden hints
    offered at the start of that step, which "Next hint" reveals there.
    """
    base = min(it[1] for it in items)
    reach, starts, pending = {}, {}, []
    step_head, seen_tactic_in_step = None, False
    for i, it in enumerate(items):
        kind, col = it[0], it[1]
        if kind == 'tac' and col == base:
            step_head = i
            t = it[3]
            opens_block = t.startswith('·') and t.strip() == '·' or re.match(r'(\||case\b|next\b).*=>\s*$', t)
            seen_tactic_in_step = not opens_block
            # a hint at the base column, outside any step, sits at the start of the next step
            starts.setdefault(i, []).extend(pending)
            pending = []
        elif kind == 'hint':
            hidden, on_bullet = it[3], it[5]
            if col == base and not on_bullet:
                reachable = True
                if hidden:
                    pending.append(i)
            elif col == base and on_bullet:
                # `· Hint "…"` at the base column opens a new top-level step
                step_head, seen_tactic_in_step = i, False
                starts.setdefault(i, [])
                reachable = True
            else:
                reachable = not seen_tactic_in_step
            if reachable and hidden and step_head is not None and not (col == base and not on_bullet):
                starts.setdefault(step_head, []).append(i)
            reach[i] = (reachable, step_head)
        else:
            seen_tactic_in_step = True
    return reach, starts


def lean_string(text):
    """The value of the body of a Lean string literal."""
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), text)


def level_hints(path):
    """A level's hints in order, as dicts: line, text (as written, with `{x}` placeholders),
    hidden, nested (seen by a player who nests the proof) and before (the tactic it precedes)."""
    items = level_items(path)
    reach, _ = walk(items)
    out = []
    for i, it in enumerate(items):
        if it[0] != 'hint':
            continue
        before = next((x[3] for x in items[i + 1:] if x[0] == 'tac'), None)
        # like the `Hint` tactic, which removes the spaces at the start of each new line
        text = lean_string(re.sub(r'\n +', '\n', it[4]))
        out.append({'line': it[2], 'text': text, 'hidden': it[3],
                    'nested': reach[i][0], 'before': before})
    return out


def steps(proof):
    """The top-level steps of a proof: each line with the lines indented below it."""
    out = []
    for line in proof.split('\n'):
        if not line.strip():
            continue
        if out and line[0] in ' \t':
            out[-1] += '\n' + line
        else:
            out.append(line)
    return out


# ---------------------------------------------------------------------------------------------
# Game data

def game():
    return json.load(open(os.path.join(GAMEDATA, 'game.json'), encoding='utf-8'))


def world_order(g):
    """The worlds in the order of the world tree; worlds side by side in the order the
    `Dependency` commands mention them."""
    nodes, edges = g['worlds']['nodes'], g['worlds']['edges']
    mentioned = [w for e in edges for w in e]
    rank = {w: (mentioned.index(w) if w in mentioned else len(mentioned), w) for w in nodes}
    preds = {w: {a for a, b in edges if b == w} for w in nodes}
    order = []
    while len(order) < len(nodes):
        ready = [w for w in nodes if w not in order and preds[w] <= set(order)]
        order.append(min(ready, key=rank.get))
    return order


def level_data(world, level):
    return json.load(open(os.path.join(GAMEDATA, f'level__{world}__{level}.json'), encoding='utf-8'))


def levels(g=None):
    """(world, level) for every level, in playing order."""
    g = g or game()
    return [(w, n) for w in world_order(g) for n in range(1, g['worldSize'][w] + 1)]


def inventory(data):
    """The names a player has in a level after playing every level before it, as the server
    computes it: every tactic, theorem and definition the level does not show as locked."""
    return [t['name'] for k in ('tactics', 'theorems', 'definitions') for t in data[k] if not t['locked']]


def docs():
    """The inventory entries, as dicts with type, name, displayName, content, introducedIn, …"""
    return [json.load(open(f, encoding='utf-8')) for f in sorted(glob.glob(os.path.join(GAMEDATA, 'doc__*.json')))]


# ---------------------------------------------------------------------------------------------
# Translations

def _escaping_at(s, i):
    while i < len(s) and s[i] == '\\':
        i += 1
    return i < len(s) and s[i] in '$`'


def extract_code_blocks(s):
    """`s` with its code spans and LaTeX replaced by `§0`, `§1`, … and the list of them: a port
    of `String.extractCodeBlocks` from the i18n package, which makes the server's lookup key."""
    out, blocks, state, i = [], [], ('text',), 0
    while i < len(s):
        escaped = s[i] == '\\' and _escaping_at(s, i + 1)
        if escaped:
            i += 1
        c = s[i]
        kind = state[0]
        if kind == 'text':
            if not escaped and c in '`$':
                state = ('start', c, 0, '')
            else:
                if c in '§\\':
                    out.append('\\')
                out.append(c)
                i += 1
        elif kind == 'start':
            _, char, length, content = state
            content += c
            if not escaped and c == char and (length <= 1 or c == '`'):
                state = ('start', char, length + 1, content)
            else:
                state = ('code', char, length, content)
            i += 1
        elif kind == 'code':
            _, char, length, content = state
            if not escaped and c == char:
                state = ('end', char, length, content, 0)
            else:
                state = ('code', char, length, content + c)
                i += 1
        else:
            _, char, length, content, end = state
            content += c
            if not escaped and c == char:
                end += 1
                if end == length:
                    state = ('text',)
                    out.append(f'§{len(blocks)}')
                    blocks.append(content)
                else:
                    state = ('end', char, length, content, end)
            else:
                state = ('code', char, length, content)
            i += 1
    if state[0] != 'text':
        out.append(state[3])
    return ''.join(out), blocks


def insert_code_blocks(s, blocks):
    """The inverse of `extract_code_blocks`, for a translation of its result."""
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append(s[i + 1])
            i += 2
        elif s[i] == '§':
            m = re.match(r'\d+', s[i + 1:])
            n = int(m.group()) if m else -1
            out.append(blocks[n] if 0 <= n < len(blocks) else '(NOT FOUND)')
            i += 1 + (len(m.group()) if m else 0)
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def translations(lang):
    """msgid -> msgstr of `.i18n/<lang>/Game.po`, without the untranslated entries."""
    return {k: v for k, v in parse_po(os.path.join(REPO, '.i18n', lang, 'Game.po')) if v}


def translate(text, po):
    """`text` as the server shows it in the language of `po`, or None if it has no translation."""
    key, blocks = extract_code_blocks(text)
    if key not in po:
        return None
    return insert_code_blocks(po[key], blocks)
