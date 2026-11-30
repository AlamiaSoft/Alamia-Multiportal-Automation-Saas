# Discovery Analysis Report — `visa.vfsglobal.com`

## 1. Session & Redaction Summary
- **Package ID:** `pkg_sess_1796018884825`
- **Start URL:** `https://visa.vfsglobal.com/pak/en/aut/login`
- **Capture Window:** `2026-11-30T06:08:04.825Z` → `2026-11-30T06:10:48.179Z`
- **Redaction Status:** `redacted` (Policy v`1.0.0`, `113` fields redacted)
- **Observed Counts:** `42` actions, `99` network events, `18` correlations

## 2. Inferred Workflow State Graph
- `Anonymous` → `Authenticated` *(confidence: 0.85)*
- `Authenticated` → `Human Checkpoint (OTP/CAPTCHA)` *(confidence: 0.90)*
- `Human Checkpoint (OTP/CAPTCHA)` → `Availability / Data Query` *(confidence: 0.85)*
- `Availability / Data Query` → `Payment Checkpoint (Manual Stop)` *(confidence: 1.00)*

## 3. Auth, Cookie & CSRF Dependencies
- **`Var:auth:authorization`** (kind: `auth`, confidence: `0.94`) — consumed by 1 endpoint(s): `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`Var:auth:authorize`** (kind: `auth`, confidence: `0.94`) — consumed by 15 endpoint(s): `POST /appointment/application`, `GET /master/center/aut/pak/en-US`, `GET /configuration/fields/aut/pak/AUTVACKHI`, `GET /master/visacategory/aut/pak/AUTVACKHI/en-US`, `GET /master/subvisacategory/aut/pak/AUTVACKHI/Default_Austria_Pakistan/en-US`, `POST /appointment/CheckIsSlotAvailable`, `GET /vas/vasbyvac/aut/pak/AUTVACKHI`, `GET /master/nationality/en-US`

## 4. Non-Static API Endpoint Inventory
| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/g/collect` | `204` | — | `_et`, `en`, `ep.application_centre`, `ep.application_number`, `ep.appointment_type`, `ep.country_of_operation` | — |
| `POST` | `/user/login` | `200` | — | `captcha_api_key`, `captcha_version`, `countrycode`, `languageCode`, `missioncode`, `password` | `FailedAttemptCount`, `IsLoginCapturePassportOCREnabled`, `PasswordExpirydays`, `accessToken`, `accountLockHours`, `authenticatorEnable` |
| `GET` | `/dev/spaces/xxg4p8gt3sg6/environments/master/entries` | `200` | `Var:auth:authorization` | — | `includes`, `items`, `limit`, `skip`, `sys`, `total` |
| `POST` | `/cdn-cgi/rum` | `204` | — | `bi`, `eventType`, `location`, `n`, `nt`, `pageloadId` | — |
| `POST` | `/cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.9349086942645372:1796016653:abOMTxvFr1Wl6PzuR1aBHUtGE9dd4vJFE2_okteiBPE/a627ac880a595b2e` | `200` | — | — | `i`, `n` |
| `POST` | `/ccm/collect` | `200` | — | — | — |
| `POST` | `/rmkt/collect/11474436140/` | `200` | — | — | — |
| `POST` | `/appointment/application` | `200` | `Var:auth:authorize` | `countryCode`, `languageCode`, `loginUser`, `missionCode`, `visaToken` | `data`, `error` |
| `GET` | `/master/center/aut/pak/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/configuration/fields/aut/pak/AUTVACKHI` | `200` | `Var:auth:authorize` | — | `BlockHoursForOCR`, `BlockHoursForRegisterOCR`, `EnableDOBAppointmentPage`, `EnableDateOfApplication`, `EnablePassportValidationCentralised`, `EnableTAAvailableAppointmentCount` |
| `GET` | `/master/visacategory/aut/pak/AUTVACKHI/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `GET` | `/master/subvisacategory/aut/pak/AUTVACKHI/Default_Austria_Pakistan/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/CheckIsSlotAvailable` | `200` | `Var:auth:authorize` | `countryCode`, `loginUser`, `missionCode`, `payCode`, `roleName`, `vacCode` | `earliestDate`, `earliestSlotLists`, `error` |
| `GET` | `/vas/vasbyvac/aut/pak/AUTVACKHI` | `200` | `Var:auth:authorize` | — | `data`, `error` |
| `GET` | `/master/nationality/en-US` | `200` | `Var:auth:authorize` | — | `_root` |
| `POST` | `/appointment/applicants` | `200` | `Var:auth:authorize` | `applicantList`, `centerCode`, `countryCode`, `feeEntryTypeCode`, `feeExemptionDetailsCode`, `feeExemptionTypeCode` | `applicantList`, `error`, `status`, `urn` |
| `POST` | `/appointment/fees` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode`, `urn` | `additionalFee`, `center`, `country`, `error`, `feeDetails`, `mission` |
| `POST` | `/appointment/applicantotp` | `200` | `Var:auth:authorize` | `OTP`, `centerCode`, `countryCode`, `languageCode`, `loginUser`, `missionCode` | `contactNumber`, `dialCode`, `emailId`, `error`, `helplineEmail`, `helplineNumber` |
| `POST` | `/appointment/calendar` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `fromDate`, `loginUser`, `missionCode`, `payCode` | `calendars`, `center`, `error`, `mission`, `visacategory` |
| `POST` | `/appointment/timeslot` | `200` | `Var:auth:authorize` | `centerCode`, `countryCode`, `loginUser`, `missionCode`, `slotDate`, `urn` | `center`, `date`, `error`, `mission`, `slots`, `visacategory` |
| `POST` | `/vas/mapvas` | `200` | `Var:auth:authorize` | `applicants`, `countrycode`, `loginuser`, `missioncode`, `urn` | `amount`, `currency`, `error`, `urn` |
| `GET` | `/consentmanager-settings/0f1f48b5-2d1c-4db6-b608-3788fc2ccd6c/c49c0d50-1435-46a3-bb7b-3db2cfd7d7b5-active.json` | `200` | — | — | `confirmationId`, `dataElements`, `identifierId`, `manualTrigger`, `preferences`, `receiptApiEndpoint` |
| `POST` | `/request/v1/consentreceipts` | `200` | — | `dsDataElements`, `identifier`, `purposes`, `requestInformation` | `receipt` |
| `POST` | `/appointment/schedule` | `200` | `Var:auth:authorize` | `CanVFSReachoutToApplicant`, `TnCConsentAndAcceptance`, `allocationId`, `aurn`, `centerCode`, `countryCode` | `DigitalSignature`, `IsAppointmentBooked`, `IsPG2Enabled`, `IsPaymentRequired`, `RequestRefNo`, `TokenExpiryDate` |
| `GET` | `/PG-Component/Payment/PXP` | `200` | — | — | — |
| `GET` | `/iCheckout/(S({session}))/PaymentMethods/Group/10000` | `200` | — | — | — |
| `POST` | `/cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.9349086942645372:1796016653:abOMTxvFr1Wl6PzuR1aBHUtGE9dd4vJFE2_okteiBPE/a627b097788d5b2e` | `200` | — | — | — |
| `POST` | `/PG-Component/rb_bf57784lha` | `200` | — | `$a` | — |

