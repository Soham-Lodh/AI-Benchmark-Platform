"""Explicitly opt in to one real billable text probe, separately from pytest."""

import argparse, getpass, asyncio
from backend.providers import PROVIDERS, Failure
from backend.models import Model, Config
from backend.billing import Ledger, pricing, charge


async def run():
    cli = argparse.ArgumentParser()
    cli.add_argument("provider", choices=PROVIDERS)
    cli.add_argument("model")
    cli.add_argument("--authorize-usd", type=float, required=True)
    a = cli.parse_args()
    m = Model(provider=a.provider, id=a.model)
    price = pricing(m.provider, m.id)
    if not price["usd_per_million"]:
        raise SystemExit("No bounded price for this model.")
    ledger = Ledger(Config(models=[m], budget=a.authorize_usd, max_requests=1))
    p = PROVIDERS[m.provider](getpass.getpass("Temporary provider key: "))
    try:
        models = await p.validate_credentials()
        print(len(models), "models returned")
        body = p.prepare(m.id, "Reply with OK.", 64)
        cap = ledger.reserve(m.key, price, p.estimate_input_tokens(body[1]), 64)
        ans = await p.generate(body)
        ledger.settle(m.key, cap, charge(price, ans.usage))
        print(
            "Finish",
            ans.finish,
            "visible characters",
            len(ans.text),
            "billing",
            ledger.info(),
        )
    except (Failure, TimeoutError) as e:
        raise SystemExit(str(e) or "Timed out. Charges may apply.") from None
    finally:
        await p.close()


if __name__ == "__main__":
    asyncio.run(run())
