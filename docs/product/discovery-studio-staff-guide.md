# Alamia Discovery Studio — Staff Quick-Start Guide

Use this Chrome extension to record a portal workflow (such as **VFS Netherlands** or **VFS Japan**) so our engineering team can build reliable automation for it.

> **Privacy & Safety:** Passwords, OTP codes, cookies, auth tokens, and personal applicant details are **automatically redacted** before export. Nothing is uploaded automatically — the file is saved locally to your computer for you to share.

---

## Step 1: Install the Extension in Chrome (1 Minute)

1. Unzip **`alamia-discovery-studio-v0.1.0.zip`** to a folder on your computer (for example, Desktop).
2. Open Google Chrome and go to: **`chrome://extensions`**
3. Turn ON **Developer mode** (toggle switch in the top-right corner).
4. Click **Load unpacked** (top-left).
5. Select the unzipped **`extension`** folder (the folder that contains `manifest.json`).
6. *(Optional)* Click the puzzle-piece icon in Chrome's toolbar and **Pin** **Alamia Discovery Studio** so it stays visible.

---

## Step 2: Record the Portal Workflow

1. Open the target portal's **Login page** directly in Chrome (for example: `https://visa.vfsglobal.com/pak/en/nld/login`).
2. Click the **Alamia Discovery Studio** icon in your toolbar.
3. Check the consent box (`I authorize attaching chrome.debugger...`).
4. In **Session Tags**, type the portal name (for example: `vfs-netherlands`).
5. Click **Start Recording**.
   - **IMPORTANT:** Chrome will show a yellow/grey bar at the top saying *"Alamia Discovery Studio started debugging this browser"*. **Do NOT click "Cancel"** on that bar — clicking Cancel immediately stops recording!
   - You will see a dark **`Alamia Discovery: RECORDING`** badge at the bottom-right of the page with **Pause / Resume** and **Stop** buttons right on the page (as well as inside the extension popup).
   - If clicking a button opens a new tab (such as *Take Me To The Website*), the extension follows the new tab automatically.
6. Walk through the **normal booking workflow** end to end:
   - Log in
   - Select center, visa category, and subcategory
   - Fill applicant details and proceed through OTP verification
   - View calendar / time slots and proceed up to the **Payment screen**
   - **STOP at the Payment screen — do NOT complete payment.**

---

## Step 3: Stop & Send the Exported File

1. Click **Stop** (either on the floating bottom-right badge or inside the extension popup).
2. Open the extension popup and click **Export DiscoveryPackage** (saves a `*.discovery-package.json` file to your Downloads folder).
3. *(Optional)* Click **Export Redacted HAR** as well if requested.
4. Send the downloaded **`*.discovery-package.json`** file to the engineering team.

### Troubleshooting
- **Didn't see the `RECORDING` badge on the page?** Refresh the portal tab once or start recording directly from the portal's login page.
- **Need to pause while looking something up?** Click **Pause** in the extension popup, then **Resume** when ready.
