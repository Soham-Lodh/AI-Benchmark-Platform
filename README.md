# ModelBench

Compare AI model responses using identical questions, inspectable grades and explicit spending limits. The two projects deploy independently. Each has its own build context, dependencies, environment example, tests and Dockerfile.

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visit_ModelBench-000000?style=for-the-badge&logo=vercel)](https://ai-benchmark-app.vercel.app/)

| Project | Runtime | Local address | Setup |
| --- | --- | --- | --- |
| [frontend](frontend/) | React 19, Tailwind CSS, Vite | http://localhost:5173 | [Web setup](frontend/README.md) |
| [backend](backend/) | FastAPI, Python 3.12, asyncio | http://127.0.0.1:8000 | [API setup](backend/README.md) |

## Local quick start

Use Git, Python 3.12 and Node.js 22.13+ with npm. In PowerShell, clone once.

~~~powershell
git clone https://github.com/Soham-Lodh/AI-Benchmark-Platform.git
cd AI-Benchmark-Platform
~~~

Open two terminals at the repository root. In the first, start the API.

~~~powershell
cd backend
Copy-Item .env.example .env
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
~~~

In the second, start the web client.

~~~powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
~~~

Open [the workspace](http://localhost:5173/workspace/) or [the public guides](http://localhost:5173/). After setup, only repeat the last command in each folder. See the project-specific instructions for macOS, Linux, tests and deployment.

## First run

1. Try **Try a sample run** with no key, or connect a provider for real evaluation. Sample responses are precomputed grading examples.
2. Enter a provider key in the masked field. Select discovered models or enter an exact ID. Listing an ID does not guarantee that inference will succeed.
3. Set the total cap and optional minimum and per-model limits. If pricing is missing, enter your provider’s rates per million tokens. Only mark a model free if your account cannot incur charges. A free confirmation bypasses spending limits for that model.
4. Choose a preset or customize categories and difficulty. Check the request count, limits and cost warnings. Confirming a live run can incur charges.
5. Monitor progress or cancel. Inspect individual responses and grading evidence, compare answers and review disputed scores. Use **Export** to keep one model or the entire report before refreshing or closing the tab.

Keys go into the running API process only. Never put provider keys into either environment file. After a live run finishes or is cancelled, the API disconnects provider keys. The final progress message carries the full report. **End session and keep reports** deletes the server copy while keeping results readable in this tab. **Clear reports** removes the local copy. Use **Home** or **New simulation** to open another tab without losing your place. Each new simulation needs a fresh connection.

The browser keeps reports in memory only. Reloading, closing or discarding the tab loses them. A server restart cannot erase a report already delivered to the browser. After disconnection, use JSON, CSV, HTML or your browser’s Print to PDF. Manual reviews and server-rendered PDF downloads require the temporary report session. A lost connection or server crash before final delivery can still prevent recovery. No account, database or Redis is required.

## Evaluation

The bank contains 300 base tasks and 3,000 seeded alternatives across 15 categories. Reference checks are computational. Human difficulty calibration and real-provider smoke tests are outstanding. Generated program execution is disabled. Coding questions cover tracing and debugging. Agent actions affect only simulated state.

See the [HTTP API](backend/docs/API.md), [verification record](backend/docs/CHECKLIST.md), [bank validation](backend/docs/bank-validation.json) and [mock load test](backend/docs/performance.json).

## Analytics and deployment

Open **Advanced settings → Long context & confidence** to test source selection and probability calibration. For paired comparisons, select at least two models. The dashboard reports matched trials, differences by question, uncertainty and accuracy under an observed spending ceiling. A new run is required to change the authorized spending policy.

The public site and private React workspace deploy together from `frontend/`. Set both `VITE_SITE_ORIGIN` and `VITE_API_ORIGIN` to HTTPS origins at build time. The public guides default to noindex until a site origin is configured. Deploy `backend/` separately as one persistent process. Set `MB_FRONTEND_ORIGINS` to the exact frontend origin and enable `MB_REQUIRE_HTTPS=true` behind a trusted TLS proxy.

- [Audit, statistical methods, measurements and remaining work](REVIEW.md)
- [Credential lifecycle, threat model and disclosure](SECURITY.md)
- [Continuous verification](.github/workflows/checks.yml)
