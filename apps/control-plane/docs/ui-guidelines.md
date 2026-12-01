# Alamia SaaS Platform — Customer-Facing Application UI/UX Guidelines

> **Document Status**: Authoritative Standard  
> **Target Audience**: Product Designers, Fullstack Engineers, and AI Development Agents  
> **Applies to**: All tenant/customer-facing business modules (TravelOS, CRM, Accounts, HRM, Inventory)

---

## 1. Executive Summary & Philosophy

In the Alamia SaaS Platform, we enforce a strict separation between **Administrative Tooling** and **Application Workspace UX**:

```
┌────────────────────────────────────────────────────────────────────────────┐
│                             ALAMIA SAAS PLATFORM                           │
├──────────────────────────────────────────┬─────────────────────────────────┤
│        CENTRAL PLATFORM ADMIN            │    CUSTOMER WORKSPACE SUITE     │
│             (/admin)                     │       (/app/{tenant_id})        │
├──────────────────────────────────────────┼─────────────────────────────────┤
│ • Engine: Filament PHP (Livewire)        │ • Engine: Inertia + React + TS  │
│ • Paradigm: CRUD Resources               │ • Paradigm: Operational Hubs    │
│ • Audience: Platform Super Admins        │ • Audience: Tenant Business User│
│ • Purpose: Tenant Provisioning, Health   │ • Purpose: Daily Workflows, CRM,│
│   Diagnostics, Plan Tier Configuration   │   Sales, Bookings, AI Copilot   │
└──────────────────────────────────────────┴─────────────────────────────────┘
```

**Filament is our internal/platform admin engine.** When building customer-facing business vertical modules, agents must **never default to stock CRUD tables**. Instead, build high-density, workflow-driven SaaS workspaces modeled after Linear, Stripe, and modern enterprise ERPs.

---

## 2. Visual Language & Design Tokens

Alamia uses an independent, premium visual design language characterized by high information density, crisp 1px borders, subtle surface elevations, and accessible contrast.

### 2.1 Color Palette
- **Backgrounds**:
  - Light: `#FFFFFF` (Base), `#F8FAFC` (Canvas/Subtle), `#F1F5F9` (Muted)
  - Dark: `#0B0F17` (Base), `#111827` (Canvas/Surface), `#1E293B` (Border/Muted)
- **Primary / Accent**:
  - Indigo / Cobalt (`#4F46E5` / `rgb(79, 70, 229)`) with vibrant hover states.
- **Borders**:
  - Ultra-crisp 1px borders (`border-border` / `border-slate-200` light, `border-slate-800` dark). Never use heavy drop shadows when a subtle border creates cleaner hierarchy.
- **Semantic Badges & Indicators**:
  - `Success`: Emerald (`bg-emerald-50 text-emerald-700 border-emerald-200`)
  - `Warning`: Amber (`bg-amber-50 text-amber-700 border-amber-200`)
  - `Danger`: Rose (`bg-rose-50 text-rose-700 border-rose-200`)
  - `Info`: Sky / Indigo (`bg-indigo-50 text-indigo-700 border-indigo-200`)
  - `Neutral`: Slate (`bg-slate-100 text-slate-700 border-slate-200`)

### 2.2 Typography Scale (Inter / Instrument Sans)
| Token | Size | Weight | Usage |
| :--- | :--- | :--- | :--- |
| `text-2xs` | 10px / 11px | `font-semibold uppercase` | Badges, micro-labels, table column headers |
| `text-xs` | 12px / 13px | `font-medium` | Metadata, helper texts, dense table cells |
| `text-sm` | 13px / 14px | `font-normal / font-medium` | Default body text, form inputs, navigation items |
| `text-base` | 15px / 16px | `font-semibold` | Card headers, section dividers |
| `text-lg` | 18px / 20px | `font-bold` | Page titles, major workspace headings |
| `text-2xl` | 24px+ | `font-extrabold tracking-tight` | KPI metrics, analytical stat numbers |

### 2.3 Spacing & Density Principles
- **Grid Rhythm**: Multiples of `4px` (`p-1`, `p-2`, `p-3`, `p-4`, `p-6`).
- **Dense by Default**: Keep table rows compact (`h-10` to `h-11`), form gaps tight (`gap-3` or `gap-4`), and avoid excessive empty padding. End users process complex business workflows faster with dense, well-aligned data.

---

## 3. The 7 Approved Screen Patterns

Every screen in an Alamia business module must conform to one of these 7 structural patterns:

