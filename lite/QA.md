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
