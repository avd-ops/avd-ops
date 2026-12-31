/* avd-ops AVD Reference Atlas core: pure index builder, <50 ms facet filter, and 1-click issue URL builder.
   Zero DOM calls, zero network calls, zero storage so Node tests and browser modules share identical logic.
   Community research project, not for production, as is; not affiliated with the author's employer or Microsoft. */

const ISSUE_BASE = 'https://github.com/avd-ops/avd-toolkit/issues/new';
const MAX_ISSUE_URL_LEN = 1980;

const VALID_PLANES = new Set(['azure', 'entra', 'intune', 'm365', 'power-platform']);
const CANONICAL_STANDINGS = ['validated', 'observed', 'disputed', 'gap', 'implemented', 'measurable', 'help-wanted', 'mapped'];
const ALL_TRACKS = ['near-zero', 'e5', 'e7', 'enterprise'];

const METHOD_PILLAR = {
  'use-cases': 'use-cases',
  'targets-benchmarks': 'capacity',
  'baseline-profile': 'capacity',
  'tune-rightsize': 'capacity',
  'sample-check': 'ux-measurement',
  security: 'security-posture',
  finops: 'finops',
  'design-tracks': 'finops',
  reliability: 'reliability',
  remediation: 'review-plan',
  assessment: 'review-plan',
  scoring: 'review-plan',
  diagnostics: 'diagnostics',
  intune: 'intune',
  entra: 'identity',
  network: 'networking-azure',
  'remote-protocols': 'protocol',
  m365: 'app-delivery',
  'desktop-devops': 'app-delivery',
  'power-platform': 'governance',
  collection: 'monitoring',
};

const METHOD_PLANE = {
  entra: 'entra',
  intune: 'intune',
  m365: 'm365',
  'power-platform': 'power-platform',
};

const WAF_TO_PILLAR = {
  cost: 'finops',
  security: 'security-posture',
  reliability: 'reliability',
  performance: 'capacity',
  operations: 'monitoring',
};

const RE_TRACK = {
  'near-zero': /\b(?:near-zero|lasr|autoscale|startvmonconnect|ephemeral|f3|f1|floor)\b/i,
  e5: /\b(?:e5|mde-p2|mdca|purview|entra-p2|sentinel-e5|security-copilot)\b/i,
  e7: /\b(?:e7|frontier|gsa|agent-365|entra-suite|copilot-sam)\b/i,
  enterprise: /\b(?:enterprise|private-link|private-endpoint|firewall|hub|anf|sentinel|multi-region|cleanroom)\b/i,
};
const RE_M365 = /\b(?:m365|onedrive|teams|office)\b/i;

const uniq = (list) => [...new Set((list || []).filter(Boolean))];

function planesFromPillarFallback(pillars, text = '') {
  const planes = new Set();
  for (const p of pillars) {
    if (p === 'identity') planes.add('entra');
    else if (p === 'intune') planes.add('intune');
    else if (p === 'app-delivery') planes.add(RE_M365.test(text) ? 'm365' : 'azure');
    else planes.add('azure');
  }
  return planes.size ? [...planes] : ['azure'];
}

function buildClaimTracksMap(map) {
  const ct = new Map();
  const add = (cl, t) => {
    if (!ct.has(cl)) ct.set(cl, new Set());
    ct.get(cl).add(t);
  };
  const dt = map?.designTracks || {};
  for (const q of dt.quadrants || []) {
    const ts = [];
    if (q.licenseTier === 'floor') ts.push('near-zero');
    if (q.licenseTier === 'e5') ts.push('e5');
    if (q.infraPosture === 'near-zero') ts.push('near-zero');
    if (q.infraPosture === 'enterprise') ts.push('enterprise');
    if ((q.claims || []).some((c) => c.includes('e7'))) ts.push('e7');
    for (const cl of q.claims || []) for (const t of ts) add(cl, t);
  }
  for (const tr of dt.traps || []) {
    for (const [t, re] of Object.entries(RE_TRACK)) {
      if (re.test(`${tr.id} ${tr.rule || ''}`)) for (const cl of tr.claims || []) add(cl, t);
    }
  }
  for (const ec of dt.e5Controls || []) {
    for (const cl of ec.claims || []) if (ec.tier) add(cl, ec.tier);
  }
  for (const rule of map?.designConstraints?.rules || []) {
    for (const [t, re] of Object.entries(RE_TRACK)) {
      if (re.test(`${rule.id} ${rule.summary || ''}`)) for (const cl of rule.claims || []) add(cl, t);
    }
  }
  return ct;
}

