---
name: alamia-ui
description: Deterministic implementation standard and recipe for building customer-facing SaaS application screens in the Alamia SaaS Platform using Inertia, React, TypeScript, Tailwind, and shadcn/ui.
---

# Alamia UI Agent Skill

When tasked with implementing or updating any customer-facing application UI, dashboard, workspace, or module screen in the Alamia SaaS Platform, **strictly follow this skill**.

---

## 1. Golden Rules
1. **Never use stock CRUD admin panel layouts** for tenant/customer-facing business modules. Filament is reserved for Platform Super Admin (`/admin`).
2. **Always use Inertia + React + TypeScript + Tailwind + shadcn/ui** for `/app/{tenant}` screens.
3. **Strict Screen Pattern Adherence**: Every page must implement one of the 7 approved patterns from `docs/ui-guidelines.md`:
   - **Pattern 1**: Operational Workspace Hub (e.g. Booking Workspace, Order Fulfillment Hub)
   - **Pattern 2**: Interactive Data Grid (search, column sorting, facet filters, batch actions)
   - **Pattern 3**: Split-Pane / Slide-over Sheet (drawers for fast sub-entity editing)
   - **Pattern 4**: Command Palette Action (`Cmd+K` keyboard shortcuts)
   - **Pattern 5**: Stepped Transactional Wizard (multi-step dialogs)
   - **Pattern 6**: Activity & Timeline Stream (chronological audit / interaction log)
   - **Pattern 7**: Contextual AI Copilot Drawer (side panel with natural language prompts)

---

## 2. The 5-Tier Implementation Hierarchy

When building or updating any screen, agents MUST follow this selection hierarchy:
1. **Tier 1 — Existing Alamia Shared Primitive**: Check `@/components/ui/*` and `@/components/shared/*`.
2. **Tier 2 — Query shadcn MCP Server**: If an element is missing, query the `shadcn` MCP server to retrieve official components, props, and variants.
3. **Tier 3 — Extend Existing Primitive**: Add new variants or styling via `cva` in the component definition.
4. **Tier 4 — Create New Reusable Primitive**: If a cross-cutting pattern applies to $\ge 2$ modules, place it in `@/components/shared/`.
5. **Tier 5 — No Isolated One-Offs**: Never create isolated duplicate tables/cards inside individual modules.

---

## 3. Step-by-Step Implementation Recipe

### Step 1: Inspect Domain & Props
Identify what data the Inertia controller will provide:
```typescript
interface PageProps {
    auth: { user: { name: string; email: string } };
    tenant: { id: string; name: string };
    entity: Record<string, any>;
    activeModules: string[];
}
```

### Step 2: Query shadcn MCP (If new component primitive is needed)
Use the `shadcn` MCP server to inspect component schemas and registry items rather than hallucinating props:
```
# MCP Tool: shadcn (search, view, docs)
```

### Step 3: Wrap in Shared Workspace Shell
Always wrap your page in `WorkspaceLayout`:
```tsx
import WorkspaceLayout from '@/layouts/WorkspaceLayout';
import { Head } from '@inertiajs/react';

export default function MyWorkspacePage({ auth, tenant, entity }: PageProps) {
    return (
        <WorkspaceLayout title="Booking Workspace" currentModule="travelos">
            <Head title="Booking Workspace — Alamia" />
            <div className="space-y-6">
                {/* Page Content following Approved Patterns */}
            </div>
        </WorkspaceLayout>
    );
}
```

### Step 4: Compose shadcn UI Primitives
Import exclusively from `@/components/ui/*` or `@/components/shared/*`:
- Layout: `Card`, `CardHeader`, `CardTitle`, `CardContent`, `Tabs`, `TabsList`, `TabsTrigger`, `TabsContent`
- Data Display: `Table`, `TableHeader`, `TableBody`, `TableRow`, `TableCell`, `Badge`, `Avatar`
- Actions & Overlays: `Button`, `Sheet`, `SheetContent`, `SheetHeader`, `Dialog`, `DropdownMenu`, `Command`
- Forms: `Input`, `Select`, `Textarea`, `Checkbox`

### Step 5: Add Empty & Loading States
Never leave an empty table without a clean empty state card:
```tsx
{items.length === 0 ? (
    <div className="flex flex-col items-center justify-center p-8 text-center border border-dashed rounded-lg">
        <p className="text-sm text-muted-foreground">No records found.</p>
        <Button size="sm" className="mt-4" onClick={handleCreate}>Create Record</Button>
    </div>
) : (
    <Table>...</Table>
)}
```

---

## 4. Verification Checklist Before Marking Complete
- [ ] Rendered cleanly in both Light and Dark mode using semantic CSS variables (`bg-background`, `border-border`).
- [ ] Keyboard accessible: interactive elements have focus rings and `Cmd+K` triggers palette.
- [ ] Information density is high, with 1px crisp borders and minimal wasted whitespace.
- [ ] Action buttons provide loading states during submission.