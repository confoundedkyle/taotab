# taoTAB Lite · QA release report

**QA date:** December 29, 2026 (Mountain Time)  
**Test entry point:** standalone local HTML opened with a file:// URL, using synthetic records on isolated browser profiles.  
**Release result:** 18 end-to-end workflow groups, 11 edge-case regression groups, and 17 accessibility scans passed. No uncaught JavaScript errors in the workflow or edge tests.

## Coverage

| Surface | Verified |
|---|---|
| Start and login | Demo isolation, branding/link, local encrypted workspace setup, wrong/mismatched passphrase, unlock, encrypted and readable restores |
| Command center | Live counts and missing feedback after interview completion |
| Requisitions and requisition detail | Create/edit all fields, duplicate ID rejection, priority/search filters and navigation |
| Pipeline | Create/edit candidate fields, stage move, status filter, requisition association, attachment shortcut |
| Interviews and hiring panels | Create/assign/edit interviews and roster members, duplicate prevention, status updates, linked candidate safeguards |
| Documents | Upload metadata and content, download byte-for-byte comparison, metadata edit, invalid extension and empty replacement handling, archive/restore/delete |
| Feedback | Separate panelist browser without workspace login, request/response JSON, scores and observations, import, duplicate response prevention, manual feedback, edit and rubric case changes |
| Notes | Requisition/candidate, role, author, text and edit |
| CSV | Templates, header mapping, quoted values, atomic rejection of invalid rows, invalid dates/status/email, malformed structure, safe formula export |
| Settings and Quick start | Stages, occupied-stage protection, dark-mode persistence, navigation |
| Saved state | Encrypted/readable exports and restores, wrong passphrase, two-tab stale-save guard, file-only mode, linked file adapter writes and external-change handling |
| Recovery and Archive | Incident lifecycle, all eight CSV reports, reconciliation report/revision tracking, archive dependencies, restore and permanent deletion |
| Responsive and accessibility | All 13 navigation pages at 390 px; desktop/mobile screenshots inspected; axe-core WCAG 2.x A/AA checks on start, all pages, an editor dialog, dark and mobile requisition views |

## Defects addressed

- Prevent changing a candidate's requisition or an interview's candidate when dependent records would become inconsistent. Imported state also rejects duplicate identities, conflicting parent/child links, duplicated ATS IDs and notes, and invalid required values.
- Validate candidate status, dates, email, incident/interview status, feedback recommendations and document categories. Reject malformed CSV quotations or ragged rows; trim ATS IDs and match requisition IDs consistently.
- Preserve scorecard ratings when competency capitalization changes; reject empty replacement files rather than silently retaining the old file.
- Protect browser autosave from stale tabs (verify again after encryption); bound record/history/state-file size; protect against repeated login/editor submissions; caution before closing after an unverified file-only download.
- Clear workspace and editor state on close; guard malformed/cancelled feedback imports; align panelist response size with importer limits.
- Improve mobile navigation and horizontal overflow, dialogue labelling, current-page indicator, form/button accessibility, search, document empty states and text contrast in light and dark modes.

## Run the regression suite

The app itself has **no runtime dependencies**. The following are development-only tools:

```sh
cd lite
npm install
npx playwright install chromium
npm test
```

You can run individual suites or point them at another standalone HTML build:

```sh
node tests/smoke.cjs /path/to/taoTAB_Lite.html
node tests/edge.cjs /path/to/taoTAB_Lite.html
node tests/accessibility.cjs /path/to/taoTAB_Lite.html
```

Set `CHROMIUM_PATH` to an installed Chromium executable if needed; set `AXE_PATH` to a locally installed axe.min.js for the accessibility scanner. This run used Playwright 1.62.1, Chromium headless 158, and axe-core 4.10.3.

## Remaining manual acceptance checks

- The linked-file write/reopen/change-conflict logic was exercised through a simulated File System Access API handle in a real Chromium browser. Test a physical local JSON file with the native picker and permission prompts on Windows Chrome/Edge.
- Firefox and Safari were not directly tested. Browsers lacking the File System Access API can use manual download/open JSON.
- Automated accessibility scans are not a complete accessibility certification. Manual screen-reader, keyboard-only, and visual testing across devices remains recommended.
- Lite has no multi-user synchronization, external calendar integration, authenticated panelist identity, server, or ATS integration. This is intentionally a continuity tool; not a penetration test or a certification for production handling of personal data.

Use fictional data first. Before updating an existing installation, download an encrypted backup from your current file and keep it in approved storage; open the backup in the new file if needed. Never store candidate data or passphrases in GitHub.

## ATS recovery and cross-browser follow-up — December 29, 2026

The prior browser limitations above are superseded by these additional tests. Tested the local file entry point, using fictional candidate records and isolated browser profiles; no live ATS calls or actual production credentials.

| Engine | End-to-end workflow groups | Edge-case groups | ATS ZIP/profile groups |
|---|---:|---:|---:|
| Chromium 158 (Playwright 1.62.1) | 18/18 | 11/11 | 4/4 |
| Firefox 151 (Playwright 1.61.0) | 18/18 | 11/11 | 4/4 |
| WebKit 26.5 (Playwright 1.62.1, Linux) | 18/18 | 11/11 | 4/4 |

Firefox 137 (Playwright 1.52.0) also passed these workflow, edge and package groups after adapting the test harness to poll browser state without CSP-blocked eval. Firefox 153's browser process failed to initialize its graphics compositor in the test environment; Firefox 151 completed the tests. Linux WebKit is the Safari engine, not an actual macOS/iOS Safari installation. A native Safari acceptance pass remains necessary.

Re-ran 17 Chromium automated WCAG A/AA accessibility scans without violations. Verified all three recovery-profile ZIP formats (including nested Greenhouse resume ZIP), CRC integrity using Python's zipfile, original attachment bytes, CSV exclusion/review, demo marker, embedded helper content, no outgoing network while using Lite, and profile persistence after encrypted unlock. The optional direct linked-file picker still needs a native Windows acceptance run; mocked file-handle logic was exercised in all three tested engines. Manual download/restore works when a browser does not support the picker.

**Connector QA: 14/14 synthetic HTTP contract and local orchestration tests passed.** Tested both provider-specific payloads, existing matches, new candidate/application creation, guarded stage moves, privacy settings for historical notes and file uploads, duplicate prevention, already reconciled revision exclusion, malformed input/demo refusal, ambiguous identities, closed jobs, read-only preview, spreadsheet review and verified-result CSV output, and journal protection after an uncertain write. The live ATS API clients were not used with production credentials; live tenant/sandbox acceptance and permission checks are still required.

The recovery release adds:
- Workspace ATS profile (Ashby, Greenhouse Harvest v3, Generic) and optional explicit job, candidate, application, stage and baseline IDs.
- Complete ZIP export with unmapped-review CSV, vendor-specific candidate/follow-up/resume packages, original documents/attachment index and complete readable JSON.
- Local review-first API helper with no credentials in the HTML, private notes and safe file types, optional non-terminal stage moves, exact ATS matches, explicit approval and operation journal.
- Native scorecard creation, scheduling, job/approval creation, hire/reject/offer actions and hiring team assignment remain manual by design, to avoid bypassing approvals or triggering unreviewed workflows.

Development-only:
```sh
npm test
npm run test:connectors
BROWSER_ENGINE=firefox node tests/smoke.cjs
BROWSER_ENGINE=webkit node tests/ats-package.cjs
```
See [ATS_RECOVERY.md](ATS_RECOVERY.md) for permissions, provider documentation, import steps and supported operations.
