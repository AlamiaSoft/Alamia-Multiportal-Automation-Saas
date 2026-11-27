import { CdpDebuggerClient } from "../debugger/cdp-client.js";
import { buildDiscoveryPackage, buildRedactedHar } from "../export/exporter.js";
import {
  loadSessionState,
  resetSessionState,
  saveSessionState
} from "../recording/state.js";
import type { RecordedAction } from "../recording/types.js";
import { redactUrl, sanitizeNetworkCapture } from "../redaction/sanitizer.js";

let actionCounter = 1;

async function updateBadge(status: string): Promise<void> {
  if (status === "RECORDING") {
    await chrome.action.setBadgeText({ text: "REC" });
    await chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
  } else if (status === "PAUSED") {
    await chrome.action.setBadgeText({ text: "PAUS" });
    await chrome.action.setBadgeBackgroundColor({ color: "#d97706" });
  } else {
    await chrome.action.setBadgeText({ text: "" });
  }
}

async function syncContentObserver(tabId: number, active: boolean, paused: boolean): Promise<void> {
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      files: ["content/observer.js"]
    });
    await chrome.tabs.sendMessage(tabId, { kind: "SET_OBSERVER_STATE", active, paused });
  } catch {
    // Restricted chrome:// or extension pages cannot receive content scripts
  }
}

const cdpClient = new CdpDebuggerClient({
  onNetworkCapture: async (raw) => {
    const state = await loadSessionState();
    if (state.status !== "RECORDING") return;

    const sanitized = sanitizeNetworkCapture(raw);
    state.network_events.push(sanitized.value);
    state.redacted_fields_count += sanitized.redactedCount;
    for (const rule of sanitized.rulesApplied) {
      if (!state.rules_applied.includes(rule)) {
        state.rules_applied.push(rule);
      }
    }
    await saveSessionState(state);
  },
  onNavigation: async (url, timestamp) => {
    const state = await loadSessionState();
    if (state.status !== "RECORDING") return;

    const redacted = redactUrl(url);
    state.actions.push({
      action_id: `act_${String(actionCounter++).padStart(3, "0")}`,
      timestamp,
      type: "navigation",
      page_url: redacted.value
    });
    state.redacted_fields_count += redacted.redactedCount;
    await saveSessionState(state);

    if (state.tab_id !== null) {
      await syncContentObserver(state.tab_id, true, false);
    }
  },
  onDetached: async (reason) => {
    const state = await loadSessionState();
    if (state.status === "RECORDING" || state.status === "PAUSED") {
      state.status = "INTERRUPTED";
      state.ended_at = new Date().toISOString();
      state.interruption_reason = `Debugger detached: ${reason}`;
      await saveSessionState(state);
      await updateBadge("INTERRUPTED");
      if (state.tab_id !== null) {
        await syncContentObserver(state.tab_id, false, false);
      }
    }
  }
});

chrome.tabs.onRemoved.addListener(async (tabId) => {
  const state = await loadSessionState();
  if (state.tab_id === tabId && (state.status === "RECORDING" || state.status === "PAUSED")) {
    await cdpClient.detach();
    state.status = "INTERRUPTED";
    state.ended_at = new Date().toISOString();
    state.interruption_reason = "Recorded tab was closed.";
    await saveSessionState(state);
    await updateBadge("INTERRUPTED");
  }
});

