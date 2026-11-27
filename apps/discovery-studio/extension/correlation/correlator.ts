import type {
  EventCorrelation,
  RecordedAction,
  SanitizedNetworkEvent
} from "../recording/types.js";

export interface CorrelatorOptions {
  /** Max milliseconds after a user action to associate network requests (default 2500ms). */
  windowMs?: number;
}

/**
 * Correlates semantic user actions with network requests based on timestamp proximity,
 * HTTP verb semantics, and resource type.
 */
export function correlateEvents(
  actions: RecordedAction[],
  networkEvents: SanitizedNetworkEvent[],
  options: CorrelatorOptions = {}
): EventCorrelation[] {
  const windowMs = options.windowMs ?? 2500;
  const correlations: EventCorrelation[] = [];
  let seq = 1;

  const sortedActions = [...actions].sort(
    (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp)
  );
  const sortedNet = [...networkEvents].sort(
    (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp)
  );

  for (let i = 0; i < sortedActions.length; i++) {
    const action = sortedActions[i];
    if (action.type === "annotation" || action.type === "input") {
      continue;
    }

    const actionTs = Date.parse(action.timestamp);
    if (Number.isNaN(actionTs)) continue;

    const nextActionTs =
      i + 1 < sortedActions.length ? Date.parse(sortedActions[i + 1].timestamp) : Infinity;
    const upperBound = Math.min(actionTs + windowMs, nextActionTs);

    const matched = sortedNet.filter((req) => {
      const reqTs = Date.parse(req.timestamp);
      if (Number.isNaN(reqTs)) return false;
      return reqTs >= actionTs - 50 && reqTs <= upperBound;
    });

    if (matched.length === 0) continue;

    const firstDelta = Math.max(0, Date.parse(matched[0].timestamp) - actionTs);
    const hasApiCall = matched.some((r) => r.resource_type === "fetch" || r.resource_type === "xhr");
    const hasWriteVerb = matched.some((r) => ["POST", "PUT", "PATCH", "DELETE"].includes(r.method));

    let confidence = 0.65;
    if (firstDelta <= 300) confidence += 0.18;
    else if (firstDelta <= 1000) confidence += 0.1;

    if (hasApiCall) confidence += 0.08;
    if (action.type === "submit" && hasWriteVerb) confidence += 0.07;
    if (action.type === "navigation" && matched.some((r) => r.resource_type === "document")) {
      confidence += 0.12;
    }

    confidence = Number(Math.min(0.98, Math.max(0.5, confidence)).toFixed(2));

    const firstReq = matched[0];
    correlations.push({
      correlation_id: `corr_${String(seq++).padStart(3, "0")}`,
      action_id: action.action_id,
      request_ids: matched.map((r) => r.request_id),
      confidence,
      rationale: `${matched.length} request(s) starting with ${firstReq.method} ${firstReq.url} fired ${firstDelta}ms after ${action.type} action.`
    });
  }

  return correlations;
}
