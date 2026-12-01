---
name: Maritime Modernism
colors:
  surface: '#f8f9ff'
  surface-dim: '#cbdbf5'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e5eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d3e4fe'
  on-surface: '#0b1c30'
  on-surface-variant: '#44474c'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#75777d'
  outline-variant: '#c5c6cd'
  surface-tint: '#525f75'
  primary: '#000000'
  on-primary: '#ffffff'
  primary-container: '#0e1c2f'
  on-primary-container: '#77849c'
  inverse-primary: '#bac7e1'
  secondary: '#426086'
  on-secondary: '#ffffff'
  secondary-container: '#b3d1fd'
  on-secondary-container: '#3b5a7f'
  tertiary: '#000000'
  on-tertiary: '#ffffff'
  tertiary-container: '#00201d'
  on-tertiary-container: '#0c9488'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d6e3fe'
  primary-fixed-dim: '#bac7e1'
  on-primary-fixed: '#0e1c2f'
  on-primary-fixed-variant: '#3a475c'
  secondary-fixed: '#d3e4ff'
  secondary-fixed-dim: '#aac9f4'
  on-secondary-fixed: '#001c38'
  on-secondary-fixed-variant: '#29486d'
  tertiary-fixed: '#89f5e7'
  tertiary-fixed-dim: '#6bd8cb'
  on-tertiary-fixed: '#00201d'
  on-tertiary-fixed-variant: '#005049'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
typography:
  display-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.015em
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
    letterSpacing: -0.005em
  body-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 22px
    letterSpacing: 0em
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
    letterSpacing: 0em
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
    letterSpacing: 0.005em
  label-lg:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-md:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.02em
  label-sm:
    fontFamily: Inter
    fontSize: 10px
    fontWeight: '700'
    lineHeight: 12px
    letterSpacing: 0.04em
  data-mono-md:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
    letterSpacing: -0.01em
  data-mono-sm:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.02em
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-compact: 0.5rem
  gutter-spacious: 1.5rem
  margin: 1.5rem
  margin-mobile: 0.75rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 0.75rem
  space-lg: 1.25rem
  space-xl: 2rem
---

## Brand & Style

This design system embodies high-stakes operational clarity, architectural precision, and institutional trust for multi-tenant enterprise travel management. Operating at the intersection of complex international distribution systems (GDS), pilgrimage logistics (Hajj & Umrah), multi-currency wholesale ledgers, and customer management, the visual narrative rejects consumer-travel whimsy in favor of disciplined maritime instrumentation and executive-grade utility.

The design movement is **Modern Enterprise Functionalism with Tactile Tonal Layering**. It pairs deep nautical command anchors with ultra-clean, information-dense operational surfaces. The emotional resonance is calm authority, zero-error precision, and effortless speed under cognitive load. Interfaces prioritize rapid parsing, structural alignment, unambiguous data status, and low visual fatigue during prolonged shifts.

## Colors

The palette establishes an immediate operational hierarchy: deep nautical blues anchor persistent navigation frames, while sharp teal and Aegean blues guide operator attention toward interactive thresholds and active workflows.

### Palette Architecture
- **Primary Navy (`#0B192C` & `#0F2038`)**: Command layers, application headers, high-level context switchers, and high-contrast typography.
- **Aegean & Azure Interactive (`#1E3E62`, `#1D4ED8`, `#0EA5E9`)**: Primary buttons, link anchors, focused states, and selected row highlights.
- **Teal / Cyan Accents (`#0D9488`, `#14B8A6`)**: Terminal action signals, real-time sync indicators, telemetry updates, and search query hits.
- **Background & Canvas Stack**:
  - Global Canvas: `#F8FAFC`
  - Sub-Canvas / Rail: `#F1F5F9`
  - Surface Card / Grid Container: `#FFFFFF`
- **Structural Borders**: `#E2E8F0` for interior module divisions; `#CBD5E1` for actionable boundaries, input borders, and table headers.

