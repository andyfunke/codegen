"""Screens from rows: two of them in a real browser, and rows that HTML, CSS or the table itself refuse.

needs LEGIS, ARCHIMEDES, TYPESCRIPT (the installed `typescript` package) and, for the browser, PLAYWRIGHT (the installed package)"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = ROOT / 'tests/screens'
READY = all(os.environ.get(n) for n in ('LEGIS', 'ARCHIMEDES', 'TYPESCRIPT'))


@unittest.skipUnless(READY, 'LEGIS, ARCHIMEDES and TYPESCRIPT must be set')
class Html(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.out = pathlib.Path(self.box.name)

    def fire(self, name, text=None, emit='typescript', **more):
        text = text or (HERE / f'{name}.md').read_text()
        (self.out / 'spec.md').write_text(text)
        (self.out / 'job.json').write_text(json.dumps(dict(emit=emit, node=name, out=str(self.out), spec=str(self.out / 'spec.md'), **more)))
        return json.loads(subprocess.run([sys.executable, '-B', str(ROOT / 'engine.py'), str(self.out / 'job.json')], capture_output=True, text=True).stdout)

    def contracts(self, *names):
        for name in names:
            done = subprocess.run([sys.executable, '-B', os.environ['LEGIS'] + '/contracts_gen.py', str(HERE / f'{name}.md'), str(self.out / 'web')], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)

    def tsc(self, *more):
        done = subprocess.run(['node', os.environ['TYPESCRIPT'] + '/bin/tsc', '--strict', '--noUncheckedIndexedAccess', '--target', 'es2023', '--lib', 'es2023,dom,dom.iterable',
                               '--module', 'nodenext', '--erasableSyntaxOnly', '--skipLibCheck', *more], cwd=self.out, capture_output=True, text=True)
        return done.stdout

    @unittest.skipUnless(os.environ.get('PLAYWRIGHT'), 'PLAYWRIGHT names no installed package')
    def test_two_screens_in_a_browser(self):
        (self.out / 'package.json').write_text('{"type": "module"}')
        for name in ('borrow', 'board'):
            self.contracts(name)
            said = self.fire(name)
            self.assertEqual([s['spot'] for s in said['open']], {'borrow': [], 'board': ['board/keeps', 'board/title']}[name])
            self.assertEqual(sorted(said['files']), [f'web/{name}/index.ts', f'web/{name}/screen.ts'])
            self.assertEqual(self.tsc('--rewriteRelativeImportExtensions', '--rootDir', 'web', '--outDir', 'js', f'web/{name}/index.ts'), '')
        done = subprocess.run(['node', str(HERE / 'browser.mjs'), str(self.out / 'js')], capture_output=True, text=True)
        self.assertEqual((done.stderr, [x for x in done.stdout.splitlines() if not x.startswith('ok ')]), ('', []))
        self.assertEqual(len(done.stdout.splitlines()), 14)

    def test_the_screen_alone_and_without_screens(self):
        self.contracts('board')
        self.assertEqual(list(self.fire('board', emit='html')['files']), ['web/board/screen.ts'])
        (self.out / 'web/board/open.ts').unlink()                    # laid once, with fewer spots
        said = self.fire('board', without=['html'])
        self.assertEqual((list(said['files']), [s['spot'] for s in said['open']]), (['web/board/index.ts'], ['board/keeps', 'board/show', 'board/flash', 'board/title']))
        self.assertEqual(self.tsc('--noEmit', '--allowImportingTsExtensions', 'web/board/index.ts'), '')

    def test_a_row_that_does_not_fit_stops_the_feature_by_name(self):
        text = (HERE / 'board.md').read_text()
        for old, new, why in (
                ('| ul |', '| list |', 'B27-board: HTML has no element <list>'),
                ('li data-testid', 'li rows="3" data-testid', 'B28-board: <li> has no attribute rows'),
                ('| item | keydown |', '| item | keypressed |', 'B37-board: HTML has no event keypressed'),
                ('margin: 0;', 'margins: 0;', 'B40-board: CSS has no property margins'),
                ('| pane | items |', '| find | items |', 'B27-board: <input> can not hold anything'),
                ('| find | input | seek |', '| find | input | seeks |', 'B24-board: seeks does nothing: no step is in it'),
                ('| Set | seek | filter |', '| Set | seek | filters |', 'B25-board: no state filters'),
                ('| pane | find |', '| panes | find |', 'B23-board: nothing is called panes'),
                ('| view | rows |', '| view | item |', 'B28-board: item is already used by B03-board'),
                ('| view | rows |', '| view | class |', 'B03-board: class can not be a name here'),
                ('| view | - | load | latest |', '| view | - | load | sometimes |', 'B12-board: When is not latest, once or if …'),
                ('| for x of rows by x.id |', '| x of rows |', 'B28-board: When is neither `if …` nor `for … of … by …`'),
                ('| Answer | - | count | shown |', '| Text | badge | - | shown |', 'board/show: no Answer row for count'),
                ('| Screen | - | flash |', '| Screen | - | blink |', 'B50-board: the port of board has no blink'),
                ('| B20-board | Element |', '| B20-board | Widget |', 'B20-board: no kind Widget'),
                ('| pane | section', '| pane | section class="x"', 'B20-board: an element has the class of its own name; style it by that name')):
            with self.subTest(why):
                self.assertEqual(text.count(old), 1, old)
                said = self.fire('board', text.replace(old, new))
                self.assertEqual((said['state'], said.get('why')), ('failed', 'ValueError: ' + why))
        self.assertFalse((self.out / 'web').exists())

    def test_the_compiler_sees_every_formula(self):
        """A wrong word in any cell with a formula is an error in screen.ts."""
        self.contracts('board')
        text = (HERE / 'board.md').read_text()
        wrong = [('x.text |', 'x.texts |'), ('find.value |', 'find.values |'), ('{heading}', '{headings}'), ('notes.move(x.id, 1)', "notes.move(x.id, '1')"), ("keys === ''", 'keys === 3'),
                 ('event.key.startsWith', 'event.keys.startsWith'), ('| number = 0', '| number = none'), ('| shown | - | - |\n| B50', '| "x" | - | - |\n| B50')]
        for i, (old, new) in enumerate(wrong):
            self.assertIn(old, text)
            self.assertEqual(self.fire('board', text.replace(old, new, 1))['state'], 'written')
            (self.out / 'web/board/screen.ts').rename(self.out / f'web/board/wrong{i}.ts')
        said = self.tsc('--noEmit', '--allowImportingTsExtensions', *(str(p.relative_to(self.out)) for p in (self.out / 'web/board').glob('wrong*.ts')))
        self.assertEqual({int(n) for n in re.findall(r'wrong(\d+)\.ts\(', said)}, {*range(len(wrong))})


if __name__ == '__main__':
    unittest.main()
