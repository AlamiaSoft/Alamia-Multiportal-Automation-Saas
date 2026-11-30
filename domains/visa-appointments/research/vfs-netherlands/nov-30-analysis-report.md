# Discovery Analysis Report — `visa.vfsglobal.com`

## 1. Session & Redaction Summary
- **Package ID:** `pkg_sess_1796019292312`
- **Start URL:** `https://visa.vfsglobal.com/pak/en/nld/login`
- **Capture Window:** `2026-11-30T06:14:52.312Z` → `2026-11-30T06:17:07.075Z`
- **Redaction Status:** `redacted` (Policy v`1.0.0`, `50` fields redacted)
- **Observed Counts:** `18` actions, `43` network events, `7` correlations

## 2. Inferred Workflow State Graph
- `Anonymous` → `Authenticated` *(confidence: 0.85)*
- `Authenticated` → `Availability / Data Query` *(confidence: 0.85)*

## 3. Auth, Cookie & CSRF Dependencies
- **`Var:auth:authorization`** (kind: `auth`, confidence: `0.94`) — consumed by 1 endpoint(s): `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`Var:auth:authorize`** (kind: `auth`, confidence: `0.94`) — consumed by 9 endpoint(s): `POST /appointment/application`, `GET /master/center/nld/pak/en-US`, `GET /configuration/fields/nld/pak/NISL`, `GET /master/visacategory/nld/pak/NISL/en-US`, `GET /master/subvisacategory/nld/pak/NISL/Default_Netherlands_Pakistan/en-US`, `POST /appointment/CheckIsSlotAvailable`, `GET /configuration/fields/nld/pak/NKAR`, `GET /master/visacategory/nld/pak/NKAR/en-US`

## 4. Non-Static API Endpoint Inventory
| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/ccm/form-data/11474436140` | `204` | — | — | — |
| `POST` | `/pagead/form-data/11474436140` | `200` | — | — | — |
| `POST` | `/rmkt/collect/11474436140/` | `200` | — | — | — |
| `POST` | `/user/login` | `200` | — | `captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password` | `FailedAttemptCount`, `IsLoginCapturePassportOCREnabled`, `PasswordExpirydays`, `accessToken`, `accountLockHours`, `authenticatorEnable` |
| `GET` | `/dev/spaces/xxg4p8gt3sg6/environments/master/entries` | `200` | `Var:auth:authorization` | — | `items`, `limit`, `skip`, `sys`, `total` |
| `POST` | `/cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.9349086942645372:1796016653:abOMTxvFr1Wl6PzuR1aBHUtGE9dd4vJFE2_okteiBPE/a627b660cf6b5b2e` | `200` | — | — | `i`, `n` |
| `POST` | `/g/collect` | `204` | — | — | — |
| `POST` | `/cdn-cgi/rum` | `204` | — | `bi`, `eventType`, `location`, `n`, `nt`, `pageloadId` | — |
| `POST` | `/ccm/collect` | `200` | — | — | — |
| `POST` | `/appointment/application` | `200` | `Var:auth:authorize` | `countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken` | `data`, `error` |
| `GET` | `/master/center/nld/pak/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/configuration/fields/nld/pak/NISL` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/nld/pak/NISL/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/nld/pak/NISL/Default_Netherlands_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/CheckIsSlotAvailable` | `200, 409` | `Var:auth:authorize` | `countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode` | `earliestDate`, `earliestSlotLists`, `error` |
| `GET` | `/configuration/fields/nld/pak/NKAR` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/nld/pak/NKAR/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/nld/pak/NKAR/Default_Netherlands_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |

## 5. Reconstructed Workflow Steps (`WorkflowSpec`)
- **`step_01_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_02_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /ccm/form-data/11474436140`
- **`step_03_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.91`): Start New Booking — `POST /g/collect`
- **`step_04_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Netherlands Islamabad — `GET /configuration/fields/nld/pak/NISL`
- **`step_05_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): Business — `POST /appointment/CheckIsSlotAvailable`
- **`step_06_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Netherlands Karachi — `GET /configuration/fields/nld/pak/NKAR`
- **`step_07_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): Business — `POST /appointment/CheckIsSlotAvailable`
