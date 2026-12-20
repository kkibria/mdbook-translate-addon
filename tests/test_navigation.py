from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mdbook_translate_addon.navigation import ChapterList, static_sidebar
from mdbook_translate_addon.publication import TranslationOptions, apply_translation
from mdbook_translate_addon.installer import InstallError


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs))


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.toc = '''<html><head></head><body><ol class="chapter">
<li class="chapter-item"><a href="index.html" target="_parent">Home</a>
<ol><li class="chapter-item"><a href="topics/chapter.html" target="_parent">A &amp; B</a></li></ol></li>
<li><a href="https://external.example/">External</a></li></ol></body></html>'''
        (self.root / 'toc.html').write_text(self.toc)
        self.html = '''<html><head><script src="toc-1234abcd.js"></script><script src="book-1234abcd.js"></script></head>
<body><nav id="mdbook-sidebar"><mdbook-sidebar-scrollbox class="sidebar-scrollbox"></mdbook-sidebar-scrollbox>
<noscript><iframe class="sidebar-iframe-outer" src="toc.html"></iframe></noscript></nav>
<main><h1>Home</h1></main></body></html>'''

    def test_nested_list_is_extracted_whole(self):
        fragment = ChapterList(self.toc).fragment
        self.assertEqual(fragment.count('<ol'), 2)
        self.assertTrue(fragment.endswith('</ol>'))
        self.assertNotIn('</body>', fragment)

    def test_real_links_remove_iframe_and_dynamic_loader_without_language_lock(self):
        for url in ['https://writer.github.io/book/', 'https://stories.example/']:
            with self.subTest(url=url):
                result = static_sidebar(self.html, self.root, self.root/'index.html', url)
                self.assertIn('data-mdbook-translate-toc', result)
                self.assertNotIn('mdbook-sidebar-scrollbox', result)
                self.assertNotIn('<iframe', result)
                self.assertNotIn('src="toc-1234abcd.js"', result)
                self.assertIn('src="book-1234abcd.js"', result)
                links = Links(result).links
                self.assertEqual(links[0]['href'], url)
                self.assertEqual(links[1]['href'], url+'topics/chapter.html')
                self.assertEqual(links[2]['href'], 'https://external.example/')
                self.assertIn('active', links[0]['class'])
                self.assertNotIn('target', links[0])
                self.assertNotIn('_x_tr_tl', result)
                self.assertNotIn('translate.goog', result)
                repeated = static_sidebar(result, self.root, self.root/'index.html', url)
                self.assertEqual(repeated, result)

    def test_nested_current_page_and_no_script_accessibility(self):
        result = static_sidebar(self.html, self.root, self.root/'topics/chapter.html', 'https://writer.github.io/book/')
        links = Links(result).links
        self.assertNotIn('active', links[0].get('class',''))
        self.assertIn('active', links[1]['class'])
        self.assertEqual(result.count('class="chapter-item expanded"'), 2)
        self.assertIn('A &amp; B', result)

    def test_missing_or_invalid_toc_fails_without_touching_input(self):
        for text in ['<html>No chapter list</html>', '<ol class="chapter"><li>Unclosed</li>']:
            (self.root/'toc.html').write_text(text)
            with self.assertRaises(InstallError):
                static_sidebar(self.html, self.root, self.root/'index.html', 'https://stories.example/')
        self.assertEqual(static_sidebar('<html>No sidebar</html>',self.root,self.root/'index.html','https://stories.example/'), '<html>No sidebar</html>')

    @unittest.skipUnless(shutil.which('mdbook'), 'mdbook not installed')
    def test_current_mdbook_build_exposes_every_chapter_in_html(self):
        source = self.root/'booksrc'
        (source/'topics').mkdir(parents=True)
        (self.root/'book.toml').write_text('[book]\ntitle="Fixture"\nsrc="booksrc"\n')
        (source/'SUMMARY.md').write_text('# Summary\n[Home](index.md)\n- [Chapter](topics/chapter.md)\n')
        (source/'index.md').write_text('# Home\n\nIntroduction.\n')
        (source/'topics/chapter.md').write_text('# Chapter\n\n## A section\n\nText.\n')
        subprocess.run(['mdbook','build',str(self.root)],check=True,capture_output=True)
        build=self.root/'book'
        for language in ['bn','es']:
            apply_translation(build,'https://writer.github.io/book/',TranslationOptions(enabled=True,language=language))
            for page in [build/'index.html',build/'topics/chapter.html']:
                html=page.read_text()
                self.assertIn('href="https://writer.github.io/book/topics/chapter.html"', html)
                self.assertNotIn('mdbook-sidebar-scrollbox', html)
                self.assertNotIn('sidebar-iframe-outer', html)
                self.assertNotRegex(html,r'<script[^>]+src="(?:../)*toc-[0-9a-f]+.js"')
                self.assertEqual(html.count('data-mdbook-translate-toc'),1)
