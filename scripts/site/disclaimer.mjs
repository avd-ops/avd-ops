// Single source of truth for the avd-ops research disclaimer, rendered from disclaimer.json.
// Pure ESM with zero Node-only builtins so both site build scripts and Cloudflare Workers can import it.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import DISCLAIMER from '../../disclaimer.json' with { type: 'json' };

export { DISCLAIMER };

export function renderNoticeHtml(up = '', opts = {}) {
  const { id = '', extraBullets = [], contributeHref = `${up}index.html#contribute` } = opts;
  const extraBulletsHtml = extraBullets.map((b) => `\n<li>${b}</li>`).join('');
  return `<details class="notice"${id ? ` id="${id}"` : ''}><summary><strong class="long">${DISCLAIMER.summaryLong}</strong><strong class="short">${DISCLAIMER.summaryShort}</strong></summary>
<div class="full"><ul><li>${DISCLAIMER.affiliation}</li>
<li>${DISCLAIMER.labOnly}</li>
<li>${DISCLAIMER.warranty}</li>${extraBulletsHtml}
<li><strong>${DISCLAIMER.contribute}</strong> See <a href="${contributeHref}">Contribute</a>.</li></ul></div></details>`;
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
<li>${DISCLAIMER.affiliation}</li>
<li>${DISCLAIMER.labOnly}</li>
<li>${DISCLAIMER.warranty}</li>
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
