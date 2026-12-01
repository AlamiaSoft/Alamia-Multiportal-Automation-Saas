Yes. Your instinct is correct.

**Filament is excellent infrastructure for CRUD-heavy software, but if you let Filament dictate the UX, your product will tend to look like an admin panel rather than a premium business application.** Filament itself emphasizes tables, forms, infolists, actions, widgets, etc.—which is exactly why it feels CRUD-oriented. ([GitHub][1])

For something like **TravelOS / accounting / CRM / operations software**, I would separate the **application architecture** from the **UI architecture**.

### The better approach

```text
                    YOUR DOMAIN
                       │
        ┌──────────────┴──────────────┐
        │                             │
   Laravel backend              Application UI
   ───────────────              ───────────────
   Models                       React
   Services                     Inertia
   Policies                     shadcn/ui
   Events                       Tailwind
   APIs                         custom design system
   MCP                          charts / command palette
   Tenancy                      workflows
```

Instead of:

```text
Laravel
   ↓
Filament Resource
   ↓
CRUD screen
```

I'd seriously consider:

**Laravel + Inertia + React + TypeScript + shadcn/ui**

The official shadcn documentation now has a Laravel + React/Inertia integration path. ([shadcn/ui][2])

And there is already OSS work around exactly this combination—for example Laravel/Inertia/React/shadcn starter projects. ([GitHub][3])

---

## Why this changes the product dramatically

A travel agency shouldn't primarily look like:

> Customers → table → Edit
> Bookings → table → Edit
> Payments → table → Edit

It should feel more like:

```text
┌─────────────────────────────────────────────────────────────┐
│ Alamia TravelOS                     🔍 Search       Ali ▾   │
├─────────────┬───────────────────────────────────────────────┤
│             │                                               │
│ Overview    │  Good afternoon, Ali                          │
│             │                                               │
│ Sales       │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ │
│ Bookings    │  │ 128    │ │  24    │ │  7     │ │ ₨4.2M  │ │
│ Customers   │  │ Sales  │ │ Pending│ │ Alerts │ │ Revenue│ │
│             │  └────────┘ └────────┘ └────────┘ └────────┘ │
│ Operations  │                                               │
│ Accounting  │  Today's Work                                 │
│             │  ┌───────────────────────────────────────────┐│
│ Reports     │  │ Visa application      Ahmed    Due 2:00PM││
│             │  │ Ticket confirmation   Kamal    Due 3:30PM││
│             │  │ Payment follow-up     Zeeshan  Due 5:00PM││
│             │  └───────────────────────────────────────────┘│
│             │                                               │
│             │  Recent bookings       Revenue trend          │
│             │  ...                    📈                    │
└─────────────┴───────────────────────────────────────────────┘
```

That's **application UX**, not CRUD UX.

---

# There is actually a third option

You don't necessarily need to throw Filament away.

I'd consider:

### **Laravel domain/backend + Filament for administrative surfaces + custom React/Inertia application for the actual product**

For example:

```text
                    ALAMIA PLATFORM
                          │
             ┌────────────┴────────────┐
             │                         │
       Application UI             Admin UI
       React/Inertia              Filament
       shadcn                     CRUD
       ────────────               ───────
       Sales                      Users
       Operations                 Permissions
       Bookings                   Tenants
       Accounting                 Settings
       Workflows                  Diagnostics
       AI Copilot                 System admin
```

This is probably the **sweet spot** for your platform.

Filament becomes your internal/admin tooling instead of being responsible for the customer-facing experience.

---

# Significant OSS work worth looking at

### 1. shadcn/ui

This is probably the most important piece.

It isn't really an "admin template." It's a **design-system/component approach**, which is exactly what you want if you're building several products on the same platform.

You get:

* command palette
* dialogs
* sheets
* dropdowns
* tabs
* cards
* data tables
* forms
* calendars
* navigation
* charts
* popovers
* tooltips
* etc.

And because components live in your application rather than being a black-box UI framework, you can heavily customize them.

The Laravel integration is now officially documented. ([shadcn/ui][2])

---

### 2. Shadcn Dashboard

There are already OSS dashboard/application shells built around shadcn + React + Tailwind.

For example, **Shadcn Dashboard** provides dashboards, tables, forms, authentication, tickets, notes, profiles and other application-level UI rather than just CRUD resources. ([GitHub][4])

