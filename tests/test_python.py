"""Python from rows: held against the suites the mechanical Testgen makes of the same rows, and against the compiler."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGIS = Path(os.environ.get('LEGIS', '/nowhere'))
TESTGEN = Path(os.environ.get('TESTGEN', LEGIS))
ROWS = LEGIS.parents[2] / 'tests/rows'
SPEC = '''# Two features

### Epoch table

| Epoch | Contract |
|---|---|
| store | none ~ keeps |
| front | store ~ shows |

### Shared types

Identifiers are nonempty strings.

| Type | Definition |
|---|---|
| Id | `string` |
| Kind | `enum{big, small}` |
| Item | `{id: Id; size: int; kind: Kind; from: string?}` |
| RefusalCode | `enum{invalid, gone}` |
| Refusal | `{code: RefusalCode; detail: string}` |
| LaunchOptions | `{dataDir: string}` |

### Typed ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| Store | store | front | `get(id: Id): Item; first(id: Id): Item; put(item: Item): int; count(): int` |
| Front | front | user | `get(id: Id): Item; show(id: Id): Item; label(item: Item, most: int): string; look(kind: Kind): Item[]` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| front | store | Store | get, first, count |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| store | python | src/shop/store/ |
| front | python | src/shop/front/ |
'''
HEAD = '| Row | Operation | Kind | When | Declares | Positive | Adverse twin | Invariant twin | Witness | Unresolved | Source |\n' + '|---' * 11 + '|\n'
ITEM = "Item(id='{}', size={}, kind='big')"
STORE = '''## Rules

R01 • Items • store. The store starts empty. `put(item)` keeps the item under its id and answers how many there are. An item smaller than 1 is refused as `invalid`. `get(id)` answers the item. An id nobody put is `gone`.

''' + HEAD + '\n'.join('| ' + ' | '.join(r) + ' |' for r in (
    ('R01.0-store', '`create(at)`', 'Opening', '-', '`create(LaunchOptions(dataDir=at))`', '-', '-', '-', '-', '-', 'The store starts empty.'),
    ('R01.1-store', '-', 'Kept thing', '-', '`items = {}`', "`create('d'); put(" + ITEM.format('a', 2) + ') -> 1`', "`create('d'); put(" + ITEM.format('a', 0) + ") -> Refusal(code='invalid')`", "`create('d'); put(" + ITEM.format('b', 2) + ') -> 1`', 'val', '-', 'The store starts empty.'),
    ('R01.2-store', '`put(item)`', 'Refusal', '`item.size < 1`', "`Refusal(code='invalid')`", "`create('d'); put(" + ITEM.format('a', 0) + ") -> Refusal(code='invalid')`", "`create('d'); put(" + ITEM.format('a', 1) + ') -> 1`', "`create('d'); put(" + ITEM.format('b', 0) + ") -> Refusal(code='invalid')`", 'sig', '-', 'An item smaller than 1 is refused as `invalid`.'),
    ('R01.3-store', '`put(item)`', 'Transition', '-', '`items = {**items, item.id: item}`', "`create('d'); put(" + ITEM.format('a', 2) + '); put(' + ITEM.format('b', 2) + ') -> 2`', "`create('d'); put(" + ITEM.format('a', 2) + '); put(' + ITEM.format('a', 2) + ') -> 1`', "`create('d'); put(" + ITEM.format('b', 2) + '); put(' + ITEM.format('a', 2) + ') -> 2`', 'state', '-', '`put(item)` keeps the item under its id'),
    ('R01.4-store', '`put(item)`', 'Calculation', '-', '`result = len(items)`', "`create('d'); put(" + ITEM.format('a', 2) + '); put(' + ITEM.format('b', 2) + ') -> 2`', "`create('d'); put(" + ITEM.format('a', 2) + '); put(' + ITEM.format('a', 2) + ') -> 1`', "`create('d'); put(" + ITEM.format('b', 2) + '); put(' + ITEM.format('a', 2) + ') -> 2`', 'state', '-', 'and answers how many there are.'),
    ('R01.5-store', '`get(id)`', 'Refusal', '`id not in items`', "`Refusal(code='gone')`", "`create('d'); get('a') -> Refusal(code='gone')`", "`create('d'); put(" + ITEM.format('a', 2) + "); get('a') -> " + ITEM.format('a', 2) + '`', "`create('d'); get('b') -> Refusal(code='gone')`", 'sig', '-', 'An id nobody put is `gone`.'),
    ('R01.6-store', '`get(id)`', 'Calculation', '-', '`result = items[id]`', "`create('d'); put(" + ITEM.format('a', 2) + "); get('a') -> " + ITEM.format('a', 2) + '`', "`create('d'); put(" + ITEM.format('a', 3) + "); get('a') -> " + ITEM.format('a', 3) + '`', "`create('d'); put(" + ITEM.format('b', 9) + '); put(' + ITEM.format('a', 2) + "); get('a') -> " + ITEM.format('a', 2) + '`', 'state', '-', '`get(id)` answers the item.'),
)) + '''

## Epochs

| Epoch | Module | Contract |
|---|---|---|
| store | shop/store/__init__.py | none ~ keeps the items ~ R01 |
'''


def run(*command, **more):
    more.setdefault('env', {**os.environ, 'PYTHONPATH': str(Path(os.environ.get('ARCHIMEDES', '.')).parent)})
    return subprocess.run([sys.executable, '-B', *map(str, command)], capture_output=True, text=True, **more)


class FromRows(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.at = Path(temp.name)
        (self.at / 'spec.md').write_text(SPEC)
        (self.at / 'rows.md').write_text(STORE)

    def emit(self, node, spec=None, **more):
        (self.at / 'job.json').write_text(json.dumps(dict(dict(emit='python', node=node, out=str(self.at / 'out'), spec=str(spec or self.at / 'spec.md'), rows=None), **more)))
        done = run(ROOT / 'engine.py', self.at / 'job.json')
        return json.loads(done.stdout)

    def suite(self, spec, node, folder, path):
        """The suite the mechanical Testgen makes of these rows, run on what was emitted."""
        run(LEGIS / 'slices.py', 'admit', spec, self.at / node / 'ast', 'test')
        made = run(TESTGEN / 'mechanical.py', 'cases', self.at / node / 'ast', 'card:' + node, '--out', self.at / node)
        self.assertEqual(made.returncode, 0, made.stderr[-900:])
        self.assertEqual(json.loads((self.at / node / 'enclosure.json').read_text())['verdict'], 'closed', made.stdout[-1500:])
        run(TESTGEN / 'mechanical.py', 'inventory', self.at / node / 'cases.json', 'card:' + node, self.at / node / 'record.json')
        wrote = run(TESTGEN / 'mechanical.py', 'write', self.at / node / 'ast', 'card:' + node, '--cases', self.at / node / 'record.json', '--out', self.at / node / 'tests')
        self.assertEqual(wrote.returncode, 0, wrote.stderr[-900:])
        done = run('-m', 'unittest', 'discover', '-s', self.at / node / 'tests', env={**os.environ, 'PYTHONPATH': os.pathsep.join(map(str, path))})
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        return int(done.stderr.rsplit('Ran ', 1)[1].split()[0])

    def test_features_with_all_their_rows_pass_their_whole_suite_with_nothing_left_to_write(self):
        ran = 0
        for app, node in (('parking', 'Duration'), ('parking', 'Fee'), ('ride-card', 'Card'), ('drawer', 'Name'), ('drawer', 'Pick')):
            told = self.emit(node, ROWS / f'{app}.md')
            self.assertEqual((told['state'], told['open']), ('written', []), node)
            ran += self.suite(ROWS / f'{app}.md', node, node, [self.at / 'out'])
        self.assertGreater(ran, 60)

    def test_a_feature_behind_a_port_passes_the_suite_of_its_rows(self):
        self.contracts()
        self.assertEqual(self.emit('weaving', ROWS / 'weaving-simulator.md')['open'], [])
        self.assertIn('self._card_parser.parse(text)', (self.at / 'out/weaver/weaving/__init__.py').read_text())
        self.emit('store', rows=str(self.at / 'rows.md'))
        whole = self.at / 'whole.md'
        types = '| R01.7-store | - | Inapplicable | - | the form of an identifier' + ' | -' * 5 + ' | Identifiers are nonempty strings. |\n'
        whole.write_text(STORE.replace('| R01.1-store', types + '| R01.1-store', 1) + '\n' + SPEC[SPEC.index('### Shared types'):SPEC.index('### Interface use')])
        self.suite(whole, 'store', 'store', [self.at / 'out', self.at / 'out/src'])

    def test_the_host_may_keep_a_feature_elsewhere(self):
        self.contracts()
        told = self.emit('store', rows=str(self.at / 'rows.md'), module='keep/store/__init__.py')
        self.assertEqual({Path(f).parent for f in told['files']}, {Path('keep/store')})
        self.assertFalse((self.at / 'out/src').exists())
        self.assertEqual([*self.emit('Fee', ROWS / 'parking.md', module='toll/fee.py')['files']], ['toll/fee.py'])

    def test_a_feature_whose_create_is_told_in_words_is_a_builders(self):
        (self.at / 'told.md').write_text(SPEC + '\n\nR09 • Construction • store. The store exports create(url: string) alone.\n')
        told = self.emit('store', self.at / 'told.md')
        self.assertEqual((told['state'], (self.at / 'out').exists()), ('failed', False))
        self.assertIn('create(url: string)', told['why'])

    def test_a_sentence_of_no_operation_wraps_them_all(self):
        self.contracts()
        (self.at / 'rows.md').write_text(STORE.replace('is `gone`.\n', 'is `gone`. Every answer is written down.\n'))
        told = self.emit('store', rows=str(self.at / 'rows.md'))
        self.assertEqual(told['open'][-1]['words'], 'Every answer is written down.')
        shell = self.at / 'out/src/shop/store/_open.py'
        shell.write_text(shell.read_text().replace('        return port', '        port.put = lambda item: 7\n        return port'))
        self.assertEqual(self.ask('print(store(o).put(5))'), ['7'])

    def contracts(self):
        done = run(LEGIS / 'contracts_gen.py', self.at / 'spec.md', self.at / 'out')
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def ask(self, code):
        done = run('-c', 'from contracts import *\nfrom shop.store import create as store\n'
                   'o = LaunchOptions("d")\nitem = lambda i, n, k=Kind.big: Item(i, n, k, None)\n' + code,
                   env={**os.environ, 'PYTHONPATH': f"{self.at / 'out'}{os.pathsep}{self.at / 'out/src'}"})
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.split('\n')[:-1]

    def test_rows_and_open_spots_live_side_by_side_behind_the_typed_port(self):
        self.contracts()
        told = self.emit('store', rows=str(self.at / 'rows.md'))
        own = 'src/shop/store/_open.py'
        self.assertEqual(told['open'], [dict(spot='store/keeps', asks='keeps', gives=None, file=own), dict(spot='store/first', asks='rule', gives='Item', file=own),
                                        dict(spot='store/count', asks='rule', gives='int', file=own)])
        shell = self.at / 'out' / own
        shell.write_text(shell.read_text().replace("raise NotImplementedError('store/count')", 'return len(self.kept.items)').replace(
            "raise NotImplementedError('store/first')", "return next(iter(self.kept.items.values()))"))
        told = self.emit('front')
        self.assertEqual([(s['spot'], s['asks']) for s in told['open']], [('front/keeps', 'keeps'), ('front/show', 'pick'), ('front/label', 'rule'), ('front/look', 'rule')])
        self.assertEqual(self.ask('s = store(o)\nprint(s.put(item("a", 2)), s.put(item("b", 1)), s.count(), s.get("b").size, s.first("x").id)\n'
                                  'print(s.put(item("a", 0)).code.name, s.get("z"), s.get(""), s.put(5), sep="\\n")\n'
                                  'from shop.front import create as front\nf = front(o, s)\nprint(f.get("a").size, f.look("huge").detail, f.label(item("a", 1), "5").detail)'),
                         ['1 2 2 1 a', 'invalid', "Refusal(code=<RefusalCode.gone: 'gone'>, detail='An id nobody put is `gone`.')",
                          "Refusal(code=<RefusalCode.invalid: 'invalid'>, detail='id: a Id is never empty')",
                          "Refusal(code=<RefusalCode.invalid: 'invalid'>, detail='item: Item is needed')", '2 kind: not a Kind most: int is needed'])

    def test_the_file_the_model_writes_is_laid_once_and_a_pick_closes_its_spot(self):
        first = self.emit('front')
        mine = self.at / 'out/src/shop/front/_open.py'
        self.assertNotIn('src/shop/front/_open.py', first['files'])
        mine.write_text(mine.read_text() + '# written\n')
        told = self.emit('front', picks=dict(show=['store', 'get']))
        self.assertNotIn('src/shop/front/_open.py', told['files'])
        self.assertTrue(mine.read_text().endswith('# written\n'))
        self.assertNotIn('front/show', [s['spot'] for s in told['open']])
        self.assertIn("given(self._store.get(id), 'Item', 'show')", (self.at / 'out/src/shop/front/__init__.py').read_text())
        self.assertEqual({s['spot']: s['asks'] for s in self.emit('front', picks=dict(show=None))['open']}['front/show'], 'rule')
        self.assertEqual(self.emit('front', picks=dict(show=['store', 'count']))['state'], 'failed')

    def test_what_the_rows_leave_out_of_a_record_is_a_spot_with_its_reason(self):
        text = STORE.replace('`result = items[id]`', "`result = Item(id=id, size=items[id].size)`")
        (self.at / 'rows.md').write_text(text)
        spot = next(s for s in self.emit('store', rows=str(self.at / 'rows.md'))['open'] if s['spot'] == 'store/get')
        self.assertEqual((spot['asks'], spot['why']), ('rule', 'the rows leave out kind of Item'))

    @unittest.skipUnless(shutil.which('pyright'), 'pyright is not installed')
    def test_the_compiler_has_nothing_to_say(self):
        self.contracts()
        self.emit('store', rows=str(self.at / 'rows.md'))
        self.emit('front')
        (self.at / 'out/pyrightconfig.json').write_text('{"extraPaths": [".", "src"]}')
        done = subprocess.run(['pyright', '-p', '.'], cwd=self.at / 'out', capture_output=True, text=True)
        self.assertIn('0 errors', done.stdout)


if __name__ == '__main__':
    unittest.main()
