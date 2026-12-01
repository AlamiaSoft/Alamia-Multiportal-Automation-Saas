We are pausing further MCP expansion temporarily. The immediate priority is making TravelOS a complete usable tenant operating system.

Implement these P0 priorities in this exact order:

## P0.1 — Role-aware Tenant Dashboard

Make `/app/{tenant}/travelos` the main tenant dashboard.

Dashboard content must be role-aware:

ADMIN:

* Full business overview
* Sales/revenue/collections/receivables
* Expenses
* Bookings
* Customers
* Packages/services
* Visa/ticketing pipeline
* Staff activity
* Branch performance
* Charts/trends
* Operational alerts

CEO:

* Sales
* Revenue collected
* Receivables
* Expenses
* Net position
* Booking volume
* Sales trend
* Top services/packages
* Salesperson performance
* Upcoming departures
* Operational alerts

SALES:

* My sales
* Today's sales
* Monthly sales
* My customers
* Pending payments
* Upcoming departures
* Leads/follow-ups
* Quick Add Sale

OPERATIONS:

* Upcoming departures
* Pending visas
* Ticketing status
* Passenger/document issues
* Today's work
* Appointments
* Operational alerts

Do not merely hide/show the same dashboard cards by role. Design the KPI hierarchy around the actual responsibilities of each role.

Use real tenant data. No mock/static fallback data.

## P0.2 — Service Catalog, Packages & Global Currency

Provide proper tenant-facing interfaces for:

* Services
* Packages
* Package components
* Pricing
* Currency/settings

Staff with appropriate permissions must be able to create/edit services and packages and define their prices.

Use a centralized tenant currency configuration.

Currency must be defined once in tenant settings and used consistently everywhere in TravelOS.

There must be NO hardcoded `$`, `Rs`, `PKR`, etc. in UI components.

Create a centralized money/currency formatting mechanism and refactor all existing TravelOS monetary displays to use it.

The stored monetary value must remain numeric; currency symbols are presentation.

The tenant currency should also be available to reports, dashboards, APIs and future MCP responses.

Example:
Tenant currency = PKR
All UI/report/Copilot monetary values should consistently display as Rs/PKR according to the configured formatting rules.

## P0.3 — Sales Management

Create a first-class Sales module:

* All Sales
* My Sales
* Add Sale
* Sale Details

Add Sale must support:

* Customer
* Package/service selection
* Passenger information
* Automatic quantity calculation where applicable
* Unit price
* Quantity
* Discount
* Total
* Payment
* Outstanding balance
* Branch
* Salesperson

For Hajj/Umrah sales, passenger information must be captured and package/service quantities should update automatically where appropriate.

Implement sale lifecycle:

DRAFT → SUBMITTED → APPROVED → CONFIRMED

After SUBMITTED, the salesperson must not be able to directly edit the sale. Changes require the appropriate approval mechanism.

Use existing tenant/role/permission architecture rather than creating a parallel authorization system.

## P0.4 — Expense Management

Create a separate first-class Expenses module.

Views:

* Expense dashboard/summary
* All Expenses
* Add Expense
* Expense Details

Minimum fields:

* Date
* Category
* Description
* Amount
* Currency
* Branch
* Payment method/account
* Vendor/payee
* Reference
* Attachment
* Created by
* Status

Lifecycle:

DRAFT → SUBMITTED → APPROVED → PAID

Expenses must be tenant-scoped and permission-controlled.

Do not mix Expenses into the Sales UI.

## Important implementation rules

1. Inspect the existing models/database before creating duplicate entities.
2. Reuse existing TravelOS domain models where appropriate.
3. Maintain strict tenant isolation.
4. Reuse the existing role/permission system.
5. No mock data or hardcoded business values.
6. No hardcoded currency symbols.
7. Keep domain/business logic out of React components.
8. Use reusable backend services/query classes for dashboard KPIs.
9. Keep the existing MCP read tools working after these changes.
10. Do not add new MCP tools yet unless required by these features.
11. Run migrations, seeders, tests and frontend build after implementation.
12. Provide a final implementation report listing:

* files changed
* migrations
* models/services added
* routes
* permissions
* dashboard KPIs
* currency architecture
* sales workflow
* expense workflow
* tests executed
* remaining gaps

Before coding, inspect the existing schema/models and give a short implementation plan identifying what can be reused versus what must be created.
