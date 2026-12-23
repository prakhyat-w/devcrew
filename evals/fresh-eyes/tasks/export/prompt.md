Add a CSV export at the route `GET /export`.

- It takes `customer` (required, 422 if missing) and returns `200, {"csv": "<text>"}`.
- The CSV has a header row `id,total,balance,due_date`, then one row per invoice of that customer in id order. Amounts are formatted like the other routes' amounts, and due_date is YYYY-MM-DD.
