#!/usr/bin/env python3
"""Play every level through a locally running Game Server, the way the game's page does.

For each level, this sends proofs to the server's proof-check API with the inventory a player
has there after playing every level before it, at the default difficulty, and checks:

* the reference proof: the level's proof without its `Hint`s, step by step, completes
  without errors or warnings, and every hint a player who nests their proof can see is shown
  (both visible hints and hidden ones, which "Next hint" reveals);
* the flat proof: the same proof with its focus dots removed and their blocks unindented,
  which is how a player sees the hints deeper inside cases, completes too, and shows every
  hint it reaches.

The hints teach plain `induction` and `cases` with focus dots, and the client cuts `with`
alternatives into separate steps, inside which no hint is shown. So a reference proof's
`induction … with` at the top level is played as plain `induction`, followed by a
`case tag =>` step for each alternative, with the names of the alternative replaced by the
ones Lean gives, which the server's goals tell. Hints are compared with their placeholders
standing for any name.

A pass means each level can be completed with what the player has, and its hints still match
the proof states they were written for: neither `lake build` nor test/check_hints.py can show
either.

Usage:
    python3 test/play_levels_api.py [--base URL] [--level World/N ...] [-v]

Needs `lake build` first, and the Game Server from the sibling checkout `../leangame` running
in development mode, which serves this repository as the game `local/<folder name>`:

    cd ../leangame && npm run start:server     # serves http://localhost:8000
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.request

import levels
from extract_proofs import dedent, parse_level, rejoin_bullets, strip_hints

DIFFICULTY = 2  # the default: a tactic or theorem that is not unlocked is an error


class Server:
    def __init__(self, base):
        self.base = base.rstrip('/')

    def request(self, method, path, body=None, timeout=60):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={'content-type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read()
            return json.loads(text) if text else None

    def start(self):
        game = os.path.basename(levels.REPO).lower()
        try:
            inst = self.request('POST', f'/api/lean/start/local/{game}', {})
        except urllib.error.HTTPError as e:
            sys.exit(f'could not start the game `local/{game}`: {e} {e.read().decode()[:200]}\n'
                     'Is the server running in development mode from ../leangame?')
        except urllib.error.URLError as e:
            sys.exit(f'no Game Server at {self.base}: {e.reason}\n'
                     'Start it with `npm run start:server` in ../leangame.')
        self.id = inst['id']
        for _ in range(150):
            status = self.request('GET', f'/api/lean/instances/{self.id}')['status']
            if status == 'running':
                return
            if status not in ('starting', 'pending'):
                break
            time.sleep(2)
        sys.exit(f'the Lean instance did not start: {status}')

    def stop(self):
        try:
            self.request('DELETE', f'/api/lean/instances/{self.id}')
        except (urllib.error.URLError, AttributeError):
            pass

    def check(self, world, level, tactics, inventory):
        return self.request('POST', f'/api/lean/instances/{self.id}/check', {
            'world': world, 'level': level, 'difficulty': DIFFICULTY,
            'inventory': inventory, 'tactics': tactics}, timeout=900)


# ---------------------------------------------------------------------------------------------
# Proofs

def statement_proof(path):
    """The proof of a level's `Statement`, with its hints, dedented."""
    _, proof, _ = levels.proof_of(open(path, encoding='utf-8').read())
    return dedent(proof.rstrip('\n'))


ALTERNATIVE = re.compile(r'\|\s*@?(?P<tag>[^\W\d][\w\']*)(?P<names>(?:\s+[^\s=]+)*)\s*=>\s*$')
OPENER = re.compile(r'(\s*)(?:·\s?|case [^\s=]+ =>\s?)')


def outside_hints(text, f):
    """`text` with `f` applied to everything but the hints' strings."""
    out, pos = [], 0
    for h in levels.HINT_RE.finditer(text):
        out += [f(text[pos:h.start()]), h.group()]
        pos = h.end()
    return ''.join(out + [f(text[pos:])])


def rename(text, names):
    def f(chunk):
        for old, new in names.items():
            chunk = re.sub(r"(?<![\w.'])" + re.escape(old) + r"(?![\w'₀-₉!?])", new, chunk)
        return chunk
    return outside_hints(text, f)


def without_alternatives(proof, check):
    """The proof with each top-level `… with` and its `| tag names =>` alternatives written as
    the tactic without `with` and `case tag =>` steps, renamed to Lean's names. `check` plays
    a list of steps."""
    lines = proof.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = next((l for l in lines[i + 1:] if l.strip() and not l.strip().startswith('Hint')), '')
        if line[:1].strip() and line.rstrip().endswith(' with') and ALTERNATIVE.match(nxt):
            lines[i] = line.rstrip()[:-len(' with')]
            result = check(player_steps('\n'.join(lines[:i + 1])))
            before = {n for h in result['steps'][-2]['goals'][0]['hyps'] for n in h['names']}
            goals = {g.get('userName'): g for g in result['steps'][-1]['goals']}
            j = i + 1
            while j < len(lines):
                m = ALTERNATIVE.match(lines[j])
                if not m:
                    if lines[j][:1].strip() and not lines[j].lstrip().startswith('Hint'):
                        break
                    j += 1
                    continue
                goal = goals.get(m.group('tag'), {'hyps': []})
                new = [n for h in goal['hyps'] for n in h['names'] if n not in before]
                names = dict(zip(m.group('names').split(), new))
                lines[j] = f"case {m.group('tag')} =>"
                k = j + 1
                while k < len(lines) and (not lines[k].strip() or lines[k][:1] in ' \t'):
                    lines[k] = rename(lines[k], names)
                    k += 1
                j = k
            i = j
        else:
            i += 1
    return '\n'.join(lines)


