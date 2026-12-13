import {
  base,
  createSurface,
  guides as axes,
  side,
  summit,
} from "./public/surface-model.js";
import { readFileSync } from "node:fs";
const template = readFileSync(new URL("./index.html", import.meta.url), "utf8");
const catalog = JSON.parse(
  readFileSync(new URL("./public/catalog.json", import.meta.url)),
);
const disclosure =
  "https://github.com/Soham-Lodh/AI-Benchmark-Platform/security/advisories/new";
const pages = {
  "": [
    "Home",
    "Compare AI models on reasoning, accuracy, latency and cost with a shared set of tasks. Inspect each grade and export your benchmark.",
  ],
  methodology: [
    "Methodology",
    "How ModelBench measures accuracy, partial credit, uncertainty and cost on shared questions.",
    [
      "A fair comparison starts with the same questions",
      "Each candidate gets the same seeded task and response contract. A model without the required capabilities may skip a task. Check effective temperature, output limits and tools in the report before comparing.",
    ],
    [
      "Read the denominator first",
      "Overall success divides fully correct answers by all scheduled tasks. Graded accuracy divides correct answers by graded tasks. For example, two correct answers, nine ungraded responses and four failed requests give 13.3% overall success and 100% graded accuracy (2 of 2). Grading coverage is 2 of 11 completed responses.",
    ],
    [
      "What counts as correct?",
      "A fraction such as 1/2 and the percentage 50% can both satisfy a numeric target of 0.5. Chart tasks specify tolerances before evaluation. Unsupported or conflicting answers can go to manual review. The original grade remains available.",
    ],
    [
      "Check the difference",
      "Pairwise gaps compare jointly graded questions and group repeated trials. At 20 or more distinct questions with varying differences, the dashboard shows an exploratory 95% interval from 2,000 resamples. Exact sign tests use at least six non-ties and adjust for multiple pairs. These cutoffs do not prove the sample is representative.",
    ],
    [
      "Read the trade-offs",
      "On shared graded tasks the frontier identifies models for which no other measured model improves accuracy, cost or median latency without sacrificing another measure. Total spend can include failed or excluded calls.",
    ],
    [
      "Confidence is a separate prediction",
      "In long-context mode, a model chooses a verdict and gives its probability of being correct. Brier score averages squared probability errors. For an 80% confidence answer, the error is 0.04 if correct and 0.64 if wrong. Lower is better.",
    ],
  ],
  providers: [
    "Providers",
    "Connect OpenAI, Google Gemini, Anthropic Claude or Groq and discover which models your key can list.",
    ...[
      ["OpenAI", "Responses"],
      ["Google Gemini", "generateContent"],
      ["Anthropic Claude", "Messages"],
      ["Groq", "Chat Completions"],
    ].map(([name, api]) => [
      name,
      "ModelBench requests the model catalog using your " +
        name +
        " credential and uses the " +
        api +
        " endpoint for generation. " +
        {
          OpenAI:
            "Embeddings and audio-only models are excluded from text trials.",
          "Google Gemini":
            "Check output limits and supported generation methods on the selected ID.",
          "Anthropic Claude":
            "Choose the exact model revision for a repeatable comparison.",
          Groq: "Account limits and pricing may vary. Confirm eligibility in your provider account before using free-only mode.",
        }[name],
    ]),
    [
      "Discovery and verification",
      "Listing a model does not guarantee inference access. You can enter an exact ID if discovery is unavailable. An optional text probe is a separate potentially billable request.",
    ],
  ],
  categories: [
    "Categories",
    "Explore 300 base questions and 3,000 seeded variants across 15 categories. Difficulty bands are estimates awaiting human calibration.",
    ...Object.entries(catalog.categories).map(([key, v]) => [
      v.name,
      v.count +
        " base questions. Examples include " +
        catalog.items
          .filter((x) => x.category === key)
          .slice(-2)
          .map((x) => x.title)
          .join(" and ") +
        ".",
    ]),
  ],
  docs: [
    "Docs",
    "Run a reproducible AI benchmark, control spending and take your evidence with you.",
    [
      "1. Try the workflow",
      "Open the workspace and choose Try a sample run. Precomputed responses illustrate grading without using a key. They cannot predict real model performance.",
    ],
    [
      "2. Connect a provider",
      "Use a limited project key. Choose available models or add an exact model ID. If available, enforce a spending cap with your provider.",
    ],
    [
      "3. Define a fair run",
      "Choose questions and difficulty, then set a seed, output cap and repetitions. Review rates and the strict budget. Confirmation starts live requests. Paid calls can outlive cancellation.",
    ],
    [
      "4. Review and export",
      "Inspect every prompt, response, grade and usage record. Export JSON for reanalysis, CSV for spreadsheets or HTML and PDF for review. Save your files before refreshing or closing the tab.",
    ],
    [
      "Run it locally",
      'See the <a href="https://github.com/Soham-Lodh/AI-Benchmark-Platform#readme">installation instructions</a> for independent React and FastAPI setup.',
    ],
  ],
  faq: [
    "FAQ",
    "Practical answers about AI evaluation, usage costs and temporary benchmark sessions.",
    [
      "Do I need a paid key?",
      "Sample playback needs no key. Live benchmarks require a supported API key. Check pricing with your provider before approving a run.",
    ],
    [
      "Can a wrong answer be reconsidered?",
      "Open the task inspector, compare the submitted answer with the acceptance conditions and record a manual score and reason. Reports retain the automated judgment.",
    ],
    [
      "Which model should I use?",
      "Start from the tasks you actually need. Compare matched accuracy, coverage, error rates, median latency and estimated spend. There is no universal winner.",
    ],
    [
      "Is model-generated code executed?",
      "No. Coding questions use tracing and debugging. Only restricted SQL runs against synthetic in-memory tables. Agent tools affect simulated state.",
    ],
    [
      "What happens if I refresh?",
      "Refreshing clears reports and opens a fresh workspace. Export first. Home and New simulation open in a new tab so you can keep reading.",
    ],
  ],
  privacy: [
    "Privacy",
    "How ModelBench handles credentials, model responses and downloadable reports.",
    [
      "Public browsing",
      "These guides require no session and load no analytics or third-party scripts. Your web host may still process connection metadata.",
    ],
    [
      "Workspace data",
      "The browser sends your key to the configured API, which keeps credentials and results in process memory. It sends model prompts to the provider you choose. Enabling a judge shares candidate text and grading criteria with that provider. Provider retention policies apply.",
    ],
    [
      "When access ends",
      "A completed or cancelled live benchmark disconnects provider keys. Server access ends after two minutes without a heartbeat, 30 minutes idle or eight hours total. End session removes server data. Reports already received stay in this tab until you clear them, refresh or leave.",
    ],
    [
      "Your files",
      "Exports can contain prompts and model responses. You control downloaded copies. Keep them private and never paste secrets in review notes or model IDs.",
    ],
  ],
  security: [
    "Security",
    "Understand the safeguards for paid API keys, the limits of budget estimates and how to disclose a concern.",
    [
      "Before entering a key",
      "Use a trusted HTTPS deployment or a local copy. Check the API destination shown in the connection dialog. Use scoped, revocable credentials with provider-side quotas. Revoke a suspected exposed key at the provider immediately.",
    ],
    [
      "Spending limits",
      "Dollar limits use estimates and reported token counts. Free-tier declarations and custom rates depend on your account. Incorrect rates, unreported usage or delayed billing can lead to higher charges.",
    ],
    [
      "Report a concern",
      'Use the <a href="' +
        disclosure +
        '">private GitHub reporting form</a> if enabled. Otherwise ask the maintainer for a private contact channel without posting details. Never attach live keys, session tokens or private reports.',
    ],
  ],
};
function surface() {
  const { x, y } = createSurface();
  function line(first, stride, color, alpha) {
    const points = Array.from({ length: side }, (_, i) => {
      const j = first + stride * i;
      return x[j].toFixed(1) + "," + y[j].toFixed(1);
    }).join(" ");
    return (
      '<polyline points="' +
      points +
      '" stroke="' +
      color +
      '" opacity="' +
      alpha +
      '"/>'
    );
  }
  let paths = "";
  for (let j = 0; j < side; j++)
    paths += line(
      j * side,
      1,
      j % 5 ? "#a9927d" : "#f2f4f3",
      j % 5 ? 0.64 : 0.95,
    );
  for (let j = 0; j < side; j += 2) paths += line(j, side, "#a9927d", 0.42);
  const marker =
    'cx="' + x[summit].toFixed(1) + '" cy="' + y[summit].toFixed(1) + '"';
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 552 390" fill="none"><path d="' +
    base +
    '" fill="#49111c" opacity=".4"/>' +
    paths +
    '<path d="' +
    axes +
    '" stroke="#f2f4f3" stroke-dasharray="3 5"/><circle ' +
    marker +
    ' r="11" stroke="#f2f4f3"/><circle ' +
    marker +
    ' r="5" fill="#f2f4f3"/></svg>'
  );
}

