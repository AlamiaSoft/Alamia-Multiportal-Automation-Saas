# Discovery Analysis Report — `visa.vfsglobal.com`

## 1. Session & Redaction Summary
- **Package ID:** `pkg_sess_1795776504873`
- **Start URL:** `https://visa.vfsglobal.com/pak/en/aut/login`
- **Capture Window:** `2026-11-27T10:48:24.873Z` → `2026-11-27T10:51:12.853Z`
- **Redaction Status:** `redacted` (Policy v`1.0.0`, `204` fields redacted)
- **Observed Counts:** `17` actions, `31` network events, `5` correlations

## 2. Inferred Workflow State Graph
- `Anonymous` → `Authenticated` *(confidence: 0.85)*
- `Authenticated` → `Human Checkpoint (OTP/CAPTCHA)` *(confidence: 0.90)*

## 3. Auth, Cookie & CSRF Dependencies
- **`Var:auth:authorization`** (kind: `auth`, confidence: `0.94`) — consumed by 1 endpoint(s): `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`Var:auth:authorize`** (kind: `auth`, confidence: `0.94`) — consumed by 14 endpoint(s): `POST /appointment/application`, `GET /master/center/aut/pak/en-US`, `GET /configuration/fields/aut/pak/AUTVACLHE`, `GET /master/visacategory/aut/pak/AUTVACLHE/en-US`, `GET /master/subvisacategory/aut/pak/AUTVACLHE/Default_Austria_Pakistan/en-US`, `POST /appointment/CheckIsSlotAvailable`, `GET /configuration/fields/aut/pak/AVACISB`, `GET /master/visacategory/aut/pak/AVACISB/en-US`

## 4. Non-Static API Endpoint Inventory
| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/user/login` | `200` | — | `captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password` | `FailedAttemptCount`, `IsLoginCapturePassportOCREnabled`, `PasswordExpirydays`, `accessToken`, `accountLockHours`, `authenticatorEnable` |
| `GET` | `/dev/spaces/xxg4p8gt3sg6/environments/master/entries` | `200` | `Var:auth:authorization` | — | `items`, `limit`, `skip`, `sys`, `total` |
| `POST` | `/cdn-cgi/rum` | `204` | — | `bi`, `eventType`, `location`, `n`, `nt`, `pageloadId` | — |
| `POST` | `/appointment/application` | `200` | `Var:auth:authorize` | `countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken` | `data`, `error` |
| `GET` | `/master/center/aut/pak/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/configuration/fields/aut/pak/AUTVACLHE` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/aut/pak/AUTVACLHE/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/aut/pak/AUTVACLHE/Default_Austria_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/CheckIsSlotAvailable` | `200` | `Var:auth:authorize` | `countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode` | `earliestDate`, `earliestSlotLists`, `error` |
| `GET` | `/configuration/fields/aut/pak/AVACISB` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/aut/pak/AVACISB/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/aut/pak/AVACISB/Default_Austria_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/vas/vasbyvac/aut/pak/AVACISB` | `200` | `Var:auth:authorize` | — | `data`, `error` |
| `GET` | `/master/nationality/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/applicants` | `200` | `Var:auth:authorize` | `applicantList`, `centerCode`, `countryCode`, `feeEntryTypeCode`, `feeExemptionDetailsCode`, `feeExemptionTypeCode` | `applicantList`, `error`, `status`, `urn` |
| `POST` | `/appointment/fees` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode`, `urn` | `additionalFee`, `center`, `country`, `error`, `feeDetails`, `mission` |
| `POST` | `/appointment/applicantotp` | `200` | `Var:auth:authorize` | `OTP`, `captcha_api_key`, `captcha_version`, `centerCode`, `countryCode`, `hcaptcha_api_key` | `contactNumber`, `dialCode`, `emailId`, `error`, `helplineEmail`, `helplineNumber` |

## 5. Reconstructed Workflow Steps (`WorkflowSpec`)
- **`step_01_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_02_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /user/login`
- **`step_03_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Start New Booking — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_04_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `GET /vas/vasbyvac/aut/pak/AVACISB`
- **`step_05_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Save — `POST /appointment/applicants`
- **`step_06_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.6`): Continue
- **`step_07_otp_verification`** (`otp_verification`, mode: `human_in_the_loop`, confidence: `0.95`): [AUTO] OTP / MFA verification checkpoint detected
- **`step_08_otp_verification`** (`otp_verification`, mode: `human_in_the_loop`, confidence: `0.91`): Generate OTP — `POST /appointment/applicantotp`
