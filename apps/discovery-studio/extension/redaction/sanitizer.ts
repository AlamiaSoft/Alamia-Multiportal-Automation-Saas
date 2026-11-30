import type {
  HttpMethod,
  NetworkResourceType,
  RawNetworkCapture,
  SanitizedNetworkEvent
} from "../recording/types.js";

export const REDACTION_POLICY_VERSION = "1.0.0";

const SENSITIVE_HEADER_KEYS = new Set([
  "authorization",
  "proxy-authorization",
  "cookie",
  "set-cookie",
  "x-csrf-token",
  "x-xsrf-token",
  "x-api-key",
  "api-key",
  "x-auth-token",
  "x-session-token"
]);

const SENSITIVE_FIELD_PATTERNS: Array<{ pattern: RegExp; rule: string; token: string }> = [
  { pattern: /(pass(word|wd|code)?|pwd|secret)/i, rule: "mask_password_inputs", token: "[REDACTED:PASSWORD]" },
  { pattern: /(otp|totp|mfa|2fa|verification[_-]?code|pin)/i, rule: "mask_otp_inputs", token: "[REDACTED:OTP]" },
  { pattern: /(token|jwt|bearer|auth|csrf|xsrf|session|cookie|apikey|api_key)/i, rule: "strip_auth_tokens", token: "[REDACTED:TOKEN]" },
  { pattern: /(card|ccnum|cvv|cvc|iban|account[_-]?number|billing)/i, rule: "mask_payment_fields", token: "[REDACTED:PAYMENT]" },
  { pattern: /(email|e-mail|phone|mobile|tel|dob|birth|passport|ssn|national[_-]?id|surname|firstname|full[_-]?name|address)/i, rule: "mask_pii_fields", token: "[REDACTED:PII]" }
];

const LEAK_DETECTION_PATTERNS: Array<{ name: string; pattern: RegExp }> = [
  { name: "jwt_token", pattern: /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/ },
  { name: "bearer_header", pattern: /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}/i },
  { name: "payment_card", pattern: /\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13})\b/ },
  { name: "real_email_address", pattern: /\b[A-Za-z0-9._%+-]+@(?!example\.test\b|portal\.example\.test\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/ }
];

export interface SanitizationResult<T> {
  value: T;
  redactedCount: number;
  rulesApplied: string[];
}

export function scrubSecretsFromText(raw: string): SanitizationResult<string> {
  if (!raw) return { value: raw, redactedCount: 0, rulesApplied: [] };
  let out = raw;
  let redactedCount = 0;
  const rules = new Set<string>();

  const replacements: Array<{ pattern: RegExp; token: string; rule: string }> = [
    {
      pattern: /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g,
      token: "[REDACTED:TOKEN]",
      rule: "strip_detected_secret_values"
    },
    {
      pattern: /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}/gi,
      token: "Bearer [REDACTED:TOKEN]",
      rule: "strip_detected_secret_values"
    },
    {
      pattern: /\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13})\b/g,
      token: "[REDACTED:PAYMENT]",
      rule: "mask_payment_fields"
    },
    {
      pattern: /\b[A-Za-z0-9._%+-]+@(?!example\.test\b|portal\.example\.test\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g,
      token: "[REDACTED:EMAIL]",
      rule: "mask_pii_fields"
    }
  ];

  for (const r of replacements) {
    out = out.replace(r.pattern, () => {
      redactedCount += 1;
      rules.add(r.rule);
      return r.token;
    });
  }

  return { value: out, redactedCount, rulesApplied: Array.from(rules) };
}