That is much closer to what you're imagining.

---

### 3. Inertia

This is the glue that makes the architecture attractive.

You don't have to build:

```text
Laravel API
      ↓
React API client
      ↓
React application
```

You can have:

```text
Laravel
   ↓
Inertia
   ↓
React pages
```

So Laravel still handles:

* routing
* authorization
* validation
* policies
* services
* tenancy
* database
* business logic

while React owns the actual experience.

That's a very good fit for your SaaS foundation.

---

# What about improving Filament itself?

There is an interesting middle ground.

**Flux UI** is the official Livewire component library and there are already Filament integrations/templates combining Filament with Flux. ([GitHub][5])

So you can get something considerably more polished than stock Filament.

But there is a catch:

**you're still fundamentally building around Filament's application model.**

You can skin it beautifully, but you're still likely to think in terms of:

> Resource → List → Create → Edit → View

rather than:

> Workspace → context → workflow → activity → entity → action

And that distinction matters enormously for something like TravelOS.

---

# My recommendation for your Alamia platform

Given what you're building, I'd make this a deliberate architectural decision:

### Foundation

**Laravel**

### Product UI

**Inertia + React + TypeScript**

### Design system

**shadcn/ui + Tailwind**

### Data visualization

**Recharts / shadcn charts**

### State

Keep server state primarily in Inertia; don't unnecessarily turn the whole thing into an API-driven SPA.

### Admin

**Filament**

### Domain

Your existing:

```text
Alamia Core
├── tenancy
├── users
├── organizations
├── permissions
├── modules
├── settings
├── audit
├── notifications
└── platform services
```

Then:

```text
Alamia Travel
├── Sales
├── Bookings
├── Customers
├── Visa
├── Ticketing
├── Packages
├── Operations
└── Accounting integration
```

And your **premium UI sits above all of that.**

---

## The important insight

Don't try to make Filament look like **Linear / Stripe / Ramp / modern ERP software**.

That's fighting its fundamental abstraction.

Instead:

> **Use Filament where CRUD is actually appropriate.**

And build your **business workspace UI** using a proper application design system.

That gives you something much more powerful:

```text
             ALAMIA UI SYSTEM
                    │
       ┌────────────┼────────────┐
       ↓            ↓            ↓
   TravelOS      Accounts      CRM
       │            │            │
       └────────────┼────────────┘
                    ↓
              Shared UX
       ─────────────────────────
       Navigation
       Command palette
       Entity pages
       Tables
       Forms
       Workspaces
       Dashboards
       Timeline
       Activity feed
       Notifications
       AI Copilot
       Keyboard shortcuts
       Global search
```

**That is what I'd build as part of your Alamia SaaS foundation.**

And importantly, you don't need to reinvent every component. There is enough OSS around **Laravel + Inertia + React + shadcn** now to make this a very viable foundation. ([GitHub][3])

If you're already deep into the **Alamia SaaS Platform Starter**, I would actually reconsider making Filament the primary UI *before you go much further*. It is much cheaper to make this architectural change now than after TravelOS and Accounts have dozens of Filament resources.

[1]: https://github.com/filamentphp/filament?utm_source=chatgpt.com "GitHub - filamentphp/filament: A powerful open-source UI framework for Laravel • Build and ship apps & admin panels fast with Livewire · GitHub"
[2]: https://ui.shadcn.com/docs/installation/laravel?utm_source=chatgpt.com "Laravel - shadcn/ui"
[3]: https://github.com/yudayahya/laravel-inertia-react-shadcn-spatie?utm_source=chatgpt.com "GitHub - yudayahya/laravel-inertia-react-shadcn-spatie: A starter kit based on Laravel Breeze which includes Inertia, React, Typescript, Tailwindcss, Shadcn/ui and Spatie. · GitHub"
[4]: https://github.com/shadcndashboard/shadcndashboard?utm_source=chatgpt.com "GitHub - shadcndashboard/shadcndashboard: Free, open source admin dashboard built with React + vite, shadcn/ui, Tailwind CSS, and TypeScript. · GitHub"
[5]: https://github.com/rappasoft/fluxui-filament-template?utm_source=chatgpt.com "GitHub - rappasoft/fluxui-filament-template: Laravel 12 + FluxUI + Filament 3 Template · GitHub"
