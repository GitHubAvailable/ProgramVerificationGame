#!/usr/bin/env python3
"""Check that every level's hints reach the player, whatever names and layout they use.

The Game Server shows a hint when the player's proof state matches the state the hint was
written at in the reference proof. Two properties of the server shape what that means:

* It reads the player's proof state only at the boundaries of the top-level steps, where a
  step is a line together with the lines indented below it. A hint written deeper in the
  reference proof, inside a `·` block, a `with` case or a `have … := by` block, only appears
  to a player who writes those tactics unindented.
* It substitutes `{x}` in a hint with the player's own name for the reference proof's
  variable `x`. A name the player chose, written literally, shows the reference proof's
  choice instead, which is wrong whenever the player chose differently.

The check fails on:

* literal names: a hint that writes, outside `{…}`, a name bound earlier in the reference
  proof by a tactic that lets the player choose it (`intro`, `obtain`, a `with` case, …);
* `with` advice: a hint that recommends `induction … with` or `cases … with`, inside whose
  cases no hint is ever shown;
* unreachable hints: a hint deeper than the start of a top-level step, when that step's start
  carries no hidden hint (`Hint (hidden := true)`) for "Next hint" to offer instead.

Exceptions are listed in ALLOWED below, each with its reason.

Usage: python3 test/check_hints.py [-v]   (-v also lists every unreachable hint)
"""
import glob, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (level file stem, name or kind) pairs that are deliberate, with the reason.
ALLOWED = {
}

HINT_RE = re.compile(r'Hint\s*(\((?P<opts>[^)]*)\))?\s*"(?P<text>(?:[^"\\]|\\.)*)"', re.S)
IDENT = r"[^\W\d][\w'₀-₉!?]*"
KEYWORDS = {'with', 'at', 'rfl', '_', 'using', 'only', 'by', 'fun', 'generalizing'}


def proof_of(src):
    m = re.search(r'^Statement\b(?P<head>.*?):=\s*by\s*\n(?P<proof>.*?)(?=^\S|\Z)', src, re.S | re.M)
    return m.group('head'), m.group('proof'), src.count('\n', 0, m.start('proof'))


def items_of(proof):
    """Split a proof into ('hint', col, line, hidden, text) and ('tac', col, line, text)."""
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


def bindings(text):
    """Names a tactic line lets the player choose, and whether they scope like a `with` case."""
    t = re.sub(r'^·\s*', '', text)
    names, alt = [], False
    m = re.match(r'\|\s*@?' + IDENT + r'((?:\s+' + IDENT + r')*)\s*=>', t)
    if m:
        return re.findall(IDENT, m.group(1)), True
    m = re.match(r'(case|next)\b\s*' + (IDENT if t.startswith('case') else '') + r'((?:\s+' + IDENT + r')*)\s*=>', t)
    if m:
        return re.findall(IDENT, m.group(2)), True
    for rx, grp in [
        (r'\b(?:intro|rintro)\s+([^;\n]*)', 1),
        (r'\bobtain\s+(.*?):=', 1),
        (r'\brcases\s+.*?\bwith\s+(.*)', 1),
        (r'\b(?:cases|by_cases|generalize|induction)\s+(' + IDENT + r')\s*:', 1),
        (r'\bgeneralize\b.*=\s*(' + IDENT + r')', 1),
        (r'\b(?:have|suffices|replace)\s+(' + IDENT + r')', 1),
        (r'\bby_contra\s+(' + IDENT + r')', 1),
    ]:
        for mm in re.finditer(rx, t):
            names += re.findall(IDENT, mm.group(grp))
    return [n for n in names if n not in KEYWORDS], alt


