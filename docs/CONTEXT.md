# Why this add-on exists

The author of *In Search of a Story* wanted a quick Bangla reading option while leaving a separately authored Bangla edition for later. A Google Translate proxy link was the quickest useful choice. The label was later broadened to “বাংলায় পড়ুন | Read in other languages with Google Translate” and moved above the cover.

The reusable project was requested after that approach worked in the book. It contains the reading link, visibility behavior, toolbar accommodation, and installation workflow. SEO metadata, cover generation, deployment providers, and the book manuscript remain outside its scope.

## Lessons to preserve

The first implementation displayed the link by default, then tried to hide it when JavaScript detected a `translate.goog` hostname. The published translated HTML retained the link but omitted that script. Checking only the hostname in a mocked script test missed the actual failure.

The working revision starts the link hidden with both the `hidden` attribute and an inline `display: none` style. JavaScript reveals it only on the original site. If Google omits the script, the hidden default remains correct. The user confirmed that behavior worked.

The next problem was mdBook's fixed contents sidebar beginning at the top of the viewport, behind Google's toolbar. Google injects `<meta http-equiv="X-Translated-By" content="Google">`. A CSS `:has()` selector can use that signal without relying on JavaScript. Moving the sidebar down and shortening its height made the contents reachable. The user confirmed that adjustment worked.

The chosen space is 64px on ordinary screens and 96px at widths up to 600px. Those are conservative fixed allowances, not measured toolbar geometry. A collapsed toolbar may leave empty space. No supported setting to automatically collapse Google's current proxy toolbar was established; do not silently promise one or add brittle auto-click code.

## Reuse decisions

- Ship local JavaScript and CSS with each book, without CDN dependencies or a runtime service controlled by this project.
- Configure the public URL, source language, default target language, label, and toolbar spacing at installation.
- Use a dedicated asset directory and a marker-delimited link block; retain a manifest with the version and installed asset fingerprints.
- Preserve existing preprocessors, styles, scripts, and manuscript text. Fail safely if a configuration layout cannot be patched without unrelated changes.
- The author subsequently requested a uv dependency with options in deploy settings and automatic application by deploy. Version 0.2.0 implements that request. The sibling book deliberately migrated away from its manual link/theme configuration; built output is now enhanced after URL resolution. The manual installer still detects legacy links to prevent accidental duplicates.
- A reusable agent skill could be added later. None is installed by this project or required to use it.

## What has been verified

The extracted behavior has working feedback from the source book. This package has offline JavaScript tests, installer tests, and a real mdBook integration build. It does not claim that every release is tested against a newly deployed live Google Translate page. Google's injected markup, script filtering, and toolbar design are external behavior and can change.

## Packaging and deployment contract

`pyproject.toml` builds a dependency-free package using `uv_build`. Canonical assets live under `src/mdbook_translate_addon/assets/` and are included in the wheel. The current patch version is 0.2.2. The root installer remains a source-checkout compatibility entry point; installed users can use `mdbook-translate-install`.

The preferred API is `TranslationOptions.from_mapping`, `apply_translation`, and `validate_translation_audit` in `mdbook_translate_addon.publication`. The caller supplies the resolved public URL; this package does not infer providers or query accounts. It returns asset paths that the caller must verify are included in the final publication audit.

Deployment mode operates on generated HTML only. Validate settings before provider actions, run the enhancement after building and URL resolution, then audit. Unknown settings and invalid values are errors. Disabled mode leaves input untouched; a normal fresh mdBook build removes earlier generated controls.

## Contents navigation in Google Translate

The user reported that using the contents panel returned to English. mdBook 0.5 generates sidebar links in a custom element through `toc-*.js` and falls back to `toc.html` in an iframe. Google injects an original-site base URL; dynamically generated links and iframe links can therefore escape its ordinary HTML rewriting.

Version 0.2.1 inserts the actual chapter-list markup from `toc.html` into each built page. It replaces the custom element with a normal scrollbox so mdBook cannot regenerate unprocessed links. The iframe fallback is removed. Links use absolute public chapter URLs, leaving Google to rewrite them into the language the reader selected, including a language chosen after entry. No language is hardcoded into chapter links.

The original site keeps normal English chapter links. Branches begin expanded so every chapter is reachable when scripts are omitted. Current-chapter marking is generated server-side, and the add-on supplies fold controls on the original site. The TOC loader is removed so it cannot regenerate original-language links or fragment links after Google rewrites the page. Other mdBook scripts remain. The dynamic “on this page” additions and original TOC scroll-position bookkeeping are not provided by the static sidebar. This trades larger per-page HTML for reliable proxy-visible navigation.

## A toolbar language change must survive navigation

The user clarified that changing the toolbar to Hindi worked on the current page, but the next TOC click returned to Bangla. This was reproduced in an isolated browser against the live book: `html.lang` changed to `hi` and the text became Hindi, while the URL and chapter anchors retained `_x_tr_tl=bn`.

Version 0.2.2 observes the translated document's language and translation classes. It updates the current proxy address and same-origin translated links to the live target, preserving other parameters and fragments. Click and auxiliary-click capture handlers recheck the selected target in case Google has rewritten a link since the language change. External links are left alone. The source language is excluded so the Original view does not overwrite the chosen target; source detection also supports Google's detected-language metadata.

The proposed script was injected into the isolated live page for verification before publication. Selecting Hindi then clicking the contents opened the next chapter with `_x_tr_tl=hi`, `html.lang=hi`, and a Hindi heading. That was a real-browser check of the script, not a claim that the book was redeployed during testing.