const mountain = `<div class="mountain">
  <img src="/surface.svg" width="552" height="390" alt="" fetchpriority="high">
  <canvas width="552" height="390" aria-hidden="true"></canvas>
  <button type="button" hidden aria-label="Pause mountain animation">
    <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
      <path class="pause" d="M4 3h2.5v10H4zM9.5 3H12v10H9.5z"/>
      <path class="play" d="M4 2v12l10-6z"/>
    </svg>
  </button>
</div><script type="module" src="/mountain.js"></script>`;
const home =
  '<div class="hero"><div><span class="eyebrow">AI model evaluation</span><h1>Same questions.<br><em>Clear trade-offs.</em></h1><p>Compare reasoning, accuracy, latency and cost on the same tasks. Inspect every answer before you choose a model.</p><div class="actions"><a class="cta" href="/workspace/">Start a benchmark →</a><a href="/methodology/">How scoring works →</a></div></div><figure>' +
  mountain +
  '<figcaption>300 base questions &nbsp; · &nbsp; 15 categories &nbsp; · &nbsp; 4 providers</figcaption></figure></div><div class="grid">' +
  [
    [
      "providers",
      "Bring your own key",
      "Connect OpenAI, Gemini, Claude or Groq. Set spending limits before you run.",
    ],
    [
      "categories",
      "Test the skills you need",
      "Choose from 3,000 seeded variations, from causal inference to agent planning.",
    ],
    [
      "docs",
      "Inspect the evidence",
      "Review the exact questions, grading decisions and real usage. Export four report formats.",
    ],
  ]
    .map(
      ([slug, h, p], i) =>
        '<a href="/' +
        slug +
        '/"><span class="num">0' +
        (i + 1) +
        " →</span><h3>" +
        h +
        "</h3><p>" +
        p +
        "</p></a>",
    )
    .join("") +
  "</div>";
