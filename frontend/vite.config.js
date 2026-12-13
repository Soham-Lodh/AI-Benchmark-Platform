import { readFileSync } from "node:fs";
import { defineConfig, loadEnv } from "vite";
import tailwindcss from "@tailwindcss/vite";
import { guides } from "./site.mjs";
function origin(raw) {
  const u = new URL(raw);
  if (
    !["http:", "https:"].includes(u.protocol) ||
    u.pathname !== "/" ||
    u.username ||
    u.password ||
    u.search ||
    u.hash ||
    u.origin !== raw.replace(/\/$/, "") ||
    !/^https?:\/\/[a-z0-9.\-]+(:\d+)?$/.test(u.origin)
  )
    throw Error("Expected an exact origin with no path or credentials.");
  if (
    u.protocol === "http:" &&
    !["localhost", "127.0.0.1"].includes(u.hostname)
  )
    throw Error("HTTPS required outside local development.");
  return u.origin;
}
export default defineConfig(({ mode, command }) => {
  const env = loadEnv(mode, process.cwd());
  const api = origin(env.VITE_API_ORIGIN || "http://127.0.0.1:8000");
  const site = env.VITE_SITE_ORIGIN ? origin(env.VITE_SITE_ORIGIN) : "";
  if (site && (!site.startsWith("https://") || !api.startsWith("https://")))
    throw Error("Public sites require HTTPS for the site and API.");
  const files = guides(site);
  // Serve exactly the same local WOFF2 faces in the guides and workspace.
  const fontRoot = "node_modules/@fontsource/fira-sans/";
  for (const weight of [400, 500, 600, 700])
    files.set(
      "fonts/fira-" + weight + ".woff2",
      readFileSync(
        fontRoot + "files/fira-sans-latin-" + weight + "-normal.woff2",
      ),
    );
  files.set("fonts/license.txt", readFileSync(fontRoot + "LICENSE"));
  const policy =
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' " +
    api +
    "; object-src 'none'; base-uri 'none'; form-action 'none'; worker-src 'none'";
  const headers = {
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  };
  return {
    plugins: [
      tailwindcss(),
      {
        name: "modelbench-pages",
        configureServer(server) {
          server.middlewares.use((req, res, next) => {
            const path = req.url.split("?")[0].slice(1);
            const file =
              path.endsWith("/") || !path ? path + "index.html" : path;
            if (!files.has(file)) return next();
            res.setHeader(
              "Content-Type",
              {
                html: "text/html",
                svg: "image/svg+xml",
                xml: "application/xml",
                txt: "text/plain",
                woff2: "font/woff2",
              }[file.split(".").pop()] + "; charset=utf-8",
            );
            res.end(files.get(file));
          });
        },
        generateBundle() {
          for (const [fileName, source] of files)
            this.emitFile({ type: "asset", fileName, source });
        },
        transformIndexHtml(html) {
          return command === "build"
            ? html.replace(
                "<head>",
                '<head><meta http-equiv="Content-Security-Policy" content="' +
                  policy +
                  '">',
              )
            : html;
        },
      },
    ],
    build: {
      // Keep font URLs compatible with font-src 'self'.
      assetsInlineLimit: (file) => (/\.woff2?$/.test(file) ? false : undefined),
      rollupOptions: { input: "workspace/index.html" },
    },
    server: { port: 5173, strictPort: true, headers },
    preview: {
      port: 5173,
      strictPort: true,
      headers: {
        ...headers,
        "Content-Security-Policy": policy + "; frame-ancestors 'none'",
      },
    },
  };
});
