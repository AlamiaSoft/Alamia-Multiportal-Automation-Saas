# Discovery Analysis Report — `visa.vfsglobal.com`

## 1. Session & Redaction Summary
- **Package ID:** `pkg_sess_1795781102130`
- **Start URL:** `https://visa.vfsglobal.com/pak/en/nld/login`
- **Capture Window:** `2026-11-27T12:05:02.130Z` → `2026-11-27T12:08:05.286Z`
- **Redaction Status:** `redacted` (Policy v`1.0.0`, `100` fields redacted)
- **Observed Counts:** `28` actions, `97` network events, `10` correlations

## 2. Inferred Workflow State Graph
- `Anonymous` → `Authenticated` *(confidence: 0.85)*
- `Authenticated` → `Payment Checkpoint (Manual Stop)` *(confidence: 1.00)*

## 3. Auth, Cookie & CSRF Dependencies
- **`Var:auth:authorization`** (kind: `auth`, confidence: `0.94`) — consumed by 1 endpoint(s): `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`Var:auth:authorize`** (kind: `auth`, confidence: `0.94`) — consumed by 16 endpoint(s): `POST /appointment/application`, `GET /configuration/fields/nld/pak/NKAR`, `GET /master/nationality/en-US`, `GET /master/subvisacategory/nld/pak/NKAR/Default_Netherlands_Pakistan/en-US`, `GET /master/center/nld/pak/en-US`, `GET /master/visacategory/nld/pak/NKAR/en-US`, `POST /appointment/CheckIsSlotAvailable`, `GET /vas/vasbyvac/nld/pak/NKAR`

## 4. Non-Static API Endpoint Inventory
| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/cdn-cgi/challenge-platform/h/g/c/a610ffa27a715b2e` | `200` | — | `secondaryToken`, `sitekey` | — |
| `POST` | `/g/collect` | `204` | — | `_et`, `en`, `ep.actual_currency`, `ep.application_centre`, `ep.application_number`, `ep.appointment_type` | — |
| `POST` | `/user/login` | `200` | — | `captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password` | `FailedAttemptCount`, `IsLoginCapturePassportOCREnabled`, `PasswordExpirydays`, `accessToken`, `accountLockHours`, `authenticatorEnable` |
| `POST` | `/cdn-cgi/challenge-platform/h/g/c/a61100150fc55b2e` | `200` | — | `secondaryToken`, `sitekey` | — |
| `GET` | `/dev/spaces/xxg4p8gt3sg6/environments/master/entries` | `200` | `Var:auth:authorization` | — | `includes`, `items`, `limit`, `skip`, `sys`, `total` |
| `POST` | `/cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.6703180607841424:1795778732:jXw4m4HQinKsfvG-djUFnNg5aeIvf8QhDck4IUGMe6I/a610de4a2f0f2704` | `200` | — | — | `i`, `n` |
| `POST` | `/cdn-cgi/rum` | `204` | — | `bi`, `eventType`, `location`, `n`, `nt`, `pageloadId` | — |
| `POST` | `/rmkt/collect/11474436140/` | `200` | — | — | — |
| `POST` | `/ccm/collect` | `200` | — | — | — |
| `POST` | `/appointment/application` | `200` | `Var:auth:authorize` | `countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken` | `data`, `error` |
| `GET` | `/configuration/fields/nld/pak/NKAR` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/nationality/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/nld/pak/NKAR/Default_Netherlands_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/center/nld/pak/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/visacategory/nld/pak/NKAR/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/CheckIsSlotAvailable` | `200` | `Var:auth:authorize` | `countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode` | `earliestDate`, `earliestSlotLists`, `error` |
| `GET` | `/vas/vasbyvac/nld/pak/NKAR` | `200` | `Var:auth:authorize` | — | `data`, `error` |
| `GET` | `/master/gender/en-US` | `200` | `Var:auth:authorize` | — | `error`, `genders` |
| `POST` | `/appointment/applicants` | `200` | `Var:auth:authorize` | `applicantList`, `centerCode`, `countryCode`, `feeEntryTypeCode`, `feeExemptionDetailsCode`, `feeExemptionTypeCode` | `applicantList`, `error`, `status`, `urn` |
| `POST` | `/appointment/fees` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode`, `urn` | `additionalFee`, `center`, `country`, `error`, `feeDetails`, `mission` |
| `POST` | `/appointment/calendar` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `fromDate`, `loginUser`, `missionCode`, `payCode` | `calendars`, `center`, `error`, `mission`, `visacategory` |
| `POST` | `/appointment/saveuseractionaudit` | `200` | `Var:auth:authorize` | `action`, `centerCode`, `countryCode`, `eadAppointmentDetail`, `firstEarliestSlotDate`, `ipAddress` | `error`, `isSavedSuccess` |
| `POST` | `/appointment/timeslot` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `loginUser`, `missionCode`, `slotDate`, `urn` | `center`, `date`, `error`, `mission`, `slots`, `visacategory` |
| `POST` | `/vas/mapvas` | `200` | `Var:auth:authorize` | `applicants`, `countrycode`, `loginuser`, `missioncode`, `urn` | `amount`, `currency`, `error`, `urn` |
| `GET` | `/consentmanager-settings/0f1f48b5-2d1c-4db6-b608-3788fc2ccd6c/c49c0d50-1435-46a3-bb7b-3db2cfd7d7b5-active.json` | `200` | — | — | `confirmationId`, `dataElements`, `identifierId`, `manualTrigger`, `preferences`, `receiptApiEndpoint` |
| `POST` | `/request/v1/consentreceipts` | `200` | — | `dsDataElements`, `identifier`, `purposes`, `requestInformation` | `receipt` |
| `POST` | `/appointment/schedule` | `200` | `Var:auth:authorize` | `CanVFSReachoutToApplicant`, `TnCConsentAndAcceptance`, `allocationId`, `aurn`, `centerCode`, `countryCode` | `DigitalSignature`, `IsAppointmentBooked`, `IsPG2Enabled`, `IsPaymentRequired`, `RequestRefNo`, `TokenExpiryDate` |
| `GET` | `/PG-Component/Payment/PXP` | `200` | — | — | — |

## 5. Reconstructed Workflow Steps (`WorkflowSpec`)
- **`step_01_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_02_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /user/login`
- **`step_03_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_04_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /user/login`
- **`step_05_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.91`): Start New Booking — `POST /rmkt/collect/11474436140/`
- **`step_06_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.91`): Continue — `GET /vas/vasbyvac/nld/pak/NKAR`
- **`step_07_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Save — `POST /appointment/applicants`
- **`step_08_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `POST /rmkt/collect/11474436140/`
- **`step_09_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.91`): Continue — `POST /g/collect`
- **`step_10_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Continue — `POST /vas/mapvas`
- **`step_11_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Pay Online — `POST /request/v1/consentreceipts`
- **`step_12_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.95`): [AUTO] Payment checkpoint detected
- **`step_13_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Continue — `POST /appointment/schedule`
- **`step_14_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.6`): Payment Checkpoint
