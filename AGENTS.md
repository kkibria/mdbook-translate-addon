# Agent instructions

This is a reusable mdBook add-on extracted from the working translation option in the sibling `search-of-story` book. Read README.md and docs/CONTEXT.md before changing it.

Keep the package independent of any one book, author, provider, public URL, or language. The current default language and label are Bangla but must remain configurable.

The essential behavior is progressive enhancement: the HTML link starts hidden; JavaScript reveals it only on the original site. Google Translate was observed omitting the original script, so a visible-by-default link with a hide script is a regression.

The sidebar adjustment must work without JavaScript, using Google's injected translation metadata. Preserve ordinary-site and print behavior. Do not describe fixed toolbar offsets as dynamic measurement or guarantee that Google's markup will never change.

The installer must plan and validate all edits before writing, preserve unrelated settings and chapter text, provide a dry run and backups, reject unsafe paths, and refuse to overwrite local customizations. Never install into the sibling book, change its files, or publish without a request to do so.

Run the Python and JavaScript checks described in README.md after code changes. Keep version, changelog, docs, and generated manifest behavior consistent. Do not invent test evidence or claim a fresh live Google preview was checked when only offline fixtures were used.

The author has now authorized deployment integration. The preferred use is a uv package dependency with options in `[deploy.translation]`; generated HTML is enhanced after the public URL is known. Keep the API independent of deployment providers. Canonical browser assets are packaged under `src/mdbook_translate_addon/assets/`. Verify wheel contents and an installed-wheel execution when changing packaging. Manual installation is an alternative, not a requirement for deploy-managed books.
