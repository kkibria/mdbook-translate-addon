"""CLI for build pipelines that already know the public publication URL."""
import argparse
from pathlib import Path
import sys
import tomllib
from .publication import TranslationOptions, apply_translation
from .installer import InstallError


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--build-dir', type=Path, required=True)
    cli.add_argument('--url', required=True)
    cli.add_argument('--settings', type=Path, default=Path('deploy.toml'))
    args = cli.parse_args()
    try:
        config = tomllib.loads(args.settings.read_text(encoding='utf-8'))
        options = TranslationOptions.from_mapping(config.get('deploy', {}).get('translation', {}))
        required = apply_translation(args.build_dir, args.url, options)
        print('Translation: ' + ('applied' if required else 'disabled'))
        return 0
    except (InstallError, OSError, ValueError) as exc:
        print(f'Translation failed: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