function tracksFromTextAndClaims(text, claimRefs, claimTrackHints, extra = []) {
  const s = new Set(extra);
  for (const [t, re] of Object.entries(RE_TRACK)) {
    if (re.test(text)) s.add(t);
  }
  for (const cl of claimRefs || []) {
    for (const t of claimTrackHints.get(cl) || []) s.add(t);
  }
  return ALL_TRACKS.filter((t) => s.has(t));
}

function observationStanding(o) {
  if (!o) return 'help-wanted';
  if (o.verdict === 'disagrees') return 'disputed';
  if (o.verdict === 'not-yet-tested') return 'help-wanted';
  const kind = o.evidenceKind || 'design';
  const rep = o.replication || 'none';
  if (kind === 'measured' && (rep === 'replicated' || rep === 'multi-estate')) return 'validated';
  if (kind === 'operational' || (kind === 'measured' && rep === 'single')) return 'observed';
  return 'implemented';
}

function standingsFromObs(obsList) {
  const s = new Set();
  for (const o of obsList) {
    if (o.verdict === 'disagrees' || o.verdict === 'not-yet-tested' || o.verdict === 'agrees' || o.verdict === 'extends') {
      s.add(observationStanding(o));
    }
  }
  return [...s];
}

function claimStandings(state) {
  if (!state || typeof state !== 'object') return ['mapped'];
  const out = [];
  if (state.validated) out.push('validated');
  if (state.observed) out.push('observed');
  if (state.disputed) out.push('disputed');
  if (state.implemented) out.push('implemented');
  if (state.measurable) out.push('measurable');
  if (state.helpWanted) out.push('help-wanted');
  if (state.mapped || !out.length) out.push('mapped');
  return out;
}

/**
 * Build a deterministic, pre-normalized search and facet index across all 1,663 records
 * (claims, dimensions, observations, gaps, endpoints, checks) strictly from (library, map).
 */
