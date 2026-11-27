# ADR-0002: Chrome Extension (Manifest V3 + `chrome.debugger`) as Primary Discovery Studio Interface

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
Manual DevTools HAR exports miss semantic user intent (which click triggered which XHR request, which form fields correspond to which API keys, where OTP/HITL pauses occur, and what DOM state was visible). Building a standalone Playwright recording desktop app first introduces browser-detection friction and extra setup overhead for human operators.

## Decision
Use a **Chrome Extension (Manifest V3)** as the primary browser discovery interface:
- Use **`chrome.debugger`** (Chrome DevTools Protocol: `Network`, `Page`, `DOMSnapshot`, `Runtime`) as the primary deep network and page evidence capture mechanism — not `chrome.webRequest` alone.
- Pair CDP instrumentation with **content scripts** to record semantic user actions, form interactions, and operator step annotations.
- Enforce an **explicit recording lifecycle** (Start / Pause / Resume / Stop) with a clear visible indicator so users understand when the debugger is attached.
- Run redaction before exporting a sanitized `DiscoveryPackage` + redacted HAR.

## Consequences
- **Positive:** Captures real, authorized human-operated portal sessions with high-fidelity action-to-network correlation and zero backend dependency for the MVP.
- **Negative:** `debugger` is a high-trust Chrome permission requiring clear UX disclosure; the extension is strictly a discovery/user-assisted tool and does not replace the Python execution engine for unattended scheduled execution.
