import type { RecordingSessionState } from "./types.js";

const STORAGE_KEY = "alamia_discovery_session_v1";

export function createIdleState(): RecordingSessionState {
  return {
    status: "IDLE",
    session_id: null,
    tab_id: null,
    started_at: null,
    ended_at: null,
    start_url: null,
    origin_host: null,
    operator_consent_confirmed: false,
    tags: [],
    actions: [],
    network_events: [],
    redacted_fields_count: 0,
    rules_applied: [],
    dom_snapshots: [],
    screenshots: []
  };
}

export async function loadSessionState(): Promise<RecordingSessionState> {
  const result = await chrome.storage.session.get(STORAGE_KEY);
  const stored = result[STORAGE_KEY] as RecordingSessionState | undefined;
  return stored ?? createIdleState();
}

export async function saveSessionState(state: RecordingSessionState): Promise<void> {
  await chrome.storage.session.set({ [STORAGE_KEY]: state });
}

export async function resetSessionState(): Promise<RecordingSessionState> {
  const fresh = createIdleState();
  await saveSessionState(fresh);
  return fresh;
}
