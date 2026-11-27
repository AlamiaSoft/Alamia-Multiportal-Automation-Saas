# Alamia Discovery Studio — Chrome Extension (Manifest V3)

Domain-neutral browser workflow discovery extension using `chrome.debugger` (CDP) + content scripts + fail-closed redaction to capture authorized operator workflows and export canonical [`DiscoveryPackage`](../../../packages/contracts/schemas/discovery-package.schema.json) artifacts.

## Permissions Rationale

| Permission | Why It Is Required |
| :--- | :--- |
| `debugger` | Attaches Chrome DevTools Protocol (`Network`, `Page`) strictly during an explicit user-consented recording session to capture complete XHR/Fetch metadata and response schemas. |
| `activeTab`, `tabs`, `scripting` | Injects the semantic action observer and visible recording indicator banner into the active tab only while recording. |
| `storage` | Persists active session state in `chrome.storage.session` across MV3 service worker suspension. |
| `downloads` | Saves sanitized `DiscoveryPackage` JSON and redacted HAR locally (no backend upload by default). |

## Build & Load Unpacked in Chrome

```powershell
cd apps/discovery-studio/extension
npm install
npm run typecheck
npm run build
npm test
```

1. Open `chrome://extensions` in Google Chrome.
2. Enable **Developer mode** (top right).
3. Click **Load unpacked** and select `apps/discovery-studio/extension/dist`.
4. Open the target portal tab, click the **Alamia Discovery Studio** extension icon, check the consent box, and click **Start Recording**.
5. Perform your authorized workflow (use the **Mark Checkpoint** button for Login, OTP/MFA, CAPTCHA, and Payment Stop), click **Stop**, and export your sanitized **DiscoveryPackage**.
6. Reconstruct a draft `WorkflowSpec`:
   ```powershell
   python apps/discovery-studio/analyzer/src/reconstruct.py path/to/exported.discovery-package.json
   ```
