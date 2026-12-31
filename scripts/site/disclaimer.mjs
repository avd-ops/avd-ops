// Single source of truth for the avd-ops research disclaimer, rendered from disclaimer.json.
// Pure ESM with zero Node-only builtins so both site build scripts and Cloudflare Workers can import it.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
import DISCLAIMER from '../../disclaimer.json' with { type: 'json' };

export { DISCLAIMER };

function escapeHtmlText(value) {
  return String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function escapeHtmlAttr(value) {
  return escapeHtmlText(value).replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function assertSafeHref(href) {
  const s = String(href);
  if (/[\x00-\x20\x7f]/.test(s)) {
    throw new Error(`unsafe contributeHref contains control or whitespace characters: ${s}`);
  }
  if (/^https:\/\//i.test(s) || s.startsWith('/') || s.startsWith('#') || /^[A-Za-z0-9._-]+(?:\/[A-Za-z0-9._-]+)*(?:#[A-Za-z0-9._-]+)?$/.test(s) || /^(?:\.\.\/)+[A-Za-z0-9._-]+(?:\/[A-Za-z0-9._-]+)*(?:#[A-Za-z0-9._-]+)?$/.test(s)) {
    return s;
  }
  throw new Error(`unsafe contributeHref scheme or format: ${s}`);
}

export function getDisclaimerProfile(profileName = 'labOnly') {
  if (!DISCLAIMER.profiles || !Object.hasOwn(DISCLAIMER.profiles, profileName)) {
    throw new Error(`unknown disclaimer profile: ${profileName}`);
  }
  return DISCLAIMER.profiles[profileName];
}

export function renderNoticeHtml(up = '', opts = {}) {
  const { id = '', extraBullets = [], contributeHref = `${up}index.html#contribute` } = opts;
  const safeHref = escapeHtmlAttr(assertSafeHref(contributeHref));
  const safeId = id ? ` id="${escapeHtmlAttr(id)}"` : '';
  const extraBulletsHtml = extraBullets.map((b) => `\n<li>${escapeHtmlText(b)}</li>`).join('');
  return `<details class="notice"${safeId}><summary><strong class="long">${escapeHtmlText(DISCLAIMER.summaryLong)}</strong><strong class="short">${escapeHtmlText(DISCLAIMER.summaryShort)}</strong></summary>
<div class="full"><ul><li>${escapeHtmlText(DISCLAIMER.affiliation)}</li>
<li>${escapeHtmlText(DISCLAIMER.labOnly)}</li>
<li>${escapeHtmlText(DISCLAIMER.warranty)}</li>${extraBulletsHtml}
<li><strong>${escapeHtmlText(DISCLAIMER.contribute)}</strong> See <a href="${safeHref}">Contribute</a>.</li></ul></div></details>`;
}

export function renderNoticePlainText() {
  return [
    DISCLAIMER.summaryLong,
    DISCLAIMER.affiliation,
    DISCLAIMER.labOnly,
    DISCLAIMER.warranty,
    DISCLAIMER.contribute,
  ].join(' ');
}

export function renderMarkdownNotice(extraSentences = []) {
  return `> ${[
    DISCLAIMER.summaryLong,
    DISCLAIMER.affiliation,
    DISCLAIMER.labOnly,
    DISCLAIMER.warranty,
    ...extraSentences,
    DISCLAIMER.contribute,
  ].join(' ')}`;
}

export function renderLegalSectionHtml() {
  return `<h2>Research and warranty disclaimer</h2>
<ul>
<li>${escapeHtmlText(DISCLAIMER.affiliation)}</li>
<li>${escapeHtmlText(DISCLAIMER.labOnly)}</li>
<li>${escapeHtmlText(DISCLAIMER.warranty)}</li>
</ul>`;
}

export function renderPortalFooterCore() {
  return `${DISCLAIMER.summaryLong} ${DISCLAIMER.affiliation} ${DISCLAIMER.warranty}`;
}

export function renderReadmeWarning() {
  return `> [!WARNING]
> **${DISCLAIMER.summaryLong}**
>
> - ${DISCLAIMER.affiliation}
> - ${DISCLAIMER.labOnly}
> - ${DISCLAIMER.warranty} See the [MIT License](LICENSE).
> - **${DISCLAIMER.contribute}** See [Contributing](#contributing).`;
}

export function renderReadmeFooterLine() {
  return `[MIT](LICENSE). ${DISCLAIMER.summaryLong} ${DISCLAIMER.affiliation}`;
}
