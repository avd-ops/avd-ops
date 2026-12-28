# avd-ops Trademark and Brand Policy

Copyright (c) 2026 Nick Prignano. All rights reserved.

This policy governs use of the `avd-ops` name, tagline, and visual identity assets. It applies to the repository going forward from `2026-12-27`.

## Covered Marks and Artwork

- The project name **`avd-ops`** (lowercase)
- The tagline **"See, then act"**
- All logo, shield mark, favicon, lockup, avatar, social-preview, and concept artwork located in `brand/`, `brand-v3/`, and `site/assets/brand/` (see [`brand/LICENSE`](brand/LICENSE) for copyright terms)

## Legal Boundaries

- **Root MIT License grants no trademark rights.** The root [`LICENSE`](LICENSE) (MIT) covers software, documentation, and workflows only. It does **not** grant permission to use the `avd-ops` name, tagline, or logos as a brand or to imply endorsement.
- **Policy statement, not registration.** This document states the maintainer's intended boundaries for permitted and unpermitted brand use. It clarifies expectations rather than creating formal trademark registration on its own.
- **Future-only artwork copyright.** Copyright in the logo and brand artwork in `brand/`, `brand-v3/`, and `site/assets/brand/` is **All Rights Reserved** effective `2026-12-27` (see [`brand/LICENSE`](brand/LICENSE)). Copies previously published under MIT commits retain their original MIT copyright terms for those prior versions, without granting trademark or endorsement rights.
- **Shared code and design tokens remain permissive.** The stylesheets and scripts in `site/assets/` (`avd-ops.css`, `avd-ops-shell.css`, `avd-ops-portal.css`, `theme.js`), [`brand/profile.schema.json`](brand/profile.schema.json), and `.github/workflows/reusable-*.yml` remain under the root **MIT License**. Self-hosted fonts in `site/assets/fonts/` remain under **SIL Open Font License 1.1** (`site/assets/fonts/LICENSE`).

## Permitted Uses (No Additional Permission Needed)

- **Official family repositories:** Repositories listed in [`repos.json`](repos.json) may vendor `site/assets/brand/` unchanged as part of the pinned design-system copy listed in `site/assets/MANIFEST.json`.
- **Truthful nominative references:** You may refer to `avd-ops` accurately in plain text to describe relationship or compatibility (for example, `"compatible with avd-ops"`, `"built on avd-ops"`, or `"forked from avd-ops"`), provided the reference does not imply official affiliation, sponsorship, or endorsement by the maintainer.

## Not Permitted Without Written Permission

- Naming a fork, hosted service, plugin, or commercial offering `avd-ops` (or a confusingly similar variant) or using the shield mark or lockup as its brand identity.
- Modifying, recoloring, stretching, or adding effects to the shield mark or lockups to imply official status.
- Forks and independent deployments should replace the brand slot, wordmark, and logo using their own identity (supported without editing core stylesheets via the Adopter Theme Customizer described in [`docs/design-system.md`](docs/design-system.md)).

## Third-Party Trademarks

Azure, Azure Virtual Desktop, Microsoft Entra, Intune, Microsoft 365, and FSLogix are trademarks of Microsoft Corporation. Any other third-party product names or trademarks mentioned in this repository belong to their respective owners and appear for neutral technical identification only, with no implied affiliation, endorsement, or SLA (see [Decision 0036](docs/knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

This is a personal community research project, not affiliated with, endorsed by, or supported by the author's employer or Microsoft.
