// Static public demo hub HTML for https://avd-ops.app/.
// Uses the shared avd-ops design system served via /assets/* (proxied from avd-ops.dev).
// Personal project, not for production, as is; not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

import { PORTAL_ROUTES } from './routes.mjs';

export function renderHubHtml() {
  const cards = PORTAL_ROUTES.map(
    (r) => `<article class="card">
<h2><a href="${r.prefix}/">${r.title}</a></h2>
<p>${r.summary}</p>
<p class="meta">Repo: <a href="https://github.com/avd-ops/${r.repo}">${r.repo}</a></p>
<p><a class="cta ghost" href="${r.prefix}/">Open ${r.title} demo</a></p>
</article>`
  ).join('\n');

  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>avd-ops public demo</title>
<meta name="description" content="Public interactive demo hub for avd-ops using static Contoso sample data. Zero auth, zero backend, zero Azure spend.">
<link rel="icon" href="/assets/brand/favicon.svg" type="image/svg+xml">
<link rel="describedby" href="/llms.txt" type="text/plain">
<link rel="ai-catalog" href="/.well-known/ai-catalog.json" type="application/ai-catalog+json">
<link rel="alternate" type="text/markdown" href="/index.md">
<link rel="stylesheet" href="/assets/avd-ops.css">
<link rel="stylesheet" href="/assets/avd-ops-shell.css">
<link rel="stylesheet" href="/assets/site.css">
<script src="/assets/theme.js"></script>
</head>
<body class="shell">
<a class="skip" href="#main">Skip to content</a>
<header class="bar"><div class="bar-in"><a class="brand" href="/"><img class="mark" src="/assets/brand/mark.svg" alt="" width="44" height="44"><span class="name"><span class="word">avd-ops</span><span class="tag">See, then act</span></span></a>
<nav class="switcher" aria-label="avd-ops tools"><a href="https://avd-ops.dev/">Docs</a><a href="/assess/">Assess</a><a href="/benchmark/">Benchmark</a><a href="https://avd-ops.dev/blog/index.html">Blog</a><a href="/status/">Status</a></nav>
<details class="notice"><summary><strong class="long">Community research project. Use at your own risk. No warranty.</strong><strong class="short">Use at your own risk</strong></summary>
<div class="full"><ul><li>Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer, Liquidware, ServiceNow or Microsoft.</li>
<li>Public demo runs on static Contoso sample data in your browser. Zero sign-in, zero backend storage, zero Azure spend.</li>
<li>Provided "as is", without warranty of any kind, under each repo's license.</li>
<li><strong>Contributions and forks are welcome and encouraged.</strong> See <a href="https://avd-ops.dev/index.html#contribute">Contribute</a>.</li></ul></div></details>
<div class="tools"><button class="iconbtn theme" type="button" aria-label="Switch theme"><svg class="sun" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="10" cy="10" r="3.5"/><path d="M10 1.8v2.2M10 16v2.2M1.8 10H4M16 10h2.2M4.2 4.2l1.6 1.6M14.2 14.2l1.6 1.6M4.2 15.8l1.6-1.6M14.2 5.8l1.6-1.6"/></svg><svg class="moon" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M16.5 12.4A7 7 0 0 1 7.6 3.5a7 7 0 1 0 8.9 8.9Z"/></svg></button><button class="iconbtn customize" type="button" aria-label="Customize theme and palette" title="Customize theme and palette" aria-expanded="false" data-design-href="/customizer/#customize"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10" cy="10" r="2.7"/><path d="M10 2.2v1.9M10 15.9v1.9M2.2 10h1.9M15.9 10h1.9M4.5 4.5l1.3 1.3M14.2 14.2l1.3 1.3M4.5 15.5l1.3-1.3M14.2 5.8l1.3-1.3"/></svg></button></div>
</div></header>
<div class="layout solo">
<main id="main" class="home">
<section class="hero" aria-labelledby="h-demo">
<div class="hero-copy">
<h1 id="h-demo">avd-ops public demo</h1>
<p class="lede">Explore the browser portals on static Contoso sample data. Nothing authenticates to Azure, nothing is stored, and no cloud resources are created.</p>
<div class="actions"><a class="cta" href="/deploy/">Open Deploy demo</a><a class="cta ghost" href="/assess/">Open Assess demo</a><a class="cta ghost" href="https://avd-ops.dev/">Read the docs on avd-ops.dev</a></div>
</div>
</section>
<section aria-labelledby="h-portals">
<h2 id="h-portals">Interactive portals</h2>
<div class="path-grid">
${cards}
</div>
</section>
</main>
</div>
<footer class="foot"><div class="in"><p>Project documentation and architecture live at <a href="https://avd-ops.dev/">avd-ops.dev</a>.</p>
<p>Every repo is open source, under MIT unless a folder says otherwise. Azure, Azure Virtual Desktop, Microsoft Entra, Intune and FSLogix are trademarks of Microsoft. Third-party product names and trademarks belong to their respective owners and appear for neutral technical identification only.</p>
<p class="credit">A <a href="https://prignano.ai/">prignano.ai</a> production</p></div></footer>
<script type="module" src="/assets/webmcp.js"></script>
</body>
</html>
`;
}
