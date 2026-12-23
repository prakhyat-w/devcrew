Add late fees.

- `ledger.invoices.late_fee_cents(conn, invoice_id)` returns the late fee as cents: the unpaid balance × 1.5% × the number of full 30-day periods since the invoice's due date, rounded down to a whole cent. There's no fee before the due date or when nothing is owed.
- Add the route `GET /late-fee`. It takes `invoice_id` and returns `200, {"late_fee": "<amount>"}`, with the amount formatted like the other routes' amounts (for example "3.00").
