/**
 * Alamia Cloudflare Email Routing Worker — Intelligent VFS / Portal OTP Forwarder
 *
 * Designed for:
 *   1. Gmail auto-forwarding filter: `from:(vfshelpline.com OR vfsglobal.com)` -> `otp@<your-cf-domain>`
 *   2. Catch-all custom booking domains: `*@b.alamiamail.com`
 *
 * Filters out non-OTP emails (confirmations, newsletters, spam) and only forwards
 * verified 6-digit portal OTP emails matching the VFS format (`donotreply@vfshelpline.com`,
 * "One Time Password", "The OTP for your application with VFS Global is XXXXXX",
 * `Website: https://visa.vfsglobal.com/...`).
 *
 * Required Cloudflare Worker Vars / Secrets:
 *   - ALAMIA_WEBHOOK_URL     e.g. https://automate.alamiaconnect.com/api/v1/webhooks/otp/inbound
 *   - ALAMIA_WEBHOOK_SECRET  must match ALAMIA_OTP_WEBHOOK_SECRET on Control Plane
 *   - ALAMIA_TENANT_ID       (optional) e.g. kamal-express
 *   - ALLOWED_PORTAL_DOMAINS (optional) comma-separated, default: vfshelpline.com,vfsglobal.com,gvcworld.eu
 */

const DEFAULT_PORTAL_DOMAINS = ["vfshelpline.com", "vfsglobal.com", "gvcworld.eu"];

export default {
  async fetch() {
    return Response.json({
      ok: true,
      worker: "alamia-otp-forwarder",
      mode: "email-routing",
    });
  },

  async email(message, env, ctx) {
    const rawText = await new Response(message.raw).text();

    const senderHeader = message.headers.get("from") || message.from || "";
    const subject = decodeMimeHeader(message.headers.get("subject") || "");
    const senderEmail = extractEmailAddress(senderHeader);

    const bodyStart = rawText.search(/\r?\n\r?\n/);
    const rawBody = bodyStart >= 0 ? rawText.slice(bodyStart).replace(/^\r?\n\r?\n/, "") : rawText;
    const cleanBody = cleanEmailBody(rawBody);

    // 1. Handle Gmail forwarding confirmation emails cleanly (print code & link in Worker logs, do not POST to Laravel)
    if (senderEmail.includes("forwarding-noreply@google.com")) {
      const confirmCode = cleanBody.match(/confirmation\s*code[:\s]+(\d{6,12})/i)?.[1] || "";
      const confirmUrl = cleanBody.match(/https:\/\/mail(?:-settings)?\.google\.com\/mail\/[^\s]+/i)?.[0] || "";
      console.log(
        `[Alamia OTP Worker] Gmail forwarding confirmation received.\nCode: ${confirmCode || "(check body)"}\nLink: ${confirmUrl || "(none)"}\nBody: ${cleanBody.slice(0, 1200)}`
      );
      return;
    }

    // 2. Verify email originates from / references a supported portal domain
    const allowedDomains = (env.ALLOWED_PORTAL_DOMAINS || "")
      .split(",")
      .map((d) => d.trim().toLowerCase())
      .filter(Boolean);
    const domainAllowlist = allowedDomains.length ? allowedDomains : DEFAULT_PORTAL_DOMAINS;

    const domainMatched = domainAllowlist.some(
      (dom) =>
        senderEmail.endsWith(`@${dom}`) ||
        senderEmail.includes(dom) ||
        cleanBody.toLowerCase().includes(dom)
    );
    if (!domainMatched) {
      console.log(`[Alamia OTP Worker] Ignored email from non-portal sender '${senderEmail}'.`);
      return;
    }

    // 3. Verify OTP intent & extract 6-digit OTP (matching VFS "One Time Password" format)
    const combinedText = `${subject} ${cleanBody}`;
    const hasOtpIntent =
      /one\s*time\s*password|otp\s+for\s+your\s+application|code\s*requested|verification\s*code|will\s+expire\s+in/i.test(
        combinedText
      );
    const otpCode = extractOtpCode(subject, cleanBody);

    if (!hasOtpIntent || !otpCode) {
      console.log(`[Alamia OTP Worker] Ignored non-OTP portal email (subject='${subject.slice(0, 80)}').`);
      return;
    }

    // 4. Resolve original VFS mailbox recipient (Gmail auto-forward sets X-Forwarded-For / Delivered-To / To)
    const forwardedFor = message.headers.get("x-forwarded-for") || "";
    const originalTo = message.headers.get("x-original-to") || "";
    const deliveredTo = message.headers.get("delivered-to") || "";
    const toHeader = message.headers.get("to") || "";

    const recipient =
      extractNonAliasRecipient([forwardedFor, originalTo, deliveredTo, toHeader], message.to) ||
      extractEmailAddress(message.to);

    const payload = {
      tenant_id: env.ALAMIA_TENANT_ID || undefined,
      channel: "email",
      recipient,
      sender: senderEmail || senderHeader.slice(0, 180),
      subject: subject.slice(0, 200),
      otp_code: otpCode,
      body: cleanBody,
      received_at: new Date().toISOString(),
    };

    const webhookUrl = (env.ALAMIA_WEBHOOK_URL || "").trim();
    if (!webhookUrl) {
      console.error("[Alamia OTP Worker] ALAMIA_WEBHOOK_URL is not configured.");
      return;
    }

    const resp = await fetch(webhookUrl, {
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
      console.error(`[Alamia OTP Worker] Webhook failed (${resp.status}): ${errText.slice(0, 250)}`);
    } else {
      console.log(`[Alamia OTP Worker] Forwarded OTP ${otpCode} for '${recipient}' cleanly.`);
    }
  },
};

function extractOtpCode(subject, body) {
  // Primary VFS pattern: "The OTP for your application with VFS Global is 433056."
  const directMatch = body.match(/OTP(?:\s+for\s+your\s+application[^0-9]{0,40})?\s+(?:is|:)\s*(\d{6})\b/i);
  if (directMatch) return directMatch[1];

  // Secondary "Code Requested" / spaced digits (e.g. Gmail summary header)
  const codeMatch = `${subject} ${body}`.match(/(?:code\s*requested|one\s*time\s*password|otp)[^\d]{0,30}(\d{6})\b/i);
  if (codeMatch) return codeMatch[1];

  // Fallback standalone 6-digit token (skipping phone numbers preceded by + or parentheses)
  const fallback = body.match(/(?<![+\d(])\b(\d{6})\b(?!\s*-?\s*\d)/);
  return fallback ? fallback[1] : "";
}

function cleanEmailBody(rawBody) {
  return String(rawBody || "")
    .replace(/=\r?\n/g, "") // quoted-printable soft breaks
    .replace(/=3D/gi, "=")
    .replace(/=20/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 4000);
}

function decodeMimeHeader(val) {
  return String(val || "").replace(/\s+/g, " ").trim();
}

function extractEmailAddress(headerVal) {
  if (!headerVal) return "";
  const match = String(headerVal).match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/);
  return match ? match[0].toLowerCase() : "";
}

function extractNonAliasRecipient(candidates, cfAlias) {
  const alias = extractEmailAddress(cfAlias);
  for (const raw of candidates) {
    const matches = String(raw || "").match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || [];
    for (const addr of matches) {
      const lower = addr.toLowerCase();
      if (lower && lower !== alias) {
        return lower;
      }
    }
  }
  return alias;
}
