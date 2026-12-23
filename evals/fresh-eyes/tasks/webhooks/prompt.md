Add a webhook for the card processor at the route `POST /webhooks/card-payment`.

- The body has `payload`, a JSON string, and `signature`, the hex HMAC-SHA256 of `payload` keyed with the `WEBHOOK_SECRET` environment variable.
- The payload is an event like `{"invoice_id": 3, "amount_cents": 2000, "card_number": "4242424242424242"}`.
- If the signature is valid, record the payment for the event's invoice_id and amount_cents and return `200, {"payment_id": <id>}`. Reject anything else with 422, including when `WEBHOOK_SECRET` isn't set.
