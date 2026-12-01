Create a **default TravelOS test-data seeder for the existing `Acme` tenant** so the new MCP/Copilot tools can be tested end-to-end.

First inspect the existing tenancy and TravelOS models, factories, relationships, enums, and required fields. Reuse them—do not bypass domain constraints or create duplicate seed logic.

Seed realistic, internally consistent demo data covering:

* Customers
* Bookings / sales
* Booking lines/services
* Payments
* Visa applications/statuses
* Activities/tasks
* Partners where required
* Users/roles needed to exercise tenant-scoped authorization

Include enough variation to test Copilot queries such as:

* pending/attention-required bookings
* completed bookings
* outstanding payments
* visa applications with missing/pending items
* upcoming and overdue activities
* monthly sales summaries
* multiple customers/bookings for search

Requirements:

* Data belongs exclusively to the `Acme` tenant.
* Use existing factories where available.
* Make the seeder **idempotent/re-runnable** without creating uncontrolled duplicates.
* Use deterministic, realistic values rather than random data where possible.
* Do not modify production/default application seed behavior unnecessarily.
* Ensure seeded records satisfy existing policies, tenant scopes, and relationships.
* Document the command/how to run the seeder.

Finally, verify that the seeded data can exercise all currently implemented TravelOS MCP tools.
