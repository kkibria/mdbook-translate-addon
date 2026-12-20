#!/usr/bin/env python3
"""Compatibility entry point for installing from a source checkout."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from mdbook_translate_addon.installer import *

if __name__ == '__main__':
    raise SystemExit(main())
