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
- Lite has no multi-user synchronization, external calendar integration, authenticated panelist identity or server. The optional separate ATS recovery helper was added in the follow-up releases below. This is intentionally a continuity tool; not a penetration test or a certification for production handling of personal data.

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

## Expanded connector release — December 29, 2026 (Mountain Time)

The primary ATS selector now includes all ten providers in the November 2026 US job-posting sample, plus six additional named systems and a generic profile. See [ATS_COVERAGE.md](ATS_COVERAGE.md) for the ranking methodology, source links, exact write capabilities, limitations and product-specific access requirements.

**Eleven API recovery adapters:** Ashby, Greenhouse, Workday, iCIMS, Lever, Workable, BambooHR, SmartRecruiters, Teamtailor, SAP SuccessFactors (existing applications only), and Oracle Recruiting Cloud (existing applications only). Five other named profiles provide vendor-aware mapping/export, not an advertised direct connector.

### Automated QA

- **39/39 Python tests passed.** The original 14 and 25 additional expanded scenarios exercise every implemented provider against synthetic response fixtures: new records where supported, existing records, exact identity/job/application readback, active-stage moves, optional notes and attachments by capability, re-run idempotency, explicit stale-baseline blocking, archive/inactive/closed records, wrong mapping IDs, duplicate email cases, invalid hosts, and terminal-stage filtering.
- Chromium 158: all 18 end-to-end workflow groups, 11 edge groups, and 17 automated accessibility scans still passed. The expanded encrypted-workspace ZIP suite passed all 18 groups (17 profiles + demo marker) before final helper hardening; the final release's 17-profile user-triggered download matrix passed, including exact embedded-helper bytes and export-only exclusion.
- WebKit 26.5 (Linux): 18/18 full encrypted-workspace ZIP groups (17 profiles plus demo marker), and all 17 final-release profile download checks passed. Safari's native macOS/iOS browser still requires an acceptance test.
- Firefox 137 (Playwright 1.52.0): 18/18 full encrypted-workspace ZIP groups (17 profiles plus demo marker), and all 17 final-release profile download checks passed. Firefox 151 could not initialize its headless compositor on this run, so the separately installed 137 engine was used; Firefox 151 passed the earlier release’s full workflow/edge and package tests.
- Browser demo mode does not use a server, sends no HTTP(S) requests, and every generated demo ZIP is marked fictional. Every profile's ZIP contains candidate review, complete workspace, reports, document mapping and raw file payloads where present. Mock API tests never send live recruiting data, and the CLI rejects demo workspaces.

The source includes the repeatable `tests/ats-package.cjs`, `tests/ats-profile-matrix.cjs`, and `ats/test_expanded.py` suites. The final browser matrix uses actual profile settings and download controls rather than injecting recovery output.

**Release gate:** no live ATS production or sandbox credentials were available. Provider-specific response shapes and tenant settings must be confirmed in an authorized sandbox before any real transfer. Unsupported fields and restricted providers have explicit manual mapping files. No guarantee of native bulk-import template compatibility except documented workflows; even those require review. Actual native Safari and native OS document-picker testing remain outstanding.

## Licensing clarification — December 30, 2026 (Mountain Time)

The standalone HTML already carried an MIT license, which is preserved verbatim.
The repository now has a matching root LICENSE, visible offline license details
on the start screen and workspace, a third-party development tooling notice,
and a README explaining that separate future Teams and Enterprise proprietary
implementations are not included in the public Lite repository. API recovery ZIPs
also include the exact license for the bundled helper (not for candidate data).

Regression checks: the dedicated license test passed start-screen and demo
keyboard activation, exact license text, mobile wrapping, and offline behavior.
Chromium's 18 core workflow groups, 17 accessibility scans, and all 17 recovery
profile matrix downloads passed. The matrix verifies that each API-enabled ZIP
contains the helper and matching license text; export-only ZIPs contain neither.
All 39 synthetic Python connector tests passed; no live ATS data was used.

## Control-level audit and corrections — December 30, 2026 (Mountain Time)

The earlier workflow/edge suites exercised page navigation, field submission and
persistence, but did **not** click every individual information control and check
its rendered text against the viewport. This was a coverage gap. On the
previous release, a targeted reproduction observed 28 clipped, obscured or
otherwise unusable help-control interactions among 106 attempted before a
mobile document-editor popup blocked the Cancel button. A separate reproducible
test showed that an entered leading blank line was stored but stripped from
the textarea when reopening the edit dialog (the HTML textarea parser discards
the first newline). Editing and saving could thus silently lose that line.

