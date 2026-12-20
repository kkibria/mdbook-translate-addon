# Changelog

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
