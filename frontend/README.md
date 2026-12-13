# ModelBench web client

This is an independent React and Tailwind project. It needs Node.js 22.13+ and npm. No Python, backend checkout or server build step is needed.

From this directory on macOS or Linux, run the following commands. In PowerShell use `Copy-Item .env.example .env` instead of `cp`.

~~~sh
cp .env.example .env
npm ci
npm run dev
~~~

Open http://localhost:5173. The default API origin is http://127.0.0.1:8000. Point `VITE_API_ORIGIN` at an HTTPS API origin without a path for a remote server. The API must allow this website's exact origin. Restart Vite after editing the environment.

- `npm run demo` runs the client alone with sample playback. This mode refuses API keys.
- `npm test` runs the client unit tests.
- `npm run build` writes the static deployment to `dist/`. Use `npm run preview` to inspect it locally.
- `npm run test:api` exercises the actual client HTTP and streaming code against the isolated mock API on port 8000. Start that test service separately as described in its own setup guide. This check refuses to run if the fixture marker is missing.
- `npm run test:e2e` expects the isolated mock API on port 8000, Chromium installed via `npx playwright install chromium` and a free port 5173. It starts its own web server. Never target a paid provider with this test.

## Deploy independently

Select `frontend` as the hosting project root. Set `VITE_API_ORIGIN=https://api.example.org` at build time, install with `npm ci`, build with `npm run build` and publish `dist` at the root of your HTTPS origin. Hash routing does not require server rewrites. Vite embeds public variables in JavaScript. Never put API keys or session tokens in this project or the hosting environment.

Alternatively, build from this directory using `docker build --build-arg VITE_API_ORIGIN=https://api.example.org -t modelbench-web .` and serve container port 8080 behind HTTPS. Apply a restrictive Content Security Policy permitting connections only to this origin and the chosen API. Do not add request recording, third-party session replay or analytics to the credentials page.