### Fixes

- Replaced absolute/fixed, sometimes clipped help popovers with a viewport-safe
  native modal information dialog. All 28 topics have nonempty text and a
  human-readable heading. Information controls are actual buttons with clear
  accessible names and touch-sized hit areas; input-associated buttons are
  outside their field labels, so they do not open a file chooser, toggle an
  option, or submit the form.
- The information dialog opens above the relevant page or record editor,
  supports explicit Close and Escape, restores keyboard focus to the initiating
  button, and does not change draft input values or dismiss the underlying editor.
  Added contextual help to record editors and priority/incident controls.
- Preserved leading and subsequent newlines when rendering saved multiline
  fields. Date/time inputs now accept valid seconds from existing records
  without a native minute-step validation conflict.

### Dedicated regression gate

`npm run test:controls` now executes both `tests/help-controls.cjs` and
`tests/text-controls.cjs`; the default `npm test` includes this gate.
Tests use real user-side clicks, emulated touchscreen taps and keyboard
interaction on file:// HTML, not direct application mutation. Help checks verify
actual message text, bounding boxes, hit testing/visibility, close/focus behavior,
and unchanged form values. The textbox checks click and type on each input,
verify immediate values, native required/number/email constraints and app-level
validation, save new and edited records, reopen and compare every field, and
close/unlock the encrypted workspace to recheck persisted data. They cover
login, searches, stage settings, all eight record editors with their ATS mapping
and scorecard fields, and the separate panelist feedback form/JSON download.

| Browser engine | Viewports | Information-control placements | Text-entry interactions | Saved/reopened field checks |
|---|---|---:|---:|---:|
| Chromium 158 | 1440×900, 390×844, 320×640 | 240/240 | 303/303 | 399/399 |
| Firefox 137 (Playwright 1.52.0) | same three viewports | 240/240 | 303/303 | 399/399 |
| WebKit 26.5 (Linux; Safari engine) | same three viewports | 240/240 | 303/303 | 399/399 |
| **Total** | **9 browser/viewport combinations** | **720/720** | **909/909** | **1,197/1,197** |

Each layout covered 80 help-button placements across 32 page, editor and
standalone feedback surfaces, 28 distinct help topics (including the targeted
note edit check, run separately for each viewport), 101 text entries, 133
saved/reopened field checks, 42 select interactions, and 34 validation
assertions. Every distinct help topic was also opened and dismissed by keyboard
on desktop in all three engines; mobile runs used touch emulation, including
390px dark mode and a narrower 320px layout. Visually inspected the mobile
attachment-help dialog and the restored document editor; no clipping or
occlusion remained.

Re-ran the original 18 workflow groups, 11 edge-case groups, all 17 ATS profile
ZIP checks, the license check, 20 Chromium accessibility scans (including
three open-help-dialog scans), and all 39 connector tests; all passed.
No network calls or uncaught page errors in the control suites. Native OS
file pickers, actual Android/iOS devices, native Safari and live ATS tenants
still require acceptance testing; these automated results do not certify those.

Keep the dedicated control checks in the pre-release gate rather than treating
page-level workflow success as equivalent to verifying individual controls.

### Product design regression (v1.3.0)
The interface refresh keeps the existing single-file storage model, ATS recovery profiles, and MIT terms. It adds a priority-first command center, direct triage jumps, grouped navigation with a narrow-screen page selector, clarified labels/tags, responsive workload cards, a simplified start screen, and coordinated light/dark styles. All changes are local (no remote assets).

Run `npm run test:ux` to verify every navigation page at 1440×900, 768×1024, 390×844 and 320×640 in both themes. It checks no horizontal page overflow, current navigation, narrow-screen page selection, action queue and workload jumps, workload totals/ordering, search/clear/status filters, semantic priority tags, and zero uncaught errors or HTTP requests. The same test supports `BROWSER_ENGINE=firefox` and `BROWSER_ENGINE=webkit`, and an optional `UX_WIDTH` for targeted reproduction. Native macOS Safari, physical iOS/Android devices and live ATS tenants remain separate acceptance targets.

**Verification, 2026-12-30:** Chromium 158, Firefox 137, Linux WebKit 26.5: 312 page/theme/viewport visits (13 pages × 2 themes × 4 widths × 3 engines), all passed. A WebKit 320px CSV file-picker overflow and native select contrast issue were found and fixed; the final UI matrix passed. Chromium control suite passed at 1440, 390 and 320px: 240 information-control checks, 303 text-entry interactions, 399 saved/reopened field round trips, 126 select checks and 102 validation checks. The 18 workflow groups, 11 edge cases, 20 automated accessibility scans, 18 ATS package checks, 17 profile-matrix checks, 39 mocked connector tests and license checks passed. No uncaught browser errors or unintended HTTP requests in the UI acceptance suite. Visual review included desktop and mobile login, dashboard, pipeline, workload and dark theme. This is browser-engine testing, not physical-device or live-tenant certification.


