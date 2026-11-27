# VFS Global — Operator Research Notes

**Status:** Preliminary observations (pre-capture)  
**Domain Pack:** `domains/visa-appointments`

## Observed Workflow Behaviors to Verify During Discovery

1. **Multi-Tab Portal Handoff (`target="_blank"`):**
   - Selecting origin/destination countries on `www.vfsglobal.com/en/individuals/index.html` and clicking *Take Me To The Website* opens the regional country portal (`visa.vfsglobal.com/...`) in a new tab.
   - *Handled in Discovery Studio (`73f95bc`)* via automatic child-tab CDP & observer attachment.

2. **30-Second Workflow Timer (Operator Observation — 2026-11-27):**
   - Operator observed a recurring ~30-second countdown timer during the VFS workflow.
   - **Discovery Question:** Verify via captured CDP network events whether this timer is purely a UI pacing delay or enforced server-side (e.g., timestamp/nonce TTL or rate-limit window).
   - **Compliance Boundary:** Per [`docs/security/redaction-and-secrets-policy.md`](../../../docs/security/redaction-and-secrets-policy.md) and platform architecture rules, automation adapters must respect portal rate limits and access controls rather than circumventing them; model any required wait window explicitly as a pacing/wait policy in `WorkflowSpec` once verified.
