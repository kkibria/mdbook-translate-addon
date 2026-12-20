# mdBook Translate Add-on

A small, self-contained Google Translate reading option for mdBook. It adds a configurable link, keeps that link out of translated copies, and makes room for Google's toolbar above the contents sidebar.

Version: **0.2.2**. Extracted from the working integration in *In Search of a Story*. The add-on uses local assets; it requires no JavaScript framework, npm dependency, CDN, or additional mdBook preprocessor. The translation itself is supplied by Google.

## Recommended: a uv dependency used by deploy

From a book project that has the deployment integration, add the GitHub repository as a dependency:

```sh
uv add git+https://github.com/kkibria/mdbook-translate-addon.git
```

This records a Python dependency with a Git source. `uv.lock` pins the resolved commit, so other machines can install the same revision with `uv sync`; a local checkout of the add-on is not required. The package can also be built as a wheel or source distribution. For development against a local checkout, use `uv add /path/to/mdbook-translate-addon` instead.

Configure the reading option in the **book's** `deploy.toml`:

```toml
[deploy.translation]
enabled = true
language = "bn"
source-language = "en"
ui-language = "en"
label = "বাংলায় পড়ুন | Read in other languages with Google Translate"
desktop-space = 64
mobile-space = 96
breakpoint = 600
```

Then run the book's usual command:

```sh
uv run deploy
```

The integrated deploy command builds the book, resolves the actual publication address, calls this package on the generated output, and audits the added assets before publishing. `--dry-run` performs the same local preparation without publication. The sibling `search-of-story` deploy command supports this for `same-repo`, `separate-repo`, and `cloudflare`.

**Adding a dependency alone cannot modify an arbitrary deploy command.** A different project's deploy implementation needs the small API hook below. It must also allow `[deploy.translation]` in its configuration parser. No install-time hooks or global command replacement are used.

```python
from mdbook_translate_addon.publication import (
    TranslationOptions, apply_translation, validate_translation_audit,
)

options = TranslationOptions.from_mapping(config.get("deploy", {}).get("translation", {}))
required = apply_translation(build_directory, resolved_public_url, options)
audited = audit_output(build_directory)  # Your existing publication audit.
validate_translation_audit(audited, required)
# Publish only the audited output.
```

Run this after URL resolution and before the final publication audit. Keep generated relative asset paths in the audit allowlist. All translation markup and assets are produced under the build directory; source chapters and `book.toml` are untouched. Setting `enabled = false` (or removing the table) disables generation on the next fresh build. Do not run manual installation and deployment management together in the same book.

The package also provides a CLI for other build pipelines:

```sh
uv run mdbook-translate \
  --build-dir gh-pages/docs \
  --url https://writer.example.org/book/ \
  --settings deploy.toml
```

Plain `mdbook serve` previews the manuscript without deployment-generated translation controls. Use the package CLI on a built preview when those controls need inspection. Deployment settings do not belong in the public manuscript.

## Alternative: install static assets into a book

Requirements: Python 3.11 or later to run the installer, and an existing mdBook project. Normal book builds still use mdBook; installed books do not need this project or Python at runtime.

From this project directory:

```sh
python3 install.py \
  --book /path/to/your-book \
  --url https://your-name.github.io/your-book/ \
  --language bn \
  --label 'বাংলায় পড়ুন | Read in other languages with Google Translate' \
  --dry-run
```

Review the planned paths, then repeat without `--dry-run` to install. The URL is the **actual public book root**, including its project path. For a custom domain, supply that domain instead. Reinstall with the new URL if the publication address changes. The installer validates URL structure but does not contact Google or verify that the site is live.

The default link page is `index.md`, relative to `[book].src`. If your book opens with `intro.md`, add `--index intro.md`. The link is placed after that page's first top-level heading, so it can appear above a cover.

Build and review using your book's usual commands, for example:

```sh
mdbook serve /path/to/your-book
```

Then publish using that project's normal deployment workflow. Installation does not build, publish, change Git settings, or set up a translation service account.

## What gets installed

| Path in your book | Purpose |
| --- | --- |
| `theme/mdbook-translate/translation.js` | Reveals the link on the original site. |
| `theme/mdbook-translate/translation.css` | Reserves sidebar space for Google's toolbar. |
| `book.toml` | Adds the files to existing `additional-js` and `additional-css` lists. |
| The selected introduction page | Contains a marker-delimited, hidden-first translation link. |
| `.mdbook-translate.json` | Tracks version, settings, link block, and asset fingerprints. |
| `.mdbook-translate-backups/install-…/` | Copies of existing files changed by that installation. |

