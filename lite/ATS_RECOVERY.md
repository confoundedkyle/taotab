# Get back to your ATS quickly

Created by Kyle Byrd • [TAOMAXXING](https://taomaxxing.substack.com/)

taoTAB Lite intentionally continues to work as a single offline HTML file. It does not require or store an ATS API credential, and its content security policy forbids connecting to any API during an outage.

## Before the outage

1. Open **Settings → Primary ATS** and choose your primary ATS from 16 named profiles or Generic / any ATS. See [coverage matrix](ATS_COVERAGE.md).
2. Enter the real requisition ID and, when available, internal ATS job ID in each requisition's **ATS recovery mapping** section.
3. For existing candidates, keep their original ATS reference, actual candidate and application IDs, and email. Record reviewed first and last names separately, especially for vendors that require structured names. If you want API stage restoration, enter the job-specific **destination ATS stage ID** and **pre-outage ATS stage ID** (actual baseline before the outage).
4. Save encrypted backups. Keep hiring attachments only on approved devices or storage.

## When the ATS is back

Open **Recovery → Download ATS recovery ZIP**. Extract the ZIP into approved, access-controlled storage. It includes:

- A full readable, restorable `workspace.json` and reports for every record type.
- `candidate-review.csv`: all candidate mappings, local statuses/stages, existing IDs, and reasons a record needs separate review.
- The original document bytes in `documents/`, with an attachment index linking files to requisitions/candidates.
- Ashby: reviewed-new-candidate CSV with candidate name/email and job mapping, plus a candidate-follow-up CSV.
- Greenhouse: reviewed-new-candidate CSV with First name / Last name / Email / Job, and a ZIP containing locally eligible candidate-linked resume files.
- Eleven API-enabled profiles: a separate `recover.py` and readable `README.txt` with local recovery instructions.

The ZIP is **not encrypted**. Do not upload it wholesale or commit it to GitHub. Keep an encrypted backup too. The candidate CSV omits candidates with existing ATS IDs, missing/duplicate emails, missing job identifiers, already reconciled revisions, archived or inactive records, and records without reviewed first and last names for providers requiring structured names. Remaining CSV rows **still need live duplicate checks** before import. The demo is explicitly marked fictional and the connector refuses demo workspaces.

### 1. Bulk import (no API credentials)

**Ashby**: Import the candidate CSV using Bulk CSV Import if enabled/authorized. Select create-only mode for genuinely new candidates. Map exactly one job identifier: actual Ashby Job ID, requisition ID (map to Job Consideration Job Title as documented), or exact job name. Unmap the unused job columns. Check downstream source/stage fields before import. Use the follow-up CSV separately only after confirming candidate identity, assignee, date, and existing follow-ups. Ashby does not natively bulk-import resumes, feed notes, or structured interview feedback through its candidate CSV; use the approved helper or your normal ATS workflow.

[Official Ashby CSV import guide](https://docs.ashbyhq.com/what-you-can-import-with-a-bulk-csv-import).

**Greenhouse**: In your authorized account, use Configure → Bulk Import → Candidates. Verify the current vendor template and map the candidate CSV's four fields, then map each job to the exact open job. If the CSV uploader instead requires its own downloaded spreadsheet, copy the reviewed rows into that template. The separate resumes ZIP can be provided to Greenhouse's resume-upload step, but Greenhouse matches the email it parses from each resume to the import spreadsheet. Verify every candidate-to-file association. Access depends on subscriptions/permissions; candidate creation can send compliance emails. This CSV does not attempt to choose a milestone or overwrite existing dispositions.

[Official Greenhouse bulk candidate import](https://support.greenhouse.io/hc/en-us/articles/360053674012-Bulk-import-candidates-from-spreadsheet).

**Other named profiles**: a provider-specific README, reviewed candidate mapping CSV and document mapping CSV guide the recovery. Their CSVs are mapping worksheets, not certified vendor-native templates.

**Generic**: The ZIP gives you a candidate review sheet, all field-level CSV exports, original documents, and full structured state. Map to your ATS's own template. No universal CSV/connector is guaranteed.

### 2. API connector (recommended for approved ATS admins)

The local helper uses Python 3.10+ **standard library only**. It is not an online service. After extracting the ZIP, open a terminal in that folder. On Windows:

```powershell
py recover.py plan workspace.json
py recover.py apply workspace.json
```

On macOS/Linux use `python3` instead of `py`.

- `plan` reads live ATS records, creates `ats-plan.json` and `ats-plan.review.csv` (spreadsheet-friendly IDs, actions, review reasons), and makes no recruiting-data writes.
- Review the proposed matches, candidate/app creation, stage moves, private notes and attachments. Credentials are prompted without echo or supplied via process environment variables; never entered in Lite, CSV/JSON, chat, or GitHub.
- `apply` recalculates the plan against the live ATS, checks for changes again after confirmation, and asks the operator to type `APPLY`. Only then does it make writes. It does not automatically retry requests with uncertain outcomes.
- A successful run saves `ats-plan.results.csv` with the verified candidate/application identifiers. The append-only `taotab-write-journal.jsonl` tracks started/verified operations, including partial runs. Retain it securely. If a write is uncertain, inspect the live ATS before continuing; do not remove a journal/lock to bypass it. Generate a new plan (new `--plan` filename) after resolving the earlier outcome. Mark each confirmed **record revision** reconciled in Lite manually.

Optional capabilities:

```powershell
py recover.py plan workspace.json --include-notes --include-files --allow-stage-moves --plan expanded.json
py recover.py apply workspace.json --plan expanded.json
```

Enable only the approved options. Stage changes may trigger ATS automation, including candidate emails. Turn off or otherwise account for these rules per your team's policy before running. Do not select `--allow-stage-moves` unless the job-specific stage mappings and baseline have been verified. Candidate/application creation can also trigger compliance workflows. Private notes require authorization; file visibility differs by ATS.

| Operation | Ashby | Greenhouse v3 |
|---|---|---|
| Match existing job and candidate/application | Exact internal ID or unique requisition ID; exact email and application relationship | Exact internal ID or unique requisition ID; exact email and application relationship |
| Create missing candidates/applications | `candidate.create` / `application.create` | `POST /v3/candidates` (includes application), or `POST /v3/applications` |
| Stage restore | Optional confirmed, non-terminal job stage; live stage must equal recorded baseline unless already at target | Optional confirmed non-terminal job stage; baseline passed as from_stage_id guard |
| Restore interview/feedback/note history | Optional private candidate note with original attribution, not a native scorecard or interview | Optional private application-linked candidate note, not a native scorecard or interview |
| Restore candidate files | Optional generic candidate file; review visibility | Optional admin-only other attachment on verified application; preserves existing resume/offer slots |
| Requisition creation/approval, roster, scheduling, hire/reject/offer actions, native scorecard restoration | Manual, supported by full export | Manual, supported by full export |

For safety, missing/ambiguous identities, mismatched baseline stages, terminal applications, archived records and current reconciled record revisions are not automatically overwritten. No fuzzy name/title matching, deletion, cross-job transfer, hiring, rejection, offer modification, or direct calendar invite is implemented.

#### Required permissions and reference docs

**Ashby**: organization-admin-approved API key with jobsRead, candidatesRead, candidatesWrite; interviewsRead when validating stage mappings. Private non-offer field access is needed to create/read private candidate notes. Set `ASHBY_API_KEY` in the shell if preferred. [Authentication](https://developers.ashbyhq.com/reference/authentication), [job list](https://developers.ashbyhq.com/reference/joblist), [candidate search](https://developers.ashbyhq.com/reference/candidatesearch), [candidate creation](https://developers.ashbyhq.com/reference/candidatecreate), [application create](https://developers.ashbyhq.com/reference/applicationcreate), [application stage change](https://developers.ashbyhq.com/reference/applicationchangestage), [private notes](https://developers.ashbyhq.com/reference/candidatecreatenote), [file upload](https://developers.ashbyhq.com/reference/candidateuploadfile).

**Greenhouse v3**: customer-built OAuth client credentials created by a Site Admin, not a legacy v1/v2 Harvest API key. v1/v2 no longer accept requests. Use `GREENHOUSE_CLIENT_ID` and `GREENHOUSE_CLIENT_SECRET` if preferred. Grant read scopes for jobs/candidates/applications, write for creating candidates/applications; optionally list/create notes and attachments and list job interview stages/move applications. Ensure that the integration system user has access to the involved jobs and private notes. [Auth](https://harvestdocs.greenhouse.io/docs/authentication), [candidate creation](https://harvestdocs.greenhouse.io/reference/post_v3-candidates), [application creation](https://harvestdocs.greenhouse.io/reference/post_v3-applications), [guarded stage move](https://harvestdocs.greenhouse.io/reference/post_v3-applications-id-move), [notes](https://harvestdocs.greenhouse.io/reference/post_v3-notes), [attachments](https://harvestdocs.greenhouse.io/reference/post_v3-attachments).

**Verification:** APIs were implemented from official provider docs and tested through synthetic transport mocks, not with any live ATS tenant. Run a small sandbox/pilot with an authorized admin and examine results before using real hiring data. No vendor endorsement or certified integration is implied.

## Developer maintenance

The app is dependency-free at runtime. `ats/recover.py`, `ats/README.txt`, and `ats/ui.js` are embedded into `index.html` so the ZIP can be generated offline. After editing `ats/expanded.py`, run `python ats/sync_connectors.py` to regenerate the standalone helper. After editing any embedded assets, run `python ats/sync_embed.py` from the Lite directory and re-run the package and connector tests.

```sh
npm install
npx playwright install chromium firefox webkit
npm test
npm run test:connectors
```

Run browser suites independently, with `BROWSER_ENGINE=firefox` or `BROWSER_ENGINE=webkit` to select the alternate engine. On PowerShell, set `$env:BROWSER_ENGINE="firefox"` first. `npm test` defaults to Chromium. See [QA.md](QA.md) for actual tested versions and limitations.


## Expanded provider support

See [ATS coverage matrix](ATS_COVERAGE.md) for all sixteen systems, supported operations, and source links. The extracted [helper instructions](ats/README.txt) include the required tenant configuration and credentials for each direct adapter. Workday and iCIMS use tenant-specific admin IDs. SAP and Oracle only update existing applications; ADP, UKG, Paylocity, Paradox and JazzHR are export/partner profiles. The implementation is tested using simulated contracts, not actual customer tenants. Run authorized sandbox validation before any live transfer.