const esc = (s) =>
  s.replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;");
export function guides(site) {
  const files = new Map([["surface.svg", surface()]]);
  const paths = [];
  const links = Object.entries(pages)
    .filter(([k]) => k)
    .map(([k, [title]]) => '<a href="/' + k + '/">' + title + "</a>")
    .join("");
  for (const [slug, [title, desc, ...sections]] of Object.entries(pages)) {
    const path = slug ? slug + "/" : "",
      url = site + "/" + path;
    const headline = slug
      ? title + " · ModelBench"
      : "ModelBench — Compare AI model accuracy, latency and cost";
    const ld = {
      "@context": "https://schema.org",
      "@type": slug ? "WebPage" : "WebApplication",
      name: headline,
      description: desc,
      ...(site ? { url } : {}),
      ...(!slug
        ? {
            applicationCategory: "DeveloperApplication",
            operatingSystem: "Web",
          }
        : {}),
    };
    const meta =
      "<title>" +
      headline +
      '</title><meta name="description" content="' +
      esc(desc) +
      '"><meta property="og:title" content="' +
      headline +
      '"><meta property="og:description" content="' +
      esc(desc) +
      '"><meta property="og:type" content="website">' +
      (site
        ? '<link rel="canonical" href="' +
          url +
          '"><meta property="og:url" content="' +
          url +
          '">'
        : '<meta name="robots" content="noindex">') +
      '<script type="application/ld+json">' +
      JSON.stringify(ld) +
      "</script>";
    const body = slug
      ? '<article><a class="eyebrow" href="/">← ModelBench</a><h1>' +
        title +
        '</h1><p class="lead">' +
        desc +
        "</p>" +
        sections
          .map(([h, p]) =>
            slug === "faq"
              ? "<details><summary>" +
                h +
                "</summary><p>" +
                p +
                "</p></details>"
              : "<section><h2>" +
                esc(h) +
                "</h2><p>" +
                (slug === "categories" ? esc(p) : p) +
                "</p></section>",
          )
          .join("") +
        '<div class="actions"><a class="cta" href="/workspace/">Open workspace →</a></div></article>'
      : home;
    files.set(
      path + "index.html",
      template
        .replace("<!--metadata-->", meta)
        .replace("<!--content-->", body)
        .replace("<!--links-->", links),
    );
    paths.push(url);
  }
  files.set(
    "robots.txt",
    "User-agent: *\nAllow: /\n" +
      (site ? "Sitemap: " + site + "/sitemap.xml\n" : ""),
  );
  if (site)
    files.set(
      "sitemap.xml",
      '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        paths.map((url) => "<url><loc>" + url + "</loc></url>").join("") +
        "</urlset>",
    );
  return files;
}
