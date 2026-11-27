import test from "node:test";
import assert from "node:assert/strict";
import { buildSync } from "esbuild";
import { writeFileSync, rmSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const extRoot = resolve(__dirname, "..");

// Bundle TS modules on the fly for Node test runner
const bundlePath = resolve(__dirname, ".test-bundle.mjs");
buildSync({
  stdin: {
    contents: `
      export * from "./redaction/sanitizer.ts";
      export * from "./correlation/correlator.ts";
      export * from "./export/exporter.ts";
      export * from "./capture/milestone-detector.ts";
    `,
    resolveDir: extRoot,
    loader: "ts"
  },
  bundle: true,
  format: "esm",
  platform: "node",
  outfile: bundlePath
});

const mod = await import(`file:///${bundlePath.replace(/\\/g, "/")}`);

test.after(() => {
  rmSync(bundlePath, { force: true });
});

test("redacts headers, URL query params, and infers schema-only payloads without leaking synthetic secrets", () => {
  const syntheticJwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U";
  const raw = {
    request_id: "req_101",
    timestamp: "2026-11-27T10:00:01.000Z",
    method: "POST",
    url: "https://portal.example.test/api/v1/auth/login?token=secret123&lang=en",
    resource_type: "Fetch",
    status_code: 200,
    duration_ms: 210,
    request_headers: {
      Authorization: `Bearer ${syntheticJwt}`,
      Cookie: "SESSIONID=super_secret_cookie",
      "Content-Type": "application/json"
    },
    response_headers: {
      "Set-Cookie": "auth=xyz987; HttpOnly"
    },
    request_body_text: JSON.stringify({
      email: "operator@example.test",
      password: "MySuperSecretPassword!",
      otp_code: "482910",
      location_code: "ISB"
    }),
    response_body_text: JSON.stringify({
      access_token: syntheticJwt,
      requires_otp: true
    })
  };

  const res = mod.sanitizeNetworkCapture(raw);
  const serialized = JSON.stringify(res.value);

  assert.equal(res.value.redacted, true);
  assert.ok(res.redactedCount >= 6);
  assert.equal(res.value.request_headers.authorization, "[REDACTED]");
  assert.equal(res.value.request_headers.cookie, "[REDACTED]");
  assert.equal(res.value.response_headers["set-cookie"], "[REDACTED]");
  assert.equal(res.value.request_payload_schema.password, "redacted_string");
  assert.equal(res.value.request_payload_schema.otp_code, "redacted_string");
  assert.equal(res.value.request_payload_schema.email, "redacted_string");
  assert.equal(res.value.request_payload_schema.location_code, "string");
  assert.equal(res.value.response_payload_schema.access_token, "redacted_string");

  // Ensure zero synthetic secrets survive serialization
  assert.ok(!serialized.includes("MySuperSecretPassword!"));
  assert.ok(!serialized.includes("482910"));
  assert.ok(!serialized.includes("super_secret_cookie"));
  assert.ok(!serialized.includes("secret123"));
  assert.ok(!serialized.includes(syntheticJwt));

  // Verify ASP.NET cookieless session path token redaction preserves route structure
  const pathRes = mod.redactUrl("https://pay.example.test/iCheckout/(S(abc123sessiontoken))/PaymentMethods/Group/10000");
  assert.equal(pathRes.value, "https://pay.example.test/iCheckout/(S(REDACTED))/PaymentMethods/Group/10000");
  assert.ok(pathRes.rulesApplied.includes("strip_path_session_tokens"));
});

test("fail-closed guard blocks export if an unredacted JWT or Bearer token is present", () => {
  const leaked = {
    note: "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
  };
  assert.throws(() => mod.assertFailClosedSanitized(leaked), /Fail-closed redaction guard/);
});

test("correlates actions to network events and exports valid DiscoveryPackage + redacted HAR", () => {
  const state = {
    status: "STOPPED",
    session_id: "sess_unit_001",
    tab_id: 1,
    started_at: "2026-11-27T10:00:00.000Z",
    ended_at: "2026-11-27T10:01:00.000Z",
    start_url: "https://portal.example.test/login",
    origin_host: "portal.example.test",
    operator_consent_confirmed: true,
    tags: ["unit-test"],
    actions: [
      {
        action_id: "act_001",
        timestamp: "2026-11-27T10:00:05.000Z",
        type: "submit",
        page_url: "https://portal.example.test/login",
        target: { css_selector: "#login-form", role: "form", label: "Login" }
      },
      {
        action_id: "act_002",
        timestamp: "2026-11-27T10:00:15.000Z",
        type: "human_checkpoint",
        page_url: "https://portal.example.test/otp",
        operator_note: "OTP verified manually"
      }
    ],
    network_events: [
      {
        request_id: "req_001",
        timestamp: "2026-11-27T10:00:05.150Z",
        method: "POST",
        url: "https://portal.example.test/api/v1/auth/login",
        resource_type: "fetch",
        status_code: 200,
        duration_ms: 150,
        request_headers: { "content-type": "application/json", authorization: "[REDACTED]" },
        request_payload_schema: { username: "string", password: "redacted_string" },
        redacted: true
      }
    ],
    redacted_fields_count: 2,
    rules_applied: ["strip_authorization_headers", "mask_password_inputs"],
    dom_snapshots: [],
    screenshots: []
  };

  const pkg = mod.buildDiscoveryPackage(state);
  assert.equal(pkg.schema_version, "1.0.0");
  assert.equal(pkg.redaction.status, "redacted");
  assert.equal(pkg.correlations.length, 1);
  assert.equal(pkg.correlations[0].action_id, "act_001");
  assert.deepEqual(pkg.correlations[0].request_ids, ["req_001"]);
  assert.ok(pkg.correlations[0].confidence >= 0.9);

  const har = mod.buildRedactedHar(pkg);
  assert.equal(har.log.version, "1.2");
  assert.equal(har.log.entries.length, 1);

  // Write temporary package for cross-language Python schema validation
  writeFileSync(resolve(__dirname, ".exported-sample.discovery-package.json"), JSON.stringify(pkg, null, 2));
});

test("avoids over-redacting boolean and numeric feature flags in response schemas", () => {
  const res = mod.inferRedactedSchema(
    JSON.stringify({
      isOTPEnabled: true,
      enablePassportType: false,
      OTPRegenerateCoolingSeconds: 60,
      OTP: "482910",
      accessToken: "secret_token_value"
    })
  );
  assert.equal(res.value.isOTPEnabled, "boolean");
  assert.equal(res.value.enablePassportType, "boolean");
  assert.equal(res.value.OTPRegenerateCoolingSeconds, "number");
  assert.equal(res.value.OTP, "redacted_string");
  assert.equal(res.value.accessToken, "redacted_string");
});

test("OTP checkpoint detector catches OTP screens without false positives on normal pages", () => {
  // Positive: OTP input present
  const hit = mod.detectMilestonesFromSignals({
    urlPath: "/your-details",
    title: "Your Details",
    headings: ["Applicant Details"],
    hasPasswordInput: false,
    hasOtpInput: true,
    hasCaptchaWidget: false,
    hasPaymentIframe: false,
    hasCardInput: false,
    hasCalendarWidget: false
  });
  assert.ok(hit.some((m) => m.key === "otp" && m.type === "human_checkpoint" && m.rationale === "otp_input_present"));

  // Negative: normal form mentioning 'adopt' / 'prototype' must NOT trigger OTP
  const clean = mod.detectMilestonesFromSignals({
    urlPath: "/applicant-form",
    title: "Adopt Prototype Settings",
    headings: ["Applicant Information"],
    hasPasswordInput: false,
    hasOtpInput: false,
    hasCaptchaWidget: false,
    hasPaymentIframe: false,
    hasCardInput: false,
    hasCalendarWidget: false
  });
  assert.equal(clean.length, 0);
});
