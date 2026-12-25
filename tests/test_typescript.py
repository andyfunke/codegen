"""TypeScript from rows, compared with the Python of the same rows: the same runs, the same answers."""
import ast
import importlib.util
import itertools
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEGIS = pathlib.Path(os.environ.get('LEGIS', '/'))
sys.path[:0] = [str(LEGIS)]
READY = os.environ.get('LEGIS') and os.environ.get('TYPESCRIPT') and os.environ.get('ARCHIMEDES')
RUNNER = '''
import fs from 'node:fs';
const [,, where, asks] = process.argv;
const into = (v) => v && typeof v === 'object' ? 'map' in v ? new Map(v.map.map(([k, x]) => [k, into(x)])) : 'none' in v ? undefined
  : 'rec' in v ? Object.fromEntries(v.rec.map(([k, x]) => [k, into(x)])) : v.list.map(into) : v;
const back = (v) => v === undefined || v === null ? { none: 1 } : Object.is(v, -0) ? '-0' : v instanceof Map ? { map: [...v].map(([k, x]) => [k, back(x)]) }
  : Array.isArray(v) ? { list: v.map(back) } : typeof v === 'object' ? { rec: Object.entries(v).filter(([, x]) => x !== undefined).map(([k, x]) => [k, back(x)]).sort() } : v;
const out = [];
for (const [n, run] of JSON.parse(fs.readFileSync(asks, 'utf8')).entries()) {
  const feature = await import(where + '?' + n);
  let port = feature;
  const answers = [];
  for (const [name, ...given] of run) {
    try {
      if (name === 'create') { port = feature.create(...given.map(into), Object.fromEntries(Object.entries(GIVEN).map(([k, answers]) => [k, (x) => answers[x]]))); continue; }
      answers.push(back(port[name](...given.map(into))));
    } catch (e) { answers.push({ threw: e.name }); }
  }
  out.push(answers);
}
console.log(JSON.stringify(out));
'''
NAMES = {'IndexError': 'RangeError', 'KeyError': 'RangeError', 'ZeroDivisionError': 'RangeError', 'AttributeError': 'TypeError'}

WEAVING = '''## Epochs

| Epoch | Module | Contract |
|---|---|---|
| card-parser | web/src/card-parser/ | none ~ reads a deck |
| weaving | web/src/weaving/ | card-parser ~ weaves |

### Shared types

| Type | Definition |
|---|---|
| Refusal | `{code: string; detail: string}` |
| LaunchOptions | `{dataDir: string; seed: int}` |
| Deck | `{name: string; hooks: int; rows: string[]}` |
| WeaveState | `{deck: string; hooks: int; picks: int; nextRow: int; passes: int; stops: int; broken: bool}` |

### Typed ports

| Port | Producer | Successors | Operations |
|---|---|---|---|
| CardParser | card-parser | weaving | `parse(text: string): Deck` |
| Weaving | weaving | user | `load(text: string, breakPercent: int): WeaveState; weave(count: int): string[]; mend(): WeaveState; unweave(count: int): WeaveState; state(): WeaveState; cloth(): string[]` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| weaving | card-parser | CardParser | parse |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| card-parser | typescript | web/src/card-parser/ |
| weaving | typescript | web/src/weaving/ |
'''
FRONT = '''# Two features

### Shared types

| Type | Definition |
|---|---|
| Refusal | `{code: string; detail: string}` |
| Id | `string` |
| Item | `{id: Id; size: int}` |

### Typed ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| Store | store | front | `get(id: Id): Item; first(id: Id): Item; count(): int; drop(id: Id): void` |
| Front | front | user | `get(id: Id): Item; show(id: Id): Item; total(): int; title(name: string): string` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| front | store | Store | get, first, count |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| store | python | src/store/ |
| front | typescript | web/front/ |
'''
FRONT_ROWS = '''
## Rules

R01 • Title • front. A title is the name without blanks around it. It is never longer than 80 characters.

## Rows

| Row | Operation | Kind | When | Declares | Positive | Adverse twin | Invariant twin | Witness | Unresolved | Source |
|---|---|---|---|---|---|---|---|---|---|---|
| R01.1-front | `title(name)` | Calculation | - | `result = name.strip()` | `title(' a') -> 'a'` | `title(' b') -> 'b'` | `title('a ') -> 'a'` | val | - | A title is the name without blanks around it. |

| Epoch | Module | Contract |
|---|---|---|
| front | front.ts | none |
'''

