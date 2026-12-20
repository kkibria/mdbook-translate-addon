from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mdbook_translate_addon.publication import (
    ASSETS, TranslationOptions, apply_translation, validate_translation_audit,
)
from mdbook_translate_addon.installer import InstallError


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.build = Path(self.temp.name).resolve()
        (self.build / 'topics').mkdir()
        html = '<html><head><title>Example</title></head><body><main><h1>A book</h1><p>Text remains.</p></main></body></html>'
        (self.build / 'index.html').write_text(html)
        (self.build / 'topics/chapter.html').write_text(html)

    def test_deploy_output_paths_settings_and_repeat(self):
        opts = TranslationOptions.from_mapping({'enabled': True, 'language': 'es', 'label': 'Español & more', 'desktop-space': 80})
        for url in ('https://writer.github.io/book/', 'https://stories.example/'):
            self.assertEqual(apply_translation(self.build, url, opts), ASSETS)
            intro = (self.build / 'index.html').read_text()
            self.assertEqual(intro.count('data-mdbook-translate hidden'), 1)
            self.assertEqual(intro.count('<!-- mdbook-translate:head -->'), 1)
            self.assertIn('_x_tr_tl=es', intro)
            self.assertIn('Español &amp; more', intro)
            self.assertIn('Text remains.', intro)
            chapter = (self.build / 'topics/chapter.html').read_text()
            self.assertIn('../theme/mdbook-translate/translation.css', chapter)
            self.assertNotIn('data-mdbook-translate hidden', chapter)
            self.assertIn('80px', (self.build / ASSETS[1]).read_text())
            validate_translation_audit(['index.html', *ASSETS], ASSETS)
        self.assertIn('stories-example.translate.goog', intro)
        self.assertNotIn('writer-github-io.translate.goog', intro)

    def test_disabled_is_unchanged(self):
        before = (self.build / 'index.html').read_bytes()
        self.assertEqual(apply_translation(self.build, 'unused', TranslationOptions()), ())
        self.assertEqual((self.build / 'index.html').read_bytes(), before)
        self.assertFalse((self.build / 'theme').exists())

    def test_bad_options_and_audit(self):
        for values in [{'enabled': 'yes'}, {'language': []}, {'mobile-space': True}, {'breakpoint': 0}, {'label': ''}, {'unknown': 1}, []]:
            with self.subTest(values=values), self.assertRaises(InstallError):
                TranslationOptions.from_mapping(values)
        with self.assertRaises(InstallError):
            validate_translation_audit(['index.html'], ASSETS)

    def test_old_link_or_invalid_html_refuses_before_writes(self):
        for text in ['<html><head></head><main><p>Missing heading</p></main></html>',
                     '<html><head></head><main><h1>A</h1><p id="bangla-translation-link">Old</p></main></html>']:
            (self.build / 'index.html').write_text(text)
            with self.assertRaises(InstallError):
                apply_translation(self.build, 'https://stories.example/', TranslationOptions(enabled=True))
            self.assertEqual((self.build / 'index.html').read_text(), text)
            self.assertFalse((self.build / 'theme').exists())

    def test_unrelated_asset_is_preserved(self):
        p = self.build / ASSETS[0]
        p.parent.mkdir(parents=True)
        p.write_text('// unrelated')
        with self.assertRaises(InstallError):
            apply_translation(self.build, 'https://stories.example/', TranslationOptions(enabled=True))
        self.assertEqual(p.read_text(), '// unrelated')

    @unittest.skipUnless(shutil.which('mdbook'), 'mdbook is not installed')
    def test_real_build_does_not_change_manuscript_or_settings(self):
        example = Path(__file__).resolve().parents[1] / 'examples/book'
        source = self.build / 'source'
        shutil.copytree(example, source)
        before = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
        subprocess.run(['mdbook', 'build', str(source)], check=True, capture_output=True)
        apply_translation(source / 'book', 'https://stories.example/book/', TranslationOptions(enabled=True))
        for relative, original in before.items():
            self.assertEqual((source / relative).read_bytes(), original)
        intro = (source / 'book/index.html').read_text()
        self.assertIn('data-mdbook-translate hidden', intro)
        self.assertIn('source', str(source))


if __name__ == '__main__':
    unittest.main()
