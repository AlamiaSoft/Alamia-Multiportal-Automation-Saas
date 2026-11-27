# Discovery Studio — Post-Capture Validation & Readiness Report

**Date:** 2026-11-27  
**Branch:** `feat/discovery-extension-mvp`  
**Scope:** Validation of Discovery Studio (Chrome MV3 Extension + Workflow Analyzer) across real VFS Japan and VFS Austria captures, prior to TravelDocs USA capture and broader workflow rollout.  
**Decision:** **READY FOR BROADER WORKFLOW CAPTURE** (with 2 minor known limitations documented below; do not begin Python execution-engine or Laravel work until TravelDocs USA is captured and contracts-v1 is finalized).

---

## 1. Resolution of Previous Analyzer Exit Code 1

- **Root Cause Identified:** In the previous shell run, `reconstruct.py` itself succeeded (`exit 0`, validated both `DiscoveryPackage` and `WorkflowSpec`, and wrote `analysis-report.md` and `workflow-spec.json`). The overall shell command returned `exit 1` solely because of a PowerShell double-quote escaping `SyntaxError` in the trailing inline `python -c` summary one-liner (`f'  [{a["type"]}] ...'`).
- **Independent Verification (Clean Output Directory):**
  - Re-ran `reconstruct.py` standalone from a fresh temp directory (`%TEMP%\alamia-clean-run-aut`) against `alamia-discovery-sess_1795776504873.discovery-package.json`:
  - **Actual Process Exit Code:** `0`
  - **Outputs Generated & Schema-Validated:** `analysis-report.md` (5,556 bytes), `workflow-spec.json` (5,511 bytes).

---

## 2. Evidence-Backed VFS Japan vs. VFS Austria Comparison

Verified directly from `pkg_sess_1795774205768` (Japan: `34` actions, `71` network events, `14` correlations) and `pkg_sess_1795776504873` (Austria: `17` actions, `31` network events, `5` correlations).

