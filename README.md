# taoTAB · Talent Acquisition Backup

**ATS offline? A+ Plan B.**

Created by **Kyle Byrd** · A [TAOMAXXING](https://taomaxxing.substack.com/) project

## taoTAB Lite

**[Download taoTAB Lite (free)](https://github.com/confoundedkyle/taotab/releases/latest/download/taoTAB_Lite.html)** — always links to the latest published standalone HTML release. Open the downloaded file in a current desktop browser such as Chrome or Edge. No installation, server, ChatGPT login, or subscription is required.

[Release history](https://github.com/confoundedkyle/taotab/releases) · [View source](lite/index.html). For maintainers: bump the Lite version in `lite/package.json` after QA, then run the **Publish taoTAB Lite** workflow on `main`. The stable download URL stays the same; existing release assets are not overwritten.

Use the fictional demo to practice first. Then create an encrypted workspace, choose and retain your own 12+ character passphrase, and configure your recruiting process. The supplied source contains fictional demonstration data only; do not commit workspace JSON, candidate files, or other recruiting data into this repository.

- Requisitions, candidate pipeline, interviews, hiring panels, documents, scorecards, feedback, notes, incident and recovery reporting.
- Encrypted browser autosave and portable JSON state; optional linked local files where the browser supports the File System Access API.
- CSV import/export and offline panelist feedback requests and responses.
- Select your primary ATS in Settings. Recovery exports a vendor-aware ZIP for 16 named ATS profiles or generic mapping. Eleven optional local API adapters (including existing-only Oracle and SAP) use a read-only preview and explicit approval; five profiles use reviewed exports or authorized partner integration. API access is not needed for Lite. No adapter is live-tenant certified.
- A priority-first command center, workload ordered by urgent assignments, semantic status tags, responsive cards and board, clear navigation, and coordinated light/dark themes.
- Compact information icons with keyboard-accessible, separate tap targets, visible search and filter reset, and visible, text-labeled navigation groups on desktop and mobile (no sideways scrolling). Status badges and fixed-label controls adjust padding/text size within readable limits, then reflow as whole controls rather than breaking labels.
- **The Way of Knowing:** interview-stage and scored-round metadata, role level, interviewer identity/seat, notice, independent scoring disclosure, evidence rating with its derived Pass / No Pass recommendation, and separate actual round outcome. Export analysis-ready records in the same CSV column order as Kyle’s [original interview record](https://confoundedkyle.github.io/interview-record/), plus a detailed stage/outcome CSV and JSON. New or edited feedback requires at least 90 characters of job-related evidence (live counter; repeated whitespace does not inflate the count). Older short records remain readable and recoverable; records missing analysis metadata are retained but excluded from analysis. Tap a rating or the Evidence info icon for four vertically ordered fictional evidence examples and the article link. Panelists choose one required four-point rating: 1–2 automatically means No Pass and 3–4 means Pass, without an override. Their evidence explains the rating. The manager’s actual round outcome stays separate; legacy contradictory recommendations are preserved only in full workspace history and normalized for current views and exports. Offline panelist requests carry the minimum, rationale, article URL and ready-to-send invitation text; the panelist sees the requirement before entering any feedback. No automatic hiring decision or pipeline change.

Lite is **single-user** and is not an ATS replacement. It cannot provide real-time multi-user collaboration or authenticate panelists. Browser storage can be cleared, and passphrases cannot be recovered. Save encrypted backups in approved storage. Unencrypted exports and feedback files contain sensitive hiring information.

[QA release report and test instructions](lite/QA.md) · [ATS recovery guide](lite/ATS_RECOVERY.md) · [ATS coverage matrix](lite/ATS_COVERAGE.md).


## License and product editions

**taoTAB Lite is free for individual and professional use.** Its existing
[MIT license](LICENSE) permits reuse under the stated terms, including the
notice-retention requirement. The complete license is embedded in the standalone
HTML and can be read offline from its footer. This repository preserves all rights
previously granted under the MIT license.

**taoTAB Teams and taoTAB Enterprise** are planned, separate commercial offerings
for company-wide shared workspaces, collaboration, and enterprise capabilities.
Their new proprietary implementations are not included in this repository and
will be maintained privately under separate commercial terms. This distinction
does not place new restrictions on previously MIT-licensed Lite code or prohibit
independently developed software. No paid subscription is required for this Lite
release.

taoTAB is created by Kyle Byrd. Retain the license and copyright notices when
redistributing MIT-licensed material. The MIT license does not confer a separate
right to imply official affiliation or endorsement. See the
[third-party notices](THIRD_PARTY_NOTICES.md) for development tooling.
