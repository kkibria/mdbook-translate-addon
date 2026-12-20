"""Enhance built HTML after a deploy command resolves its public address."""
from dataclasses import dataclass
from pathlib import Path
from html import escape
import os
import re

from .installer import InstallError, ROOT, translation_url, link_block, BEGIN, END
from .navigation import static_sidebar

HEAD_BEGIN = '<!-- mdbook-translate:head -->'
HEAD_END = '<!-- /mdbook-translate:head -->'
ASSETS = ('theme/mdbook-translate/translation.js', 'theme/mdbook-translate/translation.css')


@dataclass(frozen=True)
class TranslationOptions:
    enabled: bool = False
    language: str = 'bn'
    source_language: str = 'en'
    ui_language: str = 'en'
    label: str = 'বাংলায় পড়ুন | Read in other languages with Google Translate'
    desktop_space: int = 64
    mobile_space: int = 96
    breakpoint: int = 600

    @classmethod
    def from_mapping(cls, values):
        if not isinstance(values, dict):
            raise InstallError('[deploy.translation] must be a table.')
        names = {name.replace('_', '-'): name for name in cls.__dataclass_fields__}
        unknown = set(values) - names.keys()
        if unknown:
            raise InstallError('Unknown translation setting: ' + ', '.join(sorted(unknown)))
        options = cls(**{names[k]: v for k, v in values.items()})
        if type(options.enabled) is not bool:
            raise InstallError('translation.enabled must be true or false.')
        for name in ('language', 'source_language', 'ui_language', 'label'):
            if not isinstance(getattr(options, name), str):
                raise InstallError(f'translation.{name.replace("_", "-")} must be text.')
        if not options.label.strip() or '\n' in options.label:
            raise InstallError('translation.label must be nonempty and on one line.')
        for name in ('desktop_space', 'mobile_space', 'breakpoint'):
            value = getattr(options, name)
            if type(value) is not int or not 0 <= value <= 4096 or name == 'breakpoint' and value == 0:
                raise InstallError(f'Invalid translation.{name.replace("_", "-")} pixel count.')
        translation_url('https://validation.example/', options.source_language, options.language, options.ui_language)
        return options


def remove_block(text, begin, end):
    if text.count(begin) != text.count(end) or text.count(begin) > 1:
        raise InstallError('Malformed or repeated translation markup in generated HTML.')
    return re.sub(re.escape(begin) + r'.*?' + re.escape(end), '', text, flags=re.S)


def apply_translation(build: Path, public_url: str, options: TranslationOptions) -> tuple[str, ...]:
    """Modify generated output only; the caller must audit afterward.

    Rebuild before switching this feature off: disabled mode leaves its input
    untouched rather than deleting potentially source-owned files.
    """
    if not options.enabled:
        return ()
    options = TranslationOptions.from_mapping({k.replace('_', '-'): v for k, v in vars(options).items()})
    build = Path(build).resolve()
    url = translation_url(public_url, options.source_language, options.language, options.ui_language)
    plans = {}
    for relative in ASSETS:
        target = build / relative
        if any(p.is_symlink() for p in (target, *target.parents)):
            raise InstallError(f'Symlinked translation asset: {relative}')
        if target.exists() and 'mdbook-translate-addon:' not in target.read_text(encoding='utf-8')[:160]:
            raise InstallError(f'Refusing to overwrite an unrelated asset: {relative}')
    js = (ROOT / 'assets/translation.js').read_text()
    css = (ROOT / 'assets/translation.css').read_text()
    for key, value in [('DESKTOP', options.desktop_space), ('MOBILE', options.mobile_space), ('BREAKPOINT', options.breakpoint)]:
        css = css.replace('@' + key + '@', str(value))
    plans[build / ASSETS[0]] = js
    plans[build / ASSETS[1]] = css
    index = build / 'index.html'
    if not index.is_file():
        raise InstallError('Translation requires index.html in the generated site.')
    for page in build.rglob('*.html'):
        if any(p.is_symlink() for p in (page, *page.parents)):
            raise InstallError(f'Symlinked translation page: {page}')
        text = page.read_text(encoding='utf-8')
        text = static_sidebar(text, build, page, public_url)
        text = remove_block(text, HEAD_BEGIN, HEAD_END)
        if page == index:
            text = remove_block(text, BEGIN, END)
            if re.search(r'<[^>]+(?:data-mdbook-translate(?=[\s=>])|id=[\"\']bangla-translation-link)', text):
                raise InstallError('Remove the old hand-written translation link before enabling deployment-managed translation.')
            main = re.search(r'<main\b[^>]*>.*?</h1\s*>', text, re.S | re.I)
            if main is None:
                raise InstallError('Cannot place the translation link: index.html has no main heading.')
            text = text[:main.end()] + '\n' + link_block(url, options.label) + text[main.end():]
        links = [os.path.relpath(build / asset, page.parent).replace(os.sep, '/') for asset in ASSETS]
        head = (f'{HEAD_BEGIN}\n<link rel="stylesheet" href="{escape(links[1], quote=True)}">\n'
                f'<script defer src="{escape(links[0], quote=True)}"></script>\n{HEAD_END}\n')
        text, count = re.subn(r'</head\s*>', lambda m: head + m.group(), text, count=1, flags=re.I)
        if not count:
            raise InstallError(f'Generated HTML has no head: {page.relative_to(build)}')
        plans[page] = text
    for path, text in plans.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    return ASSETS


def validate_translation_audit(audited, required):
    missing = set(required) - set(audited)
    if missing:
        raise InstallError('Publication audit excludes translation assets: ' + ', '.join(sorted(missing)))