```
┌────────────────────────────────────────────────────────────────────────┐
│ PATTERN 1: The Operational Workspace Hub (e.g. TravelOS Booking Hub)  │
├────────────────────────────────────────────────────────────────────────┤
│ [Top Bar]: Entity ID, Status Badge, Progress Tracker, Primary Actions  │
│ ┌─────────────────────────┬──────────────────────────────────────────┐ │
│ │ Metric Highlights (KPI) │ Secondary Context / Customer Card        │ │
│ ├─────────────────────────┴──────────────────────────────────────────┤ │
│ │ Tabbed Work Area: [Roster] [Flights] [Hotels] [Ledger] [Timeline]  │ │
│ │  -> Inline row actions, status indicators, slide-over drawer hooks │ │
│ └────────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────┘
```

### Pattern 1: Operational Workspace Hub
- **When to use**: Primary operational entities with multiple lifecycle stages and child collections (e.g. A Travel Booking with passengers, tickets, visas, and installments; an Invoice with items and ledger).
- **Structure**: Sticky header bar with reference number + status badge + primary CTA buttons, followed by a KPI strip, split overview pane, and tabbed sub-entity rosters.

### Pattern 2: Interactive High-Density Data Grid
- **When to use**: Browsing lists of entities (Customers, Tour Packages, Flight Inventory, Supplier Invoices).
- **Mandatory elements**:
  - Sticky header bar with search input + facet filters (Status, Branch, Date Range).
  - Column sorting, pagination, and row count indicators.
  - Multi-select checkbox with floating batch actions bar (e.g. "*Export Selected*", "*Send Reminder*").

### Pattern 3: Split-Pane / Drawer Detail View
- **When to use**: Inspecting or editing an entity without losing context of the parent list/workspace.
- **Implementation**: Slide-over `Sheet` from the right side (widths: `sm:max-w-md` for quick edits, `sm:max-w-2xl` for complex sub-forms).

### Pattern 4: Global Command Palette (`Cmd + K`)
- **When to use**: Fast keyboard-first navigation and immediate actions.
- **Capabilities**:
  - Global fuzzy search across all active modules (Customers, Bookings, Invoices, Packages).
  - Direct navigation to any page or settings screen.
  - Quick action shortcuts (e.g. "*Create Lead*", "*Record Payment*", "*Issue Ticket*").

### Pattern 5: Stepped Wizard / Workflow Dialog
- **When to use**: Multi-step transactional creation (e.g. New Booking with passenger entry $\rightarrow$ package selection $\rightarrow$ initial payment).
- **Structure**: Modal or dedicated full-width step wizard with visual progress indicator and validation per step.

### Pattern 6: Timeline & Activity Stream
- **When to use**: Audit logs, status transition history, notes, customer interaction records.
- **Structure**: Vertical timeline with avatar, timestamp, event description, and diff badges.

### Pattern 7: Contextual AI Copilot Drawer
- **When to use**: AI agent assistant capabilities integrated into the workspace.
- **Structure**: Collapsible drawer on the right side offering contextual prompts, natural language queries, and interactive preview cards with "Apply to Booking" actions.

---

## 4. Component Mapping & Selection Matrix

Always use existing `@/components/ui/*` shadcn components before creating custom markup:

| UX Requirement | Approved Component | Composition Pattern |
| :--- | :--- | :--- |
| **Primary/Secondary Buttons** | `Button` | `<Button variant="default | outline | ghost | destructive">` |
| **Status / Category Badges** | `Badge` | `<Badge variant="success | warning | destructive | secondary">` |
| **KPI & Metric Cards** | `Card`, `CardHeader`, `CardContent` | Dense card with small title (`text-xs text-muted-foreground`), large number (`text-2xl font-bold`), and trend pill. |
| **Data Tables** | `Table`, `TableHeader`, `TableRow`, `TableCell` | Wrap inside rounded bordered container with sticky `TableHeader`. |
| **Slide-over Sheets / Drawers** | `Sheet`, `SheetContent`, `SheetHeader` | Used for sub-forms, customer lookup, and quick details inspection. |
| **Modal Confirmation** | `Dialog`, `DialogContent`, `DialogFooter` | Used for destructive actions (e.g. cancel booking, delete item). |
| **Navigation Tabs** | `Tabs`, `TabsList`, `TabsTrigger`, `TabsContent` | Dense tabs with pill or underline active indicators. |
| **Fuzzy Search & Palette** | `Command`, `CommandInput`, `CommandList` | Centralized in `CommandPalette.tsx`. |
| **Form Fields & Inputs** | `Input`, `Select`, `Textarea`, `Checkbox` | Combined with accessible `<label>` and `<p className="text-xs text-muted-foreground">`. |
| **Tooltips** | `Tooltip`, `TooltipTrigger`, `TooltipContent` | Provide keyboard shortcut hints and icon explanations. |