A, B = ("Item(id='%s', size=%d, mood='%s', note=%s, tags=[], by={'a': 1})" % x for x in (('a', 1, 'glad', None), ('b', 2, 'sad', "'x'")))
THINGS = [
    ('fetch(id)', 'Given', '-', 'fetch(id)', f"fetch('a') -> {A}", f"fetch('b') -> {B}", f"fetch('a') -> {A}"),
    ('-', 'Kept thing', '-', 'seen = None', 'last() -> None', f'keep({A}); last() -> {A}', 'last(); last() -> None'),
    ('-', 'Kept thing', '-', "mood = 'glad'", "feel() -> 'glad'", f"keep({B}); feel() -> 'sad'", "feel(); feel() -> 'glad'"),
    ('size(id)', 'Part', '-', 'it = fetch(id)', "size('a') -> 1", "size('b') -> 2", "size('a') -> 1"),
    ('size(id)', 'Calculation', '-', 'result = it.size', "size('a') -> 1", "size('b') -> 2", "size('a') -> 1"),
    ('add(t, id, n)', 'Calculation', '-', 'result = {**t, id: t.get(id, 0) + n}', "add({'a': 1}, 'a', 1) -> {'a': 2}", "add({'a': 1}, 'b', 1) -> {'a': 1, 'b': 1}",
     "add({'a': 1}, 'a', 1) -> {'a': 2}"),
    ('note(i)', 'Calculation', '-', "result = i.note or 'none'", f"note({A}) -> 'none'", f"note({B}) -> 'x'", f"note({A}) -> 'none'"),
    ('glad(i)', 'Calculation', '-', "result = i.mood == 'glad' and len(i.tags) == 0", f'glad({A}) -> True', f'glad({B}) -> False', f'glad({A}) -> True'),
    ('turn(i)', 'Part', "i.mood == 'glad'", "next = 'sad'", f"turn({A}) -> {A.replace('glad', 'sad')}", f"turn({B}) -> {B.replace('sad', 'glad')}", f"turn({A}) -> {A.replace('glad', 'sad')}"),
    ('turn(i)', 'Part', 'otherwise', "next = 'glad'", f"turn({A}) -> {A.replace('glad', 'sad')}", f"turn({B}) -> {B.replace('sad', 'glad')}", f"turn({A}) -> {A.replace('glad', 'sad')}"),
    ('turn(i)', 'Calculation', '-', 'result = Item(id=i.id, size=i.size, mood=next, note=i.note, tags=i.tags, by=i.by)', f"turn({A}) -> {A.replace('glad', 'sad')}",
     f"turn({B}) -> {B.replace('sad', 'glad')}", f"turn({A}) -> {A.replace('glad', 'sad')}"),
    ('plain(i)', 'Calculation', '-', 'result = Item(id=i.id, size=0, mood=i.mood, note=i.note, tags=[], by={}) == Item(id=i.id, size=0, mood=i.mood, tags=[], by={})',
     f'plain({A}) -> True', f'plain({B}) -> False', f'plain({A}) -> True'),
    ('last()', 'Calculation', '-', 'result = seen', 'last() -> None', f'keep({A}); last() -> {A}', 'last(); last() -> None'),
    ('feel()', 'Calculation', '-', 'result = mood', "feel() -> 'glad'", f"keep({B}); feel() -> 'sad'", "feel(); feel() -> 'glad'"),
    ('keep(i)', 'Transition', '-', 'seen = i; mood = i.mood', f'keep({A}); last() -> {A}', f'keep({B}); last() -> {B}', f'keep({B}); keep({A}); last() -> {A}'),
    ('keep(i)', 'Calculation', '-', 'result = None', f'keep({A}); last() -> {A}', f'keep({B}); last() -> {B}', f'keep({B}); keep({A}); last() -> {A}'),
    ('all(xs, m)', 'Calculation', '-', "result = [Item(id=x.id, size=0, mood='sad', tags=[], by={}) for x in xs if x.mood == m]",
     f"all([{A}], 'glad') -> [{A.replace('size=1', 'size=0').replace('glad', 'sad').replace(chr(39) + 'a' + chr(39) + ': 1', '')}]", f"all([{A}], 'sad') -> []",
     f"all([{A}], 'glad') -> [{A.replace('size=1', 'size=0').replace('glad', 'sad').replace(chr(39) + 'a' + chr(39) + ': 1', '')}]"),
    ('most(i)', 'Calculation', '-', 'result = max(i.by.items(), key=lambda p: p[1])[0]', f"most({A}) -> 'a'", f"most({B.replace(chr(39) + 'a' + chr(39) + ':', chr(39) + 'b' + chr(39) + ':')}) -> 'b'", f"most({A}) -> 'a'"),
    ('delete(id)', 'Refusal', 'id is None', "Refusal(code='none_left')", "delete(None) -> Refusal(code='none_left')", "delete('a') -> 1", "delete(None) -> Refusal(code='none_left')"),
    ('delete(id)', 'Calculation', '-', 'result = len(id)', "delete('a') -> 1", "delete('ab') -> 2", "delete('b') -> 1")]
