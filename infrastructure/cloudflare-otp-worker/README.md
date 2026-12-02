# Alamia Cloudflare OTP Email Worker

Routes VFS Global (`donotreply@vfshelpline.com`) and GVC OTP emails forwarded from agency Gmail accounts to `https://automate.alamiaconnect.com/api/v1/webhooks/otp/inbound`.

## 1. Deploy the Worker in Cloudflare
1. In **Cloudflare Dashboard -> Workers & Pages -> Create Worker** (or `npx wrangler deploy` from this folder):
   - Paste `worker.js`
2. Add **Environment Variables / Secrets** (`Settings -> Variables and Secrets`):
   - `ALAMIA_WEBHOOK_URL` = `https://automate.alamiaconnect.com/api/v1/webhooks/otp/inbound`
   - `ALAMIA_WEBHOOK_SECRET` (Secret) = same value as `ALAMIA_OTP_WEBHOOK_SECRET` in Portainer
   - `ALAMIA_TENANT_ID` = `kamal-express` (optional)
3. In **Cloudflare Dashboard -> Email -> Email Routing -> Routing Rules**:
   - Create a custom address e.g. `otp@alamiaconnect.com` -> Action: **Send to a Worker** -> `alamia-otp-forwarder`.

## 2. Zeeshan's Gmail Setup (1-Time per Gmail Account)
1. In Gmail (`kamalexpress094@gmail.com`): **Settings -> Forwarding and POP/IMAP -> Add a forwarding address** -> `otp@alamiaconnect.com`.
2. Check Cloudflare Worker **Logs** (`Observe -> Real-time Logs`) for the Google confirmation URL logged by `worker.js` and click it to verify.
3. Keep **"Disable forwarding"** selected globally, then create a **Gmail Filter**:
   - **Has the words / From:** `from:(vfshelpline.com OR vfsglobal.com) "One Time Password"`
   - **Action:** Forward it to `otp@alamiaconnect.com`
