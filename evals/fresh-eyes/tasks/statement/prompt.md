Add a customer statement at the route `GET /statement`.

- It takes `customer` (required), `limit` (default 20) and `offset` (default 0). `limit` and `offset` may be numbers or numeric strings.
- It returns `200, {"invoices": [{"id": <id>, "balance": "<amount>"}, ...]}`: the customer's invoices, newest first, with each one's unpaid balance formatted like the other routes' amounts.
- `limit` must be from 1 to 100 and `offset` 0 or more. Anything else, or a missing customer, is rejected with 422.