export function buildAtlasIndex(library, map) {
  const lib = library || {};
  const m = map || {};
  const editionSource = lib.edition?.source || 'https://github.com/avd-ops/avd-toolkit';
  const editionCommit = lib.edition?.commit || '';
  const shortCommit = editionCommit ? editionCommit.slice(0, 7) : 'pinned';
  const assessBlob = (rel) => `${editionSource}/blob/${editionCommit || 'main'}/${rel}`;

  const references = lib.references || [];
  const observations = lib.observations || [];
  const gaps = lib.gaps || [];
  const checks = lib.checks || [];
  const endpoints = lib.endpoints || [];
  const dimensions = m.dimensions || [];

  const claimByKey = new Map();
  for (const r of references) {
    for (const c of r.claims || []) {
      claimByKey.set(`ref:${r.id}#${c.id}`, { ref: r, claim: c });
    }
  }

  const obsById = new Map();
  const obsByClaimKey = new Map();
  for (const o of observations) {
    obsById.set(o.id, o);
    if (o.claim) {
      if (!obsByClaimKey.has(o.claim)) obsByClaimKey.set(o.claim, []);
      obsByClaimKey.get(o.claim).push(o);
    }
  }

  const checkById = new Map();
  const checkIndex = new Map();
  const checksByClaimKey = new Map();
  const checksByDecision = new Map();
  for (let i = 0; i < checks.length; i += 1) {
    const c = checks[i];
    checkById.set(c.id, c);
    checkIndex.set(c.id, i);
    for (const cl of c.claims || []) {
      if (!checksByClaimKey.has(cl)) checksByClaimKey.set(cl, []);
      checksByClaimKey.get(cl).push(c);
    }
    for (const dec of c.informs || []) {
      if (!checksByDecision.has(dec)) checksByDecision.set(dec, []);
      checksByDecision.get(dec).push(c);
    }
  }

  const claimTrackHints = buildClaimTracksMap({
    designTracks: m.designTracks || lib.designTracks || {},
    designConstraints: m.designConstraints || {},
  });

  const isCheckMeasurable = (ch) => {
    if (ch.standing === 'measurable') return true;
    return (ch.claims || []).some((tok) => claimByKey.get(tok)?.claim?.state?.measurable);
  };

  /* Dimension-to-check resolution (SPEC §3.4):
     union of d.home?.checks, c.informs.includes(d.home?.decision), and shared ref: claims in d.baseline?.claims */
  const dimChecksMap = new Map();
  const dimsByCheckId = new Map();
  const dimsByToken = new Map();

  for (const d of dimensions) {
    const linked = [];
    const seen = new Set();
    const push = (c) => {
      if (c && !seen.has(c.id)) { seen.add(c.id); linked.push(c); }
    };
    for (const cid of d.home?.checks || []) push(checkById.get(cid));
    if (d.home?.decision) {
      for (const ch of checksByDecision.get(d.home.decision) || []) push(ch);
    }
    const claimMatched = [];
    for (const tok of d.baseline?.claims || []) {
      if (!dimsByToken.has(tok)) dimsByToken.set(tok, []);
      dimsByToken.get(tok).push(d);
      if (tok.startsWith('ref:')) {
        for (const ch of checksByClaimKey.get(tok) || []) claimMatched.push(ch);
      }
    }
    claimMatched.sort((a, b) => checkIndex.get(a.id) - checkIndex.get(b.id));
    for (const ch of claimMatched) push(ch);
    dimChecksMap.set(d.id, linked);
    for (const ch of linked) {
      if (!dimsByCheckId.has(ch.id)) dimsByCheckId.set(ch.id, []);
      dimsByCheckId.get(ch.id).push(d);
    }
  }

  const resolveDimObs = (d) => {
    const out = [];
    const seen = new Set();
    const push = (o) => {
      if (o && !seen.has(o.id)) { seen.add(o.id); out.push(o); }
    };
    for (const tok of d.observations || []) push(obsById.get(String(tok).replace(/^obs:/, '')));
    for (const tok of d.baseline?.claims || []) {
      if (tok.startsWith('ref:')) {
        for (const o of obsByClaimKey.get(tok) || []) push(o);
      }
    }
    return out;
  };

  const claimClouds = (ref, claim) => {
    const raw = claim?.clouds?.length ? claim.clouds : (ref?.clouds?.length ? ref.clouds : ['commercial']);
    return uniq(raw);
  };

  const items = [];

  /* 1. Claims (1,231) */
  for (const r of references) {
    const rPillars = r.pillars?.length ? uniq(r.pillars) : ['governance'];
    for (const c of r.claims || []) {
      const key = `ref:${r.id}#${c.id}`;
      const pillars = rPillars;
      let planes = c.planes?.length ? uniq(c.planes) : [];
      if (!planes.length) {
        const pSet = new Set();
        for (const ch of checksByClaimKey.get(key) || []) if (VALID_PLANES.has(ch.plane)) pSet.add(ch.plane);
        for (const mid of c.citedBy || []) if (METHOD_PLANE[mid]) pSet.add(METHOD_PLANE[mid]);
        planes = pSet.size ? [...pSet] : planesFromPillarFallback(pillars, `${r.id} ${c.id} ${c.says || ''}`);
      }
      const clouds = claimClouds(r, c);
      const standings = claimStandings(c.state);
      const tracks = c.tracks?.length
        ? uniq(c.tracks)
        : tracksFromTextAndClaims(`${r.id} ${c.id} ${c.says || ''}`, [key], claimTrackHints);

      items.push({
        type: 'claim',
        id: key,
        title: `${r.title} — #${c.id}`,
        subtitle: c.says || '',
        href: `sources/${r.id}.html#${c.id}`,
        issueTarget: key,
        issueMeta: { edition: shortCommit, url: r.url },
        pillars,
        planes,
        clouds,
        standings,
        tracks,
        badges: [c.kind || 'published', ...standings.filter((s) => s !== 'mapped').slice(0, 2)],
        searchText: `${key} ${r.id} ${r.title} ${c.id} ${c.says || ''} ${pillars.join(' ')} ${planes.join(' ')} ${clouds.join(' ')} ${standings.join(' ')} ${tracks.join(' ')}`.toLowerCase(),
      });
    }
  }

  /* 2. Dimensions (205) + canonical dimensionsFacets map matching build-standards.mjs 1:1 */
  const dimensionsFacets = {};
  for (const d of dimensions) {
    const dPillars = uniq([d.pillar]);
    const dChecks = dimChecksMap.get(d.id) || [];
    const dObs = resolveDimObs(d);
    const dClaims = d.baseline?.claims || [];

    const planeSet = new Set();
    for (const ch of dChecks) if (VALID_PLANES.has(ch.plane)) planeSet.add(ch.plane);
    for (const cl of dClaims) {
      const entry = claimByKey.get(cl);
      if (!entry) continue;
      for (const mid of entry.claim.citedBy || []) if (METHOD_PLANE[mid]) planeSet.add(METHOD_PLANE[mid]);
    }
    const dPlanes = planeSet.size
      ? [...planeSet]
      : planesFromPillarFallback(dPillars, `${d.id} ${d.title} ${d.decides || ''}`);

    const cloudSet = new Set();
    for (const cl of dClaims) {
      const entry = claimByKey.get(cl);
      if (entry) for (const cld of claimClouds(entry.ref, entry.claim)) cloudSet.add(cld);
    }
    for (const o of dObs) {
      for (const cld of (o.clouds?.length ? o.clouds : [])) cloudSet.add(cld);
    }
    const dClouds = cloudSet.size ? [...cloudSet] : ['commercial'];

    const standingSet = new Set();
    if (d.baseline?.standing === 'gap' || dClaims.some((x) => x.startsWith('gap:'))) standingSet.add('gap');
    for (const st of standingsFromObs(dObs)) standingSet.add(st);
    for (const cl of dClaims) {
      const st = claimByKey.get(cl)?.claim?.state;
      if (!st) continue;
      if (st.observed) standingSet.add('observed');
      if (st.validated) standingSet.add('validated');
      if (st.implemented) standingSet.add('implemented');
    }
    if (d.landingZone?.length) standingSet.add('implemented');
    if (dChecks.some(isCheckMeasurable)) standingSet.add('measurable');
    if (dClaims.some((x) => x.startsWith('ref:'))) standingSet.add('mapped');
    const dStandings = [...standingSet];

    const extraTracks = d.id.startsWith('finops.design-track-') ? ALL_TRACKS : [];
    const dTracks = tracksFromTextAndClaims(
      `${d.id} ${d.title} ${d.decides || ''} ${d.baseline?.says || ''} ${(d.landingZone || []).join(' ')} ${d.note || ''}`,
      dClaims,
      claimTrackHints,
      extraTracks,
    );

    dimensionsFacets[d.id] = {
      pillars: dPillars,
      planes: dPlanes,
      clouds: dClouds,
      standings: dStandings,
      tracks: dTracks,
      checks: dChecks.map((c) => c.id),
      observations: dObs.map((o) => o.id),
    };

    items.push({
      type: 'dimension',
      id: d.id,
      title: d.title,
      subtitle: d.decides || d.baseline?.says || '',
      href: `#dim-${d.id}`,
      issueTarget: `dimension:${d.id}`,
      issueMeta: { edition: shortCommit, decision: d.home?.decision || '' },
      pillars: dPillars,
      planes: dPlanes,
      clouds: dClouds,
      standings: dStandings,
      tracks: dTracks,
      badges: [d.baseline?.standing || 'dimension', ...dPlanes],
      searchText: `${d.id} ${d.title} ${d.decides || ''} ${d.home?.decision || ''} ${(d.landingZone || []).join(' ')} ${d.baseline?.says || ''} ${dPillars.join(' ')} ${dPlanes.join(' ')} ${dClouds.join(' ')} ${dStandings.join(' ')} ${dTracks.join(' ')}`.toLowerCase(),
    });
  }

  /* 3. Observations (56) */
  for (const o of observations) {
    const parent = o.claim ? claimByKey.get(o.claim) : null;
    const pillars = o.pillars?.length
      ? uniq(o.pillars)
      : (parent?.ref?.pillars?.length ? uniq(parent.ref.pillars) : ['monitoring']);
    const clouds = o.clouds?.length
      ? uniq(o.clouds)
      : (parent ? claimClouds(parent.ref, parent.claim) : ['commercial']);
    const planes = o.planes?.length
      ? uniq(o.planes)
      : planesFromPillarFallback(pillars, `${o.id} ${o.observed || ''}`);
    const standings = [observationStanding(o)];
    const tracks = o.tracks?.length
      ? uniq(o.tracks)
      : tracksFromTextAndClaims(`${o.id} ${o.claim || ''} ${o.observed || ''}`, [o.claim, `obs:${o.id}`].filter(Boolean), claimTrackHints);

    items.push({
      type: 'observation',
      id: o.id,
      title: `obs:${o.id}`,
      subtitle: o.observed || `${o.verdict} on ${o.claim || 'claim'}`,
      href: `field-reality.html#obs-${o.id}`,
      issueTarget: o.claim || `obs:${o.id}`,
      issueMeta: { edition: shortCommit },
      pillars,
      planes,
      clouds,
      standings,
      tracks,
      badges: [o.verdict, `${o.evidenceKind || 'design'} / ${o.replication || 'none'}`],
      searchText: `obs:${o.id} ${o.id} ${o.claim || ''} ${o.verdict} ${o.evidenceKind || ''} ${o.replication || ''} ${o.observed || ''} ${pillars.join(' ')} ${planes.join(' ')} ${clouds.join(' ')} ${standings.join(' ')} ${tracks.join(' ')}`.toLowerCase(),
    });
  }

  /* 4. Gaps (55) */
  for (const g of gaps) {
    const gapToken = `gap:${g.id}`;
    const refDims = dimsByToken.get(gapToken) || [];
    const pillarSet = new Set(g.pillars || []);
    const planeSet = new Set(g.planes || []);
    const cloudSet = new Set(g.clouds || []);

    for (const d of refDims) {
      const df = dimensionsFacets[d.id];
      if (df) {
        for (const p of df.pillars) pillarSet.add(p);
        for (const pl of df.planes) planeSet.add(pl);
        for (const cl of df.clouds) cloudSet.add(cl);
      }
    }
    for (const mId of g.citedBy || []) {
      if (METHOD_PILLAR[mId]) pillarSet.add(METHOD_PILLAR[mId]);
      if (METHOD_PLANE[mId]) planeSet.add(METHOD_PLANE[mId]);
    }
    if (!pillarSet.size) pillarSet.add('governance');
    const pillars = [...pillarSet];
    const planes = planeSet.size ? [...planeSet] : planesFromPillarFallback(pillars, `${g.id} ${g.title}`);
    const clouds = cloudSet.size ? [...cloudSet] : ['commercial'];
    const tracks = g.tracks?.length
      ? uniq(g.tracks)
      : (g.id === 'design-tracks' ? [...ALL_TRACKS] : tracksFromTextAndClaims(`${g.id} ${g.title}`, [gapToken], claimTrackHints));
    const standings = ['gap'];

    items.push({
      type: 'gap',
      id: g.id,
      title: `gap:${g.id}`,
      subtitle: g.title,
      href: assessBlob(`gaps/${g.id}.md`),
      issueTarget: gapToken,
      issueMeta: { edition: shortCommit },
      pillars,
      planes,
      clouds,
      standings,
      tracks,
      badges: ['gap', ...planes],
      searchText: `${gapToken} ${g.id} ${g.title} ${pillars.join(' ')} ${planes.join(' ')} ${clouds.join(' ')} gap ${tracks.join(' ')}`.toLowerCase(),
    });
  }

  /* 5. Checks (74) */
  for (const ch of checks) {
    const pillarSet = new Set(ch.pillars || []);
    const cloudSet = new Set(ch.clouds || []);
    const standingSet = new Set(['mapped']);
    if (isCheckMeasurable(ch)) standingSet.add('measurable');

    for (const tok of ch.claims || []) {
      const entry = claimByKey.get(tok);
      if (entry) {
        for (const p of entry.ref.pillars || []) pillarSet.add(p);
        for (const cl of claimClouds(entry.ref, entry.claim)) cloudSet.add(cl);
      }
      for (const o of obsByClaimKey.get(tok) || []) {
        standingSet.add(observationStanding(o));
      }
    }
    for (const d of dimsByCheckId.get(ch.id) || []) {
      if (d.pillar) pillarSet.add(d.pillar);
    }
    if (!pillarSet.size && ch.pillar && WAF_TO_PILLAR[ch.pillar]) {
      pillarSet.add(WAF_TO_PILLAR[ch.pillar]);
    }
    if (!pillarSet.size) pillarSet.add('monitoring');
    if (!cloudSet.size) cloudSet.add('commercial');

    const pillars = [...pillarSet];
    const planes = VALID_PLANES.has(ch.plane) ? [ch.plane] : ['azure'];
    const clouds = [...cloudSet];
    const standings = [...standingSet];
    const tracks = ch.tracks?.length
      ? uniq(ch.tracks)
      : tracksFromTextAndClaims(`${ch.id} ${ch.title}`, ch.claims || [], claimTrackHints);

    items.push({
      type: 'check',
      id: ch.id,
      title: ch.title,
      subtitle: `${ch.id} (${planes[0]}${ch.severity ? `, ${ch.severity}` : ''})`,
      href: assessBlob('method.json'),
      issueTarget: `check:${ch.id}`,
      issueMeta: { edition: shortCommit },
      pillars,
      planes,
      clouds,
      standings,
      tracks,
      badges: [planes[0], ch.severity || 'check', standingSet.has('measurable') ? 'measurable' : 'mapped'],
      searchText: `${ch.id} ${ch.title} ${ch.plane || ''} ${ch.pillar || ''} ${ch.severity || ''} ${(ch.informs || []).join(' ')} ${(ch.facts || []).join(' ')} ${pillars.join(' ')} ${planes.join(' ')} ${clouds.join(' ')} ${standings.join(' ')} ${tracks.join(' ')}`.toLowerCase(),
    });
  }

  /* 6. Endpoints (42) */
  for (const ep of endpoints) {
    const dimId = ep.dimension || (ep.list === 'client' ? 'network.client' : 'network.required-endpoints');
    const dim = dimensions.find((d) => d.id === dimId);
    const dimFacet = dimensionsFacets[dimId];
    const pillars = ep.pillars?.length ? uniq(ep.pillars) : uniq([...(dim ? [dim.pillar] : []), 'endpoints']);
    const planes = ep.planes?.length ? uniq(ep.planes) : (dimFacet?.planes?.length ? dimFacet.planes : ['azure']);
    const clouds = ep.clouds?.length ? uniq(ep.clouds) : ['commercial'];

    const standingSet = new Set(['mapped']);
    if (ep.standings?.length) {
      for (const s of ep.standings) standingSet.add(s);
    } else {
      if (ep.standing && ep.standing !== 'mapped') standingSet.add(ep.standing);
      const claimKey = ep.source?.claim;
      for (const o of (claimKey ? obsByClaimKey.get(claimKey) || [] : [])) standingSet.add(observationStanding(o));
      if (dimFacet?.standings?.includes('measurable')) standingSet.add('measurable');
    }
    const standings = [...standingSet];

    const tracks = ep.tracks?.length
      ? uniq(ep.tracks)
      : tracksFromTextAndClaims(
          `${ep.id} ${ep.host || ''} ${ep.purpose || ''} ${ep.note || ''} ${ep.serviceTag || ''}`,
          [ep.source?.claim, ...(dim?.baseline?.claims || [])].filter(Boolean),
          claimTrackHints,
        );

    const label = ep.host || `${ep.kind}: ${String(ep.protocol || '').toUpperCase()}/${ep.port} (${ep.purpose})`;
    items.push({
      type: 'endpoint',
      id: ep.id,
      title: label,
      subtitle: `${ep.id} (${ep.list} · ${String(ep.protocol || '').toUpperCase()}/${ep.port} · ${ep.verdict})`,
      href: `#ep-${ep.id}`,
      issueTarget: `endpoint:${ep.id}`,
      issueMeta: { edition: shortCommit, dimId, url: ep.source?.url },
      pillars,
      planes,
      clouds,
      standings,
      tracks,
      badges: [ep.list, ep.verdict, ep.serviceTag || `${String(ep.protocol || '').toUpperCase()}/${ep.port}`],
      searchText: `${ep.id} ${ep.list} ${label} ${ep.host || ''} ${ep.kind || ''} ${ep.protocol || ''} ${ep.port || ''} ${ep.purpose || ''} ${ep.verdict || ''} ${ep.serviceTag || ''} ${ep.note || ''} ${dimId} ${pillars.join(' ')} ${planes.join(' ')} ${clouds.join(' ')} ${standings.join(' ')} ${tracks.join(' ')}`.toLowerCase(),
    });
  }

  const byType = { claim: [], dimension: [], observation: [], gap: [], endpoint: [], check: [] };
  const pillarSet = new Set();
  const planeSet = new Set();
  const cloudSet = new Set();
  const standingSet = new Set();
  const trackSet = new Set();

  for (const item of items) {
    if (byType[item.type]) byType[item.type].push(item);
    for (const v of item.pillars) pillarSet.add(v);
    for (const v of item.planes) planeSet.add(v);
    for (const v of item.clouds) cloudSet.add(v);
    for (const v of item.standings) standingSet.add(v);
    for (const v of item.tracks) trackSet.add(v);
  }

  const orderedStandings = CANONICAL_STANDINGS.filter((s) => standingSet.has(s));
  for (const s of [...standingSet].sort()) if (!orderedStandings.includes(s)) orderedStandings.push(s);

  const orderedTracks = ALL_TRACKS.filter((t) => trackSet.has(t));
  for (const t of [...trackSet].sort()) if (!orderedTracks.includes(t)) orderedTracks.push(t);

  return {
    items,
    facets: {
      types: ['dimension', 'claim', 'observation', 'gap', 'endpoint', 'check'],
      pillars: [...pillarSet].sort(),
      planes: [...planeSet].sort(),
      clouds: [...cloudSet].sort(),
      standings: orderedStandings,
      tracks: orderedTracks,
    },
    counts: {
      total: items.length,
      claim: byType.claim.length,
      dimension: byType.dimension.length,
      observation: byType.observation.length,
      gap: byType.gap.length,
      endpoint: byType.endpoint.length,
      check: byType.check.length,
    },
    byType,
    dimensionsFacets,
  };
}