async function downloadJsonArtifact(filename: string, data: unknown): Promise<void> {
  const jsonText = JSON.stringify(data, null, 2);
  const dataUrl = `data:application/json;charset=utf-8,${encodeURIComponent(jsonText)}`;
  await chrome.downloads.download({
    url: dataUrl,
    filename,
    saveAs: true
  });
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  (async () => {
    try {
      if (msg?.kind === "GET_STATE") {
        const state = await loadSessionState();
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "START_RECORDING") {
        const [activeTab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!activeTab?.id || !activeTab.url || !activeTab.url.startsWith("http")) {
          sendResponse({
            ok: false,
            error: "Open an http/https portal tab before starting Discovery Studio."
          });
          return;
        }
        if (!msg.consentConfirmed) {
          sendResponse({
            ok: false,
            error: "Operator consent for chrome.debugger inspection is required."
          });
          return;
        }

        const state = await resetSessionState();
        actionCounter = 1;
        const now = new Date().toISOString();
        const urlObj = new URL(activeTab.url);

        state.status = "RECORDING";
        state.session_id = `sess_${Date.now()}`;
        state.tab_id = activeTab.id;
        state.started_at = now;
        state.start_url = redactUrl(activeTab.url).value;
        state.origin_host = urlObj.host;
        state.operator_consent_confirmed = true;
        state.tags = Array.isArray(msg.tags) ? msg.tags : [];

        await cdpClient.attach(activeTab.id);
        await saveSessionState(state);
        await updateBadge("RECORDING");
        await syncContentObserver(activeTab.id, true, false);

        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "PAUSE_RECORDING") {
        const state = await loadSessionState();
        if (state.status !== "RECORDING") {
          sendResponse({ ok: false, error: "Session is not actively recording." });
          return;
        }
        state.status = "PAUSED";
        cdpClient.setPaused(true);
        await saveSessionState(state);
        await updateBadge("PAUSED");
        if (state.tab_id !== null) {
          await syncContentObserver(state.tab_id, true, true);
        }
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "RESUME_RECORDING") {
        const state = await loadSessionState();
        if (state.status !== "PAUSED") {
          sendResponse({ ok: false, error: "Session is not paused." });
          return;
        }
        state.status = "RECORDING";
        cdpClient.setPaused(false);
        await saveSessionState(state);
        await updateBadge("RECORDING");
        if (state.tab_id !== null) {
          await syncContentObserver(state.tab_id, true, false);
        }
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "STOP_RECORDING") {
        const state = await loadSessionState();
        await cdpClient.detach();
        state.status = "STOPPED";
        state.ended_at = new Date().toISOString();
        await saveSessionState(state);
        await updateBadge("STOPPED");
        if (state.tab_id !== null) {
          await syncContentObserver(state.tab_id, false, false);
        }
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "ADD_CHECKPOINT") {
        const state = await loadSessionState();
        if (state.status !== "RECORDING" && state.status !== "PAUSED") {
          sendResponse({ ok: false, error: "Start a recording session first." });
          return;
        }
        const pageUrl = state.start_url || "https://portal.example.test/";
        const action: RecordedAction = {
          action_id: `act_${String(actionCounter++).padStart(3, "0")}`,
          timestamp: new Date().toISOString(),
          type: "human_checkpoint",
          page_url: pageUrl,
          operator_note: String(msg.note || "Operator checkpoint")
        };
        state.actions.push(action);
        await saveSessionState(state);
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "CONTENT_ACTION") {
        const state = await loadSessionState();
        if (state.status !== "RECORDING") {
          sendResponse({ ok: true });
          return;
        }
        const incoming = msg.action as Omit<RecordedAction, "action_id">;
        state.actions.push({
          ...incoming,
          action_id: `act_${String(actionCounter++).padStart(3, "0")}`
        });
        if (incoming.value_redacted) {
          state.redacted_fields_count += 1;
          if (!state.rules_applied.includes("mask_sensitive_content_inputs")) {
            state.rules_applied.push("mask_sensitive_content_inputs");
          }
        }
        await saveSessionState(state);
        sendResponse({ ok: true });
        return;
      }

      if (msg?.kind === "EXPORT_PACKAGE") {
        const state = await loadSessionState();
        const pkg = buildDiscoveryPackage(state);
        const filename = `alamia-discovery-${pkg.session.session_id}.discovery-package.json`;
        await downloadJsonArtifact(filename, pkg);
        sendResponse({ ok: true, filename, package: pkg });
        return;
      }

      if (msg?.kind === "EXPORT_HAR") {
        const state = await loadSessionState();
        const pkg = buildDiscoveryPackage(state);
        const har = buildRedactedHar(pkg);
        const filename = `alamia-discovery-${pkg.session.session_id}.redacted.har`;
        await downloadJsonArtifact(filename, har);
        sendResponse({ ok: true, filename });
        return;
      }

      if (msg?.kind === "RESET_SESSION") {
        await cdpClient.detach();
        const fresh = await resetSessionState();
        await updateBadge("IDLE");
        sendResponse({ ok: true, state: fresh });
        return;
      }

      sendResponse({ ok: false, error: `Unknown message kind: ${String(msg?.kind)}` });
    } catch (err) {
      sendResponse({ ok: false, error: err instanceof Error ? err.message : String(err) });
    }
  })();

  return true;
});
