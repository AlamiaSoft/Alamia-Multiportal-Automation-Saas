# Discovery Analysis Report — `visa.vfsglobal.com`

## 1. Session & Redaction Summary
- **Package ID:** `pkg_sess_1796037754534`
- **Start URL:** `https://visa.vfsglobal.com/pak/en/nld/login`
- **Capture Window:** `2026-11-30T11:22:34.534Z` → `2026-11-30T11:26:41.947Z`
- **Redaction Status:** `redacted` (Policy v`1.0.0`, `116` fields redacted)
- **Observed Counts:** `38` actions, `70` network events, `16` correlations

## 2. Inferred Workflow State Graph
- `Anonymous` → `Authenticated` *(confidence: 0.85)*
- `Authenticated` → `Availability / Data Query` *(confidence: 0.85)*
- `Availability / Data Query` → `Payment Checkpoint (Manual Stop)` *(confidence: 1.00)*

## 3. Auth, Cookie & CSRF Dependencies
- **`Var:auth:authorization`** (kind: `auth`, confidence: `0.94`) — consumed by 1 endpoint(s): `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`Var:auth:authorize`** (kind: `auth`, confidence: `0.94`) — consumed by 18 endpoint(s): `POST /appointment/application`, `GET /master/center/nld/pak/en-US`, `GET /configuration/fields/nld/pak/NISL`, `GET /master/visacategory/nld/pak/NISL/en-US`, `GET /master/subvisacategory/nld/pak/NISL/Default_Netherlands_Pakistan/en-US`, `POST /appointment/CheckIsSlotAvailable`, `GET /vas/vasbyvac/nld/pak/NISL`, `GET /master/gender/en-US`

## 4. Non-Static API Endpoint Inventory
| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/user/login` | `200` | — | `captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password` | `FailedAttemptCount`, `IsLoginCapturePassportOCREnabled`, `PasswordExpirydays`, `accessToken`, `accountLockHours`, `authenticatorEnable` |
| `GET` | `/dev/spaces/xxg4p8gt3sg6/environments/master/entries` | `200` | `Var:auth:authorization` | — | `includes`, `items`, `limit`, `skip`, `sys`, `total` |
| `POST` | `/cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.8498883642727184:1796034637:i1sOLkNKTjlqOysYLnjTIVMqJ-uogUsU29VKmxpmd6Y/a629796ebb9f4b13` | `200` | — | — | `i`, `n` |
| `POST` | `/cdn-cgi/rum` | `204` | — | `bi`, `eventType`, `location`, `n`, `nt`, `pageloadId` | — |
| `POST` | `/appointment/application` | `200` | `Var:auth:authorize` | `countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken` | `data`, `error` |
| `GET` | `/master/center/nld/pak/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/configuration/fields/nld/pak/NISL` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/nld/pak/NISL/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/nld/pak/NISL/Default_Netherlands_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/CheckIsSlotAvailable` | `200` | `Var:auth:authorize` | `countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode` | `earliestDate`, `earliestSlotLists`, `error` |
| `GET` | `/vas/vasbyvac/nld/pak/NISL` | `200` | `Var:auth:authorize` | — | `data`, `error` |
| `GET` | `/master/gender/en-US` | `200` | `Var:auth:authorize` | — | `error`, `genders` |
| `GET` | `/master/nationality/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/applicants` | `200` | `Var:auth:authorize` | `applicantList`, `centerCode`, `countryCode`, `feeEntryTypeCode`, `feeExemptionDetailsCode`, `feeExemptionTypeCode` | `applicantList`, `error`, `status`, `urn` |
| `POST` | `/appointment/fees` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode`, `urn` | `additionalFee`, `center`, `country`, `error`, `feeDetails`, `mission` |
| `POST` | `/appointment/calendar` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `fromDate`, `loginUser`, `missionCode`, `payCode` | `calendars`, `center`, `error`, `mission`, `visacategory` |
| `POST` | `/appointment/saveuseractionaudit` | `200` | `Var:auth:authorize` | `action`, `centerCode`, `countryCode`, `eadAppointmentDetail`, `firstEarliestSlotDate`, `ipAddress` | `error`, `isSavedSuccess` |
| `POST` | `/appointment/timeslot` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `loginUser`, `missionCode`, `slotDate`, `urn` | `center`, `date`, `error`, `mission`, `slots`, `visacategory` |
| `POST` | `/vas/mapvas` | `200` | `Var:auth:authorize` | `applicants`, `countrycode`, `loginuser`, `missioncode`, `urn` | `amount`, `currency`, `error`, `urn` |
| `GET` | `/consentmanager-settings/0f1f48b5-2d1c-4db6-b608-3788fc2ccd6c/c49c0d50-1435-46a3-bb7b-3db2cfd7d7b5-active.json` | `200` | — | — | `confirmationId`, `dataElements`, `identifierId`, `manualTrigger`, `preferences`, `receiptApiEndpoint` |
| `POST` | `/request/v1/consentreceipts` | `200` | — | `dsDataElements`, `identifier`, `purposes`, `requestInformation` | `receipt` |
| `POST` | `/appointment/schedule` | `200, 409, 429` | `Var:auth:authorize` | `CanVFSReachoutToApplicant`, `TnCConsentAndAcceptance`, `allocationId`, `aurn`, `centerCode`, `countryCode` | `code`, `description` |
| `POST` | `/log/create` | `200` | `Var:auth:authorize` | `countryCode`, `endPoint`, `errorCode`, `errorDescription`, `languageCode`, `loginUser` | `_root` |
| `POST` | `/user/logout` | `200` | `Var:auth:authorize` | `countryCode`, `missionCode`, `username` | `code`, `error`, `message` |

## 5. Reconstructed Workflow Steps (`WorkflowSpec`)
- **`step_01_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_02_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /user/login`
- **`step_03_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Start New Booking — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_04_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Netherlands Islamabad — `GET /configuration/fields/nld/pak/NISL`
- **`step_05_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): Tourist — `POST /appointment/CheckIsSlotAvailable`
- **`step_06_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `GET /vas/vasbyvac/nld/pak/NISL`
- **`step_07_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Save — `POST /appointment/applicants`
- **`step_08_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_10_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): December 1, 2026 — `POST /appointment/timeslot`
- **`step_11_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_13_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Pay Online — `POST /request/v1/consentreceipts`
- **`step_14_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.95`): [AUTO] Payment checkpoint detected
- **`step_15_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Continue — `POST /appointment/schedule`