### Navigation discoverability regression (v1.3.1)

Following user feedback, replace the scrolling navigation and redundant narrow-screen page selector with a compact text-first wordmark and six always-visible destinations: Overview, Recruiting, Interviewing, Files & Notes, Recovery, and Settings & Help. Overview is direct; the other five disclose their labeled page links. Mobile uses a two-column grid of umbrella buttons and a full-width submenu; only one group expands at a time. Desktop retains the familiar sidebar. The current group is highlighted; the selected page receives a visible indicator when its menu is open. Selecting a page focuses its heading without scrolling away from navigation. Starting a demo or opening a saved workspace resets scroll to the top. Existing workflow, filtering, workload, offline storage, ATS and license logic are retained.

The revised UX gate checks that all six headings are visible without scrolling at each tested width, that each submenu and its buttons fit within the visible viewport, that groups open via keyboard or touch and close with Escape, that the correct page is active, and that all pages in both themes fit the viewport. Other suites use a shared navigation helper which opens the relevant disclosure by clicking its visible label before choosing a page. Real devices and native Safari remain distinct from emulated browser-engine testing.

Verification on Dec. 30: Chromium passed all 104 page/theme/viewport visits (four widths); the full label-casing correction was independently checked at each width in both themes, including the opened menus. Firefox and Linux WebKit also passed the narrow-screen disclosure and label visibility checks. All 18 workflow groups, 11 edge groups, 20 Chromium accessibility scans, and the narrowest Chromium control suite (80 help placements, 101 text entries, 133 saved/reopened fields, 42 selects, 34 validation assertions) passed. No claim is made about native Safari or physical devices. Earlier v1.3 ATS integration tests remain applicable to the unchanged connector implementation.


### The Way of Knowing interview feedback (v1.4.0)