export function redactUrl(rawUrl: string): SanitizationResult<string> {
  const rules = new Set<string>();
  let redactedCount = 0;

  try {
    const parsed = new URL(rawUrl);
    if (parsed.username || parsed.password) {
      parsed.username = "REDACTED";
      parsed.password = "REDACTED";
      redactedCount += 1;
      rules.add("strip_url_credentials");
    }

    for (const [key, val] of parsed.searchParams.entries()) {
      let masked = false;
      for (const entry of SENSITIVE_FIELD_PATTERNS) {
        if (entry.pattern.test(key)) {
          parsed.searchParams.set(key, "REDACTED");
          redactedCount += 1;
          rules.add("strip_sensitive_query_params");
          masked = true;
          break;
        }
      }
      if (!masked && val && LEAK_DETECTION_PATTERNS.some((p) => p.pattern.test(val))) {
        parsed.searchParams.set(key, "REDACTED");
        redactedCount += 1;
        rules.add("strip_detected_secret_values");
      }
    }

    // Redact ASP.NET cookieless session path tokens like /(S(abc123))/ while preserving path structure
    if (/\/\(S\([^)]+\)\)\//i.test(parsed.pathname)) {
      parsed.pathname = parsed.pathname.replace(/\/\(S\([^)]+\)\)\//gi, "/(S(REDACTED))/");
      redactedCount += 1;
      rules.add("strip_path_session_tokens");
    }

    // Scrub any leaked email/token embedded directly inside URL path segments
    const pathScrub = scrubSecretsFromText(decodeURIComponent(parsed.pathname));
    if (pathScrub.redactedCount > 0) {
      parsed.pathname = pathScrub.value.replace(/\[REDACTED:[A-Z]+\]/g, "REDACTED");
      redactedCount += pathScrub.redactedCount;
      for (const r of pathScrub.rulesApplied) rules.add(r);
    }

    return { value: parsed.toString(), redactedCount, rulesApplied: Array.from(rules) };
  } catch {
    return { value: "https://invalid-url.example.test/redacted", redactedCount: 1, rulesApplied: ["fallback_invalid_url"] };
  }
}

export function redactHeaders(
  headers?: Record<string, string>
): SanitizationResult<Record<string, string>> {
  const out: Record<string, string> = {};
  const rules = new Set<string>();
  let redactedCount = 0;

  if (!headers) {
    return { value: out, redactedCount: 0, rulesApplied: [] };
  }

  for (const [rawKey, rawVal] of Object.entries(headers)) {
    const keyLower = rawKey.toLowerCase();
    if (SENSITIVE_HEADER_KEYS.has(keyLower) || /token|secret|auth|cookie|key/i.test(keyLower)) {
      out[keyLower] = "[REDACTED]";
      redactedCount += 1;
      rules.add(keyLower.includes("cookie") ? "strip_cookies" : "strip_authorization_headers");
    } else if (typeof rawVal === "string" && LEAK_DETECTION_PATTERNS.some((p) => p.pattern.test(rawVal))) {
      out[keyLower] = "[REDACTED]";
      redactedCount += 1;
      rules.add("strip_detected_secret_values");
    } else {
      out[keyLower] = String(rawVal);
    }
  }

  return { value: out, redactedCount, rulesApplied: Array.from(rules) };
}

export function classifySensitiveInput(
  fieldNameOrLabel: string,
  inputType?: string
): { isSensitive: boolean; placeholder: string; rule?: string } {
  const lowerType = (inputType || "").toLowerCase();
  if (lowerType === "password") {
    return { isSensitive: true, placeholder: "[REDACTED:PASSWORD]", rule: "mask_password_inputs" };
  }
  if (lowerType === "email" || lowerType === "tel") {
    return { isSensitive: true, placeholder: "[REDACTED:PII]", rule: "mask_pii_fields" };
  }
  for (const entry of SENSITIVE_FIELD_PATTERNS) {
    if (entry.pattern.test(fieldNameOrLabel)) {
      return { isSensitive: true, placeholder: entry.token, rule: entry.rule };
    }
  }
  return { isSensitive: false, placeholder: "" };
}