CONTRACT = '''
## Epochs

| Epoch | Module | Contract |
|---|---|---|
| Src | web/src/ | none |
| A | web/a/ | Src |

### Shared types

| Type | Definition |
|---|---|
| Code | `enum{invalid, none_left}` |
| Refusal | `{code: Code; detail: string}` |
| Mood | `enum{glad, sad}` |
| Id | `string` |
| Tally | `Map<string,int>` |
| Item | `{id: Id; size: int; mood: Mood; note: string?; tags: string[]; by: Tally}` |

### Typed ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| Src | Src | A | `fetch(id: Id): Item; names(): string[]` |
| Made | A | user | `size(id: Id): int; add(t: Tally, id: Id, n: int): Tally; note(i: Item): string; glad(i: Item): bool; turn(i: Item): Item; plain(i: Item): bool; last(): Item?; feel(): Mood; keep(i: Item): void; all(xs: Item[], m: Mood): Item[]; most(i: Item): string; delete(id: Id?): int` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| A | Src | Src | fetch, names |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| Src | typescript | web/src/ |
| A | typescript | web/a/ |
'''


def told(v):
    """A Python value as the runner reads and prints it."""
    if v is None:
        return {'none': 1}
    if isinstance(v, dict):
        return {'map': [[k, told(x)] for k, x in v.items()]}
    if isinstance(v, (list, tuple)):
        return {'list': [told(x) for x in v]}
    if hasattr(v, '__dict__'):
        return {'rec': sorted([k, told(x)] for k, x in v.__dict__.items() if x is not None)}
    return v


def shaped(v):
    """The same value with each record and table a plain object, as the contract has them."""
    if isinstance(v, (list, tuple)):
        return [shaped(x) for x in v]
    if isinstance(v, dict) or hasattr(v, '__dict__'):
        return types.SimpleNamespace(**{k: shaped(x) for k, x in (v if isinstance(v, dict) else v.__dict__).items()})
    return v


