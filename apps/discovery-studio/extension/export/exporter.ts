import type { DiscoveryPackage, RecordedAction, RecordingSessionState } from "../recording/types.js";
import { correlateEvents } from "../correlation/correlator.js";
import {
  assertFailClosedSanitized,
  REDACTION_POLICY_VERSION,
  redactUrl,
  scrubSecretsFromText
} from "../redaction/sanitizer.js";

function sanitizeActionForExport(
  action: RecordedAction
): { action: RecordedAction; redactedCount: number; rulesApplied: string[] } {
  let redactedCount = 0;
  const rules = new Set<string>();

  const scrub = (val?: string): string | undefined => {
    if (!val) return val;
    const res = scrubSecretsFromText(val);
    redactedCount += res.redactedCount;
    for (const r of res.rulesApplied) rules.add(r);
    return res.value;
  };

  const urlRes = redactUrl(action.page_url);
  redactedCount += urlRes.redactedCount;
  for (const r of urlRes.rulesApplied) rules.add(r);

  const sanitized: RecordedAction = {
    ...action,
    page_url: urlRes.value,
    ...(action.target
      ? {
          target: {
            ...action.target,
            css_selector: scrub(action.target.css_selector) ?? action.target.css_selector,
            label: scrub(action.target.label)
          }
        }
      : {}),
    ...(action.value_preview !== undefined ? { value_preview: scrub(action.value_preview) } : {}),
    ...(action.operator_note !== undefined ? { operator_note: scrub(action.operator_note) } : {})
  };

  return { action: sanitized, redactedCount, rulesApplied: Array.from(rules) };
}

export function buildDiscoveryPackage(
  state: RecordingSessionState,
  browserVersion = "Chrome MV3"
): DiscoveryPackage {
  if (!state.session_id || !state.started_at || !state.start_url) {
    throw new Error("Cannot export DiscoveryPackage: no active or completed session.");
  }
  if (!state.operator_consent_confirmed) {
    throw new Error("Cannot export DiscoveryPackage: operator consent was not confirmed.");
  }

  let extraRedactedCount = 0;
  const extraRules = new Set<string>();
  const sanitizedActions = state.actions.map((a) => {
    const res = sanitizeActionForExport(a);
    extraRedactedCount += res.redactedCount;
    for (const r of res.rulesApplied) extraRules.add(r);
    return res.action;
  });

  const sanitizedNetworkEvents = state.network_events.map((evt) => {
    const u = redactUrl(evt.url);
    extraRedactedCount += u.redactedCount;
    for (const r of u.rulesApplied) extraRules.add(r);
    return { ...evt, url: u.value };
  });

  const correlations = correlateEvents(sanitizedActions, sanitizedNetworkEvents);
  const startUrlRedacted = redactUrl(state.start_url);
  const rulesApplied = Array.from(
    new Set([
      "enforce_schema_only_payloads",
      ...state.rules_applied,
      ...startUrlRedacted.rulesApplied,
      ...extraRules
    ])
  );

  const nowIso = new Date().toISOString();
  const pkg: DiscoveryPackage = {
    schema_version: "1.0.0",
    package_id: `pkg_${state.session_id}`,
    captured_at: nowIso,
    session: {
      session_id: state.session_id,
      started_at: state.started_at,
      ended_at: state.ended_at ?? nowIso,
      start_url: startUrlRedacted.value,
      origin_host: state.origin_host ?? undefined,
      browser_name: "Chrome",
      browser_version: browserVersion,
      capture_engine: "chrome.debugger",
      operator_consent_confirmed: true,
      tags: state.tags.length > 0 ? state.tags : ["sanitized"]
    },
    redaction: {
      status: "redacted",
      policy_version: REDACTION_POLICY_VERSION,
      redacted_fields_count: state.redacted_fields_count + startUrlRedacted.redactedCount + extraRedactedCount,
      rules_applied: rulesApplied
    },
    actions: sanitizedActions,
    network_events: sanitizedNetworkEvents,
    correlations,
    evidence: {
      redacted_har_ref: `${state.session_id}.redacted.har`,
      dom_snapshots: state.dom_snapshots,
      screenshots: state.screenshots
    }
  };

  // Fail-closed verification: throws if any leaked secret signature is found
  assertFailClosedSanitized(pkg);
  return pkg;
}

export function buildRedactedHar(pkg: DiscoveryPackage): Record<string, unknown> {
  const har = {
    log: {
      version: "1.2",
      creator: {
        name: "Alamia Discovery Studio",
        version: "0.1.0"
      },
      comment: `Redacted HAR exported under policy v${pkg.redaction.policy_version}. Payloads replaced by schemas.`,
      entries: pkg.network_events.map((evt) => ({
        startedDateTime: evt.timestamp,
        time: evt.duration_ms ?? 0,
        request: {
          method: evt.method,
          url: evt.url,
          httpVersion: "HTTP/2",
          headers: Object.entries(evt.request_headers ?? {}).map(([name, value]) => ({
            name,
            value
          })),
          queryString: [],
          cookies: [],
          headersSize: -1,
          bodySize: -1,
          postData: evt.request_payload_schema
            ? {
                mimeType: "application/json",
                text: JSON.stringify(evt.request_payload_schema)
              }
            : undefined
        },
        response: {
          status: evt.status_code,
          statusText: "",
          httpVersion: "HTTP/2",
          headers: Object.entries(evt.response_headers ?? {}).map(([name, value]) => ({
            name,
            value
          })),
          cookies: [],
          content: {
            size: 0,
            mimeType: "application/json",
            text: evt.response_payload_schema
              ? JSON.stringify(evt.response_payload_schema)
              : ""
          },
          redirectURL: "",
          headersSize: -1,
          bodySize: -1
        },
        cache: {},
        timings: {
          send: 0,
          wait: evt.duration_ms ?? 0,
          receive: 0
        }
      }))
    }
  };

  assertFailClosedSanitized(har);
  return har;
}
