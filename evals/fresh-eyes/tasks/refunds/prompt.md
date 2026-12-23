Add refunds.

- `ledger.payments.record_refund(conn, invoice_id, amount_cents)` records a refund and returns its id. A refund can't be more than what has been paid on the invoice, minus earlier refunds. A refund increases the invoice's balance again.
- Add the route `POST /refunds`, taking `invoice_id` and `amount` (like `POST /payments`) and returning `201, {"id": <refund id>}`. Invalid refunds are rejected with 422, and an unknown invoice with 404.
