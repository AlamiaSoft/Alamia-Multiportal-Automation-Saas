import type { DiscoveryPackage, RecordingSessionState } from "../recording/types.js";
import { correlateEvents } from "../correlation/correlator.js";
import {
  assertFailClosedSanitized,
  REDACTION_POLICY_VERSION,
  redactUrl
} from "../redaction/sanitizer.js";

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

  const correlations = correlateEvents(state.actions, state.network_events);
  const startUrlRedacted = redactUrl(state.start_url);
  const rulesApplied = Array.from(
    new Set([
      "enforce_schema_only_payloads",
      ...state.rules_applied,
      ...startUrlRedacted.rulesApplied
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
      redacted_fields_count: state.redacted_fields_count + startUrlRedacted.redactedCount,
      rules_applied: rulesApplied
    },
    actions: state.actions,
    network_events: state.network_events,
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
