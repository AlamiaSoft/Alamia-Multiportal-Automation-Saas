We need to finalize the UI/UX architecture for all customer-facing applications/modules in the Alamia SaaS Multitenant Starter.

The goal is NOT merely to build a beautiful TravelOS dashboard. Build a reusable, executable **Alamia Application UI/UX System** that future development agents can follow with minimal design/planning work.

Establish:

1. `docs/ui-guidelines.md` — the authoritative UI/UX standard for all customer-facing apps/modules.
2. Agent skills under the project's appropriate `skills/` structure that teach agents how to implement the standard.
3. A reusable Alamia application shell and shared UI foundation using Inertia + React + TypeScript + Tailwind + shadcn/ui.
4. A clear mapping of common UX needs to approved shadcn components/patterns.
5. Rules for when to compose existing components, when to extend them, and when creating a new reusable component is justified.
6. Standard patterns for navigation, page hierarchy, workspaces, entity detail screens, tables, forms, filters, search, command palette, drawers, dialogs, tabs, timelines, activity feeds, status/priority indicators, dashboards, empty/loading/error states, notifications, confirmations, bulk actions, responsive behavior, accessibility, keyboard interactions and contextual AI/Copilot.
7. Clear rules distinguishing CRUD/admin interfaces from customer-facing application UX. Filament remains appropriate for platform/admin CRUD; customer-facing UX should use the Alamia UI system.
8. A deterministic implementation workflow future agents can follow: inspect requirements → identify screen/workflow type → select approved pattern → select/compose shadcn components → implement → verify against UI checklist. Agents should not perform extensive UX ideation unless requirements genuinely introduce a new interaction pattern.
9. A component/pattern registry documenting reusable components and preventing duplicate implementations across modules.
10. A definition of the Alamia visual language: typography, spacing, density, borders, radii, elevation, states, colors, iconography, motion and layout principles. Do not simply copy Linear/Stripe/Ramp; establish an independent Alamia design language inspired by modern premium SaaS.
11. A strict rule that reusable UI patterns discovered while implementing a module must be promoted into the shared system when they are broadly applicable.

Use TravelOS/Kamal Express as the first real implementation and validation case, but design the system for future products such as Accounts, CRM, HRM and other vertical applications.

The final result should allow a future agent to receive a requirement such as “implement the customer detail screen” or “build the booking workspace” and proceed primarily by applying the documented skills, patterns and component rules rather than independently designing the UX from scratch.

Before implementation, inspect the existing Alamia SaaS Starter architecture and current TravelOS implementation. Preserve existing domain/business logic and tenancy architecture. The UI system must remain decoupled from domain logic and usable across modules.

Deliver the documentation, agent skills, shared component foundation, and one representative TravelOS implementation proving the system works.
