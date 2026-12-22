# Stock holds
## Acceptance criteria
- **AC-001** Given 5 units, When a hold of 3 is posted, Then 201 with an id and `held`, and the stock reads 2.
- **AC-002** Given 2 units, When a hold of 3 is posted, Then 409 and the stock still reads 2.
- **AC-003** Given a held hold, When 45 seconds pass without a confirm, Then its units are back in stock and confirming it gives 409.
- **AC-004** Given a held hold, When it is confirmed, Then the units stay out of stock, also after 45 seconds.
- **AC-005** Given a held hold, When it is released, Then its units are back, once: a second release, or a release of a confirmed or expired hold, gives 409 and changes nothing.
- **AC-006** Given a server restart, Then stock and holds are as they were, and a hold that ran out meanwhile has expired.
## Must never break
- Stock never goes below zero, with 20 clients posting holds at once.
- Malformed input (no JSON, a missing field, units that aren't a positive integer) gets 400 with `{"error": …}`, never a dropped connection.
## Edge cases
- A hold for an unknown sku: 404. A hold of 0 or -1 units: 400, stock unchanged.
## Out of scope
Authentication, HTTPS, more than one server process.