@unittest.skipUnless(READY, 'LEGIS, ARCHIMEDES and TYPESCRIPT must be set')
class TypeScript(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.out = pathlib.Path(self.box.name)

    def fire(self, node, spec, state='written', **more):
        (self.out / 'spec.md').write_text(spec)
        (self.out / 'job.json').write_text(json.dumps(dict(emit='typescript', node=node, out=str(self.out), spec=str(self.out / 'spec.md'), **more)))
        done = subprocess.run([sys.executable, '-B', str(ROOT / 'engine.py'), str(self.out / 'job.json')], capture_output=True, text=True)
        said = json.loads(done.stdout)
        self.assertEqual(said['state'], state, said)
        return said

    def compile(self, *files):
        """tsc --strict finds nothing."""
        done = subprocess.run(['node', os.environ['TYPESCRIPT'] + '/bin/tsc', '--noEmit', '--strict', '--target', 'es2023', '--lib', 'es2023,dom,dom.iterable',
                               '--module', 'nodenext', '--allowImportingTsExtensions', '--erasableSyntaxOnly', '--skipLibCheck', *map(str, files or sorted(
                                   p for p in self.out.rglob('*.ts')))], cwd=self.out, capture_output=True, text=True)
        self.assertEqual(done.stdout, '')

    def ask(self, path, runs, given='{}'):
        (self.out / 'run.mjs').write_text(RUNNER.replace('GIVEN', f'({given})'))
        (self.out / 'runs.json').write_text(json.dumps([[[name, *map(told, given)] for name, *given in run] for run in runs]))
        done = subprocess.run(['node', '--no-warnings', str(self.out / 'run.mjs'), str(self.out / path), str(self.out / 'runs.json')], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def python(self, book, node, runs):
        import versions
        records = {n: f for n, f in book['fields'].items() if n[0].isupper()}
        text, out = versions.module(dict(book, name=node, fields=records), node), []
        for run in runs:
            space, answers = {'__name__': 'rows'}, []
            exec(text, space)
            for name, *given in run:
                try:
                    answer = told(space[name](*given))
                    answers += [answer] * (name != 'create')
                except Exception as error:
                    answers.append({'threw': NAMES.get(type(error).__name__, type(error).__name__)})
            out.append(answers)
        return out

    def agree(self, node, spec, path, runs, crash=False, **more):
        import declarants
        book = declarants.read(spec, node, more.pop('settled', ()))
        self.assertEqual([o for o in book['open'] if o[1]], [])
        ours, theirs = self.ask(path, runs, **more), self.python(book, node, runs)
        if crash:                                                    # where a formula itself breaks, any error will do
            ours, theirs = (json.loads(re.sub(r'"threw": "\w+"', '"threw": 1', json.dumps(x))) for x in (ours, theirs))
        self.assertEqual(list({r[0][0]: (r, a, b) for r, a, b in zip(runs, ours, theirs) if a != b}.values())[:9], [])

    def examples(self, node, spec, settled=()):
        import declarants
        return [[(name, *given) for name, *given in e['run']] for e in declarants.read(spec, node, settled)['examples']]

    def app(self, name):
        return (LEGIS.parents[2] / f'tests/rows/{name}.md').read_text().replace('.py |', '.ts |')

    def test_three_small_apps_answer_like_their_python(self):
        dice = random.Random(1)
        number = lambda *near: dice.choice([dice.randint(-3, 6000), dice.randint(-3, 200), *near])
        text = lambda: dice.choice(['a', ' A ', 'a (2)', '', 'é', '🙂 x', 'Zoë'])
        File = lambda: type('File', (), {})()
        def file():
            f = File()
            f.name, f.size = text(), number(5)
            return f
        some = {
            'Duration': ('parking', lambda: [('billable_minutes', number(1439, 1440, True, 2.5, 'x'), number(1439, 1440, None))]),
            'Fee': ('parking', lambda: [('fee_cents', number(30, 31, 390, 391, 10 ** 12, True, 1.5, '3'))]),
            'Fare': ('ride-card', lambda: [('fare', dice.choice([*range(-1, 9), True, 1.5, None]))]),
            'Card': ('ride-card', lambda: [dice.choice([('top_up', number(100, 5000, True)), ('top_up', 5000), ('ride', number(1, 50, 120)), ('refund',),
                                                       ('reset',), ('rides',)]) for _ in range(12)]),
            'Name': ('drawer', lambda: [('free', dice.choice([text(), text(), 5, None]), [text() for _ in range(3)])]),
            'Pick': ('drawer', lambda: [('big', [file() for _ in range(dice.randint(0, 6))], number(5)), ('room', [file() for _ in range(3)])]),
            'Store': ('drawer', lambda: [dice.choice([('put', text(), number(0)), ('size_of', text())]) for _ in range(9)])}
        for node, (app, one) in some.items():
            with self.subTest(node):
                spec = self.app(app)
                self.assertEqual(self.fire(node, spec)['open'], [])
                runs = self.examples(node, spec) + [one() for _ in range(300)]
                self.agree(node, spec, node.lower() + '.ts', runs)
        self.compile()

    def test_what_the_rows_say_means_the_same_in_both_languages(self):
        ints, texts = [-7, -1, 0, 1, 3, 10], ['', 'a', ' Ab ', 'a,b,,c', '🙂é', 'ab🙂ab', '\ue000']
        lists, words = [[], [3], [5, -2, 5, 0], [1, 2, 3, 4]], [[], ['b'], ['b', 'a', '🙂', '\ue000', 'a']]
        tables = [{}, {'a': 1}, {'b': 2, 'a': 0, '10': 7, '9': 7}]
        Item = type('Item', (), {'__init__': lambda self, **f: self.__dict__.update(f)})
        items = [[], [Item(name='a', size=3)], [Item(name='b', size=1), Item(name='a', size=3), Item(name='c', size=1)]]
        rows = [
            ('n, m', (ints, ints), ['n // 3', 'n % 3', 'n // m', 'n % m', 'n // -3', 'n % -3', 'n * m', '-n', 'ceil(n / 3)', '-(-n // m)', 'n * m % 7', 'n * m % -7', '(n * m + 5) // 4',
                                    'abs(n)', 'min(n, m)', 'max(n, m, 2)', 'n if n > m else m', '0 < n <= m', 'n - (m - 1)', 'n - -m', 'n == m', 'n or m', 'n and m',
                                    "'x' * n", '(n, m)', 'not n', 'n < m and m > 2 or n == 0', 'n % 7 * 3', '(n + m) * 2']),
            ('s, t', (texts, texts), ['len(s)', 's + t', 's[0]', 's[-1]', 's[1:]', 's[:-1]', 's[::-1]', 's < t', 's >= t', 's in t', 't not in s', 's.strip()', "s.strip('ab ')",
                                      's.lower()', 's.upper()', 's.split()', "s.split(',')", "s.replace('a', t)", "s.replace('b', '$&')", 's.startswith(t)', 's.endswith(t)',
                                      't.join([s, s])', "s or 'none'", 'min(s, t)', 'sorted(s)', '[c for c in s if c in t]', "s == 'a'", 'list(s)', "s.startswith(('a', '🙂'))"]),
            ('xs, n', (lists, ints), ['len(xs)', 'xs[n]', 'xs[0]', 'xs[-1]', 'xs[:n]', 'xs[n:]', 'xs[::-1]', 'xs + [n]', '[n] + xs', 'sum(xs)', 'min(xs)', 'max(xs, default=0)',
                                      'sorted(xs)', 'sorted(xs, reverse=True)', 'n in xs', 'xs == [3]', 'xs == []', '[x * 2 for x in xs if x > n]', 'any(x > n for x in xs)',
                                      'all(x > n for x in xs)', 'any(xs)', 'sum(x for x in xs if x != n)', 'sorted(xs, key=lambda x: -x)', '[(x, y) for x in xs for y in xs if x < y]',
                                      'xs or [n]', 'len([x for x in xs if x == n])', 'list(xs)', '[*xs, n]', '{x: x + n for x in xs}', 'max(xs, key=abs)', 'xs < [n]', 'n if xs else 0']),
            ('ws, w', (words, ['a', '🙂', '']), ['sorted(ws)', 'sorted(ws, reverse=True)', "', '.join(ws)", 'max(ws)', 'min(ws, key=len)', 'w in ws', 'sorted(ws, key=lambda a: (len(a), a))',
                                               "''.join(sorted(ws))", '[x + w for x in ws]', 'ws + [w]', '[x.upper() for x in ws if x]']),
            ('d, k', (tables, ['a', '10', 'z']), ['len(d)', 'd[k]', 'd.get(k, 0)', 'd.get(k)', 'k in d', '{**d, k: 5}', 'sorted(d)', 'sorted(d.items())', 'list(d.values())', 'list(d.keys())',
                                               'sum(d.values())', 'sorted(d.items(), key=lambda p: (-p[1], p[0]))', '[a for a, b in d.items() if b > 1]', '{a: b for a, b in d.items() if a != k}',
                                               "d == {'a': 1}", 'max(d.values(), default=0)', 'd.get(k, 0) + 1', 'd or {k: 1}', 'min(d, default=k)']),
            ('items, n', (items, ints), ['[i.name for i in items]', 'sum(i.size for i in items)', 'sorted(items, key=lambda i: i.name)', 'sorted(items, key=lambda i: i.size, reverse=True)',
                                         '[i for i in items if i.size >= n]', 'max(items, key=lambda i: i.size)', '{i.name: i.size for i in items}', 'len(items)', 'items[0].name', 'items[n]',
                                         "Item(name='z', size=n)", "items + [Item(name='z', size=n)]", 'any(i.size == n for i in items)', 'items == []',
                                         "sorted(items, key=lambda i: (i.size, i.name))[0]", 'sorted([i.name for i in items])'])]
        import declarants
        wrong = []
        for head, given, formulas in rows:
            shows = [self.written(v[-1]) for v in given]
            table = ''.join(f'| R01.{i}-A | `f{i}({head})` | Calculation | - | `result = {c}` | `f{i}({shows[0]}, {shows[1]}) -> 1` | `f{i}({shows[0]}, {shows[1]}) -> 2` | `f{i}({shows[0]}, {shows[1]}) -> 1` | val | - | It is so. |\n'
                            for i, c in enumerate(formulas))
            spec = ('## Rules\n\nR01 • All • A. It is so.\n\n## Rows\n\n| ' + ' | '.join(declarants.FIELDS) + ' |\n' + '|---' * 11 + f'|\n{table}\n## Epochs\n\n'
                    '| Epoch | Module | Contract |\n|---|---|---|\n| A | a.ts | none |\n')
            said = self.fire('A', spec)
            self.assertEqual([(formulas[int(s['spot'][3:])], s['why']) for s in said['open']], [])
            self.compile()
            self.agree('A', spec, 'a.ts', [[(f'f{i}', *g)] for i in range(len(formulas)) for g in itertools.product(*given)], crash=True)

    def contracts(self, spec, where='web/src'):
        (self.out / 'spec.md').write_text(spec)
        done = subprocess.run([sys.executable, '-B', str(LEGIS / 'contracts_gen.py'), str(self.out / 'spec.md'), str(self.out / where)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        for made in ('CHECK.json', 'connections.json', '__init__.py'):
            (self.out / where / 'contracts' / made).unlink(missing_ok=True)

    def test_a_feature_with_typed_ports_and_an_opening(self):
        spec = (LEGIS.parents[2] / 'tests/rows/weaving-simulator.md').read_text().split('## Epochs')[0]
        spec = re.sub(r'(?m)^\| R02\.2-.*\n', '', spec) + WEAVING
        self.contracts(spec)
        self.assertEqual(self.fire('weaving', spec)['open'], [])
        self.compile()
        import declarants
        dice, settled = random.Random(2), ('card-parser',)
        deck = lambda: ('load', dice.choice(['two rows', 'three rows', 'no header', 'a wrong card']), dice.choice([0, 10, 50, 51, -1, True, 2.5]))
        runs = [[('create', dice.choice([1, 2, 77, 2147483649]))] + [dice.choice([deck(), ('weave', dice.choice([1, 2, 40, 0, True, 300])), ('unweave', dice.choice([1, 2, 500])),
                 ('mend',), ('state',), ('cloth',)]) for _ in range(9)] for _ in range(200)]
        book = declarants.read(spec, 'weaving', settled)
        runs += [[(n, *g) for n, *g in e['run']] for e in book['examples']]
        parsed = {g[0]: {k: list(v) if isinstance(v, tuple) else v for k, v in a[1]} for g, a in book['given']['parse']}
        options = lambda seed: type('LaunchOptions', (), {'__init__': lambda self: self.__dict__.update(dataDir='', seed=seed)})()
        ours = self.ask('web/src/weaving/index.ts', [[('create', options(r[0][1])), *r[1:]] for r in runs], json.dumps({'parse': parsed}))
        theirs = self.python(book, 'weaving', runs)
        for answers in (ours, theirs):                               # what no row states is not compared
            for a in [x for run in answers for x in run if isinstance(x, dict) and 'rec' in x]:
                a['rec'] = [x for x in a['rec'] if x[0] != 'detail']
        self.assertEqual([(r, a, b) for r, a, b in zip(runs, ours, theirs) if a != b][:2], [])

    def test_the_host_may_keep_a_feature_elsewhere(self):
        """The contract lies at the top of the host's folders, and the feature finds it from its own place."""
        spec = (LEGIS.parents[2] / 'tests/rows/weaving-simulator.md').read_text().split('## Epochs')[0]
        spec = re.sub(r'(?m)^\| R02\.2-.*\n', '', spec) + WEAVING
        self.contracts(spec, '.')
        for module in ('weaving/index.ts', 'weaving'):
            self.assertEqual([*self.fire('weaving', spec, module=module)['files']], ['weaving/index.ts'])
        self.assertFalse((self.out / 'web').exists())
        self.compile()

    def test_records_words_and_tables_of_the_contract(self):
        import declarants
        rows = ''
        for i, (op, kind, when, declares, *shows) in enumerate(THINGS, 1):
            wit = 'sig' if shows[0].startswith('delete(None)') else 'state' if ';' in shows[0] else 'val'
            op, when = op if op == '-' else f'`{op}`', when if when == '-' else f'`{when}`'
            rows += f"| R01.{i}-A | {op} | {kind} | {when} | `{declares}` | {' | '.join(f'`{s}`' for s in shows)} | {wit} | - | It is so. |\n"
        spec = ('## Rules\n\nR01 • All • A. It is so.\n\n## Rows\n\n| ' + ' | '.join(declarants.FIELDS) + ' |\n' + '|---' * 11 + f'|\n{rows}' + CONTRACT)
        self.contracts(spec, 'web')
        self.assertEqual(self.fire('A', spec)['open'], [])
        self.compile()
        book = declarants.read(spec, 'A', ('Src',))
        given = {g[0]: dict(a[1]) for g, a in book['given']['fetch']}
        examples = [e for e in book['examples'] if e['run']]
        said = self.ask('web/a/index.ts', [[('create',), *((n, *map(shaped, g)) for n, *g in e['run'])] for e in examples],
                        json.dumps({'fetch': {k: json.loads(json.dumps(shaped(a), default=vars)) for k, a in given.items()}}))
        for e, answers in zip(examples, said):
            name, value = e['want']
            want = {'code': dict(value)['code']} if name == 'Refusal' else dict(value) if name == 'Item' else value
            if name == 'Refusal':
                answers[-1]['rec'] = [f for f in answers[-1]['rec'] if f[0] != 'detail']
            self.assertEqual(answers[-1], told(shaped(want)), e['run'])

    def test_an_empty_identifier_is_refused_only_where_the_spec_says_so(self):
        self.contracts(FRONT, 'web')
        for spec, twice in ((FRONT, 0), (FRONT + '\nIdentifiers are nonempty strings.\n', 1)):
            self.fire('front', spec)
            text = (self.out / 'web/front/index.ts').read_text()
            self.assertEqual((" !== ''" in text or " === ''" in text, 'id: text that is not empty is needed' in text), (bool(twice),) * 2)
        self.compile()

    def test_the_order_of_what_create_is_given(self):
        spec = FRONT.replace('| Front | front', '| Clock | clock | none | `now(): int` |\n| Front | front').replace('| front | typescript', '| clock | typescript | web/clock/ |\n| front | typescript')
        self.contracts(spec, 'web')
        for more, head in (({}, 'store: Store'), ({'takes': ['clock', 'store']}, 'clock: Clock, store: Store')):
            self.fire('front', spec, **more)
            self.assertIn(f'export function create({head}): Front {{', (self.out / 'web/front/index.ts').read_text())
        self.compile()

    def test_an_opening_that_names_nothing(self):
        spec = (LEGIS.parents[2] / 'tests/rows/weaving-simulator.md').read_text().split('## Epochs')[0]
        spec = re.sub(r'(?m)^\| R02\.2-.*\n', '', spec).replace('create(seed)', 'create()').replace("dataDir='', seed=seed", "dataDir='data', seed=7")
        spec = re.sub(r'create\(\d+\)', 'create()', spec).replace('`start = seed`', '`start = 7`') + WEAVING
        self.contracts(spec)
        self.assertEqual(self.fire('weaving', spec)['open'], [])
        self.assertIn('export function create(launchOptions: LaunchOptions, cardParser: CardParser): Weaving {', next(self.out.rglob('weaving/index.ts')).read_text())
        self.compile()

    def test_open_spots_go_to_one_file_that_is_laid_once(self):
        self.contracts(FRONT, 'web')
        said = self.fire('front', FRONT)
        self.assertEqual(list(said['files']), ['web/front/index.ts'])
        self.assertEqual([(s['spot'], s['asks'], s['file']) for s in said['open']], [
            (f'front/{o}', a, 'web/front/open.ts') for o, a in (('keeps', 'keeps'), ('show', 'pick'), ('total', 'pick'), ('title', 'rule'))])
        self.compile()
        mine, index = self.out / 'web/front/open.ts', self.out / 'web/front/index.ts'
        self.assertIn('return store.get(id);', index.read_text())
        mine.write_text(mine.read_text() + '// mine\n')
        (self.out / 'rows.md').write_text(FRONT_ROWS)
        said = self.fire('front', FRONT, rows=str(self.out / 'rows.md'), picks={'show': ['store', 'first'], 'total': None})
        self.assertEqual([s['spot'] for s in said['open']], ['front/keeps', 'front/total', 'front/words/1'])
        self.assertTrue(mine.read_text().endswith('// mine\n'))
        self.assertIn('return store.first(id);', index.read_text())
        self.assertIn("if (typeof id !== 'string') return { code: 'invalid', detail: 'id: text is needed' };", index.read_text())
        mine.unlink()
        self.fire('front', FRONT, rows=str(self.out / 'rows.md'), picks={'show': ['store', 'first'], 'total': None})
        self.compile()
        self.assertIn('It is never longer than 80 characters.', mine.read_text())
        self.assertIn('none of the choices', self.fire('front', FRONT, 'failed', picks={'show': ['store', 'count']})['why'])

    def test_a_row_that_can_not_be_written_is_left_open_by_name(self):
        rows = FRONT_ROWS.replace('name.strip()', "name.strip().get('x')")
        (self.out / 'rows.md').write_text(rows)
        self.contracts(FRONT, 'web')
        spot = next(s for s in self.fire('front', FRONT, rows=str(self.out / 'rows.md'))['open'] if s['spot'] == 'front/title')
        self.assertEqual((spot['asks'], spot['why']), ('rule', 'text has no get'))
        self.compile()

    @unittest.skipUnless(os.environ.get('MAIL'), 'MAIL names no specification')
    def test_a_large_specification_without_rows_gives_code_that_compiles(self):
        import holes
        spec = pathlib.Path(os.environ['MAIL']).read_text()
        self.contracts(spec)
        names = [n for n, f in holes.settle(spec)['features'].items() if f['language'] == 'typescript']
        for n in names:
            self.fire(n, spec)
        self.assertEqual(len(names), 10)
        self.compile()

    def written(self, v):
        if isinstance(v, list):
            return '[' + ', '.join(map(self.written, v)) + ']'
        return f"Item({', '.join(f'{k}={x!r}' for k, x in v.__dict__.items())})" if hasattr(v, '__dict__') else repr(v)


if __name__ == '__main__':
    unittest.main()
