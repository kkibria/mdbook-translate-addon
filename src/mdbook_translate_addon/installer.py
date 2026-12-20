#!/usr/bin/env python3
"""Install a local, versioned Google Translate reading option into an mdBook."""
from __future__ import annotations

import argparse
from copy import deepcopy
from hashlib import sha256
from html import escape
import json
import ipaddress
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tomllib
from urllib.parse import urlencode, urlsplit

from . import __version__
ROOT = Path(__file__).resolve().parent
VERSION = __version__
ASSET_DIR = 'theme/mdbook-translate'
MANIFEST = '.mdbook-translate.json'
BEGIN = '<!-- mdbook-translate:start -->'
END = '<!-- mdbook-translate:end -->'


class InstallError(ValueError):
    pass


def fingerprint(data: bytes) -> str:
    return sha256(data).hexdigest()


def contained(root: Path, relative: str) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts:
        raise InstallError(f'Expected a path within the book: {relative}')
    path = root / rel
    if not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in (path, *path.parents)):
        raise InstallError(f'Refusing a symlinked or external path: {relative}')
    return path


def translation_url(public_url: str, source: str, target: str, ui: str) -> str:
    parts = urlsplit(public_url)
    if (parts.scheme not in {'http', 'https'} or not parts.hostname or parts.username
            or parts.password or parts.port or parts.query or parts.fragment):
        raise InstallError('--url must be a public HTTP(S) book URL, without credentials, port, query, or fragment.')
    try:
        host = parts.hostname.encode('idna').decode('ascii')
    except UnicodeError as exc:
        raise InstallError('Invalid publication hostname.') from exc
    if '.' not in host or not re.fullmatch(r'[a-z0-9.-]+', host):
        raise InstallError('--url needs a public hostname, not localhost or an IP literal.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise InstallError('--url needs a public hostname, not an IP address.')
    for value in (source, target, ui):
        if not re.fullmatch(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{2,8})*|auto', value):
            raise InstallError(f'Invalid language code: {value!r}')
    if target == 'auto' or ui == 'auto':
        raise InstallError('Only the source language can be auto.')
    proxy = host.replace('-', '--').replace('.', '-') + '.translate.goog'
    query = urlencode({'_x_tr_sl': source, '_x_tr_tl': target, '_x_tr_hl': ui,
                       '_x_tr_pto': 'wapp', '_x_tr_sch': parts.scheme})
    return f'https://{proxy}{parts.path or "/"}?{query}'


def update_config(text: str) -> str:
    """Patch plain output.html tables; validate semantic equality to the intended edit.

    No TOML rewriting library or wholesale reserialization: comments and other
    settings remain intact. Unusual/inline target tables fail before any writes.
    """
    original = tomllib.loads(text)
    expected = deepcopy(original)
    if not isinstance(expected.get('output', {}), dict) or not isinstance(expected.get('output', {}).get('html', {}), dict):
        raise InstallError('output.html must be a TOML table.')
    html = expected.setdefault('output', {}).setdefault('html', {})
    additions = {'additional-js': f'{ASSET_DIR}/translation.js',
                 'additional-css': f'{ASSET_DIR}/translation.css'}
    for key, asset in additions.items():
        current = html.setdefault(key, [])
        if not isinstance(current, list) or not all(isinstance(x, str) for x in current):
            raise InstallError(f'output.html.{key} must be an array of paths.')
        if asset not in current:
            current.append(asset)
    if expected == original:
        return text
    # Only genuine table boundaries have a complete valid TOML prefix. This
    # ignores lookalike headers inside a multiline string or multiline array.
    headers = []
    for match in re.finditer(r'^\s*(\[[^\n]+\])[^\n]*$', text, re.M):
        try:
            tomllib.loads(text[:match.start()])
        except tomllib.TOMLDecodeError:
            continue
        headers.append(match)
    target = next((h for h in headers if re.fullmatch(r'\[\s*output\s*\.\s*html\s*\]', h.group(1))), None)
    if target:
        start = target.end()
        stop = next((h.start() for h in headers if h.start() > target.start()), len(text))
        body = text[start:stop]
        for key, asset in additions.items():
            match = re.search(r'^\s*' + re.escape(key) + r'\s*=', body, re.M)
            if match:
                tail = body[match.start():]
                lines = tail.splitlines(keepends=True)
                length = 0
                for line in lines:
                    length += len(line)
                    try:
                        parsed = tomllib.loads(tail[:length])
                    except tomllib.TOMLDecodeError:
                        continue
                    if key in parsed:
                        break
                else:
                    raise InstallError(f'Cannot safely edit {key}.')
                replacement = '\n' + key + ' = ' + json.dumps(html[key], ensure_ascii=False) + '\n'
                body = body[:match.start()] + replacement + body[match.start()+length:]
            else:
                if key in original.get('output', {}).get('html', {}):
                    raise InstallError(f'Use an unquoted {key} key in [output.html] before installing.')
                body = body.rstrip() + '\n' + key + ' = ' + json.dumps(html[key], ensure_ascii=False) + '\n\n'
        result = text[:start] + body + text[stop:]
    else:
        result = text.rstrip() + '\n\n[output.html]\n' + ''.join(
            key + ' = ' + json.dumps(html[key], ensure_ascii=False) + '\n' for key in additions)
    try:
        actual = tomllib.loads(result)
    except tomllib.TOMLDecodeError as exc:
        raise InstallError('Cannot safely patch this TOML layout. Use a plain [output.html] table; no files were changed.') from exc
    if actual != expected:
        raise InstallError('TOML validation found an unrelated change; no files were changed.')
    return result


def link_block(url: str, label: str) -> str:
    return (f'{BEGIN}\n<p data-mdbook-translate hidden style="display: none;">'
            f'<a class="notranslate" translate="no" href="{escape(url, quote=True)}">'
            f'{escape(label)}</a></p>\n{END}')


def update_index(text: str, block: str, previous: dict) -> str:
    if BEGIN in text or END in text:
        pattern = re.escape(BEGIN) + r'.*?' + re.escape(END)
        matches = list(re.finditer(pattern, text, re.S))
        if len(matches) != 1 or text.count(BEGIN) != 1 or text.count(END) != 1:
            raise InstallError('Expected exactly one complete translation marker block.')
        old = matches[0].group()
        if old != block and old != previous.get('link_block'):
            raise InstallError('The translation block was edited locally; preserve your changes before updating.')
        return text[:matches[0].start()] + block + text[matches[0].end():]
    if 'bangla-translation-link' in text:
        raise InstallError('This book has the original custom translation link. Migrate it deliberately; installation will not add a duplicate.')
    heading = re.search(r'^# [^\n]+(?:\n|$)', text, re.M)
    if not heading:
        raise InstallError('The selected index needs a top-level # heading for link placement.')
    return text[:heading.end()].rstrip() + '\n\n' + block + '\n\n' + text[heading.end():].lstrip('\n')


def install(args) -> list[str]:
    book = args.book.resolve()
    if not book.is_dir():
        raise InstallError(f'Book directory does not exist: {book}')
    config_path = contained(book, 'book.toml')
    text = config_path.read_text(encoding='utf-8')
    config = tomllib.loads(text)
    src = config.get('book', {}).get('src', 'src')
    if not isinstance(src, str) or not args.index.endswith('.md'):
        raise InstallError('The book source must be a directory path and --index must select a Markdown file.')
    index_rel = str(Path(src) / args.index)
    index = contained(book, index_rel)
    if not index.is_file():
        raise InstallError(f'Index not found: {index_rel}; use --index relative to the book source.')
    for field in ('desktop_space', 'mobile_space', 'breakpoint'):
        value = getattr(args, field)
        if not 0 <= value <= 4096 or field == 'breakpoint' and value == 0:
            raise InstallError(f'{field} must be a sensible nonnegative pixel count (breakpoint must be positive).')
    if not args.label.strip() or '\n' in args.label:
        raise InstallError('--label must be nonempty, on one line.')
    manifest_path = contained(book, MANIFEST)
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if not isinstance(previous, dict) or not isinstance(previous.get('assets', {}), dict):
        raise InstallError('Invalid installation manifest; no files were changed.')
    if previous and previous.get('addon') != 'mdbook-translate-addon':
        raise InstallError('Unrecognized install manifest; refusing to overwrite it.')
    url = translation_url(args.url, args.source_language, args.language, args.ui_language)
    block = link_block(url, args.label)
    js = (ROOT / 'assets/translation.js').read_text()
    css = (ROOT / 'assets/translation.css').read_text()
    for token, value in [('DESKTOP', args.desktop_space), ('MOBILE', args.mobile_space), ('BREAKPOINT', args.breakpoint)]:
        css = css.replace('@' + token + '@', str(value))
    assets = {f'{ASSET_DIR}/translation.js': js.encode(), f'{ASSET_DIR}/translation.css': css.encode()}
    for relative, data in assets.items():
        path = contained(book, relative)
        if path.exists() and path.read_bytes() != data:
            if fingerprint(path.read_bytes()) != previous.get('assets', {}).get(relative):
                raise InstallError(f'Existing or locally modified asset: {relative}; no files were changed.')
    if previous.get('index') and previous['index'] != index_rel:
        raise InstallError('Moving an installed link to another page requires deliberate manual migration.')
    manifest = {'addon': 'mdbook-translate-addon', 'version': VERSION, 'index': index_rel,
                'settings': {k: v for k, v in vars(args).items() if k not in {'book', 'dry_run'}},
                'link_block': block, 'assets': {p: fingerprint(data) for p, data in assets.items()}}
    changes = {**assets, 'book.toml': update_config(text).encode(),
               index_rel: update_index(index.read_text(), block, previous).encode(),
               MANIFEST: (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()}
    pending = {relative: data for relative, data in changes.items()
               if not contained(book, relative).exists() or contained(book, relative).read_bytes() != data}
    if not args.dry_run and pending:
        # Validate the whole plan first. Back up existing files before writes;
        # a failed copy never reaches the mutation loop.
        backups = contained(book, '.mdbook-translate-backups')
        backups.mkdir(exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix='install-', dir=backups))
        for relative in pending:
            path = contained(book, relative)
            if path.exists():
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, saved)
        for relative, data in pending.items():
            path = contained(book, relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(f'Backups: {backup}')
    for relative in pending:
        print(('Would update: ' if args.dry_run else 'Updated: ') + relative)
    if not pending:
        print('Already up to date.')
    return list(pending)


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--version', action='version', version=VERSION)
    cli.add_argument('--book', type=Path, required=True, help='mdBook project root')
    cli.add_argument('--url', required=True, help='published book root URL, including any project path')
    cli.add_argument('--language', default='bn', help='default translation language (default: bn)')
    cli.add_argument('--source-language', default='en')
    cli.add_argument('--ui-language', default='en')
    cli.add_argument('--label', default='বাংলায় পড়ুন | Read in other languages with Google Translate')
    cli.add_argument('--index', default='index.md', help='link page relative to [book].src')
    cli.add_argument('--desktop-space', type=int, default=64)
    cli.add_argument('--mobile-space', type=int, default=96)
    cli.add_argument('--breakpoint', type=int, default=600)
    cli.add_argument('--dry-run', action='store_true')
    return cli


def main() -> int:
    try:
        install(parser().parse_args())
        return 0
    except (InstallError, OSError, ValueError, TypeError) as exc:
        print(f'Install failed: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
