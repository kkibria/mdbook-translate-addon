from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from install import ASSET_DIR, BEGIN, END, InstallError, install, parser, translation_url, update_config


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.book = Path(self.temp.name).resolve()
        (self.book / 'pages').mkdir()
        self.config = '''# Owner's configuration\n[book]\ntitle = "Example"\nsrc = "pages"\n\n[preprocessor.example]\ncommand = "keep-this"\n\n[output.html]\nadditional-js = [\n  "custom.js", # Existing behavior\n]\nadditional-css = ["custom.css"]\n\n[output.html.search]\nenable = false\n'''
        (self.book / 'book.toml').write_text(self.config)
        (self.book / 'pages/index.md').write_text('# Example\n\nOriginal introduction.\n')
        (self.book / 'pages/SUMMARY.md').write_text('# Summary\n\n[Intro](index.md)\n')
        (self.book / 'custom.js').write_text('// custom\n')
        (self.book / 'custom.css').write_text('/* custom */\n')

    def args(self, *extra):
        return parser().parse_args(['--book', str(self.book), '--url', 'https://writer.github.io/my-book/', *extra])

    def apply(self, *extra):
        with redirect_stdout(io.StringIO()):
            return install(self.args(*extra))

    def test_install_preserves_settings_and_is_idempotent(self):
        self.apply()
        parsed = tomllib.loads((self.book / 'book.toml').read_text())
        self.assertEqual(parsed['preprocessor']['example']['command'], 'keep-this')
        self.assertFalse(parsed['output']['html']['search']['enable'])
        self.assertEqual(parsed['output']['html']['additional-js'], ['custom.js', f'{ASSET_DIR}/translation.js'])
        self.assertEqual(parsed['output']['html']['additional-css'], ['custom.css', f'{ASSET_DIR}/translation.css'])
        index = (self.book / 'pages/index.md').read_text()
        self.assertIn('Original introduction.', index)
        self.assertIn('hidden style="display: none;"', index)
        self.assertEqual(index.count(BEGIN), 1)
        self.assertEqual(self.apply(), [])
        self.assertEqual(len(list((self.book / '.mdbook-translate-backups').iterdir())), 1)

    def test_dry_run_writes_nothing(self):
        original = {p.relative_to(self.book): p.read_bytes() for p in self.book.rglob('*') if p.is_file()}
        self.assertTrue(self.apply('--dry-run'))
        after = {p.relative_to(self.book): p.read_bytes() for p in self.book.rglob('*') if p.is_file()}
        self.assertEqual(after, original)

    def test_language_label_offsets_and_update(self):
        self.apply()
        self.apply('--language', 'es', '--label', 'Español & "more" <languages>', '--desktop-space', '80', '--mobile-space', '112')
        index = (self.book / 'pages/index.md').read_text()
        self.assertIn('_x_tr_tl=es', index)
        self.assertIn('Español &amp; &quot;more&quot; &lt;languages&gt;', index)
        self.assertEqual(index.count(BEGIN), 1)
        css = (self.book / ASSET_DIR / 'translation.css').read_text()
        self.assertIn('80px', css)
        self.assertIn('112px', css)
        self.assertNotIn('@DESKTOP@', css)

    def test_existing_or_modified_assets_are_not_overwritten(self):
        self.apply()
        path = self.book / ASSET_DIR / 'translation.js'
        path.write_text('// a local customization')
        before = (self.book / 'pages/index.md').read_bytes()
        with self.assertRaises(InstallError):
            self.apply('--language', 'es')
        self.assertEqual(path.read_text(), '// a local customization')
        self.assertEqual((self.book / 'pages/index.md').read_bytes(), before)

    def test_modified_link_is_not_overwritten(self):
        self.apply()
        p = self.book / 'pages/index.md'
        p.write_text(p.read_text().replace('Read in other languages', 'A local edit'))
        with self.assertRaises(InstallError):
            self.apply('--language', 'es')

    def test_old_book_link_does_not_get_a_duplicate(self):
        p = self.book / 'pages/index.md'
        p.write_text('# Example\n\n<p id="bangla-translation-link">Old link</p>\n')
        with self.assertRaises(InstallError):
            self.apply()
        self.assertEqual((self.book / 'book.toml').read_text(), self.config)

    def test_url_and_path_validation(self):
        url = translation_url('https://a-b.example.org/nested/book/', 'en', 'bn', 'en')
        self.assertTrue(url.startswith('https://a--b-example-org.translate.goog/nested/book/?'))
        for value in ['javascript:alert(1)', 'https://user:secret@example.org/', 'https://example.org:8443/', 'https://example.org/?q=1', 'https://localhost/']:
            with self.subTest(value=value), self.assertRaises(InstallError):
                translation_url(value, 'en', 'bn', 'en')
        for args in [('--index', '../../outside.md'), ('--desktop-space', '-1'), ('--language', 'bad<script>')]:
            with self.subTest(args=args), self.assertRaises(InstallError):
                self.apply(*args)

    def test_symlink_target_is_refused(self):
        (self.book / 'theme').symlink_to(self.book / 'pages', target_is_directory=True)
        with self.assertRaises(InstallError):
            self.apply()
        self.assertEqual((self.book / 'book.toml').read_text(), self.config)

    def test_config_variants(self):
        for value in [
            '[book]\ntitle="A"\n',
            '[book]\ntitle="A"\n[output.html.search]\nenable=false\n',
            '[book]\ndescription="""A description\n[output.html]\nnot a table\n"""\n',
        ]:
            with self.subTest(value=value):
                result = update_config(value)
                self.assertEqual(tomllib.loads(result)['book'], tomllib.loads(value)['book'])
                self.assertEqual(update_config(result), result)
        with self.assertRaises(InstallError):
            update_config('[output]\nhtml={additional-js=["custom.js"]}\n')

    @unittest.skipUnless(shutil.which('mdbook'), 'mdbook is not installed')
    def test_real_mdbook_build(self):
        # Keep fixture preprocessor metadata in preservation tests; remove the
        # intentionally nonexistent command for the real build.
        (self.book / 'book.toml').write_text(self.config.replace('[preprocessor.example]\ncommand = "keep-this"\n\n', ''))
        self.apply()
        result = subprocess.run(['mdbook', 'build', str(self.book)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        html = (self.book / 'book/index.html').read_text()
        self.assertIn('data-mdbook-translate', html)
        self.assertIn('theme/mdbook-translate/translation-', html)
        assets = list((self.book / 'book/theme/mdbook-translate').iterdir())
        self.assertTrue(any(p.suffix == '.js' for p in assets))
        self.assertTrue(any(p.suffix == '.css' for p in assets))


if __name__ == '__main__':
    unittest.main()
