taoTAB ATS Recovery Package — Created by Kyle Byrd
=================================================
SENSITIVE: This ZIP is not encrypted. Extract it ONLY to approved access-controlled storage.
Retain an encrypted taoTAB state backup separately. Do not upload the whole ZIP to an ATS or GitHub.

QUICK START
1. Confirm the ATS is restored, pause outage edits, and appoint your reconciliation lead.
2. Review candidate-review.csv. No CSV row is proof a candidate is missing from the live ATS.
3. Choose ONE transfer method: the vendor bulk import workflow OR the optional API helper.
   Verify live candidates, jobs, permissions, duplicates, automation/email rules, and privacy first.
4. Check the actual results in the ATS, then mark confirmed local record revisions reconciled in Lite.

ARCHIVE CONTENTS
workspace.json: complete readable state, including attachment bytes; can also be reopened in taoTAB.
reports/: full CSV records and explicit IDs (no attachment contents), reconciliation list, and document index.
documents/: original bytes, names prefixed with local ID and revision.
candidate-review.csv: all candidates, their job, identifiers, local stage, and reasons to exclude from bulk import.
vendor files (if applicable): candidate-import-REVIEW-FIRST.csv for locally eligible NEW candidate rows;
  Ashby followup-REVIEW-FIRST.csv; Greenhouse resumes-REVIEW-FIRST.zip (candidate-linked resumes only).
All spreadsheet cells are escaped against formula injection. Job titles, sources, and stage names must
be mapped to their exact live ATS values. Never upload blindly; filter out candidates already in the ATS.
Archived/inactive or already reconciled candidates, existing IDs, ambiguous duplicate emails, missing identifiers, and (Greenhouse)
missing structured first/last names are omitted from candidate-import CSV and remain in review CSV.
Greenhouse resume matcher parses email inside each resume; filename alone does not match. Review every attachment.
Ashby CSV only handles structured records, not the candidate feed or resumes. Review follow-ups and assignees first.

OPTIONAL ATS API HELPER (requires approved local Python 3.10+; no extra libraries)
The HTML never connects online and never stores API secrets. The script is a separate admin tool.
On Windows, open a terminal in the extracted package folder (PowerShell or Command Prompt); run:
    py recover.py plan workspace.json
    py recover.py apply workspace.json
On macOS/Linux replace py with python3.
For additional optional private notes and candidate files, preview with:
    py recover.py plan workspace.json --include-notes --include-files --plan expanded-plan.json
    py recover.py apply workspace.json --plan expanded-plan.json
For explicit stage restoration (may run ATS automations including email), add --allow-stage-moves
when generating a plan. Requires a verified job-specific stage ID and, for existing applications, the
recorded baseline ATS stage ID. No auto hire/reject/offer or job transfers.
The plan reads live ATS data, makes NO ATS writes, and saves ats-plan.json. Open ats-plan.review.csv for a spreadsheet-friendly summary of actions, IDs and review items. Review the plan JSON too; it is the input for apply. Apply rechecks the live state and requires typing APPLY.
If anything changed, generate a fresh plan with a new --plan filename rather than overwriting.
Credentials are prompted without echo or read from env vars; never enter them into Lite or commit them.
An uncertain write stops the execution. Inspect the live ATS and taotab-write-journal.jsonl before retry.
Do not remove the journal or a stale lock to bypass an unresolved write. Only clear a stale lock after confirming no process is running and resolving previous writes. Keep one recovery operator per workspace.
Current revisions already marked reconciled are excluded from writes; related unreconciled records still use the verified mapping.
A successful apply also saves a .results.csv with the verified candidate/application IDs; the journal covers each verified write, including partial runs.
The helper does not automatically mark Lite records reconciled; verify each revision in the ATS first.
API connectors are implementation-tested with synthetic/mock data, NOT certified in your live tenant.
Use a sandbox and small approved pilot before using real candidate data.

ASHBY
Admin-authorized API key with jobsRead, candidatesRead, candidatesWrite; interviewsRead if using stage mapping.
Private notes also require private non-offer field access; confirm candidate file visibility before opting in.
ASHBY_API_KEY environment variable optional. API references:
https://developers.ashbyhq.com/reference/authentication
https://docs.ashbyhq.com/what-you-can-import-with-a-bulk-csv-import
For bulk import, map the Requisition ID to Job Consideration Job Title as documented when IDs are used;
map only one matching job identifier (prefer the real Ashby Job ID when available and unmap the others), set create-only for new candidate CSV, and review before committing.

GREENHOUSE
Use customer-built Harvest v3 OAuth credentials from your Site Admin (v1/v2 retired).
GREENHOUSE_CLIENT_ID and GREENHOUSE_CLIENT_SECRET optional; otherwise prompted.
Authorize list jobs, candidates, applications; create candidates and applications; optional list/create private
notes and attachments; optional list job interview stages and move applications.
https://harvestdocs.greenhouse.io/docs/authentication
https://support.greenhouse.io/hc/en-us/articles/360053674012-Bulk-import-candidates-from-spreadsheet
Map First name, Last name, Email and Job against the vendor's current template and open jobs. Bulk import
availability depends on your plan/permissions. Candidate creation or stage moves may trigger compliance emails or rules.
The API copies candidate files as admin-only 'other' attachments, preserving existing resume/offer slots.

OTHER ATS
Use the generic exports and original documents as your mapping source. No claim of a universal import schema.
Native scorecards, interview scheduling, hiring decisions, req creation/approval, users, and role assignments remain manual.
