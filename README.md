# SecondKnock

Rescues failed deliveries over chat. When a parcel cannot be delivered, SecondKnock messages the customer in English, Hindi, Hinglish or Tamil, agrees a fix, and records it with the courier: at most one courier action per customer decision, with a receipt for each.

**Status:** under construction. Nothing here is ready to use yet.

## Develop

Requires Docker. Settings come from environment variables only; they are listed in `backend/src/secondknock/config.py`.

```bash
docker compose -f compose.dev.yaml run --rm dev uv run pytest -q
```

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md). You may read, run and evaluate the code. Commercial use needs permission from the author.