## 5. Reconstructed Workflow Steps (`WorkflowSpec`)
- **`step_01_authentication`** (`authentication`, mode: `automated_browser`, confidence: `0.6`): Sign In
- **`step_02_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.98`): Email*
Password*
Sign In
Forgot Password
I don't have an acc — `POST /user/login`
- **`step_03_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.91`): Start New Booking — `POST /g/collect`
- **`step_04_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Austria Visa Application Centre, Karachi — `GET /configuration/fields/aut/pak/AUTVACKHI`
- **`step_05_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Austria Visa — `GET /master/subvisacategory/aut/pak/AUTVACKHI/Default_Austria_Pakistan/en-US`
- **`step_06_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): Visa C — `POST /appointment/CheckIsSlotAvailable`
- **`step_07_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `GET /vas/vasbyvac/aut/pak/AUTVACKHI`
- **`step_08_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Save
- **`step_10_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.6`): Continue
- **`step_11_otp_verification`** (`otp_verification`, mode: `human_in_the_loop`, confidence: `0.91`): Generate OTP — `POST /appointment/applicantotp`
- **`step_12_otp_verification`** (`otp_verification`, mode: `human_in_the_loop`, confidence: `0.95`): [AUTO] OTP / MFA verification checkpoint detected
- **`step_13_otp_verification`** (`otp_verification`, mode: `human_in_the_loop`, confidence: `0.91`): Verify — `POST /appointment/applicantotp`
- **`step_14_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Continue — `POST /rmkt/collect/11474436140/`
- **`step_15_navigation`** (`navigation`, mode: `automated_browser`, confidence: `0.91`): Navigation — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_16_data_extraction`** (`data_extraction`, mode: `automated_http`, confidence: `0.91`): December 22, 2026 — `POST /appointment/timeslot`
- **`step_17_authentication`** (`authentication`, mode: `automated_http`, confidence: `0.83`): Continue — `GET /dev/spaces/xxg4p8gt3sg6/environments/master/entries`
- **`step_18_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Continue — `POST /g/collect`
- **`step_19_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Pay Online — `POST /request/v1/consentreceipts`
- **`step_20_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.95`): [AUTO] Payment checkpoint detected
- **`step_21_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.91`): Continue — `POST /g/collect`
- **`step_22_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.73`): Payment Checkpoint — `POST /cdn-cgi/challenge-platform/h/g/precursor/b9d4778be3d9/0.9349086942645372:1796016653:abOMTxvFr1Wl6PzuR1aBHUtGE9dd4vJFE2_okteiBPE/a627b097788d5b2e`
- **`step_23_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.75`): [AUTO] Payment checkpoint detected — `GET /iCheckout/(S(REDACTED))/PaymentMethods/Group/10000`
- **`step_24_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.6`): Payment Checkpoint
- **`step_25_payment_checkpoint`** (`payment_checkpoint`, mode: `manual_stop`, confidence: `0.95`): [AUTO] Payment checkpoint detected
