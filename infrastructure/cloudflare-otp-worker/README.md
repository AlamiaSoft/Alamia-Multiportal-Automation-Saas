# Alamia Cloudflare OTP Email Worker (`alamia-otp-forwarder`)

Routes VFS Global (`donotreply@vfshelpline.com`) and GVC OTP emails to the Alamia Control Plane (`https://automate.alamiaconnect.com/api/v1/webhooks/otp/inbound`).

> **Who runs these steps?** Platform Admin / DevOps runs **Sections 1–2 once** per environment. Booking staff **never** touch Wrangler, Cloudflare, or DNS. For full-cloud scale without Gmail filters, see **Section 4 (Catch-All Custom Domain)**.

---

## 1. Deploy & Configure the Worker (Platform Admin — Once)

```powershell
cd infrastructure/cloudflare-otp-worker
npm install
npx wrangler login        # once per workstation
npm run deploy            # deploys alamia-otp-forwarder + observability logs
npm run secret            # paste ALAMIA_OTP_WEBHOOK_SECRET matching Portainer
```

Verify health endpoint returns `200`:
```powershell
curl https://alamia-otp-forwarder.amr-shah.workers.dev/
# {"ok":true,"worker":"alamia-otp-forwarder","mode":"email-routing"}
```

---

## 2. Wire Cloudflare Email Routing Subdomain (Platform Admin — Once)

Using a dedicated subdomain (`otp.kamalexpress.com.pk`) keeps root business email MX records (`kamalexpress.com.pk`) untouched:

1. In **Cloudflare Dashboard -> `kamalexpress.com.pk` -> Email -> Email Routing**:
   - Enable Email Routing on subdomain **`otp.kamalexpress.com.pk`** (adds Cloudflare MX/SPF/DKIM records only for `otp.kamalexpress.com.pk`).
2. Add a **Routing Rule**:
   - **Custom address:** `vfs@otp.kamalexpress.com.pk`
   - **Action:** **Send to a Worker** -> `alamia-otp-forwarder`

---

## 3. Connect an Agency Gmail Account (Phase A Pilot — Once per VFS Gmail)

> Staff operators do **not** each need their own Gmail forwarder unless each operator registers separate VFS accounts. This setup is done **once per VFS portal mailbox** (e.g. `kamalexpress094@gmail.com`).

1. Start live log tailing in a terminal:
   ```powershell
   cd infrastructure/cloudflare-otp-worker
   npm run tail
   ```
2. In Gmail (`Settings -> See all settings -> Forwarding and POP/IMAP`):
   - Click **Add a forwarding address** -> enter `vfs@otp.kamalexpress.com.pk` -> **Next** -> **Proceed**.
3. Watch `npm run tail` for the logged Google verification link (`forwarding-noreply@google.com`):
   ```
   [Alamia OTP Worker] Gmail forwarding confirmation received.
   Link: https://mail.google.com/mail/vf-...
   ```
   Open that link in the **same Chrome profile** signed into that Gmail account and click **Confirm** (do not open in a different Google account session or Google will show a Temporary Error).
4. Back in Gmail **Forwarding and POP/IMAP**:
   - Keep **"Disable forwarding"** selected (so only the filter forwards OTPs, not all personal mail) and click **Save Changes**.
5. Create the **Gmail Filter** (Search bar -> **Show search options**):
   - **From:** `@vfsglobal` (or `@vfshelpline OR @vfsglobal`)
   - **Has the words:** `"One Time Password"`
   - Click **Create filter** -> check **Forward it to:** `vfs@otp.kamalexpress.com.pk` -> **Create filter**.
   *(Tip: click **Search** in the filter editor first to verify it matches real VFS OTP emails in Inbox.)*

---

## 4. Full Cloud / Multi-Staff Scale (Phase B & C — Zero Gmail Filters Needed)

Manual Gmail forwarding + `wrangler tail` confirmation is **Phase A only** and does not scale to dozens of staff or hundreds of client mailboxes. In **Phase B/C (Full Cloud)** (see full spec in [`docs/architecture/otp-ingestion-architecture.md`](../../docs/architecture/otp-ingestion-architecture.md)):
- Switch to a **single Cloudflare Email Routing Catch-All rule** (`*@otp.kamalexpress.com.pk` or `*@b.alamiamail.com` -> **Send to a Worker** -> `alamia-otp-forwarder`).
- Register portal accounts directly as `jp-001@otp.<domain>`, `jp-002@otp.<domain>`, etc. (**zero Gmail accounts, zero confirmation links, and zero manual filters**).
- Add Cloudflare's built-in `await message.forward(env.FALLBACK_FORWARD_EMAIL)` in `worker.js` for **non-OTP emails** (account activation links, password resets, booking confirmations, payment receipts) so Cloudflare forwards them straight to the agency's verified Destination Address with zero third-party SMTP/email service required.
