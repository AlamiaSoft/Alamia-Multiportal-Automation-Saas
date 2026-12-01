Implement the minimum production-ready MCP foundation for the TravelOS Copilot. Do NOT build the full Copilot Starter/framework yet.

### Objective

Wire the existing TravelOS Copilot/AI layer to Laravel AI SDK + Laravel MCP and expose a small set of tenant-scoped, semantic TravelOS capabilities.

First inspect the existing project architecture, current Copilot implementation, tenancy system, authorization/policies, TravelOS domain/query/action layer and installed Laravel versions/packages. Reuse existing business logic; do not duplicate domain logic inside MCP tools.

### Required infrastructure

1. Install/configure the current compatible `laravel/ai` and `laravel/mcp` packages.
2. Configure a Laravel MCP server for TravelOS.
3. Wire the TravelOS Copilot agent to consume the MCP tools through Laravel AI SDK.
4. Ensure authenticated tenant context flows into every tool.
5. MCP/tool inputs must NEVER be allowed to select or override the tenant.
6. Enforce existing authorization/policies inside the application layer.
7. Use structured, minimal responses. Never return entire Eloquent models, unrestricted columns, or large collections.
8. Add MCP Inspector/unit tests for the tools.
9. Document the setup and conventions briefly for future development.

### Initial semantic tools

Implement only these read-oriented capabilities:

* `travel.customer.summary`
* `travel.booking.summary`
* `travel.booking.attention`
* `travel.operations.my_work`
* `travel.booking.search`
* `travel.sales.summary`
* `travel.payment.summary`
* `travel.visa.status`
* `travel.booking.activity`

Tools must call existing Query/Service/Domain layers wherever possible. If an existing suitable query does not exist, create a small reusable query/service rather than putting business logic directly in the MCP tool.

### Tool design rules

Tools must answer meaningful business questions, not expose database tables.

Prefer:
`travel.booking.attention`

over:
`booking.list`

Prefer:
`travel.payment.summary`

over:
`payment.list`

Every tool should have:

* precise description explaining WHEN the AI should use it
* strict input schema
* tenant-safe authorization
* bounded result size
* only fields relevant to the task
* structured output
* deterministic business logic outside the LLM

Do not expose generic database access to the production TravelOS Copilot.

### Context-efficiency requirement

The implementation must follow the Alamia principle:

**Compute at the source, reason at the edge.**

Database/application code determines facts, aggregates, filters and business-state information. MCP exposes those capabilities. The LLM interprets, explains and reasons over the resulting minimal context.

Do NOT send large datasets to the model and ask it to calculate/filter/derive facts that the application can determine.

### Do NOT implement yet

Do not build mutation/action tools such as ticket issuance, payment recording, booking creation, visa submission, assignment, etc. Those will be a later phase requiring explicit authorization, confirmation/HITL and audit handling.

Do not build the complete reusable Alamia Copilot framework in this task.

### Acceptance test

A tenant user should be able to ask questions such as:

* "What needs my attention today?"
* "What's the status of Ahmed's booking?"
* "Why is Ahmed's booking still pending?"
* "Show me my pending work."
* "How are sales doing this month?"
* "Does this customer have any outstanding payment?"
* "What's missing from this visa application?"

The Copilot should answer using the TravelOS MCP capabilities, with no cross-tenant data exposure and without receiving unnecessary raw records.

Finish by documenting the implemented MCP endpoint/tools and the conventions future TravelOS tools must follow.