export function inferRedactedSchema(
  bodyText?: string,
  depth = 0
): SanitizationResult<Record<string, unknown> | undefined> {
  if (!bodyText || !bodyText.trim()) {
    return { value: undefined, redactedCount: 0, rulesApplied: [] };
  }
  // Ignore binary / gzip / non-printable payloads (e.g. application/x-clarity-gzip)
  if (/[\x00-\x08\x0E-\x1F]/.test(bodyText.slice(0, 64))) {
    return { value: undefined, redactedCount: 0, rulesApplied: [] };
  }
  const rules = new Set<string>();
  let redactedCount = 0;

  const NUMERIC_SECRET_RE = /(^(otp|pin|cvv|cvc)$|pass(word|code)|card|phone|mobile|passport|ssn)/i;

  const inspectValue = (val: unknown, keyHint: string, currentDepth: number): unknown => {
    if (currentDepth > 4) return "truncated";
    if (val === null) return "null";

    // Preserve boolean feature flags (e.g. isOTPEnabled, isPassportModuleEnabled) to avoid over-redaction
    if (typeof val === "boolean") return "boolean";

    // Preserve numeric config counters/TTLs (e.g. OTPRegenerateCoolingSeconds) unless key is a numeric secret
    if (typeof val === "number") {
      if (NUMERIC_SECRET_RE.test(keyHint)) {
        redactedCount += 1;
        rules.add("mask_numeric_secret_fields");
        return "redacted_string";
      }
      return "number";
    }

    if (Array.isArray(val)) {
      if (val.length === 0) return "array";
      return [inspectValue(val[0], keyHint, currentDepth + 1)];
    }
    if (typeof val === "object") {
      const schemaObj: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(val as Record<string, unknown>)) {
        schemaObj[k] = inspectValue(v, k, currentDepth + 1);
      }
      return schemaObj;
    }
    if (typeof val === "string") {
      const sensitive = classifySensitiveInput(keyHint);
      if (sensitive.isSensitive) {
        redactedCount += 1;
        if (sensitive.rule) rules.add(sensitive.rule);
        return "redacted_string";
      }
      if (LEAK_DETECTION_PATTERNS.some((p) => p.pattern.test(val))) {
        redactedCount += 1;
        rules.add("strip_detected_secret_values");
        return "redacted_string";
      }
      return "string";
    }
    return typeof val;
  };

  try {
    const parsed = JSON.parse(bodyText);
    const result = inspectValue(parsed, "", depth);
    if (result && typeof result === "object" && !Array.isArray(result)) {
      return { value: result as Record<string, unknown>, redactedCount, rulesApplied: Array.from(rules) };
    }
    return { value: { _root: result }, redactedCount, rulesApplied: Array.from(rules) };
  } catch {
    // Handle application/x-www-form-urlencoded keys only (never raw values)
    if (bodyText.includes("=") && !bodyText.trimStart().startsWith("<")) {
      const formSchema: Record<string, unknown> = {};
      const params = new URLSearchParams(bodyText);
      for (const [k] of params.entries()) {
        const sensitive = classifySensitiveInput(k);
        if (sensitive.isSensitive) {
          redactedCount += 1;
          if (sensitive.rule) rules.add(sensitive.rule);
          formSchema[k] = "redacted_string";
        } else {
          formSchema[k] = "string";
        }
      }
      if (Object.keys(formSchema).length > 0) {
        return { value: formSchema, redactedCount, rulesApplied: Array.from(rules) };
      }
    }
    return { value: undefined, redactedCount, rulesApplied: Array.from(rules) };
  }
}

function normalizeMethod(method: string): HttpMethod {
  const upper = (method || "GET").toUpperCase();
  const allowed: HttpMethod[] = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"];
  return allowed.includes(upper as HttpMethod) ? (upper as HttpMethod) : "GET";
}

function normalizeResourceType(resourceType: string): NetworkResourceType {
  const lower = (resourceType || "other").toLowerCase();
  if (lower === "document") return "document";
  if (lower === "xhr") return "xhr";
  if (lower === "fetch") return "fetch";
  if (lower === "websocket") return "websocket";
  return "other";
}

const PUBLIC_CATALOG_URL_RE = /\/master\/(center|visacategory|subvisacategory)\//i;
const SAFE_CATALOG_FIELDS = new Set([
  "code",
  "isocode",
  "centercode",
  "centername",
  "name",
  "categorycode",
  "categoryname",
  "visacategorycode",
  "visacategoryname",
  "subcategorycode",
  "subcategoryname"
]);