def flatten(proof):
    """The proof without focus dots and `case tag =>`, their blocks unindented, or None if it
    has other alternatives, which cannot be unindented this way."""
    if re.search(r'(?m)^\s*(?:·\s*)?(?:case\s+\S+\s+[^=\s]|next\b|\|)', proof):
        return None
    out, bullets = [], []  # the columns of the open focus dots and cases
    for line in proof.split('\n'):
        if not line.strip():
            out.append(line)
            continue
        col = len(line) - len(line.lstrip())
        while bullets and col <= bullets[-1]:
            bullets.pop()
        shift = 2 * len(bullets)
        line = line[min(shift, col):]
        m = OPENER.match(line)
        if m:
            bullets.append(col)
            line = m.group(1) + line[m.end():]
            if not line.strip():
                continue
        out.append(line)
    return '\n'.join(out)


def player_steps(proof):
    """The steps a player types for a proof with hints: the proof without them."""
    return levels.steps(dedent(rejoin_bullets(strip_hints(proof))).strip('\n'))


def expected_hints(proof):
    """The texts of the hints a player sees in `proof`, with `{x}` as the reference names."""
    items = levels.items_of(proof)
    reach, _ = levels.walk(items)
    out = []
    for i, it in enumerate(items):
        if it[0] == 'hint' and reach[i][0]:
            out.append((it[2], levels.lean_string(re.sub(r'\n +', '\n', it[4]))))
    return out


def normalize(text):
    """A hint's text with its spaces folded, for comparison."""
    return ' '.join(text.split())


def pattern(text):
    """A hint's text as a pattern, with its placeholders standing for any name."""
    parts = re.split(r'\{[^{}]*\}', normalize(text))
    return re.compile(r'\S+?'.join(map(re.escape, parts)) + '$')


# ---------------------------------------------------------------------------------------------
# Results

def problems_of(result):
    """Errors and warnings of a check, as `step n: message`."""
    out = []
    for n, step in enumerate(result['steps']):
        for d in step.get('diagnostics', []):
            if d.get('severity') in (1, 2):
                kind = 'error' if d['severity'] == 1 else 'warning'
                out.append(f'step {n}: {kind}: ' + d['message'].split('\n')[0][:120])
    return out


def shown_hints(result):
    return {normalize(h['text']) for step in result['steps'] for g in step['goals']
            for h in g.get('hints', [])}


def play(server, world, level, path, verbose):
    data = levels.level_data(world, level)
    inventory = levels.inventory(data)
    check = lambda tactics: server.check(world, level, tactics, inventory)
    proof = without_alternatives(statement_proof(path), check)
    failures, notes = [], []
    variants = [('reference', proof)]
    flat = flatten(proof)
    if flat is None:
        notes.append('has alternatives that cannot be unindented, played as written only')
    elif flat != proof:
        variants.append(('flat', flat))
    for name, text in variants:
        tactics = player_steps(text)
        result = check(tactics)
        if not result['completed']:
            failures.append(f'{name} proof does not complete' +
                            (' (warnings only)' if result.get('completedWithWarnings') else ''))
        failures += [f'{name} proof, {p}' for p in problems_of(result)]
        shown = shown_hints(result)
        for line, hint in expected_hints(text):
            if not any(pattern(hint).match(s) for s in shown):
                failures.append(f'{name} proof does not show the hint at proof line {line}: {hint[:70]!r}')
        if verbose:
            notes.append(f'{name}: {len(tactics)} steps, {len(shown)} hints shown')
    return failures, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default='http://localhost:8000', help='the Game Server')
    ap.add_argument('--level', nargs='*', help='only these levels, as World/N, e.g. Behavior/3')
    ap.add_argument('-v', action='store_true', help='also list what each level played')
    args = ap.parse_args()

    files = {}
    for path in levels.level_files():
        info = parse_level(path)
        files[(info['world'], info['level'])] = path
    todo = levels.levels()
    if args.level:
        wanted = {tuple(x.split('/')) for x in args.level}
        todo = [(w, n) for w, n in todo if (w, str(n)) in wanted]

    server = Server(args.base)
    server.start()
    failed = 0
    try:
        for world, level in todo:
            t = time.time()
            failures, notes = play(server, world, level, files[(world, level)], args.v)
            failed += bool(failures)
            print(f"{'FAIL' if failures else 'ok  '}  {world}/{level}  ({time.time() - t:.0f}s)")
            for f in failures:
                print(f'      {f}')
            for n in notes:
                print(f'      note: {n}')
    finally:
        server.stop()
    print(f'{len(todo)} levels, {failed} failed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
