# Contributing & Development Conventions

## 1. Git Branching Strategy

Keep `main` clean and deployable. Every milestone lives on its own focused branch:

```text
main
├── feat/repository-foundation
├── feat/contracts-v1
├── feat/discovery-extension-mvp
├── feat/network-intelligence
├── feat/workflow-reconstruction
├── feat/visa-domain-pack
└── feat/python-execution-engine
```

- Never mix Chrome extension, contract schema, Python runtime, and domain-pack changes in a single giant branch.
- Every architectural decision or boundary change requires an ADR in `docs/adr/`.

## 2. Non-Negotiable Hygiene Rules

- **No credentials, tokens, OTPs, cookies, or applicant PII** in any commit.
- **No raw HAR exports or unredacted recordings** committed anywhere in the repository.
- **Sanitized test fixtures only** — use placeholder domains (`portal.example.test`) and synthetic IDs (`user@example.test`, `REDACTED`).
- **Domain isolation** — Core packages (`packages/contracts`, `apps/discovery-studio`, `apps/execution-engine`) must pass domain-neutrality checks (no hardcoded vendor/vertical names).
- **Contract-first changes** — Update `packages/contracts/schemas/*.schema.json` and fixtures *before* changing TypeScript, Python, or PHP consumers.
- **Zero guessing, assuming, or inventing** — Never guess or invent portal UI labels, API codes, category/sub-category names, selectors, or fallback defaults. Every portal value in `route.json`, playbooks, adapters, and UI catalogs must come directly from verified live captures, live DOM/API inspection, or explicit user confirmation; if missing or unmatched at runtime, fail cleanly instead of guessing.

## 3. Code & Documentation Standards

- **JSON Schema:** Draft 2020-12 (`https://json-schema.org/draft/2020-12/schema`), strict `additionalProperties: false` on core envelope objects unless explicitly marked extensible.
- **Python:** PEP 8, strong type hints (`typing` / Pydantic v2), `pytest` for unit and integration tests.
- **TypeScript:** Strict mode (`strict: true`), ESLint/Prettier, unit tests for correlation and redaction logic.
- **Documentation:** Explicitly distinguish **implemented** components from **proposed/deferred** architecture. Never claim implementation is complete when only documentation or scaffolding exists.
