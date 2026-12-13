"""Local-only browser test fixture. No provider can perform network access."""

import asyncio, httpx, sys, json, os
from app.main import app
from app.providers import PROVIDERS, OpenAI, Failure


@app.get("/fixture-health")
async def fixture_health():
    return {"offline": True}


class Fixture(OpenAI):
    def __init__(self, key):
        async def answer(request):
            if key not in ("offline-fixture", "offline-stalled", "offline-rejection"):
                return httpx.Response(401)
            if request.method == "GET":
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {"id": "gpt-4.1-mini"},
                            {"id": "gpt-4.1-mini-2025-04-14"},
                            {"id": "text-embedding-3-small"},
                        ]
                    },
                )
            if key == "offline-rejection":
                return httpx.Response(400)
            await asyncio.sleep(20 if key == "offline-stalled" else 0.3)
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [
                                {"type": "output_text", "text": "Final answer: 42"}
                            ],
                        }
                    ],
                    "usage": {"input_tokens": 30, "output_tokens": 15},
                },
            )

        super().__init__(key, httpx.MockTransport(answer))


def offline(key):
    raise Failure("Only the offline OpenAI fixture is available.", 422)


PROVIDERS.update({name: offline for name in PROVIDERS})
PROVIDERS["openai"] = Fixture
if __name__ == "__main__":
    # Several synthetic 30-task runs can finish in a single minute.
    os.environ.update(MB_RPM="5000", MB_TPM="100000000")
    import uvicorn

    port = int(
        sys.argv[sys.argv.index("--port") + 1]
        if "--port" in sys.argv
        else os.getenv("PORT", 8000)
    )
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)
