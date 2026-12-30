# ATS recovery coverage · taoTAB Lite

Created by Kyle Byrd • [TAOMAXXING](https://taomaxxing.substack.com/)

## Which ten ATS platforms?

The **November 2026 US direct-employer job-posting sample** compiled by Aspen Tech Labs (reported by [Job Board Doctor on December 24, 2026](https://www.jobboarddoctor.com/2026/12/24/top-ats-systems-2026-job-postings-employers/)) is the prioritization sample, not a census of employer installations or global market share. Different samples rank ATSs differently. For example, the [Jobscan analysis](https://www.jobscan.co/blog/Fortune-500-use-applicant-tracking-systems/) emphasizes Greenhouse, Workday, Lever and iCIMS in its wider company sample. This release covers the posting-sample top ten plus popular modern systems and the specifically requested JazzHR.

| Rank in sample | ATS | Share | Recovery path in Lite |
|---:|---|---:|---|
| 1 | Workday | 17% | SOAP: new candidate + application, optional documents |
| 2 | iCIMS | 8.4% | Candidate and workflow API, active status changes |
| 3 | ADP | 5.2% | Export/approved Marketplace integration |
| 4 | Oracle Recruiting Cloud | 4.3% | Existing applications only, phase/state moves and optional documents |
| 5 | UKG Pro | 3.7% | Export/approved integration |
| 6 | SAP SuccessFactors | 3.1% | Existing applications only, active status changes |
| 7 | Paylocity | 2.9% | Export/approved integration |
| 8 | Paradox | 2.7% | Export; use underlying ATS as system of record |
| 9 | Greenhouse | 2.7% | Harvest v3: candidate, application, stage, private history and files |
| 10 | SmartRecruiters | 2.5% | Candidate/application, active status, optional generic files |

Additional: Ashby, Lever, Workable, BambooHR, Teamtailor, JazzHR. 16 named profiles plus generic.

## Implemented capability matrix

These are **developer-ready local recovery adapters**, not vendor-certified integrations. No actual ATS tenants, credentials or live candidate data were available, so the QA uses synthetic mock contracts, including read-only planning, explicit approval, verified responses, duplicate handling and export integrity. Require an authorized sandbox smoke test on the organization's actual schema, API version, credentials and automation rules before live use.

| Provider | New candidate + application | Existing active stage/status | Private history as note | Additional documents | Conditions / authoritative developer source |
|---|---|---|---|---|---|
| Ashby | Yes | Yes | Yes | Yes | [Ashby API](https://developers.ashbyhq.com/reference) |
| Greenhouse | Yes | Yes | Yes | Yes | [Harvest API v3](https://harvestdocs.greenhouse.io/) |
| Workday | New person only | No | No | Candidate-level, opt-in admin category | [Recruiting v45.2 WSDL](https://community.workday.com/sites/default/files/file-hosting/productionapi/Recruiting/v45.2/Recruiting.wsdl); authorized ISU, true open req, approved active stage. No arbitrary Move_Candidate; does not append an application to an existing person. |
| iCIMS | Yes | Yes | No | No | [Profiles](https://developer-community.icims.com/applications/applicant-tracking/profiles-api), [search](https://developer-community.icims.com/applications/applicant-tracking/search-api), [workflows](https://developer-community.icims.com/applications/applicant-tracking/workflows-api); authorized tenant-specific OAuth and folder/status mapping. |
| Lever | Yes, posting-scoped opportunity | Yes | Secret note, no follower notification | Yes | [Lever API](https://hire.lever.co/developer/documentation); authorized actor + region. Multi-posting/ambiguous records skipped. |
| Workable | Yes, job-scoped candidate | Yes | Restricted comments | Restricted comment attachment | [Candidate create](https://workable.readme.io/reference/job-candidates-create), [comments](https://workable.readme.io/reference/comment-on-candidate), [files](https://workable.readme.io/reference/candidate-files); approved member/token. |
| BambooHR | Yes, default status | Yes, existing only | No | No | [ATS API](https://documentation.bamboohr.com/reference/applicant-tracking); configured active status IDs and job-required fields. |
| SmartRecruiters | Yes, default status | Yes | No | Generic file | [Candidate API](https://developers.smartrecruiters.com/reference/candidatesaddtojob-1), [status](https://developers.smartrecruiters.com/reference/candidatesstatusupdate-1); tenant key, job-specific application. |
| Teamtailor | Yes | Yes | No | No | [JSON:API](https://docs.teamtailor.com/), regional API and 20261106 version. No externally hosted attachments. |
| SAP SuccessFactors | No | Yes, existing non-anonymized application only | No | No | [Candidate](https://help.sap.com/docs/successfactors-platform/sap-successfactors-api-reference-guide-odata-v2/candidate-and-candidatebackground) and [OData business rules](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/odata-and-rules); templates, consent and statuses vary. Native create exists, but Lite does not fabricate required fields or consent. |
| Oracle Recruiting Cloud | No | Yes, existing confirmed application only | No | Opt-in admin category | [Candidate API](https://docs.oracle.com/en/cloud/saas/human-resources/farws/api-recruiting-candidates.html), [job application API](https://docs.oracle.com/en/cloud/saas/human-resources/farws/api-recruiting-job-applications.html); explicit numeric IDs and approved process phase/state. Public candidate creation is distinct from authorized application creation. |
| ADP | Export | Export | Export | Export | [Recruiting Management API](https://developers.adp.com/articles/preview/guide-about-this-api-0?chapter=2) documents create/update behind Marketplace setup; [WFN catalog](https://developers.adp.com/articles/guides/adp-workforce-now-api-catalog) offers narrower recruiting scope. [Recruiting attachment API](https://developers.adp.com/articles/preview/guide-upload-recruiting-document-api-guide-for-adp-recruiting-management-0) is Marketplace-enabled. ADPRM status writes use an externally mapped candidate/requisition pair (not an application item ID), may return success without applying a status, and require Marketplace configuration/mTLS. Confirm unique mappings, readback, product and permissions in an authorized tenant before implementing. Do not use hire/onboarding endpoints. |
| UKG Pro | Export | Export | Export | Export | [UKG Compose](https://developer.ukg.com/proplatform/docs/form-triggers) documents recruiting workflows; tenant-approved write contract/setup needed. |
| Paylocity | Export | Export | Export | Export | [Developer portal](https://developer.paylocity.com/integrations/docs/using-developer-portal); no generally available candidate/application write contract verified. |
| Paradox | Export | Export | Export | Export | Often a conversational layer; select underlying ATS to recover system-of-record fields. Verify the specific customer's implementation. |
| JazzHR | Export | Export | Export | Export | [Partner Apply API](https://apidoc.jazzhrapis.com/custom-apply/) can submit applications; approved partner credentials and job-specific screening answers required. No safe documented partner duplicate lookup verified; [legacy API](https://www.resumatorapi.com/v1/) requires authorized access to complete contract verification. |

## What still needs manual reconciliation?

Final dispositions, offers and hires; approvals and requisition creation; scorecards as native scorecards; interview/meeting creation; feedback and candidate notes where private note behavior is not verified; all provider-specific fields absent from Lite; restricted or ambiguous candidates, jobs, statuses and documents. Unsupported data is retained in the package, not silently dropped. All candidate-import CSVs are **review-first**, and except for the documented Ashby/Greenhouse mappings are worksheets rather than certified import formats. Do not upload the entire ZIP to an ATS.

A tenant administrator or implementation partner can use the per-profile mapping and document index to create the import or middleware mapping for a restricted provider. For an integration using a third-party unified API, verify contractual permission, data residency, retention, costs, and recruiting write coverage before transmitting applicant data to it. The standalone release has no such dependency.