The installer validates its complete plan before writing. It preserves unrelated configuration values and content, including preprocessors, scripts, and styles. It patches ordinary `[output.html]` tables and validates the result with Python's TOML parser. Comments outside the replaced asset-list entries are preserved; comments within those replaced arrays may be removed. Inline or unusually expressed destination tables can be refused instead of rewritten speculatively.

Repeated installation with identical arguments is a no-op. To change language, label, URL, or spacing, rerun with the desired complete configuration. Defaults apply again when options are omitted; previous settings are recorded for reference, not implicitly merged with new arguments.

Locally modified add-on assets or a modified generated link block are not overwritten. Resolve or preserve those changes before updating. The original book's legacy `bangla-translation-link` is also detected to avoid duplicate links. The sibling book now uses deployment-managed translation; its previous hand-written integration was deliberately removed during that migration.

If an I/O error interrupts installation, backups remain available. The operation spans several files and is not a filesystem transaction.

## Manual installer configuration

| Option | Default | Meaning |
| --- | --- | --- |
| `--book` | Required | mdBook project root. |
| `--url` | Required | Public book root URL. |
| `--language` | `bn` | Initial translation language. |
| `--source-language` | `en` | Original language, or `auto`. |
| `--ui-language` | `en` | Google toolbar language. |
| `--label` | Bangla plus English label above | Link wording; provide an appropriate label when choosing another language. |
| `--index` | `index.md` | Markdown page relative to the configured book source. |
| `--desktop-space` | `64` | Pixels reserved above the sidebar. |
| `--mobile-space` | `96` | Sidebar clearance on narrow screens. |
| `--breakpoint` | `600` | Maximum narrow-screen width in CSS pixels. |
| `--dry-run` | Off | Validate and list changes without writing. |

Example for Spanish on a custom domain:

```sh
python3 install.py \
  --book /path/to/your-book \
  --url https://books.example.org/ \
  --language es \
  --label 'Leer en español | Read in other languages with Google Translate'
```

The target language is an initial choice; readers can select another in Google's toolbar. The add-on follows the active translated language and updates the proxy address and chapter links so navigation does not revert to the entry language. Available languages and service behavior are controlled by Google.

## Why the hidden default matters

Google Translate can omit a site's original scripts from its translated HTML. A visible link plus JavaScript that tries to hide it therefore fails.

This add-on emits the link **hidden by default** and reveals it only on the original site. No JavaScript on a translated page means the link stays hidden. On the original site, JavaScript must be enabled for the link to appear.

The sidebar fix uses Google's injected `X-Translated-By` metadata through CSS `:has()`. It does not require the JavaScript file to run and does not alter ordinary pages or print layout. CSS `:has()` requires a modern browser.

The toolbar allowance is fixed, not dynamically measured. It may leave space when the toolbar is collapsed. Google's service, URL conventions, and injected markup can change; this is not an official Google integration. A separately maintained translated edition can be added later without this proxy toolbar.

## Try the example

Copy `examples/book` to a writable temporary directory, install into the copy with an example public URL, and build it:

```sh
cp -R examples/book /tmp/mdbook-translate-example
python3 install.py \
  --book /tmp/mdbook-translate-example \
  --url https://writer.example.org/book/
mdbook build /tmp/mdbook-translate-example
```

This checks a local build. The example hostname is illustrative; the translation link needs a real publicly reachable site to work end to end.

## Verify changes

```sh
python3 -m unittest discover -s tests -v
node --test tests/*.test.cjs
```

Python tests cover installation, preservation, dry runs, repeated installation, customized assets, path handling, settings, and a real mdBook build when mdBook is installed. JavaScript tests cover original/translated contexts, metadata detection, lookalike hostnames, document readiness, and pages without a link. They simulate browser DOM behavior and do not replace a live translated-page check.

## Update or remove

For Git dependency use, run `uv sync --upgrade-package mdbook-translate-addon` in the book to fetch an updated revision and refresh its lockfile. For local-path development, keep the checkout available at the path recorded by uv. Build distributions with `uv build`. No remote publication is performed automatically.

For manual static installations, keep a tagged checkout of this project for reproducible installations. Change `VERSION` and record meaningful behavior changes in `CHANGELOG.md` for a new release. Copying the installed assets into each book means updating this project alone does not change existing books.

To remove the add-on, remove its marked link block, its two entries in `[output.html]`, the dedicated `theme/mdbook-translate/` files, and the manifest. Restore backups selectively if needed; restoring an old whole chapter or configuration file can discard unrelated later edits. Keep backups until you are satisfied with the result.

Future agent sessions should read [AGENTS.md](AGENTS.md) and [the context notes](docs/CONTEXT.md). These explain the original failures and the behavior that must survive refactoring.
