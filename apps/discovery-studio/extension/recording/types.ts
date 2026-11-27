export type RecordingStatus = "IDLE" | "RECORDING" | "PAUSED" | "STOPPED" | "INTERRUPTED";

export type SemanticActionType =
  | "navigation"
  | "click"
  | "input"
  | "select"
  | "submit"
  | "file_upload"
  | "human_checkpoint"
  | "annotation";

export interface ActionTarget {
  css_selector?: string;
  role?: string;
  label?: string;
  input_type?: string;
}

export interface RecordedAction {
  action_id: string;
  timestamp: string;
  type: SemanticActionType;
  page_url: string;
  target?: ActionTarget;
  value_redacted?: boolean;
  value_preview?: string;
  operator_note?: string;
}

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE" | "OPTIONS" | "HEAD";
export type NetworkResourceType = "document" | "xhr" | "fetch" | "websocket" | "other";

export interface RawNetworkCapture {
  request_id: string;
  timestamp: string;
  method: string;
  url: string;
  resource_type: string;
  status_code: number;
  duration_ms?: number;
  request_headers?: Record<string, string>;
  response_headers?: Record<string, string>;
  request_body_text?: string;
  response_body_text?: string;
  initiator_type?: string;
}

export interface SanitizedNetworkEvent {
  request_id: string;
  timestamp: string;
  method: HttpMethod;
  url: string;
  resource_type: NetworkResourceType;
  status_code: number;
  duration_ms?: number;
  request_headers?: Record<string, string>;
  response_headers?: Record<string, string>;
  request_payload_schema?: Record<string, unknown>;
  response_payload_schema?: Record<string, unknown>;
  redacted: true;
}

export interface EventCorrelation {
  correlation_id: string;
  action_id: string;
  request_ids: string[];
  confidence: number;
  rationale?: string;
}

export interface ScreenshotRef {
  screenshot_id: string;
  timestamp: string;
  page_url: string;
  artifact_ref: string;
}

export interface DomSnapshotRef {
  snapshot_id: string;
  timestamp: string;
  page_url: string;
  artifact_ref: string;
}

export interface RecordingSessionState {
  status: RecordingStatus;
  session_id: string | null;
  tab_id: number | null;
  started_at: string | null;
  ended_at: string | null;
  start_url: string | null;
  origin_host: string | null;
  operator_consent_confirmed: boolean;
  tags: string[];
  actions: RecordedAction[];
  network_events: SanitizedNetworkEvent[];
  redacted_fields_count: number;
  rules_applied: string[];
  dom_snapshots: DomSnapshotRef[];
  screenshots: ScreenshotRef[];
  interruption_reason?: string;
}

export interface DiscoveryPackage {
  schema_version: "1.0.0";
  package_id: string;
  captured_at: string;
  session: {
    session_id: string;
    started_at: string;
    ended_at: string;
    start_url: string;
    origin_host?: string;
    browser_name?: string;
    browser_version?: string;
    capture_engine: "chrome.debugger" | "playwright_trace";
    operator_consent_confirmed: true;
    tags?: string[];
  };
  redaction: {
    status: "redacted";
    policy_version: string;
    redacted_fields_count: number;
    rules_applied: string[];
  };
  actions: RecordedAction[];
  network_events: SanitizedNetworkEvent[];
  correlations: EventCorrelation[];
  evidence: {
    redacted_har_ref?: string;
    dom_snapshots: DomSnapshotRef[];
    screenshots: ScreenshotRef[];
  };
}