/**
 * Filter pre-indexed atlas items in <50 ms across all 1,663 records.
 */
export function filterAtlas(index, filters = {}) {
  const {
    query = '',
    type = 'all',
    pillar = 'all',
    plane = 'all',
    cloud = 'all',
    standing = 'all',
    track = 'all',
  } = filters || {};

  const items = index?.items || [];
  const tokens = String(query).trim().toLowerCase().split(/\s+/).filter(Boolean);
  const checkType = type && type !== 'all';
  const checkPillar = pillar && pillar !== 'all';
  const checkPlane = plane && plane !== 'all';
  const checkCloud = cloud && cloud !== 'all';
  const checkStanding = standing && standing !== 'all';
  const checkTrack = track && track !== 'all';

  const matches = [];
  const countsByType = { claim: 0, dimension: 0, observation: 0, gap: 0, endpoint: 0, check: 0 };
  const matchedDimIds = new Set();
  const matchedEndpointIds = new Set();

  for (let i = 0; i < items.length; i += 1) {
    const item = items[i];
    if (checkType && item.type !== type) continue;
    if (checkPillar && !item.pillars.includes(pillar)) continue;
    if (checkPlane && !item.planes.includes(plane)) continue;
    if (checkCloud && !item.clouds.includes(cloud)) continue;
    if (checkStanding && !item.standings.includes(standing)) continue;
    if (checkTrack && !item.tracks.includes(track)) continue;

    if (tokens.length) {
      let ok = true;
      for (let t = 0; t < tokens.length; t += 1) {
        if (!item.searchText.includes(tokens[t])) { ok = false; break; }
      }
      if (!ok) continue;
    }

    matches.push(item);
    countsByType[item.type] = (countsByType[item.type] || 0) + 1;
    if (item.type === 'dimension') matchedDimIds.add(item.id);
    else if (item.type === 'endpoint') matchedEndpointIds.add(item.id);
  }

  return {
    matches,
    total: matches.length,
    countsByType,
    matchedDimIds,
    matchedEndpointIds,
  };
}

