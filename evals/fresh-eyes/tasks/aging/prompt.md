Add an aging report at the route `GET /aging`.

- It takes `customer` (required, 422 if missing) and returns `200, {"buckets": {...}, "shares": {...}}`, both keyed `current`, `1-30`, `31-60` and `61+`.
- `buckets` holds the customer's unpaid balances summed by whole days past the due date (an invoice not yet due, or due today, is `current`), formatted like the other routes' amounts. Paid-off invoices don't count; partly paid ones count their unpaid part.
- `shares` holds each bucket's share of the total unpaid, as a percentage with one decimal, like `"33.3%"`.
