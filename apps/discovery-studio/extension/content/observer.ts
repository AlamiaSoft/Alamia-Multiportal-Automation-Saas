import { detectMilestonesFromSignals } from "../capture/milestone-detector.js";
import { classifySensitiveInput, redactUrl, scrubSecretsFromText } from "../redaction/sanitizer.js";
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
    const rawLabel =
      el.getAttribute("aria-label") ||
      el.getAttribute("placeholder") ||
      (htmlEl.innerText ? htmlEl.innerText.trim().slice(0, 60) : "") ||
      el.getAttribute("name") ||
      undefined;
    const labelText = rawLabel ? scrubSecretsFromText(rawLabel).value : undefined;

    return {
      css_selector: scrubSecretsFromText(buildSelector(el)).value,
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
    // Only render the floating recording pill in the top-level frame (never inside iframes)
    if (window !== window.top) return;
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
    const pauseLabel = paused ? "Resume" : "Pause";
    const pauseBg = paused ? "#0284c7" : "#d97706";

    bannerEl.innerHTML = `
      <span style="width:8px;height:8px;border-radius:50%;background:${dotColor};display:inline-block;"></span>
      <strong style="letter-spacing:0.03em;">Alamia Discovery: ${statusText}</strong>
      <button id="__alamia-btn-pause" style="background:${pauseBg};color:#ffffff;border:none;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:600;">${pauseLabel}</button>
      <button id="__alamia-btn-stop" style="background:#dc2626;color:#ffffff;border:none;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:600;">Stop</button>
      <button id="__alamia-btn-checkpoint" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;">Mark Checkpoint</button>
    `;

    bannerEl.querySelector("#__alamia-btn-pause")?.addEventListener("click", (e) => {
      e.stopPropagation();
      chrome.runtime.sendMessage({ kind: paused ? "RESUME_RECORDING" : "PAUSE_RECORDING" }).catch(() => {});
    });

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

      // Capture verbatim dropdown option codes & labels (allowlist-only, zero PII) when Angular mat-select opens
      const matSel = targetEl.closest("mat-select");
      if (matSel) {
        const selTarget = extractTarget(matSel);
        window.setTimeout(() => {
          const opts = Array.from(document.querySelectorAll("mat-option"))
            .map((o) => {
              const name = scrubSecretsFromText((o.textContent || "").trim()).value;
              const code = (o.id || o.getAttribute("data-value") || "").trim();
              return { code, name };
            })
            .filter((item) => item.name.length > 0 && item.name.length <= 140)
            .slice(0, 60);
          if (opts.length > 0) {
            sendAction("annotation", selTarget, {
              operator_note: `[CATALOG_OPTIONS] ${JSON.stringify(opts)}`
            });
          }
        }, 450);
      }

      const matOpt = targetEl.closest("mat-option");
      if (matOpt) {
        const chosen = (matOpt.textContent || "").trim().slice(0, 120);
        if (chosen) {
          sendAction("select", extractTarget(matOpt), {
            value_redacted: false,
            value_preview: chosen
          });
        }
        return;
      }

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
        const selectEl = targetEl as HTMLSelectElement;
        const opts = Array.from(selectEl.options)
          .map((o) => ({
            code: (o.value || "").trim(),
            name: scrubSecretsFromText((o.textContent || "").trim()).value
          }))
          .filter((item) => item.name.length > 0 && item.name.length <= 140)
          .slice(0, 60);
        const selectedOpt = selectEl.options[selectEl.selectedIndex];
        const preview = selectedOpt
          ? scrubSecretsFromText(`${selectedOpt.value || ""}:${(selectedOpt.textContent || "").trim()}`).value
          : "[SELECTED_OPTION]";
        sendAction("select", target, {
          value_redacted: false,
          value_preview: preview,
          ...(opts.length > 0 ? { operator_note: `[CATALOG_OPTIONS] ${JSON.stringify(opts)}` } : {})
        });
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

  // Automatic domain-neutral screen & checkpoint detector (for non-technical operators)
  const reportedMilestones = new Set<string>();

  const detectScreenMilestones = (): void => {
    if (!active || paused || window !== window.top) return;
    const urlKey = `${window.location.origin}${window.location.pathname}`;
    const headings = Array.from(document.querySelectorAll("h1, h2, h3"))
      .map((el) => (el.textContent || "").trim())
      .filter(Boolean)
      .slice(0, 5);

    const milestones = detectMilestonesFromSignals({
      urlPath: window.location.pathname,
      title: document.title,
      headings,
      hasPasswordInput: Boolean(document.querySelector('input[type="password"]')),
      hasOtpInput: Boolean(
        document.querySelector(
          'input[autocomplete="one-time-code"], input[name*="otp" i], input[id*="otp" i], input[placeholder*="otp" i], input[placeholder*="verification code" i]'
        )
      ),
      hasCaptchaWidget: Boolean(
        document.querySelector(
          'iframe[src*="recaptcha"], iframe[src*="turnstile"], iframe[src*="hcaptcha"], .cf-turnstile, .g-recaptcha, [data-sitekey]'
        )
      ),
      hasPaymentIframe: Boolean(
        document.querySelector(
          'iframe[src*="checkout"], iframe[src*="payment"], iframe[src*="stripe"], iframe[src*="adyen"], iframe[src*="pxp"]'
        )
      ),
      hasCardInput: Boolean(
        document.querySelector(
          'input[autocomplete^="cc-"], input[name*="card" i], input[name*="cvv" i], input[name*="cvc" i]'
        )
      ),
      hasCalendarWidget: Boolean(
        document.querySelector(
          '.mat-calendar, .datepicker, [role="grid"][aria-label*="calendar" i], input[type="date"]'
        )
      )
    });

    for (const m of milestones) {
      const dedupKey = `${urlKey}::${m.key}`;
      if (reportedMilestones.has(dedupKey)) continue;
      reportedMilestones.add(dedupKey);
      sendAction(m.type, undefined, { operator_note: m.note });
    }

    // Detect dynamic countdown timers (e.g. "Please wait 25 seconds before saving") without capturing PII
    const bodySnippet = (document.body?.innerText || "").slice(0, 2500);
    const timerMatch = bodySnippet.match(/wait\s+(\d+)\s+second/i);
    if (timerMatch) {
      const tKey = `${urlKey}::countdown_timer`;
      if (!reportedMilestones.has(tKey)) {
        reportedMilestones.add(tKey);
        sendAction("annotation", undefined, {
          operator_note: `[COUNTDOWN_TIMER] observed_seconds=${timerMatch[1]}`
        });
      }
    }
  };

  let milestoneTimer: number | null = null;
  const scheduleMilestoneScan = (): void => {
    if (!active || paused || window !== window.top) return;
    if (milestoneTimer !== null) window.clearTimeout(milestoneTimer);
    milestoneTimer = window.setTimeout(() => {
      milestoneTimer = null;
      detectScreenMilestones();
    }, 750);
  };

  const domObserver = new MutationObserver(() => scheduleMilestoneScan());

  // SPA navigation detection
  window.addEventListener("popstate", () => {
    sendAction("navigation");
    scheduleMilestoneScan();
  });
  window.addEventListener("hashchange", () => {
    sendAction("navigation");
    scheduleMilestoneScan();
  });

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.kind === "SET_OBSERVER_STATE") {
      active = Boolean(msg.active);
      paused = Boolean(msg.paused);
      renderBanner();
      if (active && !paused && window === window.top) {
        domObserver.observe(document.documentElement, { childList: true, subtree: true });
        scheduleMilestoneScan();
      } else {
        domObserver.disconnect();
      }
      sendResponse({ ok: true });
    }
    return false;
  });
}