/**
 * Build a deterministic, <2,000-char GitHub issue URL on avd-ops/avd-toolkit carrying the pinned edition
 * and exact target ID (never pointing at an unpinned main branch).
 */
export function buildIssueUrl(kind, targetId, meta = {}) {
  const normKind = kind === 'observation' ? 'evidence' : kind;
  const rawEdition = String(meta.commit || meta.edition || '').replace(/^avd-(?:assess|toolkit)@/, '');
  const short = rawEdition ? rawEdition.slice(0, 7) : 'pinned';
  const editionLine = `Edition: avd-toolkit@${short}`;
  const target = String(targetId || '').trim();
  const dimLine = meta.dimId && !target.includes(meta.dimId) ? `Dimension: dimension:${meta.dimId}` : '';
  const urlLine = meta.url ? `Upstream URL: ${meta.url}` : '';
  const decLine = meta.decision ? `Decision: ${meta.decision}` : '';
  const reminder = 'Reminder: Do not paste tenant IDs, subscription IDs, secrets, or internal domain names.';

  let labels = 'drift';
  let title = `Drift: ${target}`;
  let lines = [];

  if (normKind === 'evidence') {
    labels = 'evidence';
    title = `Observation: ${target}`;
    lines = [
      `Claim/Target: ${target}`,
      'Verdict: agrees | extends | disagrees',
      'EvidenceKind: design | operational | measured',
      'Replication: none | single | replicated',
      editionLine,
      urlLine,
      dimLine,
      'Observed:',
      '',
      reminder,
    ];
  } else if (normKind === 'gap') {
    labels = 'gap';
    title = `Gap: ${target}`;
    lines = [
      `Target: ${target}`,
      'What is missing:',
      editionLine,
      urlLine,
      dimLine,
      '',
      reminder,
    ];
  } else {
    labels = 'drift';
    title = `Drift: ${target}`;
    lines = [
      `Target: ${target}`,
      editionLine,
      urlLine,
      decLine,
      dimLine,
      'What drifted:',
      '',
      reminder,
    ];
  }

  const cleanLines = lines.filter((l, idx) => l !== '' || (idx > 0 && lines[idx - 1] !== ''));
  const makeUrl = (bodyText) => {
    const params = new URLSearchParams({ labels, title, body: bodyText });
    return `${ISSUE_BASE}?${params.toString()}`;
  };

  let out = makeUrl(cleanLines.join('\n'));
  if (out.length >= MAX_ISSUE_URL_LEN) {
    const compact = [cleanLines[0], editionLine, ...(dimLine ? [dimLine] : []), reminder];
    out = makeUrl(compact.join('\n'));
    if (out.length >= MAX_ISSUE_URL_LEN) {
      out = makeUrl(`${cleanLines[0]}\n${editionLine}`);
    }
  }
  return out;
}