### 2.1 Shared Transport / API Layer (Verified Identical)
- **API Host:** `https://lift-api.vfsglobal.com` (16/16 authenticated calls on Austria; 25/25 on Japan).
- **Auth & Authorization Lifecycle:**
  - `POST /user/login` — **identical request schema** (`captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password`, `username`) + custom headers `blackcarpet`, `clientsource`, `route`.
  - Authenticated requests use custom header **`authorize`** (plus `clientsource`, `route`), NOT standard `Authorization` (which is only used by VFS's Contentful CMS host `d2ab400qlgxn2g.cloudfront.net`).
- **Master Data & Slot Search Lifecycle (Verified Identical Schemas):**
  - `POST /appointment/application` (`countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken`)
  - `GET /master/center/{mission}/{country}/en-US`
  - `GET /configuration/fields/{mission}/{country}/{vac}`
  - `GET /master/visacategory/{mission}/{country}/{vac}/en-US`
  - `GET /master/subvisacategory/{mission}/{country}/{vac}/{cat}/en-US`
  - `POST /appointment/CheckIsSlotAvailable` (`countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode`, `visaCategoryCode` → `earliestDate`, `earliestSlotLists`, `error`)
  - `POST /appointment/applicants` (identical 14-key request schema → `urn`, `status`, `applicantList`)
  - `POST /appointment/fees` (identical 6-key request schema → `feeDetails`, `additionalFee`)

### 2.2 Observed Route-Specific Differences & Unverified Gaps
| Area | VFS Japan (`jpn/pak`) | VFS Austria (`aut/pak`) | Classification |
| :--- | :--- | :--- | :--- |
| **Route Identity & Centers** | `mission=jpn`, `country=pak`, VAC `JPIA`, category `JAPC` | `mission=aut`, `country=pak`, VACs `AUTVACLHE`, `AVACISB`, category `Default_Austria_Pakistan` | **Route Config** |
| **OTP Endpoint (`POST /appointment/applicantotp`)** | 6 request keys (`OTP`, `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode`) | Adds 3 CAPTCHA keys (`captcha_api_key`, `captcha_version`, `hcaptcha_api_key`) | **Route Config + Adapter Hook** (`otp.requires_captcha`) |
| **Error / Rate-Limit Behavior** | Observed HTTP `409` on `/appointment/CheckIsSlotAvailable` and `/appointment/applicants` | Only HTTP `200` observed | **Partially Observed** — session-expiration (`401`) and lockout handling NOT yet observed on either route |
| **Post-OTP Stages** | Captured through `/appointment/calendar`, `/appointment/timeslot`, `/vas/mapvas`, `/request/v1/consentreceipts`, `/appointment/schedule`, and Payment Gateway stop (`PG-Component/Payment/PXP`, `payments.kalixa.com`) | Stopped at `POST /appointment/applicantotp` (Generate OTP) | **Unverified on Austria** — do not assume Austria's post-OTP payment/VAS flow matches Japan until captured |

### 2.3 Shared Adapter Recommendation
- **Shared `VFSAdapter` (Transport & Core Lift API):** Justified by evidence for `/user/login`, `authorize` header lifecycle, `/master/*`, `/configuration/fields/*`, `/appointment/CheckIsSlotAvailable`, `/appointment/applicants`, `/appointment/fees`.
- **Route-Specific Config (`routes/vfs-japan/`, `routes/vfs-austria/`):** `mission_code`, `country_code`, `vac_codes`, `category_codes`, `otp.requires_captcha`.
- **Route-Specific Adapter Hooks Still Needed:** Pre-OTP CAPTCHA hook (Austria), post-OTP VAS/payment gateway handoff hook (varies by country processor).

---

## 3. Redaction Quality & Leak Audit

### 3.1 Breakdown of Austria's `204` Redacted Fields
| Category | Count | Details |
| :--- | :---: | :--- |
| Request/Response Headers | `23` | `req:authorization` (8), `req:authorize` (15) → `"[REDACTED]"` |
| Request Payload Schema Fields | `28` | `password`, `OTP`, `captcha_api_key`, `hcaptcha_api_key`, `siteToken`, `visaToken`, `passportNumber`, `dateOfBirth`, `emailId`, `firstName`, `addressline1/2`, `nationalId`, `pincode`, etc. |
| Response Payload Schema Fields | `149` | `accessToken`, `taResetPWDToken`, `emailId`, `passportNumber` — **PLUS over-redacted boolean/numeric feature flags** (see 3.3) |
| Content-Script Form Inputs | `4` | Masked password/email/PII inputs (`value_redacted: true`) |
| **Total** | **`204`** | **0 raw credentials, 0 OTPs, 0 cookies, 0 JWTs, 0 real user emails leaked** |

### 3.2 Leak & Repository Hygiene Scan
- **JWT / Bearer / Password / Cookie Leaks:** `0` across both Japan and Austria packages.
- **Email-like Pattern Check:** Only `1` match in each package — VFS Global's own `<input placeholder="jane.doe@email.com">` UI label (synthetic placeholder, not operator PII).
- **ASP.NET Cookieless Session Path Token:** Caught `2` raw path tokens in the earlier Japan export (`/iCheckout/(S(...))/`), scrubbed from saved repo artifacts (`0` matches in `domains/visa-appointments/research/vfs-japan/*`), and patched in `sanitizer.ts` (`strip_path_session_tokens`).
- **Git Hygiene:** `git ls-files` verified **0** `.har` files and **0** raw `*.discovery-package.json` captures committed.

### 3.3 Over-Redaction Defect Found & Fixed
- **Defect:** `inferRedactedSchema` previously tested `classifySensitiveInput(keyHint)` *before* checking `typeof val`, turning harmless boolean/numeric feature flags (`isOTPEnabled: true`, `OTPRegenerateCoolingSeconds: 60`, `isPassportModuleEnabled: false`) into `"redacted_string"`.
- **Fix Applied:** Updated [`sanitizer.ts`](../../apps/discovery-studio/extension/redaction/sanitizer.ts) to preserve `"boolean"` and non-secret `"number"` types in payload schemas while continuing to redact all sensitive strings and numeric secrets (`otp`, `pin`, `cvv`, `card`, `phone`, `passport`, `ssn`). Verified with new unit test in `discovery-studio.test.mjs`.

---

## 4. Automatic OTP Checkpoint Detection Validation

- **Observed Evidence (VFS Austria):** `act_016` on `https://visa.vfsglobal.com/pak/en/aut/your-details` emitted `type: "human_checkpoint"`, `operator_note: "[AUTO] OTP / MFA verification checkpoint detected"`, reconstructed as `step_07_otp_verification` with `execution_mode: "human_in_the_loop"` and `confidence: 0.95`.
- **Policy Compliance:** Strictly modeled as a human-in-the-loop pause; zero OTP interception or MFA bypass logic exists.
- **False-Positive & Positive Test Coverage:** Extracted pure detector [`capture/milestone-detector.ts`](../../apps/discovery-studio/extension/capture/milestone-detector.ts) with explicit `rationale` (`otp_input_present` / `otp_context_keyword`) and added unit tests verifying:
  - Positive detection when OTP input/signals appear.
  - Zero false positives on normal applicant forms or pages containing substrings like `"adopt"` / `"prototype"`.

---

## 5. TravelDocs USA — Independent Discovery Target Prerequisites

TravelDocs USA (CGI Federal / USTravelDocs / AVITS / AIS depending on mission) must **not** be assumed to share VFS Global's Lift REST API architecture.

- **Independent Identity:** Provider `traveldocs` (separate from `vfs` and `gvc`), route `traveldocs-pk-us` (or exact origin → `US` country code).
- **Capture Prerequisites:**
  1. Reload updated **Alamia Discovery Studio** extension in `chrome://extensions` (includes over-redaction fix, `/(S(...))/` path redaction, `allFrames: true`, and auto-checkpoint detection).
  2. Tag session explicitly: `traveldocs-usa, pilot, sanitized`.
  3. Capture from official login URL through security questions / MFA / MRV receipt / calendar screen (stopping before irreversible scheduling or payment).
  4. Expect server-rendered HTML forms, cookie/CSRF sessions, or Salesforce Aura endpoints — do not assume JSON REST responses.

---

## 6. Readiness Verdict & Known Limitations

| Area | Status | Notes |
| :--- | :--- | :--- |
| MV3 Extension (`chrome.debugger`, multi-tab, `allFrames`, auto-checkpoints) | **Implemented & Tested** | `tsc --noEmit` 0 errors; `npm test` 5/5 pass |
| Redaction Engine & Fail-Closed Guard | **Implemented & Tested** | Over-redaction fixed; `0` secret leaks on real VFS captures |
| Workflow Analyzer (`reconstruct.py` + `analyzers.py` + `report.py`) | **Implemented & Tested** | Clean-run exit code `0`; `test_analyzer.py` 5/5 pass |
| Contract Suite (`DiscoveryPackage`, `WorkflowSpec`) | **Implemented & Tested** | `validate_contracts.py` 7/7 pass |
| **Known Limitations** | **Tracked** | (1) DOM snapshots & screenshots on checkpoints not yet wired into CDP capture (empty arrays today). (2) `401` session-expiration recovery not yet observed in live captures. (3) Remaining 4 schemas (`AutomationDomain`, `PortalContext`, `ExecutionTask`, `WorkerContract`) still pending `feat/contracts-v1`. |

**Recommendation:** **READY FOR BROADER WORKFLOW CAPTURE** — proceed with capturing **TravelDocs USA** as an independent portal target, then finalize `feat/contracts-v1` before touching the Python execution engine.
