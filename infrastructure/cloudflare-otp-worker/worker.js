/**
 * Alamia Cloudflare Email Routing Worker — VFS Global OTP Inbound Forwarder
 *
 * Receives emails forwarded by Gmail filters (`from:vfsglobal.com`) or a catch-all
 * custom booking domain (`*@b.alamiamail.com`), extracts headers + body text, and
 * POSTs them to the Alamia Laravel Control Plane (`POST /api/v1/webhooks/otp/inbound`).
 *
 * Required Cloudflare Worker Secrets / Vars:
 *   - ALAMIA_WEBHOOK_URL     e.g. https://control.alamiaconnect.com/api/v1/webhooks/otp/inbound
 *   - ALAMIA_WEBHOOK_SECRET  shared secret matching ALAMIA_OTP_WEBHOOK_SECRET on Laravel
 *   - ALAMIA_TENANT_ID       (optional) default tenant slug e.g. kamal-express
 */

export default {
  async email(message, env, ctx) {
    const rawText = await new Response(message.raw).text();

    // Extract original recipient (Gmail auto-forward sets X-Forwarded-For / Delivered-To / To)
    const deliveredTo =
      message.headers.get("x-forwarded-for") ||
      message.headers.get("x-original-to") ||
      message.headers.get("delivered-to") ||
      message.headers.get("to") ||
      message.to ||
      "";

    const sender = message.headers.get("from") || message.from || "";
    const subject = message.headers.get("subject") || "";

    // Strip headers & crude HTML tags so Laravel receives clean body text containing OTP + Website URL
    const bodyStart = rawText.indexOf("\r\n\r\n");
    const rawBody = bodyStart >= 0 ? rawText.slice(bodyStart + 4) : rawText;
    const cleanBody = rawBody
      .replace(/=\r?\n/g, "") // decode soft line breaks (quoted-printable)
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 4000);

    const payload = {
      tenant_id: env.ALAMIA_TENANT_ID || undefined,
      channel: "email",
      recipient: extractEmailAddress(deliveredTo) || extractEmailAddress(message.to),
      sender: extractEmailAddress(sender) || sender.slice(0, 180),
      subject: subject.slice(0, 200),
      body: cleanBody,
      headers: {
        to: message.to || "",
        delivered_to: deliveredTo.slice(0, 255),
      },
      received_at: new Date().toISOString(),
    };

    const resp = await fetch(env.ALAMIA_WEBHOOK_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        "X-Alamia-Webhook-Secret": env.ALAMIA_WEBHOOK_SECRET || "",
      },
      body: JSON.stringify(payload),
    });

    if (!resp.ok) {
      const errText = await resp.text().catch(() => "");
      console.error(`Alamia OTP webhook failed (${resp.status}): ${errText.slice(0, 200)}`);
    }
  },
};

function extractEmailAddress(headerVal) {
  if (!headerVal) return "";
  const match = String(headerVal).match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/);
  return match ? match[0].toLowerCase() : "";
}
