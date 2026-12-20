"""Expose mdBook's TOC as real page links for Google's HTML link rewriter."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import quote, unquote, urljoin, urlsplit

from .installer import InstallError

BEGIN = '<!-- mdbook-translate:toc -->'
END = '<!-- /mdbook-translate:toc -->'


class ChapterList(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.text = text
        self.lines = text.splitlines(keepends=True)
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line))
        self.depth = 0
        self.start = None
        self.fragment = None
        self.feed(text)

    def position(self):
        line, column = self.getpos()
        return self.starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag != 'ol':
            return
        if self.depth:
            self.depth += 1
        elif self.fragment is None and 'chapter' in dict(attrs).get('class', '').split():
            self.start = self.position()
            self.depth = 1

    def handle_endtag(self, tag):
        if tag == 'ol' and self.depth:
            self.depth -= 1
            if not self.depth:
                stop = self.text.index('>', self.position()) + 1
                self.fragment = self.text[self.start:stop]


class ChapterLinks(HTMLParser):
    """Rewrite start tags only; preserve names, nesting, and existing markup."""
    def __init__(self, text, base, current):
        super().__init__()
        self.text, self.base, self.current = text, base, current
        self.starts = [0]
        for line in text.splitlines(keepends=True):
            self.starts.append(self.starts[-1] + len(line))
        self.edits = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if tag not in {'a', 'li'}:
            return
        values = dict(attrs)
        classes = values.get('class', '').split()
        if tag == 'li':
            if 'chapter-item' not in classes:
                return
            # All chapters must remain reachable if Google drops the scripts.
            if 'expanded' not in classes:
                classes.append('expanded')
            values['class'] = ' '.join(classes)
        else:
            values.pop('target', None)  # No iframe remains to escape from.
            href = values.get('href')
            if href:
                resolved = urljoin(self.base, href)
                parts = urlsplit(resolved)
                if parts.scheme in {'http', 'https'}:
                    if resolved.split('#')[0] == self.base + 'index.html':
                        resolved = self.base + ('#' + parts.fragment if parts.fragment else '')
                    values['href'] = resolved
                    classes = [name for name in classes if name != 'active']
                    here = urlsplit(self.current)
                    destination = urlsplit(resolved)
                    if (destination.scheme, destination.netloc, unquote(destination.path)) == (here.scheme, here.netloc, unquote(here.path)):
                        classes.append('active')
                    if classes:
                        values['class'] = ' '.join(classes)
                    else:
                        values.pop('class', None)
        attributes = ''.join(' ' + key + ('' if value is None else '="' + escape(value, quote=True) + '"')
                             for key, value in values.items())
        line, column = self.getpos()
        start = self.starts[line - 1] + column
        self.edits.append((start, start + len(self.get_starttag_text()), '<' + tag + attributes + '>'))

    def result(self):
        text = self.text
        for start, stop, replacement in reversed(self.edits):
            text = text[:start] + replacement + text[stop:]
        return text


def static_sidebar(html: str, build: Path, page: Path, public_url: str) -> str:
    """Replace the mdBook custom-element sidebar with pre-rendered contents.

    The generated TOC loader is removed so it cannot recreate links after
    Google has rewritten the HTML. Other mdBook scripts stay in place.
    """
    pattern = re.escape(BEGIN) + r'.*?' + re.escape(END)
    existing = list(re.finditer(pattern, html, re.S))
    placeholder = re.search(r'<mdbook-sidebar-scrollbox\b[^>]*>.*?</mdbook-sidebar-scrollbox\s*>', html, re.S | re.I)
    if not existing and placeholder is None:
        return html  # Older mdBook/custom themes may already have inline TOCs.
    if len(existing) > 1 or html.count(BEGIN) != html.count(END):
        raise InstallError('Malformed static sidebar markup in generated HTML.')
    toc = build / 'toc.html'
    if not toc.is_file() or toc.is_symlink():
        raise InstallError('Static sidebar requires an unsymlinked toc.html from mdBook.')
    fragment = ChapterList(toc.read_text(encoding='utf-8')).fragment
    if fragment is None:
        raise InstallError('Cannot find the chapter list in toc.html.')
    base = public_url.rstrip('/') + '/'
    relative = page.relative_to(build).as_posix()
    current = base if relative == 'index.html' else urljoin(base, quote(relative, safe='/'))
    contents = ChapterLinks(fragment, base, current).result()
    block = BEGIN + '\n<div class="sidebar-scrollbox" data-mdbook-translate-toc>' + contents + '</div>\n' + END
    start, stop = existing[0].span() if existing else placeholder.span()
    html = html[:start] + block + html[stop:]
    # Without JS the old iframe fallback would otherwise cover/duplicate the list.
    html = re.sub(r'<noscript>\s*<iframe\b[^>]*class=[\"\'][^\"\']*sidebar-iframe-outer[^\"\']*[\"\'][^>]*>\s*</iframe>\s*</noscript>', '', html, flags=re.S | re.I)
    def keep_other_scripts(match):
        tag = match.group()
        source = re.search(r'\bsrc=["\']([^"\']+)["\']', tag, re.I)
        if source and re.fullmatch(r'toc(?:-[0-9a-f]{8,})?\.js', Path(urlsplit(source.group(1)).path).name):
            return ''
        return tag
    html = re.sub(r'<script\b[^>]*>\s*</script\s*>', keep_other_scripts, html, flags=re.I)
    return html
