# Changelog

## 0.2.2

- Preserve a newly selected toolbar language when following chapter links. Google may translate the current DOM without changing the original `_x_tr_tl` parameter.
- Synchronize the proxy address and internal translated links with the active document language, and recheck clicked links immediately before navigation.
- Preserve query parameters, fragments, external links, and the source/original view.
- Reproduced the Bangla-to-Hindi reversion and verified the fix in an isolated live browser before release.

## 0.2.1

- Render mdBook's contents links into every built reading page, rather than relying on JavaScript or an iframe that can return readers to the original language.
- Use ordinary public chapter URLs so Google rewrites them for the reader's currently selected language; never hardcode the default target language into chapter navigation.
- Preserve nested contents, current-chapter highlighting, and fold controls on the original site. Keep all branches accessible without scripts.

## 0.2.0

- Package the add-on as `mdbook-translate-addon`, with wheel and source builds.
- Add a deployment API and `mdbook-translate` CLI using `[deploy.translation]` settings.
- Generate links and assets only in built output after the publication URL is resolved.
- Include browser assets inside the wheel; retain the manual installer as an alternative.
- Integrate the sibling book's GitHub and Cloudflare deployment paths, with final audit checks.

## 0.1.0

Initial extraction of the working mdBook translation pattern:

- Configurable Google Translate entry link and default language.
- Hidden-first behavior when the translation proxy omits JavaScript.
- CSS sidebar clearance in translated views, with configurable desktop/mobile spacing.
- Dependency-free Python installer with dry run, backups, manifest, and customization checks.
- Installer and JavaScript tests plus a real mdBook build fixture.