Source: Kyle Byrd’s [The Way of Knowing](https://taomaxxing.substack.com/p/the-way-of-knowing) and the [original interview record](https://confoundedkyle.github.io/interview-record/). Use the article’s evidence and measurement approach without inferring that every company needs the same number of interviews.

- Requisition: capture role level. Hiring panel roster: capture stable interviewer ID and seat. Interview: explicitly record stage, scored round number and total, actual duration, direction before the round, actual outcome and new evidence/debrief rationale. The latter fields are recruiter-entered and do not move the candidate automatically.
- Panel feedback, including a standalone offline request/response: reuse known role, level, stage, round and roster ID/seat; capture interviewer notice (including zero), scoring independence, specific attribute, 1–4 evidence rating and separate Pass / No Pass. Continue to support prior five-point competency rubrics as separate detail; older Mixed ratings remain readable but do not become four-point ratings. Incomplete/quick notes are preserved and clearly flagged; complete analysis records require all context, direction, an eligible four-point rating and at least 90 characters of job-related evidence. The character threshold is a completeness check, not a guarantee of evidence quality.
- The Interview record CSV uses precisely the original interview record form’s 17 headers/order and code values (ADVANCE/HOLD, seat code, Yes/No independence, exposure). Candidate reference is an ATS or local ID, not the name. Stage & outcome CSV appends stage, actual round outcome, prior direction, observed direction change only when both are definite, duration, new evidence and stable local IDs. Each row is one interviewer seat, so deduplicate by interview ID before summing time or counting round outcomes. JSON includes the original field names plus the stage-specific metadata.
- Complete archived records are included for longitudinal analysis; incomplete records remain available in the full feedback/backup CSV and JSON. Exposure to prior feedback is kept and flagged; exclude those records from independent-round analysis. No score or vote automatically makes a candidate decision and no causal or predictive-performance claim is made. Export files are unencrypted and must be handled as sensitive employment records. The worksheet itself was not modified; the original form's CSV schema is the compatibility contract.
- Recovery ZIP includes the complete original feedback records plus the three analysis files under reports/. These are supplemental reports, not a guarantee of vendor-specific ATS scorecard API ingestion.
- Test: npm run test:knowing exercises the scheduler, standalone request, independent scoring, Pass/No Pass separate from rating and actual outcome, validation, persistence/restore, canonical CSV headers, and complete exports in the recovery ZIP. It supports BROWSER_ENGINE and KNOW_WIDTH. The control-level suite now includes all added fields and dialogs.

Verification, December 30, 2026: the targeted interview-record end-to-end suite passed in Chromium at 1440×900, 390×844 and 320×640, Firefox at 320×640, and Linux WebKit at 320×640. It exercised round-number validation, independent and exposed feedback, explicit panelist and actual outcomes (including conflicting evidence ratings), stable submission time, zero notice, offline panelist download and import, three exports, archived feedback, the full recovery ZIP, and no unintended HTTP requests. The 18 Chromium workflow groups passed; the 320px control regression passed 86 help-button placements, 139 text-entry interactions, 186 saved/reopened field checks, 57 selects and 34 validation assertions. Visually reviewed the feedback page and editor at 320, 390 and 1440px. Native Safari, physical devices and live ATS write access remain separate verification targets.


### Clickable evidence-rating guide (v1.4.1)

Displayed ratings on feedback cards and requisition detail are focusable buttons. They open the existing top-layer help dialog with the current rating, all four rating labels, the distinction from Pass / No Pass, and an explicit article link to The Way of Knowing. The local editor and offline panelist form have the same guide next to the rating selector. The guide doesn't change any ratings or decisions. The article opens in a new tab only on the user's click; unrelated help dialogs hide the rating and link.

Run npm run test:rating to check the four-point scale and legacy/unassessed states, exact link destination and new-tab activation (intercepted by the test browser; no real hiring data sent), keyboard and touch, focus restoration, no clipped dialog content or unexpected HTTP requests, and record/field retention. Verified Chromium at 1440×900, 390×844 and 320×640, Firefox at 320×640 and Linux WebKit at 320×640 in both themes. Visually reviewed the modal at 320px and 390px. These remain browser-engine checks, not native device certification.


### Responsive status and action controls (v1.4.2)

The baseline audit reproduced split priority/status badges in requisition/interview tables, a wrapping Recovery in progress indicator at 320px, export buttons and narrow tablet navigation labels, plus squeezed actions in requisition detail. Fixed-label badges and actions now use compact horizontal padding, a 12px minimum label font (13px for ordinary actions), and whole-control reflow instead of wrapping or clipping. The top bar has separate flexible status and action groups; export buttons reflow according to their intrinsic width, table columns reserve enough space for whole status labels, and the tablet sidebar prioritizes labeled navigation over decorative icons. Dynamic record names and competency text can still wrap, and existing wide tables/pipeline boards retain their own scroll regions without expanding the page.

Run npm run test:status-fit across Chromium, Firefox and Linux WebKit. It measures actual text-node line boxes and bounds, visible fixed-control font size, all status/priority/stage select option widths, and body overflow in both themes on every standard page, opened navigation groups, requisition detail, relevant editors, and demo/live status modes. It includes synthetic less-common record statuses, an archive, long record names, and the three incident states; it does not alter user data. Use FIT_WIDTH for a single viewport. Native Safari and physical devices are not certified by these engine tests.

Verification, Dec. 30: Chromium passed 320, 390, 621, 768, and 1440px (including the mobile/tablet breakpoint); Firefox and Linux WebKit passed 320px. The seven browser/viewport runs made 10,080 checks of rendered fixed-label controls and 2,338 option-width checks before the additional expanded reconciliation coverage. No status/action text split, clipped label or page-wide horizontal overflow; both themes and live autosave/file-only states exercised. The 320px Chromium navigation and clickable-rating acceptance suites also passed. Visual review confirmed whole badges in the requisition table, compact incident state, reflowed export buttons, and visible tablet group labels.

### Compact information controls and evidence minimum (v1.4.3)
- Information circles are 18 px inside distinct 28 px desktop / 32 px narrow-screen or coarse-pointer button targets. Keyboard focus, touch activation and help dialog return focus remain intact. The help dialog keeps its close button visible while longer content scrolls independently.
- Rating and evidence help include four clearly fictional, job-related examples for the same reliability competency (Strong Yes, Yes, No, Strong No), the 90-character requirement, and the Way of Knowing article. Examples model the assessed question, observed behavior, and relation to the competency rather than unsupported conclusions.
- The local editor and standalone panelist response have a live minimum-character counter, accessible input validation, and consistent save/response/import checks. Count trimmed text with repeated whitespace collapsed. Fewer than 90 characters cannot be newly saved, submitted, or imported as a new response; existing short records in restored workspaces are retained, flagged incomplete and excluded from analysis. Other missing metadata does not block saving if evidence meets the threshold. Character count is not a quality score.
- Regression verification: Chromium (320 px and desktop rating), Firefox and Linux WebKit (320 px) passed rating examples, direct article link, key/touch help interaction, 89/90-character boundary, whitespace-padding rejection, local edit and standalone response validation, short-import rejection and legacy-state preservation. Chromium narrow-screen control audit and 26 automated accessibility scans passed, including new evidence/rating help in light and dark modes. Native Safari and actual phone acceptance remain separate.

### Panelist request guidance (v1.4.4)
- The downloaded assignment JSON now contains a 90-character evidence minimum, requirement, rationale, the official TAOMAXXING article title/URL and ready-to-send message. The JSON remains version-1 compatible; old request files continue to open. The panelist sees built-in guidance and a clickable article link above all response fields, and prior evidence validation still prevents a short response download. Incoming JSON cannot override the canonical requirement/link.
- Hiring panels provides an expandable message with a Copy panelist instructions button (clipboard write or select-to-copy fallback). The copy has no candidate or panelist identity; the user sends it with the HTML and request JSON through an approved secure channel. No message is sent automatically.
- Verified generated request bytes, invitation copy/fallback, visible pre-form guidance and exact article link, response minimum, import and export in Chromium (320 and 1440 px), Firefox and Linux WebKit (320 px). Older requests remain usable. Chromium 95 control checks across 32 surfaces and 29 accessibility scans passed, including expanded invitation and stand-alone panelist guidance. Physical devices/native Safari remain unverified.

### Vertical rating scale and draft panelist recommendation (v1.4.5)
- The rating help displays 1 Strong No, 2 No, 3 Yes and 4 Strong Yes as four separate lines, with the examples ordered the same way. The article link and evidence requirement remain accessible. 
- An explicit selection of a four-point rating in a draft with no prior/explicit recommendation suggests No Pass for 1–2 or Pass for 3–4, with a visible editable suggestion. Legacy Mixed/Not assessed never suggests a recommendation. Changing a rating updates only an unmodified draft suggestion; a panelist's previously recorded or manually chosen recommendation is preserved. Nothing is recorded before Save/download; the actual round outcome, pipeline stage, and original analysis export remain independent.
- Chromium (320 px/1440 px), Firefox and Linux WebKit (320 px) passed vertical scale, four example order, rating-linked suggestion, manual override, legacy rating handling, existing-record protection, help keyboard/touch, article link and standalone panelist form. Chromium narrow-screen fit verified 1,585 fixed-control and 334 select-option checks, 29 accessibility scans, and the interview-record request/response, separation, recovery and export test. Native Safari and physical phones remain separate acceptance targets.

### One owned rating, one panelist decision (v1.4.6)
- Replaced the editable panelist recommendation with a read-only result. 1 Strong No and 2 No deterministically map to No Pass/HOLD; 3 Yes and 4 Strong Yes map to Pass/ADVANCE. New or edited feedback requires selecting one of the four ratings and entering at least 90 characters of evidence; existing Mixed/Not assessed records remain readable and incomplete. No override, including on the standalone form, local save, response import or exports. No change to the candidate pipeline or manager/debrief actual round outcome.
- Updated vertical scale, examples, request JSON, pre-form guidance and copyable invitation to teach ownership of the rating and supporting evidence. Older contradictory responses and full state files are normalized from their rating, with the old separate choice preserved in the full workspace's explicitly named legacyPanelDecision audit property; not included as a second active result in normal feedback CSVs/reports. A legacy response lacking a four-point rating cannot be imported as newly completed feedback.
- Chromium desktop and narrow mobile, Firefox and Linux WebKit narrow mobile passed mapping, required rating, no override, legacy restore/import, response tamper rejection/normalization, evidence validation, and analysis/report separation. Chromium full 18 workflow groups, 139 text-entry fields/184 save-and-reopen checks, 29 accessibility scans and 1,581 fixed-control/334 select-option fit checks passed. Verified all 17 recovery profiles and 39 mock connector tests. Full recovery ZIP and standalone CSV report results are canonical even with simulated stale conflicting values; actual round outcome remains independent. Native Safari/physical-device and live-ATS testing remain separate.

### Launch tagline (v1.4.7)
- Updated the startup headline and public README to Kyle's selected “ATS offline? A+ Plan B.” The two-line headline fits at 320, 390, 768 and 1440 px. Visual review confirmed the mobile and desktop startup screens, and Chromium passed the 104 light/dark navigation views and workload/triage regression tests across those widths. Functionality is unchanged from v1.4.6.