### Semantic Domain Roles
- **Confirmed / Settled / Paid**: `#059669` (Emerald 600) on `#ECFDF5` (Emerald 50).
- **In Review / Document Pending / Time-Limit**: `#D97706` (Amber 600) on `#FFFBEB` (Amber 50).
- **Exception / Discrepancy / Unpaid / Void**: `#E11D48` (Rose 600) on `#FFF1F2` (Rose 50).
- **Special Operations (Hajj, Umrah, VIP Tier)**: `#7C3AED` (Violet 600) on `#F5F3FF` (Violet 50) with border `#DDD6FE`.

## Typography

Typography balances rapid scanning with dense numerical alignment. **Plus Jakarta Sans** provides structural elegance and geometric clarity across structural headings, subheads, and navigational contexts. **Inter** is deployed across interactive controls, data tables, metrics, and labels to utilize its advanced OpenType features.

### OpenType & Numerical Rendering Rules
- All tabular financial records, PNR codes, ticket numbers, passport identifiers, and flight timestamps must explicitly enable tabular numbers: `font-feature-settings: "tnum" 1, "cv05" 1`.
- Currencies (`PKR`, `USD`, `SAR`, `AED`) require uppercase letter spacing (`+0.04em`) when prepended to tabular figures.
- Flight route strings (e.g., `KHI → JED → DXB`) utilize semi-bold tracking with uniform arrow symbols to eliminate horizontal jitter during live table updates.

## Layout & Spacing

The OS utilizes a 12-column fluid-grid architecture with persistent utility sidebars and adaptive work surfaces optimized for 1440px+ workstations, scaling reliably down to 1024px tablets and field-agent smartphones.

### Grid & Density Modes
- **Command Layout (Desktop > 1280px)**: 12 columns, fixed 64px left icon rail, 240px secondary collapsible tenant/context drawer, 16px (`gutter`) column spacing, and 24px (`margin`) workspace margins.
- **Field Terminal (Mobile / Small Tablet < 768px)**: Single column stream with docked sticky action bars; 12px outer canvas margins (`margin-mobile`), 8px interior gaps (`gutter-compact`).
- **Data Density Switcher**: Data tables and form sheets support a compact mode scaling down base cell padding from `space-md` (12px) to `space-xs` (4px vertical, 8px horizontal) to maximize row volume per screen.

## Elevation & Depth

Visual hierarchy relies on structural, tonal borders combined with soft ambient surface layering rather than high-contrast dropshadows, ensuring zero glare during high-frequency usage.

### Surface Tiers
- **Tier 0 (Foundation)**: `#F8FAFC` base application canvas. Zero elevation.
- **Tier 1 (Surface Cards & Grids)**: `#FFFFFF` pure white surfaces framed by a 1px border of `#E2E8F0`. Elevation shadow: `0 1px 3px 0 rgba(11, 25, 44, 0.04), 0 1px 2px -1px rgba(11, 25, 44, 0.02)`.
- **Tier 2 (Floating Filter Bars & Detail Flyouts)**: `#FFFFFF` surface framed by `#CBD5E1`. Elevation shadow: `0 4px 6px -1px rgba(11, 25, 44, 0.07), 0 2px 4px -2px rgba(11, 25, 44, 0.05)`.
- **Tier 3 (Modals & Command Palettes)**: `#FFFFFF` overlaid on `#0B192C` backdrop with 45% opacity and 4px blur. Modal box shadow: `0 20px 25px -5px rgba(11, 25, 44, 0.12), 0 8px 10px -6px rgba(11, 25, 44, 0.08)`.
- **Tier 4 (Tenant Header & Navigation Rail)**: Solid `#0B192C` or `#0F2038`. Visual containment through bottom border separation using `rgba(255, 255, 255, 0.08)`.

## Shapes

