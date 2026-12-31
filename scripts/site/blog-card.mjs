// Renders the link preview card (1200x630) for the AVD deployment landscape post, from the brand profile's
// colors, fonts and logo. The post names the card in its front matter (image, imageAlt).
// Needs Playwright with a Chromium, which the tests don't: run it by hand after changing the card or the title.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   npm i --no-save playwright@1.56.1 && npx playwright install chromium   # once; not a dependency of the site
//   node scripts/site/blog-card.mjs
import { mkdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const data = (f, type) => `data:${type};base64,${readFileSync(join(root, 'site/assets', f)).toString('base64')}`;
const { colors } = JSON.parse(readFileSync(join(root, 'brand/profile.json'), 'utf8'));
const c = (token) => colors[token].dark;

const SLUG = '2026-12-21-avd-deployment-landscape';
const ACTIVE = 44; const TOTAL = 61; // the post's own totals row, December 2026
const tiles = Array.from({ length: TOTAL }, (_, i) => `<i${i < ACTIVE ? ' class="on"' : ''}></i>`).join('');

const html = `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Display;font-weight:700;src:url(${data('fonts/schibsted-grotesk-latin-700-normal.woff2', 'font/woff2')})}
@font-face{font-family:Mono;font-weight:600;src:url(${data('fonts/ibm-plex-mono-latin-600-normal.woff2', 'font/woff2')})}
*{box-sizing:border-box}
body{margin:0;width:1200px;height:630px;padding:56px 64px;background:${c('--brand-ink')};color:${c('--shell-fg')};display:grid;grid-template:auto 1fr / 1fr 276px;column-gap:48px}
img{height:84px;display:block;grid-column:1 / -1}
h1{margin:0;align-self:end;font:700 100px/1.02 Display;letter-spacing:-.03em}
h1 span{display:block;margin-top:22px;font-size:58px;line-height:1.1;letter-spacing:-.02em;color:${c('--accent')}}
aside{align-self:end}
div{display:grid;grid-template-columns:repeat(7,30px);gap:10px}
i{height:22px;border:3px solid ${c('--line-strong')}}
i.on{background:${c('--brand')};border-color:${c('--brand')}}
p{margin:24px 0 0;font:600 29px/1.3 Mono;letter-spacing:-.02em}
</style><img src="${data('brand/lockup-dark.svg', 'image/svg+xml')}">
<h1>AVD Deployment Landscape<span>Where We Are Today</span></h1>
<aside><div>${tiles}</div><p>${TOTAL} solutions,<br>${ACTIVE} active</p></aside>`;

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html);
await page.evaluate(() => document.fonts.ready);
mkdirSync(join(root, 'site/assets/blog'), { recursive: true });
await page.screenshot({ path: join(root, `site/assets/blog/${SLUG}.png`) });
await browser.close();
console.log(`wrote site/assets/blog/${SLUG}.png`);
