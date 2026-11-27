import { classifySensitiveInput, redactUrl } from "../redaction/sanitizer.js";
import type { ActionTarget, RecordedAction, SemanticActionType } from "../recording/types.js";

declare global {
  interface Window {
    __ALAMIA_DISCOVERY_OBSERVER_LOADED__?: boolean;
  }
}

if (!window.__ALAMIA_DISCOVERY_OBSERVER_LOADED__) {
  window.__ALAMIA_DISCOVERY_OBSERVER_LOADED__ = true;

  let active = false;
  let paused = false;
  let bannerEl: HTMLDivElement | null = null;

  const buildSelector = (el: Element): string => {
    if (el.id) return `#${CSS.escape(el.id)}`;
    const tag = el.tagName.toLowerCase();
    const name = el.getAttribute("name");
    if (name) return `${tag}[name="${name}"]`;
    const dataTestId = el.getAttribute("data-testid") || el.getAttribute("data-action");
    if (dataTestId) return `${tag}[data-testid="${dataTestId}"]`;
    const aria = el.getAttribute("aria-label");
    if (aria) return `${tag}[aria-label="${aria.slice(0, 40)}"]`;
    const cls = Array.from(el.classList).slice(0, 2).join(".");
    return cls ? `${tag}.${cls}` : tag;
  };

  const extractTarget = (el: Element): ActionTarget => {
    const htmlEl = el as HTMLElement;
    const inputEl = el as HTMLInputElement;
    const labelText =
      el.getAttribute("aria-label") ||
      el.getAttribute("placeholder") ||
      (htmlEl.innerText ? htmlEl.innerText.trim().slice(0, 60) : "") ||
      el.getAttribute("name") ||
      undefined;

    return {
      css_selector: buildSelector(el),
      role: el.getAttribute("role") || el.tagName.toLowerCase(),
      label: labelText,
      input_type: inputEl.type || undefined
    };
  };

  const sendAction = (
    type: SemanticActionType,
    target?: ActionTarget,
    extra?: { value_redacted?: boolean; value_preview?: string; operator_note?: string }
  ): void => {
    if (!active || paused) return;
    const urlRes = redactUrl(window.location.href);
    const action: Omit<RecordedAction, "action_id"> = {
      timestamp: new Date().toISOString(),
      type,
      page_url: urlRes.value,
      ...(target ? { target } : {}),
      ...(extra ?? {})
    };
    chrome.runtime.sendMessage({ kind: "CONTENT_ACTION", action }).catch(() => {});
  };

  const removeBanner = (): void => {
    if (bannerEl && bannerEl.parentNode) {
      bannerEl.parentNode.removeChild(bannerEl);
    }
    bannerEl = null;
  };

  const renderBanner = (): void => {
    if (!active) {
      removeBanner();
      return;
    }
    if (!bannerEl) {
      bannerEl = document.createElement("div");
      bannerEl.id = "__alamia-discovery-banner";
      Object.assign(bannerEl.style, {
        position: "fixed",
        bottom: "14px",
        right: "14px",
        zIndex: "2147483647",
        background: "#0f172a",
        color: "#f8fafc",
        border: "1px solid #334155",
        borderRadius: "8px",
        padding: "8px 12px",
        fontFamily: "system-ui, -apple-system, sans-serif",
        fontSize: "12px",
        display: "flex",
        alignItems: "center",
        gap: "10px",
        boxShadow: "0 10px 25px rgba(0,0,0,0.35)"
      });
      document.documentElement.appendChild(bannerEl);
    }

    const dotColor = paused ? "#f59e0b" : "#ef4444";
    const statusText = paused ? "PAUSED" : "RECORDING";

    bannerEl.innerHTML = `
      <span style="width:8px;height:8px;border-radius:50%;background:${dotColor};display:inline-block;"></span>
      <strong style="letter-spacing:0.03em;">Alamia Discovery: ${statusText}</strong>
      <button id="__alamia-btn-checkpoint" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;">Mark Checkpoint</button>
      <button id="__alamia-btn-stop" style="background:#dc2626;color:#ffffff;border:none;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;">Stop</button>
    `;

    bannerEl.querySelector("#__alamia-btn-checkpoint")?.addEventListener("click", (e) => {
      e.stopPropagation();
      const note = window.prompt("Checkpoint label (e.g. OTP entered, CAPTCHA solved, Payment stop):");
      if (note && note.trim()) {
        sendAction("human_checkpoint", undefined, { operator_note: note.trim() });
      }
    });

    bannerEl.querySelector("#__alamia-btn-stop")?.addEventListener("click", (e) => {
      e.stopPropagation();
      chrome.runtime.sendMessage({ kind: "STOP_RECORDING" }).catch(() => {});
    });
  };

  document.addEventListener(
    "click",
    (event) => {
      if (!active || paused) return;
      const targetEl = event.target as Element | null;
      if (!targetEl || targetEl.closest("#__alamia-discovery-banner")) return;
      const interactive = targetEl.closest("button, a, [role='button'], input[type='submit'], input[type='button']");
      if (interactive) {
        sendAction("click", extractTarget(interactive));
      }
    },
    true
  );

  document.addEventListener(
    "change",
    (event) => {
      if (!active || paused) return;
      const targetEl = event.target as HTMLInputElement | HTMLSelectElement | null;
      if (!targetEl || targetEl.closest("#__alamia-discovery-banner")) return;

      const target = extractTarget(targetEl);
      if (targetEl.tagName === "SELECT") {
        sendAction("select", target, { value_redacted: false, value_preview: "[SELECTED_OPTION]" });
        return;
      }
      if (targetEl.type === "file") {
        sendAction("file_upload", target, { value_redacted: true, value_preview: "[REDACTED:FILE]" });
        return;
      }

      const fieldHint = `${targetEl.name || ""} ${targetEl.id || ""} ${target.label || ""}`;
      const classification = classifySensitiveInput(fieldHint, targetEl.type);
      if (classification.isSensitive) {
        sendAction("input", target, {
          value_redacted: true,
          value_preview: classification.placeholder
        });
      } else {
        sendAction("input", target, {
          value_redacted: false,
          value_preview: `[TEXT:${(targetEl.value || "").length} chars]`
        });
      }
    },
    true
  );

  document.addEventListener(
    "submit",
    (event) => {
      if (!active || paused) return;
      const form = event.target as HTMLFormElement | null;
      if (!form) return;
      sendAction("submit", extractTarget(form));
    },
    true
  );

  // SPA navigation detection
  window.addEventListener("popstate", () => sendAction("navigation"));
  window.addEventListener("hashchange", () => sendAction("navigation"));

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.kind === "SET_OBSERVER_STATE") {
      active = Boolean(msg.active);
      paused = Boolean(msg.paused);
      renderBanner();
      sendResponse({ ok: true });
    }
    return false;
  });
}
