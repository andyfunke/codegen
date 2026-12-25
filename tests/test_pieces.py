import json, os, pathlib, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = ROOT / 'lang'
sys.path.insert(0, str(HERE))
import pieces


class Pieces(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('LEGIS'), 'LEGIS is not set')
    def test_every_python_file_here_comes_back_the_same(self):
        files = sorted(ROOT.rglob('*.py')) + sorted(pathlib.Path(os.environ['LEGIS']).glob('*.py'))
        self.assertGreater(len(files), 20)
        self.assertEqual([f.name for f in files if not pieces.same(f)[1]], [])

    def test_odd_python_values_come_back(self):
        code = "x = [1, 2.5, 3j, b'a\\x00', None, True, ..., 'é', -0.0]\ndef f(a, /, b=1, *, c, d=2, **e):\n    global x\n    return {**e, 'k': (yield)}\n"
        rows = json.loads(json.dumps(pieces.py_apart(code)))
        self.assertEqual(pieces.py_apart(pieces.py_together(rows)), pieces.py_apart(code))

    @unittest.skipUnless(os.environ.get('TYPESCRIPT'), 'TYPESCRIPT is not set')
    def test_typescript_comes_back_the_same(self):
        code = 'export const f = <T,>(a: T[], n = `x${a.length}y`) => {\n  // note\n  return a\n    .map((x) => x!)\n};\nlet r = /a[/]b/g, s = 1 / 2 / 3;\nreturn_: for (;;) break return_;\n'
        rows = pieces.ts_apart(code)
        self.assertEqual([r[:4] for r in pieces.ts_apart(pieces.ts_together(rows))], [r[:4] for r in rows])
        self.assertGreater(len(rows), 60)

    def test_an_opening_is_read(self):
        self.assertEqual(pieces.opening('input type="date" min={f({a: "}"})} .value={from}'),
                         ('input', [('type', 'date', None), ('min', None, 'f({a: "}"})'), ('.value', None, 'from')]))
        for bad in ('', 'input min={a', 'input ='):
            with self.assertRaises(ValueError):
                pieces.opening(bad)

    def test_what_html_does_not_have_is_named(self):
        say = lambda text, *above: pieces.element_faults(*pieces.opening(text), above)
        self.assertEqual(say('button type="submit" data-x="1" aria-label="Go" disabled={busy}', 'p'), [])
        self.assertEqual(say('buton'), ['HTML has no element <buton>'])
        self.assertEqual(say('input colour="red"'), ['<input> has no attribute colour'])
        self.assertTrue(say('button type="sumbit"')[0].startswith('type="sumbit" is none of'))
        self.assertEqual(say('li', 'div'), ['<li> can not stand in <div>'])
        self.assertEqual(say('div', 'p'), ['<div> can not stand in <p>'])
        self.assertEqual(say('span', 'input'), ['<input> can not hold anything'])
        self.assertEqual(say('input', 'span', 'button'), ['<input> can not stand in <button>'])
        self.assertEqual(say('form', 'div', 'form'), ['<form> can not stand in <form>'])
        self.assertEqual(say('input .value="x"'), ['.value needs an expression'])

    def test_events_and_styles(self):
        self.assertEqual(pieces.event_faults('submit'), [])
        self.assertEqual(pieces.event_faults('sumbit'), ['HTML has no event sumbit'])
        self.assertEqual(pieces.style_faults('--ink: #123; color: var(--ink); background: url(a;b)'), [])
        self.assertEqual(pieces.style_faults('colour: red; margin'), ['CSS has no property colour', 'can not read: margin'])

    def test_the_tables_name_no_app_and_no_component(self):
        self.assertEqual(sorted(pieces.HTML), ['elements', 'events', 'global', 'properties'])
        self.assertEqual((len(pieces.HTML['elements']), len(pieces.HTML['events']), len(pieces.HTML['properties'])), (113, 118, 842))

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / 'a.py'
            f.write_text('def f(x):\n    return x + 1\n')
            run = lambda *a: subprocess.run([sys.executable, '-B', str(HERE / 'pieces.py'), *a], capture_output=True, text=True)
            self.assertEqual(run('check', str(f)).stdout, f'{f}: 10 pieces, same\n')
            (pathlib.Path(t) / 'r.json').write_text(run('apart', str(f)).stdout)
            self.assertEqual(run('together', t + '/r.json').stdout, f.read_text())


if __name__ == '__main__':
    unittest.main()
