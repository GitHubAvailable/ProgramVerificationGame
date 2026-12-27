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
import os, re, sys

import levels

# (level file stem, name or kind) pairs that are deliberate, with the reason.
ALLOWED = {
}

IDENT = r"[^\W\d][\w'₀-₉!?]*"
KEYWORDS = {'with', 'at', 'rfl', '_', 'using', 'only', 'by', 'fun', 'generalizing'}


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
    stem = os.path.splitext(os.path.basename(path))[0]
    items = levels.level_items(path)
    reach, starts = levels.walk(items)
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

    for i, it in enumerate(items):
        if it[0] != 'hint':
            continue
        hidden, text = it[3], it[4]
        reachable, step_head = reach[i]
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
    files = levels.level_files()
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
