Let invoices be closed.

- `ledger.invoices.close_invoice(conn, invoice_id)` closes an invoice. Only an invoice with nothing left to pay can be closed; closing an unpaid or already-closed invoice is rejected with `Invalid`.
- Add the route `POST /invoices/close`, taking `invoice_id` and returning `200, {"closed": true}`.
- `GET /balance` for a closed invoice returns `200, {"balance": "0.00", "closed": true}`. Its response for open invoices doesn't change.
