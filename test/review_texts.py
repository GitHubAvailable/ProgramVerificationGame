#!/usr/bin/env python3
"""Write every player-facing text of a world in reading order, next to its translation.

For reviewing text without playing: per world, the world's introduction, then for each level
its title, introduction, statement, hints and conclusion, then the world's conclusion and the
inventory entries the world introduces. Each hint says whether it is visible or hidden (shown
by "Next hint"), whether a player who nests their proof sees it, and the tactic it comes
before. The first world also has the game's own texts: its card, introduction and Info.

Texts are shown as written, Markdown and all, so that formatting can be reviewed too. A
translation is looked up the way the Game Server does it; a text without one says so.

Usage:
    python3 test/review_texts.py [--world World ...] [--lang zh] [--format html|md]

Writes test/results/review-<world>-<lang>.html (or .md), one file per world, by default for
every world. Needs `lake build` first: the worlds, levels and inventory come from its output,
so a new world or level is included without changing this script.
"""
import argparse, html, os

import levels

OUT = os.path.join(levels.REPO, 'test', 'results')


def sections(world, first):
    """The texts of a world in reading order, as (heading, [(label, text)]) pairs."""
    g = levels.game()
    out = []
    if first:
        tile = g['tile']
        out.append(('Game', [('Title', g['title']), ('Card: short description', tile['short']),
                             ('Card: description', tile['long']),
                             ('Card: prerequisites', tile['prerequisites']),
                             ('Introduction', g['introduction']), ('Info', g['info']),
                             ('Conclusion', g['conclusion'])]))
    node = g['worlds']['nodes'][world]
    out.append((f'World: {world}', [('Title', node['title']), ('Introduction', node['introduction'])]))

    files = {}
    for path in levels.level_files():
        src = open(path, encoding='utf-8').read()
        if f'World "{world}"' in src:
            n = int(src.split('\nLevel ', 1)[1].split()[0])
            files[n] = path
    statements = {}
    for n in range(1, g['worldSize'][world] + 1):
        d = levels.level_data(world, n)
        statements[d['statementName']] = n
        texts = [('Title', d['title']), ('Introduction', d['introduction']),
                 ('Statement', d['descrText'])]
        for h in levels.level_hints(files[n]):
            kind = 'Hidden hint (Next hint)' if h['hidden'] else 'Hint'
            where = '' if h['nested'] else ', only in an unindented proof'
            before = f", before `{h['before']}`" if h['before'] else ', at the end'
            texts.append((f"{kind}, line {h['line']}{where}{before}", h['text']))
        texts.append(('Conclusion', d['conclusion']))
        out.append((f'{world} {n}: {d["title"]}', texts))
    out.append((f'World: {world}, conclusion', [('Conclusion', node['conclusion'])]))

    entries = []
    for d in levels.docs():
        intro = d['introducedIn']
        here = (intro and intro[0]['world'] == world) or \
               (not intro and d['type'] == 'Theorem' and d['name'] in statements)
        if here:
            level = intro[0]['level'] if intro else statements[d['name']]
            entries.append((level, d['type'], d['displayName'], d['content']))
    out.append((f'Inventory entries introduced in {world}',
                [(f'{t} `{name}`, level {n}', c) for n, t, name, c in sorted(entries)]))
    return out


def unplaced():
    """Inventory entries no level introduces, nor proves as its statement."""
    named = {levels.level_data(w, n)['statementName'] for w, n in levels.levels()}
    return [(f"{d['type']} `{d['displayName']}`", d['content']) for d in levels.docs()
            if not d['introducedIn'] and d['name'] not in named]


def write(path, title, secs, po, lang, fmt):
    missing = 0
    def tr(text):
        nonlocal missing
        if not text or not text.strip():
            return ''
        t = levels.translate(text, po)
        missing += t is None
        return t
    if fmt == 'md':
        out = [f'# {title}\n']
        for heading, texts in secs:
            out.append(f'\n## {heading}\n')
            for label, text in texts:
                t = tr(text)
                out.append(f'\n**{label}**\n\n{text or "(empty)"}\n')
                if text and text.strip():
                    quoted = '\n'.join('> ' + l for l in (t or f'(no {lang} translation)').split('\n'))
                    out.append(f'\n{quoted}\n')
        body = ''.join(out)
    else:
        e = lambda s: html.escape(s or '')
        rows = []
        for heading, texts in secs:
            rows.append(f'<h2>{e(heading)}</h2>')
            for label, text in texts:
                t = tr(text)
                cls = ' missing' if text and text.strip() and t is None else ''
                rows.append(f'<div class="label">{e(label)}</div>'
                            f'<div class="row"><div class="en">{e(text) or "<i>(empty)</i>"}</div>'
                            f'<div class="tr{cls}">{e(t) if t is not None else ("<i>(no translation)</i>" if cls else "")}</div></div>')
        body = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{e(title)}</title><style>
body {{ font: 15px/1.55 system-ui, sans-serif; max-width: 1400px; margin: 2em auto; padding: 0 1em; color: #222; }}
h1 {{ font-size: 1.5em; }} h2 {{ font-size: 1.15em; margin: 2em 0 .5em; border-bottom: 1px solid #ccc; }}
.label {{ font-size: .8em; color: #666; margin-top: .9em; }}
.row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.2em; }}
.en, .tr {{ white-space: pre-wrap; background: #f7f7f7; padding: .4em .6em; border-radius: 4px; }}
.missing {{ background: #fde8e8; }}
@media (prefers-color-scheme: dark) {{ body {{ background: #1b1b1b; color: #ddd; }}
  .en, .tr {{ background: #262626; }} .missing {{ background: #4a2020; }} }}
</style></head><body><h1>{e(title)}</h1>
{"".join(rows)}
</body></html>
'''
    open(path, 'w', encoding='utf-8').write(body)
    return missing


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--world', nargs='*', help='only these worlds, e.g. Behavior')
    ap.add_argument('--lang', default='zh', help='the translation to show, e.g. zh')
    ap.add_argument('--format', choices=['html', 'md'], default='html')
    args = ap.parse_args()

    order = levels.world_order(levels.game())
    worlds = args.world or order
    unknown = set(worlds) - set(order)
    if unknown:
        ap.error(f"unknown world {', '.join(sorted(unknown))}; the worlds are {', '.join(order)}")
    po = levels.translations(args.lang)
    os.makedirs(OUT, exist_ok=True)
    for world in worlds:
        secs = sections(world, world == order[0])
        if world == order[-1] and unplaced():
            secs.append(('Inventory entries no level introduces', unplaced()))
        path = os.path.join(OUT, f'review-{world}-{args.lang}.{args.format}')
        n = sum(len(t) for _, t in secs)
        missing = write(path, f'{world}: English and {args.lang}', secs, po, args.lang, args.format)
        print(f'{os.path.relpath(path, levels.REPO)}: {n} texts' +
              (f', {missing} without a translation' if missing else ''))


if __name__ == '__main__':
    main()