---

---

## 5. The 5-Tier Component Implementation Hierarchy

To ensure consistency, prevent duplicate code, and keep development deterministic, agents and engineers MUST adhere to this strict 5-tier hierarchy:

```
┌────────────────────────────────────────────────────────────────────────┐
│                      IMPLEMENTATION HIERARCHY                          │
├────────────────────────────────────────────────────────────────────────┤
│ 1. Existing Alamia Shared Component / Pattern (@/components/ui/*,      │
│    @/components/shared/*, @/layouts/*)                                 │
│         ↓ (If none exists)                                             │
│ 2. Compose/Use shadcn/ui component discovered via shadcn MCP server   │
│         ↓ (If variant needed)                                          │
│ 3. Extend / configure shadcn component (props/variants with cva)       │
│         ↓ (If no suitable standard primitive)                         │
│ 4. Create a new reusable Alamia component (Promote to shared system)  │
│         ↓                                                              │
│ 5. NEVER build isolated one-off UI copies inside individual modules   │
└────────────────────────────────────────────────────────────────────────┘
```

1. **Tier 1 — Existing Alamia Shared Components**: Always check `resources/js/components/ui/` and `resources/js/components/shared/` first. If a component already satisfies the requirement, use it.
2. **Tier 2 — shadcn/ui Component (via MCP Server)**: If an element is missing (e.g. `calendar`, `popover`, `hover-card`, `pagination`), use the `shadcn` MCP server to inspect component schemas, official props, and code snippets instead of guessing.
3. **Tier 3 — Extend Existing Primitives**: When a variation is needed (e.g., custom badge colors, button sizes), extend the component's `cva` (class-variance-authority) variants in the component definition.
4. **Tier 4 — Create New Reusable Alamia Primitive**: If a cross-cutting pattern is identified (e.g., `MetricCard`, `TimelineView`, `StatusPillGroup`) that applies to 2 or more modules (e.g. TravelOS and Accounts), create it under `@/components/shared/`.
5. **Tier 5 — Avoid Isolated One-Offs**: Domain-specific pages (`modules/{Module}/resources/js/Pages/`) must compose shared primitives rather than reimplementing raw tables, cards, or button styles.

---

## 6. shadcn UI MCP Server Integration

AI development agents must leverage the **shadcn MCP server** (`shadcn@latest mcp`) when generating or refining customer-facing components:

### MCP Agent Capabilities:
- **Inspect Registry**: Discover available components, blocks, and templates.
- **Accurate APIs & Props**: Retrieve exact TypeScript interfaces, variants, and sub-component exports (e.g., `DropdownMenuTrigger`, `DropdownMenuContent`, `DropdownMenuItem`) directly from the registry without relying on hallucinated APIs.
- **Verified Code Snippets**: Pull verified component templates when adding new primitives to `resources/js/components/ui/`.

---

## 7. Deterministic Agent Workflow

Future development agents implementing a new screen or module must follow this 5-step checklist:

```
[ Step 1: Inspect Requirements & Domain Models ]
   │
[ Step 2: Classify Screen into 1 of the 7 Approved Patterns ]
   │
[ Step 3: Query shadcn MCP / UI Registry for Required Primitives ]
   │
[ Step 4: Implement Page in modules/{Module}/resources/js/Pages/ ]
   │
[ Step 5: Verify against Alamia UI Verification Checklist ]
```

### UI Verification Checklist:
- `[ ]` **Density**: Information is compact, legible, and organized without massive empty margins.
- `[ ]` **Borders & Elevation**: Elements use clean 1px borders (`border-border`) rather than heavy drop shadows.
- `[ ]` **State Coverage**: Loading skeletons, empty states with clear CTAs, and error boundaries are present.
- `[ ]` **Keyboard & Accessibility**: Buttons/inputs are focusable with visible focus rings; `Cmd+K` is responsive.
- `[ ]` **Dark Mode Native**: Colors use Tailwind semantic CSS variables (`bg-background`, `text-foreground`, `border-border`).
- `[ ]` **Responsive**: Layout flexes gracefully from mobile drawer to wide-screen desktop multi-pane.