The interface employs a disciplined **Soft (Scale 1)** corner geometry. Rounded forms are kept deliberate and tight to preserve usable rectangular area inside data-dense tables, split ledgers, and input matrices.

### Shape Geometry Rules
- **Micro Elements (Badges, Chips, Form Inputs, Buttons)**: `0.25rem` (4px). Clean, rigid, and space-efficient.
- **Cards, Modules, and Flyouts (`rounded-lg`)**: `0.5rem` (8px). Delivers subtle corner smoothing without clipping dense internal data.
- **Modals, Floating Panels, and Drawers (`rounded-xl`)**: `0.75rem` (12px). Applied strictly to macro containers floating above the primary workspace.
- **Status Pills (Exclusive Exception)**: Pill forms (`9999px`) are reserved strictly for single-token statuses (e.g., Confirmed, Issued, Void) to visually decouple metadata from actionable rectangular inputs.

## Components

### Buttons
- **Primary**: Deep Navy background (`#0B192C`), crisp white text, 4px border radius. Hover state transitions to `#1E3E62`. Focus rings utilize a 2px offset with `#0EA5E9`.
- **Accent / Operational**: Rich Teal (`#0D9488`), white text. Used for terminal conversion actions (e.g., "Issue Ticket", "Generate Voucher").
- **Secondary / Outlined**: White background, 1px border (`#CBD5E1`), Navy text (`#0B192C`). Hover fills to `#F1F5F9`.
- **Ghost / Table Inline**: Transparent background, text `#1E3E62`, hovering to `#F1F5F9` padding bounds.

### Input Fields & Search Bars
- Background `#FFFFFF`, 1px border `#CBD5E1`, 4px border radius.
- Height: Compact `32px` for table filters; Standard `38px` for transaction forms.
- Focus State: 1px border `#0EA5E9` accompanied by `0 0 0 3px rgba(14, 165, 233, 0.15)`.
- Prepend / Append slots support monospaced currency badges (`USD`, `SAR`, `PKR`) with muted grey background `#F8FAFC`.

### Data Tables (Core Operational Component)
- **Header Row**: `#F8FAFC` background, 1px bottom border `#CBD5E1`, uppercase 11px font (`label-md`), tracking `+0.04em`, text `#64748B`.
- **Data Rows**: Default background `#FFFFFF`, bottom border 1px `#F1F5F9`. Alternating zebra striping optional for >50 rows using `#FCFDFF`.
- **Row Hover**: Solid `#F0F9FF` (Light Sky Tint) with an active 2px left border accent in `#0EA5E9`.
- **Numeric Cells**: Explicit right-alignment with `data-mono-md` font and tabular spacing.

### Status Badges & Chips
- **Structure**: 4px radius or full pill, font size `11px`, font weight `600`, padding `2px 8px`.
- **Variants**:
  - *Confirmed / Ticketed*: Text `#059669`, Background `#ECFDF5`, Border `1px solid #A7F3D0`.
  - *Pending / Under Review*: Text `#D97706`, Background `#FFFBEB`, Border `1px solid #FDE68A`.
  - *Exception / Cancelled*: Text `#E11D48`, Background `#FFF1F2`, Border `1px solid #FECDD3`.
  - *Pilgrimage / Hajj & Umrah*: Text `#7C3AED`, Background `#F5F3FF`, Border `1px solid #DDD6FE`.

### Contextual Action Ribbon
- Sticky docked bottom bar or persistent sub-header ribbon for mass-operations (e.g., "Bulk Invoice", "Re-issue PNRs", "Export Manifest").
- Dark themed: Background `#0F2038`, text `#FFFFFF`, border-top `1px solid rgba(255,255,255,0.1)`. Features direct keyboard shortcut cues beside each action label.

### Selection Controls (Checkboxes & Radios)
- 16x16px footprint, 3px corner radius on checkboxes, full circle on radios.
- Border `#CBD5E1`, transitioning to solid `#0B192C` when checked with a crisp white tick mark.