def check(path):
    src = open(path, encoding='utf-8').read()
    stem = os.path.splitext(os.path.basename(path))[0]
    head, proof, offset = proof_of(src)
    items = [it[:2] + (it[2] + offset,) + it[3:] for it in items_of(proof)]
    base = min(it[1] for it in items)
    problems, unreachable = [], []

    # Scopes: (names, start index, column, is_alternative)
    scopes = []
    for i, it in enumerate(items):
        if it[0] != 'tac':
            continue
        names, alt = bindings(it[3])
        if names:
            col = it[1] if alt else it[1] + (2 if it[3].startswith('·') else 0)
            scopes.append((names, i, col, alt))

    def in_scope(i):
        out = set()
        for names, start, col, alt in scopes:
            if start >= i:
                continue
            ended = False
            for it in items[start + 1:i + 1]:
                c = it[1]
                if (alt and c <= col) or (not alt and c < col):
                    ended = True
                    break
            if not ended:
                out.update(names)
        return out

    # The start of each top-level step: the step's head line at the base column.
    # A hint at the base column, outside any step, sits at the start of the step after it.
    step_head = None
    seen_tactic_in_step = False
    starts = {}  # head index -> list of hidden hint indices at the step start
    pending = []  # hidden hints at the base column, waiting for the step they start
    for i, it in enumerate(items):
        kind, col = it[0], it[1]
        if kind == 'tac' and col == base:
            step_head = i
            t = it[3]
            opens_block = t.startswith('·') and t.strip() == '·' or re.match(r'(\||case\b|next\b).*=>\s*$', t)
            seen_tactic_in_step = not opens_block
            starts.setdefault(i, []).extend(pending)
            pending = []
            continue
        if kind == 'hint':
            hidden, text, on_bullet = it[3], it[4], it[5]
            if col == base and not on_bullet:
                reachable = True
                if hidden:
                    pending.append(i)
            elif col == base and on_bullet:
                # `· Hint "…"` at the base column opens a new top-level step.
                step_head, seen_tactic_in_step = i, False
                starts.setdefault(i, [])
                reachable = True
            else:
                reachable = not seen_tactic_in_step
            if reachable and hidden and step_head is not None and not (col == base and not on_bullet):
                starts.setdefault(step_head, []).append(i)
            if not reachable and not hidden:
                unreachable.append((i, step_head, it[2], text))

            plain = re.sub(r'\{[^}]*\}', '', text)
            spans = re.findall(r'`([^`]*)`', plain)
            literal = sorted({tok for s in spans for tok in re.findall(IDENT, s)} & in_scope(i))
            for name in literal:
                if (stem, name) not in ALLOWED:
                    problems.append(f'line {it[2]}: literal name `{name}` (write `{{{name}}}`)')
            for s in spans:
                if re.search(r'\b(induction|cases)\b[^`]*\bwith\s*$', s.strip()) or re.match(r'\|\s*\w+.*=>', s.strip()):
                    if (stem, 'with') not in ALLOWED:
                        problems.append(f'line {it[2]}: recommends `with` cases: `{s.strip()}`')
        elif kind == 'tac':
            seen_tactic_in_step = True

    missing = {}
    for i, head_i, line, text in unreachable:
        if not starts.get(head_i):
            missing.setdefault(head_i, []).append(line)
    for head_i, lines in missing.items():
        if (stem, 'unreachable') not in ALLOWED:
            hl = items[head_i][2] if head_i is not None else 1
            problems.append(f'hints on lines {lines} are unreachable in a nested proof, and the '
                            f'step starting on line {hl} has no hidden hint')
    return stem, problems, unreachable


def main():
    verbose = '-v' in sys.argv
    files = sorted(glob.glob(os.path.join(REPO, 'Game', 'Levels', '*', 'L*.lean')))
    failed = 0
    total_unreachable = 0
    for path in files:
        stem, problems, unreachable = check(path)
        world = os.path.basename(os.path.dirname(path))
        total_unreachable += len(unreachable)
        if problems or (verbose and unreachable):
            print(f'{world}/{stem}')
            for p in problems:
                print(f'  {p}')
            if verbose:
                for _, _, line, text in unreachable:
                    print(f'  (unreachable when nested) line {line}: {text[:70]!r}')
        failed += bool(problems)
    print(f'{len(files)} levels, {failed} with problems, {total_unreachable} hints reachable only '
          f'in an unindented proof')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