function extractSafeCatalogItems(url: string, bodyText?: string): Array<Record<string, string>> | undefined {
  if (!bodyText || !PUBLIC_CATALOG_URL_RE.test(url)) return undefined;
  try {
    const parsed = JSON.parse(bodyText);
    const rows = Array.isArray(parsed) ? parsed : Array.isArray(parsed?.data) ? parsed.data : [];
    if (!rows.length) return undefined;
    const out: Array<Record<string, string>> = [];
    for (const row of rows.slice(0, 80)) {
      if (!row || typeof row !== "object" || Array.isArray(row)) continue;
      const item: Record<string, string> = {};
      for (const [k, v] of Object.entries(row as Record<string, unknown>)) {
        if (typeof v === "string" && v.trim() && SAFE_CATALOG_FIELDS.has(k.toLowerCase())) {
          const scrubbed = scrubSecretsFromText(v.trim()).value;
          if (!scrubbed.includes("[REDACTED:")) {
            item[k] = scrubbed.slice(0, 140);
          }
        }
      }
      if (Object.keys(item).length > 0) out.push(item);
    }
    return out.length > 0 ? out : undefined;
  } catch {
    return undefined;
  }
}

export function sanitizeNetworkCapture(
  raw: RawNetworkCapture
): SanitizationResult<SanitizedNetworkEvent> {
  const urlRes = redactUrl(raw.url);
  const reqHeaders = redactHeaders(raw.request_headers);
  const resHeaders = redactHeaders(raw.response_headers);
  const reqSchema = inferRedactedSchema(raw.request_body_text);
  const resSchema = inferRedactedSchema(raw.response_body_text);
  const catalogItems = extractSafeCatalogItems(urlRes.value, raw.response_body_text);
  if (catalogItems) {
    resSchema.value = { ...(resSchema.value ?? {}), _catalog_items: catalogItems };
  }

  const rules = new Set<string>([
    "enforce_schema_only_payloads",
    ...urlRes.rulesApplied,
    ...reqHeaders.rulesApplied,
    ...resHeaders.rulesApplied,
    ...reqSchema.rulesApplied,
    ...resSchema.rulesApplied
  ]);

  const sanitized: SanitizedNetworkEvent = {
    request_id: raw.request_id,
    timestamp: raw.timestamp,
    method: normalizeMethod(raw.method),
    url: urlRes.value,
    resource_type: normalizeResourceType(raw.resource_type),
    status_code: Math.max(0, Math.min(599, Number(raw.status_code) || 0)),
    redacted: true
  };

  if (typeof raw.duration_ms === "number" && raw.duration_ms >= 0) {
    sanitized.duration_ms = Math.round(raw.duration_ms);
  }
  if (Object.keys(reqHeaders.value).length > 0) {
    sanitized.request_headers = reqHeaders.value;
  }
  if (Object.keys(resHeaders.value).length > 0) {
    sanitized.response_headers = resHeaders.value;
  }
  if (reqSchema.value) {
    sanitized.request_payload_schema = reqSchema.value;
  }
  if (resSchema.value) {
    sanitized.response_payload_schema = resSchema.value;
  }

  return {
    value: sanitized,
    redactedCount:
      urlRes.redactedCount +
      reqHeaders.redactedCount +
      resHeaders.redactedCount +
      reqSchema.redactedCount +
      resSchema.redactedCount,
    rulesApplied: Array.from(rules)
  };
}

/**
 * Fail-closed verification: scans serialized artifact JSON for leaked secret patterns.
 * Throws an error to block export if any unredacted secret signature is detected.
 */
export function assertFailClosedSanitized(payload: unknown): void {
  const serialized = JSON.stringify(payload);
  for (const detector of LEAK_DETECTION_PATTERNS) {
    if (detector.pattern.test(serialized)) {
      throw new Error(
        `Fail-closed redaction guard blocked export: detected potential unredacted secret (${detector.name}).`
      );
    }
  }
}
