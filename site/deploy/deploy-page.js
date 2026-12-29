/* Page controller for site/deploy/index.html (ADR 0064).
 * Pure client-side logic with zero network calls, zero innerHTML sinks, and in-memory state only for
 * pasted outputs, imports, and resource IDs. localStorage holds ONLY non-sensitive UI preferences.
 * Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT.
 */
(function () {
  'use strict';

  const D = window.AvdOpsDeployCore;
  const DATA = window.AvdOpsDeployData || { snapshot: { ref: '', templates: {} }, retailPrices: { items: [] } };
  const MLZ_DATA = window.AvdOpsMissionLzData || { contract: { pinnedSha40: '', defaultOverrides: {} }, retailPrices: { items: [] } };
  const PIN = window.AvdOpsCatalogPin;
  const SLICES = window.AvdOpsCatalogSlices;
  const ENGINE = window.AvdOpsEngine;
  const THEME = window.AvdOpsDeployTheme;

  if (!D || !ENGINE) return;

  let verifiedRetailPrices = null;
  let catalogVerifyError = '';
  let catalogVerifyPromise = null;
  let verifiedRegionSlices = Object.create(null);
  let verifiedRegionSlicePromises = Object.create(null);
  let workloadPlanImportSeq = 0;

  function ensureVerifiedRetailPrices() {
    if (catalogVerifyPromise) return catalogVerifyPromise;
    catalogVerifyPromise = (async () => {
      try {
        if (!PIN || !SLICES || typeof SLICES.retailPrices !== 'string') {
          throw new D.CatalogIntegrityError('Missing catalog-pin.js or raw retail-prices slice.');
        }
        verifiedRetailPrices = await D.verifyRetailPricesSlice(SLICES, PIN, {});
        catalogVerifyError = '';
      } catch (err) {
        verifiedRetailPrices = null;
        catalogVerifyError = err && err.message ? err.message : String(err);
      }
      return verifiedRetailPrices;
    })();
    return catalogVerifyPromise;
  }

  async function ensureVerifiedRegionSlice(cloudKey, region) {
    if (cloudKey !== 'commercial' && cloudKey !== 'usgov') {
      throw new D.CatalogIntegrityError(`Invalid resolved pricing cloudKey "${String(cloudKey)}".`);
    }
    const regionKey = `${cloudKey}:${String(region || '')}`;
    if (verifiedRegionSlices[regionKey]) return verifiedRegionSlices[regionKey];
    if (!PIN || !PIN.SLICE_SHAS || !PIN.SLICE_SHAS[regionKey] || !SLICES || !SLICES.regions || typeof SLICES.regions[regionKey] !== 'string') {
      return null;
    }
    if (!verifiedRegionSlicePromises[regionKey]) {
      verifiedRegionSlicePromises[regionKey] = (async () => {
        try {
          const slice = await D.verifyCatalogRegionSlice(regionKey, SLICES, PIN, {});
          verifiedRegionSlices[regionKey] = slice;
          return slice;
        } catch (err) {
          delete verifiedRegionSlicePromises[regionKey];
          throw err;
        }
      })();
    }
    return verifiedRegionSlicePromises[regionKey];
  }

  function ensureVerifiedSliceForConfig(cfg) {
    const c = cfg || {};
    const cloud = c.cloud === 'usgov' ? 'usgov' : 'commercial';
    const location = c.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2');
    const regionKey = `${cloud}:${location}`;
    if (!PIN || !PIN.SLICE_SHAS || !PIN.SLICE_SHAS[regionKey]) {
      return Promise.resolve(null);
    }
    if (verifiedRegionSlices[regionKey]) return Promise.resolve(verifiedRegionSlices[regionKey]);
    return ensureVerifiedRegionSlice(cloud, location);
  }

  function getVerifiedPricesForConfig(cfg) {
    if (catalogVerifyError) {
      throw new D.CatalogIntegrityError(catalogVerifyError);
    }
    if (!verifiedRetailPrices) {
      throw new D.CatalogIntegrityError('Retail pricing catalog SHA-256 verification pending or unavailable.');
    }
    const c = cfg || {};
    const cloud = c.cloud === 'usgov' ? 'usgov' : 'commercial';
    const location = c.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2');
    const regionKey = `${cloud}:${location}`;
    const hasBundledSlice = Boolean(PIN && PIN.SLICE_SHAS && PIN.SLICE_SHAS[regionKey]);
    const slice = verifiedRegionSlices[regionKey];
    if (hasBundledSlice && !slice) {
      ensureVerifiedSliceForConfig(c).then(() => renderAll()).catch(() => {});
      throw new D.CatalogIntegrityError(`Regional pricing catalog slice "${regionKey}" SHA-256 verification pending or unavailable.`);
    }
    if (slice && slice.regionData) {
      return D.projectRegionDataToRetailSnapshot(verifiedRetailPrices, slice.regionData, cloud, location, {
        computeMeterName: state.workloadPlanComputeMeter || undefined,
      });
    }
    const locLower = String(location).toLowerCase();
    return {
      ...verifiedRetailPrices,
      items: (verifiedRetailPrices.items || []).filter((it) => (
        it
        && it.cloud === cloud
        && (String(it.region || '').toLowerCase() === locLower || it.region === 'Global')
      )),
    };
  }

  const RUNIN_PREF_KEY = 'avd-ops-deploy-runin';
  const LEGACY_PORTAL_URL = 'https://avd-ops.github.io/avd-landing-zone/portal/';

  const STEPS = [
    { id: 0, phase: 'Plan', label: 'Intake' },
    { id: 1, phase: 'Plan', label: 'Path & identity' },
    { id: 2, phase: 'Plan', label: 'Sizing & preflight' },
    { id: 3, phase: 'Deploy', label: 'Networking' },
    { id: 4, phase: 'Deploy', label: 'Shared services' },
    { id: 5, phase: 'Deploy', label: 'Host pool' },
    { id: 6, phase: 'Use', label: 'Verify & handoff' },
    { id: 7, phase: 'Close', label: 'Teardown' },
  ];

  const PHASES = ['Plan', 'Deploy', 'Use', 'Close'];

  const RUNIN_LABELS = {
    'cloudshell-pwsh': 'Cloud Shell, PowerShell',
    'cloudshell-bash': 'Cloud Shell, Bash',
    windows: 'Windows, local pwsh 7',
    macos: 'macOS, local pwsh 7',
  };

  function defaultRunIn() {
    try {
      const raw = localStorage.getItem(RUNIN_PREF_KEY);
      if (raw === 'cloudshell-bash') return { where: 'cloudshell', shell: 'bash' };
      if (raw === 'windows') return { where: 'windows', shell: 'pwsh' };
      if (raw === 'macos') return { where: 'macos', shell: 'pwsh' };
    } catch (e) { /* storage blocked */ }
    return { where: 'cloudshell', shell: 'pwsh' };
  }

  function saveRunIn(runIn) {
    try {
      const key = ENGINE.runin.platformKey(runIn);
      localStorage.setItem(RUNIN_PREF_KEY, key);
    } catch (e) { /* storage blocked */ }
  }

  function initialDeadlineIso() {
    const d = new Date(Date.now() + 24 * 3600 * 1000);
    return d.toISOString().replace(/\.\d{3}Z$/, 'Z');
  }

  function createInitialMlzConfig() {
    return {
      cloud: 'commercial',
      location: 'eastus2',
      topology: 'single-sub',
      identifier: 'mlz01',
      environmentAbbreviation: 'dev',
      tenantId: '',
      hubSubscriptionId: '',
      operationsSubscriptionId: '',
      sharedServicesSubscriptionId: '',
      identitySubscriptionId: '',
      firewallSupernetIPAddress: '10.0.128.0/18',
      hubVirtualNetworkAddressPrefix: '10.0.128.0/23',
      plannedAvdSpokePrefixesText: '10.0.140.0/23',
      isLab: true,
      labRunId: 'mlz-lab-001',
      horizonHours: 4,
      firewallSkuTier: 'Standard',
      firewallIntrusionDetectionMode: 'Off',
      additionalFwPipCount: 0,
      policy: 'NISTRev4',
      deployPolicy: false,
      enableAvdFirewallRules: true,
      enableProxy: true,
      enableEntraJoinRules: true,
      enableShortpathTurnRule: true,
      enableWindowsUpdateRules: true,
      deployBastion: false,
      deployWindowsVirtualMachine: false,
      deployLinuxVirtualMachine: false,
      deployIdentity: false,
      deployActiveDirectoryDomainServices: false,
      addsDomainName: '',
      deploySentinel: false,
      deployNetworkWatcherTrafficAnalytics: false,
      deployHubNatGateway: false,
      natGatewayPublicIpPrefixLength: 30,
      natGatewayZone: '',
      deployVpnGateway: false,
      vpnGatewaySku: 'VpnGw2',
      vpnLocalGatewayIpAddress: '',
      vpnLocalAddressPrefixesText: '',
      informedConsentChecked: false,
      whatIf: true,
      confirmLabHandoff: false,
    };
  }

  // Strictly in-memory state for all IDs, outputs, imports, and ceilings.
  function createInitialState() {
    return {
      activeMode: 'avd',
      mlzStep: 1,
      mlzConfig: createInitialMlzConfig(),
      mlzDiscovered: {},
      step: 0,
      maxReached: 2,
      runIn: defaultRunIn(),
      headlessDeviceCode: false,
      intake: null,
      workloadPlan: null,
      workloadPlanMeta: null,
      workloadPlanComputeMeter: null,
      selectedWorkloadSeedIndex: null,
      cafOrgBinding: null,
      cafStampBinding: null,
      config: {
        hostPlacement: 'azure',
        connectivity: 'connected',
        profileStorageType: '',
        path: 'standard',
        cloud: 'commercial',
        identitySolution: 'EntraKerberos-CloudOnly',
        vnetMode: 'new',
        existingVnetResourceId: '',
        virtualMachineSubnetResourceId: '',
        imageSource: 'marketplace',
        keyManagementDisks: 'PlatformManaged',
        isLab: true,
        reuseExistingKeyVault: false,
        subscriptionId: '',
        tenantId: '',
        approvedSubscriptionsText: '',
        location: 'eastus2',
        labRunId: 'lab-001',
        identifier: 'avdlab',
        virtualMachineNamePrefix: 'avdl',
        virtualMachineSize: 'Standard_D4ads_v5',
        sessionHostCount: 1,
        storageBackend: 'azureFiles',
        teardownDeadlineUtc: initialDeadlineIso(),
        autoShutdownUtc: '22:00',
        enableMonitoring: true,
        deployFSLogixStorage: true,
        hsmRetentionDays: 90,
        defaultRouting: 'nat',
        nvaIpAddress: '',
        hubVnetResourceId: '',
        customDnsServersText: '',
        includeAvdBypassRoutes: false,
        virtualNetworkGatewayOnHub: undefined,
        existingLogAnalyticsWorkspaceResourceId: '',
        existingPrivateDnsZoneResourceIds: null,
        skipSharedServices: false,
        enableHelperVm: false,
        domainJoinOperations: false,
        appGroupSecurityGroupsText: '',
        useKeyVaultLookup: false,
        keyVaultName: '',
        kvAdminUserSecret: '',
        kvAdminPassSecret: '',
        localParamNetworking: './networking.parameters.json',
        localParamHostpool: './hostpool.parameters.json',
        exportMode: 'public-redacted',
        externalAttachEligible: false,
        discardLastCopy: false,
        teardownExecute: false,
        whatIf3: true,
        whatIf4: true,
        whatIf5: true,
        informedConsentChecked: false,
        cafWorkload: '',
        cafEnv: '',
        cafDelimiter: '__unset__',
        cafRequiredTagKeysText: '',
        cafTagsText: '',
        cafRgOverridesText: '',
        monitoringSubscriptionId: '',
        privateDnsZonesSubscriptionId: '',
        readOnlyPlatformSubscriptionsText: '',
        auditRetentionDays: '',
        estimatedMonthlyIngestionGb: '',
      },
      unknownCeilings: {},
      stageStates: {
        predeploy: null,
        networking: null,
        sharedServices: null,
        deploy: null,
        cleanup: null,
      },
      outputs: D.normalizeOutputs({}),
    };
  }

  let state = createInitialState();

  function $(id) {
    return document.getElementById(id);
  }

  function clearEl(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function makeEl(tag, attrs, text) {
    const el = document.createElement(tag);
    if (attrs) {
      for (const k of Object.keys(attrs)) {
        if (attrs[k] === false || attrs[k] === null || attrs[k] === undefined) continue;
        if (attrs[k] === true) el.setAttribute(k, '');
        else el.setAttribute(k, String(attrs[k]));
      }
    }
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function getApprovedSubscriptions() {
    const raw = (state.config.approvedSubscriptionsText || '')
      .split(/[\s,;]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (raw.length > 0) return raw;
    if (state.config.subscriptionId && D.PATTERNS.guid.test(state.config.subscriptionId.trim())) {
      return [state.config.subscriptionId.trim()];
    }
    return [];
  }

  function parseKeyValueMap(rawText, label) {
    const t = String(rawText || '').trim();
    if (!t) return null;
    if (t.startsWith('{')) {
      const parsed = D.parseJsonSafe(t);
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error(`${label} JSON must be an object.`);
      }
      return parsed;
    }
    const out = {};
    for (const rawLine of t.split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line) continue;
      const eq = line.indexOf('=');
      if (eq <= 0) {
        throw new Error(`Invalid ${label} line "${line}"; expected key=value per line or JSON object.`);
      }
      out[line.slice(0, eq).trim()] = line.slice(eq + 1).trim();
    }
    return Object.keys(out).length > 0 ? out : null;
  }

  function parseReqTagList(rawText) {
    return String(rawText || '')
      .split(/[,\r\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function buildCoreConfig() {
    const c = state.config;
    const approved = getApprovedSubscriptions();
    const storageBackend = c.storageBackend === 'azurefiles' ? 'azureFiles' : c.storageBackend;
    const base = {
      hostPlacement: c.hostPlacement || 'azure',
      connectivity: c.connectivity || 'connected',
      ...(c.profileStorageType ? { profileStorageType: c.profileStorageType } : {}),
      path: c.path,
      cloud: c.cloud,
      identitySolution: c.identitySolution,
      location: c.location.trim() || (c.cloud === 'usgov' ? 'usgovvirginia' : 'eastus2'),
      subscriptionId: c.subscriptionId.trim(),
      tenantId: c.tenantId.trim(),
      approvedSubscriptions: approved,
      labRunId: c.labRunId.trim() || 'lab-001',
      identifier: c.identifier.trim() || 'avdlab',
      virtualMachineNamePrefix: c.virtualMachineNamePrefix.trim() || 'avdl',
      virtualMachineSize: c.virtualMachineSize,
      sessionHostCount: Math.max(1, parseInt(c.sessionHostCount, 10) || 1),
      storageBackend,
      teardownDeadlineUtc: c.teardownDeadlineUtc.trim() || initialDeadlineIso(),
      autoShutdownUtc: c.autoShutdownUtc,
      enableMonitoring: Boolean(c.enableMonitoring),
      deployFSLogixStorage: Boolean(c.deployFSLogixStorage),
      keyManagementDisks: c.keyManagementDisks,
      hsmRetentionDays: Math.max(7, Math.min(90, parseInt(c.hsmRetentionDays, 10) || 90)),
      isLab: Boolean(c.isLab),
      reuseExistingKeyVault: Boolean(c.reuseExistingKeyVault),
      keyVaultEnablePurgeProtection: c.isLab && !c.reuseExistingKeyVault ? false : true,
      vnetMode: c.vnetMode,
      existingVnetResourceId: c.vnetMode === 'existing' ? c.existingVnetResourceId.trim() : '',
      skipSharedServices: Boolean(c.skipSharedServices),
      defaultRouting: c.defaultRouting,
      ...(c.defaultRouting === 'nva' && c.nvaIpAddress.trim() ? { nvaIpAddress: c.nvaIpAddress.trim() } : {}),
      ...(c.hubVnetResourceId && c.hubVnetResourceId.trim() ? { hubVnetResourceId: c.hubVnetResourceId.trim() } : {}),
      ...(c.customDnsServersText && c.customDnsServersText.trim()
        ? { customDnsServers: c.customDnsServersText.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean) }
        : {}),
      ...(c.defaultRouting === 'nva' && c.includeAvdBypassRoutes ? { includeAvdBypassRoutes: true } : {}),
      ...(typeof c.virtualNetworkGatewayOnHub === 'boolean' ? { virtualNetworkGatewayOnHub: c.virtualNetworkGatewayOnHub } : {}),
      ...(c.existingLogAnalyticsWorkspaceResourceId && c.existingLogAnalyticsWorkspaceResourceId.trim()
        ? { existingLogAnalyticsWorkspaceResourceId: c.existingLogAnalyticsWorkspaceResourceId.trim() }
        : {}),
      ...(c.existingPrivateDnsZoneResourceIds && typeof c.existingPrivateDnsZoneResourceIds === 'object'
        ? { existingPrivateDnsZoneResourceIds: c.existingPrivateDnsZoneResourceIds }
        : {}),
      enableHelperVm: Boolean(c.enableHelperVm),
      domainJoinOperations: Boolean(c.domainJoinOperations),
      virtualMachineSubnetResourceId: (c.vnetMode === 'existing' ? c.virtualMachineSubnetResourceId.trim() : '') || (state.outputs.subnetResourceIds && state.outputs.subnetResourceIds[0]) || '',
      appGroupSecurityGroups: (c.appGroupSecurityGroupsText || '').split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean),
      federalAvdRef: (DATA.snapshot && DATA.snapshot.ref) || D.PINNED_SHA,
      externalAttachEligible: c.isLab && c.externalAttachEligible,
      unknownCeilings: state.unknownCeilings,
      ...(Array.isArray(c.sessionHostVmApplications) && c.sessionHostVmApplications.length > 0 ? { sessionHostVmApplications: c.sessionHostVmApplications } : {}),
      ...(typeof c.deploymentVirtualMachineSize === 'string' && c.deploymentVirtualMachineSize.trim() ? { deploymentVirtualMachineSize: c.deploymentVirtualMachineSize.trim() } : {}),
      useKeyVaultLookup: Boolean(c.useKeyVaultLookup),
      keyVaultName: c.keyVaultName.trim(),
      kvAdminUserSecret: c.kvAdminUserSecret.trim(),
      kvAdminPassSecret: c.kvAdminPassSecret.trim(),
    };

    const merged = (state.cafOrgBinding || state.cafStampBinding)
      ? D.mergeCafBindings(state.cafOrgBinding, state.cafStampBinding, base)
      : base;

    const hasWorkload = Boolean(c.cafWorkload && c.cafWorkload.trim());
    const hasEnv = Boolean(c.cafEnv && c.cafEnv.trim());
    const hasDelim = c.cafDelimiter !== undefined && c.cafDelimiter !== '__unset__';
    if (hasWorkload || hasEnv || hasDelim) {
      const nc = { ...(merged.namingConvention || {}) };
      if (hasWorkload) nc.workload = c.cafWorkload.trim();
      if (hasEnv) nc.environment = c.cafEnv.trim();
      if (hasDelim) nc.delimiter = c.cafDelimiter;
      if (!nc.components) nc.components = ['resourceType', 'workload', 'purpose', 'location'];
      merged.namingConvention = nc;
    }

    const reqTags = parseReqTagList(c.cafRequiredTagKeysText);
    if (reqTags.length > 0) merged.requiredTagKeys = reqTags;

    const parsedTags = parseKeyValueMap(c.cafTagsText, 'tags');
    if (parsedTags) merged.tags = parsedTags;

    const parsedRg = parseKeyValueMap(c.cafRgOverridesText, 'resourceGroupOverrides');
    if (parsedRg) merged.resourceGroupOverrides = parsedRg;

    if (merged.isLab && merged.resourceGroupOverrides && merged.resourceGroupOverrides.consolidatedResourceGroupName) {
      throw new Error('caf-rg-lab-ban: resourceGroupOverrides.consolidatedResourceGroupName is forbidden when isLab is true.');
    }

    if (c.monitoringSubscriptionId && c.monitoringSubscriptionId.trim()) {
      merged.monitoringSubscriptionId = c.monitoringSubscriptionId.trim();
    }
    if (c.privateDnsZonesSubscriptionId && c.privateDnsZonesSubscriptionId.trim()) {
      merged.privateDnsZonesSubscriptionId = c.privateDnsZonesSubscriptionId.trim();
    }
    const roSubs = (c.readOnlyPlatformSubscriptionsText || '')
      .split(/[\s,;]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (roSubs.length > 0) merged.readOnlyPlatformSubscriptions = roSubs;

    if (c.auditRetentionDays !== '' && c.auditRetentionDays !== null && c.auditRetentionDays !== undefined) {
      merged.auditRetentionDays = Number(c.auditRetentionDays);
    }
    if (c.estimatedMonthlyIngestionGb !== '' && c.estimatedMonthlyIngestionGb !== null && c.estimatedMonthlyIngestionGb !== undefined) {
      merged.estimatedMonthlyIngestionGb = Number(c.estimatedMonthlyIngestionGb);
    }
    return merged;
  }

  function hasValidSubAndTenant() {
    return D.PATTERNS.guid.test(state.config.subscriptionId.trim()) && D.PATTERNS.guid.test(state.config.tenantId.trim());
  }

  function isStepSkipped(stepId) {
    if (stepId === 3) return state.config.path === 'poc' || state.config.vnetMode === 'existing';
    if (stepId === 4) return state.config.path === 'poc' || state.config.skipSharedServices;
    return false;
  }

  function getEstimate() {
    const cfg = buildCoreConfig();
    return D.estimateCost(cfg, getVerifiedPricesForConfig(cfg), {
      unknownCeilings: state.unknownCeilings,
      informedConsentChecked: state.config.informedConsentChecked,
      retryBufferUsd: 5,
    });
  }

  function isPreflightReady() {
    const st = state.stageStates.predeploy;
    if (!st || st.status !== 'ready') return false;
    return true;
  }

  function isByoPlacement() {
    return ['azure-local', 'avd-hybrid', 'mixed'].includes(state.config.hostPlacement);
  }

  function canUnlockDeploy() {
    if (isByoPlacement()) return false;
    try {
      return getEstimate().canProceed && isPreflightReady();
    } catch (err) {
      return false;
    }
  }

  // Show public-host warning on all non-loopback and non-file: origins.
  function updatePublicHostBanner() {
    const banner = $('public-host-banner');
    if (!banner) return;
    const proto = window.location.protocol;
    const host = window.location.hostname;
    const isLocal = proto === 'file:' || host === 'localhost' || host === '127.0.0.1' || host === '[::1]';
    banner.classList.toggle('hidden', isLocal);
  }

  function renderByoHandoff() {
    const panel = $('byo-handoff-panel');
    if (!panel) return;
    const byo = isByoPlacement();
    panel.classList.toggle('hidden', !byo);
    if (!byo) return;

    const l3Err = $('byo-l3-error');
    const preview = $('byo-handoff-preview');
    const dlBtn = $('dl-byo-handoff');
    const pill = $('byo-placement-pill');
    const reasonEl = $('byo-reason-text');
    const billingUl = $('byo-billing-list');
    const teardownUl = $('byo-teardown-list');
    const arcUl = $('byo-arc-checklist');
    const linksUl = $('byo-learn-links');

    try {
      const handoff = D.buildByoDeployerHandoff({
        hostPlacement: state.config.hostPlacement,
        cloud: state.config.cloud,
        connectivity: state.config.connectivity,
        profileStorageType: state.config.profileStorageType || (state.config.storageBackend === 'azurefiles' ? 'azure-files' : (state.config.storageBackend === 'azureFiles' ? 'azure-files' : state.config.storageBackend)),
      }, state.intake);
      if (l3Err) {
        l3Err.textContent = '';
        l3Err.classList.add('hidden');
      }
      if (dlBtn) dlBtn.disabled = false;
      if (pill) pill.textContent = `${handoff.hostPlacement} (${handoff.deployerContract})`;
      if (reasonEl) reasonEl.textContent = handoff.reason;
      if (preview) preview.textContent = JSON.stringify(handoff, null, 2);

      if (billingUl) {
        clearEl(billingUl);
        for (const b of handoff.billingDisclosures) {
          billingUl.appendChild(makeEl('li', null, `[${b.area} | pricingStatus=${b.pricingStatus}] ${b.note}`));
        }
      }
      if (teardownUl) {
        clearEl(teardownUl);
        for (const t of handoff.teardownDisclosures) {
          teardownUl.appendChild(makeEl('li', null, `${t.item}: ${t.detail}`));
        }
      }
      if (arcUl) {
        clearEl(arcUl);
        for (const s of handoff.arcOnboardingChecklist) {
          arcUl.appendChild(makeEl('li', null, `[${s.plane}] ${s.step}`));
        }
      }
      if (linksUl) {
        clearEl(linksUl);
        const allowed = new Set(Array.isArray(D.LEARN_LINKS) ? D.LEARN_LINKS : []);
        for (const url of handoff.learnLinks) {
          if (!allowed.has(url) || !String(url).startsWith('https://learn.microsoft.com/')) continue;
          const li = makeEl('li');
          const a = document.createElement('a');
          a.setAttribute('href', url);
          a.setAttribute('target', '_blank');
          a.setAttribute('rel', 'noopener noreferrer');
          a.textContent = url;
          li.appendChild(a);
          linksUl.appendChild(li);
        }
      }
    } catch (err) {
      if (l3Err) {
        clearEl(l3Err);
        l3Err.appendChild(makeEl('p', null, err.message));
        l3Err.classList.remove('hidden');
      }
      if (dlBtn) dlBtn.disabled = true;
      if (preview) preview.textContent = `Blocked: ${err.message}`;
    }
  }

  function syncMatrixControls() {
    if ($('cfg-host-placement')) $('cfg-host-placement').value = state.config.hostPlacement || 'azure';
    if ($('dl-cli-config')) $('dl-cli-config').disabled = isByoPlacement();
    renderByoHandoff();
    const path = state.config.path;
    const mat = D.PATH_MATRIX[path];
    const cloudSel = $('cfg-cloud');
    const idSel = $('cfg-identity');
    const vnetSel = $('cfg-vnet-mode');
    const diskSel = $('cfg-disk-keys');

    // Enforce cloud availability
    for (const opt of cloudSel.options) {
      opt.disabled = !mat.clouds.includes(opt.value);
    }
    if (!mat.clouds.includes(state.config.cloud)) {
      state.config.cloud = mat.clouds[0];
    }
    cloudSel.value = state.config.cloud;

    // Enforce identity availability
    for (const opt of idSel.options) {
      opt.disabled = !mat.identitySolutions.includes(opt.value);
    }
    if (!mat.identitySolutions.includes(state.config.identitySolution)) {
      state.config.identitySolution = mat.identitySolutions[0];
    }
    idSel.value = state.config.identitySolution;

    // PoC skips networking & shared services
    const isPoc = path === 'poc';
    vnetSel.disabled = isPoc;
    if (isPoc) vnetSel.value = 'new';
    $('poc-note').classList.toggle('hidden', !isPoc);

    // Existing VNet inputs
    const isExistingVnet = !isPoc && state.config.vnetMode === 'existing';
    $('existing-vnet-wrap').classList.toggle('hidden', !isExistingVnet);
    $('subnet-id-wrap').classList.toggle('hidden', !isExistingVnet);
    $('appgroups-wrap').classList.toggle('hidden', !isPoc);

    // Automated defaults & HSM warning
    if (state.config.storageBackend === 'azurefiles') {
      state.config.storageBackend = 'azureFiles';
    }
    $('cfg-storage').value = state.config.storageBackend;
    if (path === 'automated') {
      if (!['CustomerManaged', 'CustomerManagedHSM'].includes(state.config.keyManagementDisks)) {
        state.config.keyManagementDisks = 'CustomerManagedHSM';
      }
    } else if (path === 'poc' && state.config.keyManagementDisks === 'CustomerManaged') {
      state.config.keyManagementDisks = 'PlatformManaged';
    }
    const pmDiskOpt = diskSel.querySelector('option[value="PlatformManaged"]');
    if (pmDiskOpt) {
      pmDiskOpt.disabled = (path === 'automated');
    }
    const cmDiskOpt = diskSel.querySelector('option[value="CustomerManaged"]');
    if (cmDiskOpt) {
      cmDiskOpt.disabled = (path === 'poc');
    }
    const showHsm = state.config.keyManagementDisks === 'CustomerManagedHSM';
    diskSel.value = state.config.keyManagementDisks;
    $('hsm-warning').classList.toggle('hidden', !showHsm);
    $('hsm-days-wrap').classList.toggle('hidden', !showHsm);

    // Step 3/4 skipped states & NVA IP field
    const s3Skip = isStepSkipped(3);
    $('s3-skipped').classList.toggle('hidden', !s3Skip);
    $('s3-active').classList.toggle('hidden', s3Skip);
    const nvaWrap = $('nva-ip-wrap');
    if (nvaWrap) {
      nvaWrap.classList.toggle('hidden', s3Skip || state.config.defaultRouting !== 'nva');
    }
    const bypassEl = $('cfg-include-avd-bypass');
    if (bypassEl) {
      const nvaActive = state.config.defaultRouting === 'nva';
      bypassEl.disabled = !nvaActive;
      if (!nvaActive && state.config.includeAvdBypassRoutes) {
        state.config.includeAvdBypassRoutes = false;
        bypassEl.checked = false;
      }
    }
    if (s3Skip) {
      $('s3-skipped-text').textContent = isPoc
        ? 'Networking is built into hostpoolPoc.json for PoC fast-path. Press Next to continue.'
        : 'Using your existing VNet (referenced-not-owned). Step 3 is skipped and excluded from teardown.';
    }

    const s4Poc = isPoc;
    $('s4-skipped').classList.toggle('hidden', !s4Poc);
    $('s4-active').classList.toggle('hidden', s4Poc);
    $('s4-inner').classList.toggle('hidden', s4Poc || state.config.skipSharedServices);

    // Update Step 5 label & KV fields
    const tmplLabel = path === 'poc' ? 'hostpoolPoc.json' : (path === 'automated' ? 'automatedHostPool.json' : 'hostpool.json');
    $('s5-term-label').textContent = `Step 5 ${tmplLabel}`;
    $('kv-lookup-fields').classList.toggle('hidden', !state.config.useKeyVaultLookup);

    // Advisory only shown in Cloud Shell mode
    $('timeout-advisory').classList.toggle('hidden', state.runIn.where !== 'cloudshell');

    // Sync ExternalAttach toggle eligibility
    const extEl = $('cfg-ext-attach');
    extEl.disabled = !state.config.isLab;
    if (!state.config.isLab) {
      state.config.externalAttachEligible = false;
      extEl.checked = false;
    }

    // Update Run-in labels across all steps
    const rKey = ENGINE.runin.platformKey(state.runIn);
    const labelText = RUNIN_LABELS[rKey] || 'Cloud Shell, PowerShell';
    document.querySelectorAll('.runin-label').forEach((el) => { el.textContent = labelText; });
    document.querySelectorAll('.term[data-shell]').forEach((el) => {
      el.setAttribute('data-shell', state.runIn.shell === 'bash' ? 'bash' : 'pwsh');
    });
  }

  function renderProgress() {
    const list = $('steps');
    const bar = $('steps-bar');
    clearEl(list);
    clearEl(bar);

    for (const s of STEPS) {
      const li = makeEl('li', { class: s.id === state.step ? 'current' : (s.id < state.step ? 'done' : '') }, s.label);
      list.appendChild(li);
    }

    const deployUnlocked = canUnlockDeploy();
    for (const phaseName of PHASES) {
      const pSteps = STEPS.filter((s) => s.phase === phaseName);
      const isNow = pSteps.some((s) => s.id === state.step);
      const pli = makeEl('li', {
        class: isNow ? 'phase now' : 'phase',
        'data-steps': String(pSteps.length),
      });
      pli.appendChild(makeEl('span', { class: 'phase-name' }, phaseName));
      const segs = makeEl('div', { class: 'segs' });
      for (const s of pSteps) {
        const locked = s.id >= 3 && s.id <= 5 && !deployUnlocked && s.id > state.maxReached;
        const cls = s.id === state.step ? 'seg current' : (s.id < state.step ? 'seg done' : 'seg');
        const btn = makeEl('button', {
          type: 'button',
          class: cls,
          title: `Step ${s.id}: ${s.label}${isStepSkipped(s.id) ? ' (skipped)' : ''}`,
          'aria-label': `Step ${s.id}: ${s.label}`,
          disabled: locked,
        });
        if (s.id === state.step) btn.setAttribute('aria-current', 'step');
        btn.addEventListener('click', () => goToStep(s.id));
        segs.appendChild(btn);
      }
      pli.appendChild(segs);
      bar.appendChild(pli);
    }
  }

  function renderCost() {
    const cafErrEl = $('caf-config-error');
    const gate = $('spend-gate-status');
    const tbody = $('cost-rows');
    const warnBox = $('cost-warnings');
    let est;
    try {
      est = getEstimate();
      if (cafErrEl) cafErrEl.textContent = '';
    } catch (err) {
      if (cafErrEl) cafErrEl.textContent = err.message;
      clearEl(tbody);
      clearEl(warnBox);
      const box = makeEl('div', { class: 'callout danger' });
      box.appendChild(makeEl('p', null, err.message));
      warnBox.appendChild(box);
      gate.textContent = `Blocked: ${err.message}`;
      return;
    }

    const pill = $('cost-snapshot-pill');
    pill.textContent = est.staleWarning ? `Snapshot stale (${est.ageDays}d old)` : `Snapshot ${est.pricedAtUtc.slice(0, 10)} (${est.ageDays}d old)`;
    pill.className = est.staleWarning ? 'pill warn-pill' : 'pill good';

    const horizonLabel = est.horizonHours ? `${est.horizonHours}-hour` : `${est.horizonDays}-day`;
    $('cost-stale-note').textContent = est.staleWarning
      ? `Warning: pinned retail snapshot is ${est.ageDays} days old (warning threshold: 30 days). Verify live Azure rates before deploying (${est.schema}, ${horizonLabel} horizon; digest computed by CLI harness).`
      : `Priced from offline retail snapshot (${est.currency}, ${est.cloud}/${est.region}, ${est.schema}, ${horizonLabel} horizon; estimateDigest: null in browser preview). Zero runtime pricing fetches under connect-src 'none'.`;
    $('cost-priced').textContent = est.staleWarning ? 'unknown (stale)' : `$${est.pricedMonthlyUsd.toFixed(2)}`;
    $('cost-overrun').textContent = est.staleWarning ? 'unknown (stale)' : `$${est.maxCleanupOverrunUsd.toFixed(2)}`;
    $('cost-total').textContent = est.staleWarning ? 'unknown (stale)' : `$${est.totalCeilingUsd.toFixed(2)}`;
    $('cost-disclaimer').textContent = est.disclaimer;

    clearEl(tbody);
    for (const line of est.lines) {
      const tr = makeEl('tr');
      tr.appendChild(makeEl('td', { class: 'mono' }, line.key));
      tr.appendChild(makeEl('td', null, line.category));
      tr.appendChild(makeEl('td', null, `${line.qty} x ${line.unit}`));
      tr.appendChild(makeEl('td', { class: 'num' }, line.monthlyUsd === null ? 'unknown' : `$${line.monthlyUsd.toFixed(2)}`));
      const tdStatus = makeEl('td');
      if (line.status === 'unknown') {
        const currentVal = state.unknownCeilings[line.key] || '';
        const wrap = makeEl('div', { class: 'actions' });
        wrap.appendChild(makeEl('span', { class: 'pill warn-pill' }, 'unknown'));
        const inp = makeEl('input', {
          type: 'number',
          min: '1',
          step: '1',
          class: 'ceiling-input',
          placeholder: 'USD/mo',
          'aria-label': `Defensible monthly USD ceiling for ${line.key}`,
          value: currentVal,
        });
        inp.addEventListener('change', (e) => {
          const v = Number(e.target.value);
          if (v > 0) state.unknownCeilings[line.key] = v;
          else delete state.unknownCeilings[line.key];
          renderCost();
          renderProgress();
          updateNavButtons();
        });
        wrap.appendChild(inp);
        tdStatus.appendChild(wrap);
        if (line.note) tdStatus.appendChild(makeEl('small', { class: 'muted' }, line.note));
      } else {
        tdStatus.appendChild(makeEl('span', { class: 'pill good' }, 'priced'));
        if (line.note) tdStatus.appendChild(makeEl('small', { class: 'muted' }, ` ${line.note}`));
      }
      tr.appendChild(tdStatus);
      tbody.appendChild(tr);
    }

    clearEl(warnBox);
    for (const w of est.warnings) {
      const box = makeEl('div', { class: 'callout caution' });
      box.appendChild(makeEl('p', null, w));
      warnBox.appendChild(box);
    }

    if (est.staleWarning) {
      gate.textContent = `Blocked: pinned retail snapshot is ${Number.isFinite(est.ageDays) ? est.ageDays : 'unknown'} days old (> 30d). Refresh the offline pricing catalog before deploying.`;
    } else if (est.unresolvedUnknowns.length > 0) {
      gate.textContent = `Blocked: enter a defensible USD/mo ceiling for ${est.unresolvedUnknowns.join(', ')} to unlock Steps 3–5.`;
    } else if (!state.config.informedConsentChecked) {
      gate.textContent = 'Blocked: check the informed-consent box above to unlock Steps 3–5.';
    } else if (!isPreflightReady()) {
      gate.textContent = 'Spend checklist complete. Run and paste a ready Step 2 preflight output below to unlock Steps 3–5.';
    } else {
      gate.textContent = 'Ready: spend checklist and Step 2 preflight passed. You can proceed to deployment.';
    }
  }

  function renderCommands() {
    let cfg;
    try {
      cfg = buildCoreConfig();
    } catch (err) {
      const msg = `Fix configuration to generate command: ${err.message}`;
      ['cmd-preflight', 'cmd-resume-3', 'cmd-resume-4', 'cmd-resume-5', 'cmd-networking', 'cmd-shared', 'cmd-hostpool', 'cmd-teardown'].forEach((id) => {
        if ($(id)) $(id).textContent = msg;
      });
      return;
    }
    const readyIds = hasValidSubAndTenant();
    const cmdOpts = (whatIf, localParamFile) => ({
      sha40: cfg.federalAvdRef,
      whatIf,
      headlessDeviceCode: state.headlessDeviceCode,
      localParamFile,
      keyVaultLookup: state.config.useKeyVaultLookup && state.config.keyVaultName.trim()
        ? {
          vaultName: state.config.keyVaultName.trim(),
          secretNames: {
            ...(state.config.kvAdminUserSecret.trim() ? { virtualMachineAdminUserName: state.config.kvAdminUserSecret.trim() } : {}),
            ...(state.config.kvAdminPassSecret.trim() ? { virtualMachineAdminPassword: state.config.kvAdminPassSecret.trim() } : {}),
          },
        }
        : undefined,
    });

    // Step 2 preflight
    if (!readyIds) {
      $('cmd-preflight').textContent = 'Enter a valid target subscription ID and tenant ID above to generate the preflight command.';
    } else {
      try {
        $('cmd-preflight').textContent = D.buildPreflightCommand(cfg, state.runIn, cmdOpts(false));
      } catch (err) {
        $('cmd-preflight').textContent = `Fix configuration to generate command: ${err.message}`;
      }
    }

    // Resume commands (Steps 3, 4, 5)
    const resumeText = readyIds && cfg.approvedSubscriptions.length > 0
      ? safeBuild(() => D.buildResumeCommand(cfg, state.runIn, cmdOpts(false)))
      : 'Enter a valid subscription ID and tenant ID in Step 2 to generate the ARM resume check.';
    ['cmd-resume-3', 'cmd-resume-4', 'cmd-resume-5'].forEach((id) => { $(id).textContent = resumeText; });

    // Step 3 networking
    if (!readyIds) {
      $('cmd-networking').textContent = 'Enter a valid subscription ID and tenant ID in Step 2 to generate the networking command.';
    } else if (!isStepSkipped(3)) {
      $('cmd-networking').textContent = safeBuild(() => {
        const params = D.buildParametersJson('networking', cfg);
        return D.buildDeployCommand('networking', cfg, params, state.runIn, cmdOpts(state.config.whatIf3, state.config.localParamNetworking));
      });
    }

    // Step 4 shared services
    if (!readyIds) {
      $('cmd-shared').textContent = 'Enter a valid subscription ID and tenant ID in Step 2 to generate the shared services command.';
    } else if (!isStepSkipped(4)) {
      $('cmd-shared').textContent = safeBuild(() => {
        const params = D.buildParametersJson('sharedServices', cfg);
        return D.buildDeployCommand('sharedServices', cfg, params, state.runIn, cmdOpts(state.config.whatIf4));
      });
    }

    // Step 5 host pool
    if (!readyIds) {
      $('cmd-hostpool').textContent = 'Enter a valid subscription ID and tenant ID in Step 2 to generate the host pool command.';
    } else {
      $('cmd-hostpool').textContent = safeBuild(() => {
        const stage = cfg.path;
        if (stage !== 'poc' && !cfg.virtualMachineSubnetResourceId) {
          throw new Error('Provide a session host subnet resource ID in Step 2 (or paste Step 3 networking output).');
        }
        const params = D.buildParametersJson(stage, cfg);
        return D.buildDeployCommand(stage, cfg, params, state.runIn, cmdOpts(state.config.whatIf5, state.config.localParamHostpool));
      });
    }

    // Step 7 teardown
    const inv = $('teardown-inventory');
    clearEl(inv);
    const items = [
      ['Approved subscriptions', cfg.approvedSubscriptions.join(', ') || '(none)'],
      ['Created resource groups', state.outputs.createdResourceGroups.join(', ') || '(none captured yet)'],
      ['Role assignment IDs', String(state.outputs.roleAssignmentIds.length)],
      ['Policy assignment IDs', String(state.outputs.policyAssignmentIds.length)],
      ['Policy definition IDs', String(state.outputs.policyDefinitionIds.length)],
      ['Pre-existing VNet (excluded)', state.config.vnetMode === 'existing' ? (state.config.existingVnetResourceId || 'referenced-not-owned') : '(none)'],
    ];
    for (const [k, v] of items) {
      const box = makeEl('div', { class: 'kv-item' });
      box.appendChild(makeEl('span', { class: 'k' }, k));
      box.appendChild(makeEl('span', { class: 'v' }, v));
      inv.appendChild(box);
    }

    if (!state.config.discardLastCopy) {
      $('cmd-teardown').textContent = 'Confirm the sole-copy backup check (-DiscardLastCopy) above to generate the teardown command.';
    } else if (!readyIds) {
      $('cmd-teardown').textContent = 'Enter a valid subscription ID and tenant ID in Step 2 to generate the teardown command.';
    } else {
      $('cmd-teardown').textContent = safeBuild(() => D.buildTeardownCommand(cfg, state.outputs, state.runIn, {
        discardLastCopy: true,
        execute: state.config.teardownExecute,
        headlessDeviceCode: state.headlessDeviceCode,
      }));
    }
  }

  function safeBuild(fn) {
    try {
      return fn();
    } catch (err) {
      return `Cannot generate command yet: ${err.message}`;
    }
  }

  function renderHandoff() {
    try {
      const cfg = buildCoreConfig();
      const ctx = buildRedactionContext();
      const handoff = D.buildHandoffExport(cfg, state.outputs, state.config.exportMode, ctx);
      $('handoff-preview').textContent = JSON.stringify(handoff, null, 2);
      $('handoff-status').textContent = handoff.exportMode === 'local-attach'
        ? 'local-attach preserves real IDs — never paste into public issues.'
        : 'public-redacted strips GUIDs, resource names, and sovereign hosts.';
    } catch (err) {
      $('handoff-preview').textContent = `Could not build handoff preview: ${err.message}`;
    }
  }

  function buildRedactionContext() {
    const c = state.config;
    const known = [];
    const prefixes = [];
    if (c.identifier) prefixes.push(c.identifier.trim());
    if (c.virtualMachineNamePrefix) prefixes.push(c.virtualMachineNamePrefix.trim());
    if (c.keyVaultName) known.push({ kind: 'name', value: c.keyVaultName.trim() });
    for (const rg of state.outputs.createdResourceGroups || []) known.push({ kind: 'name', value: rg });
    const extraTerms = ($('report-terms') ? $('report-terms').value : '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    let namingConvention;
    let resourceGroupOverrides;
    let tags;
    try {
      const cfg = buildCoreConfig();
      namingConvention = cfg.namingConvention;
      resourceGroupOverrides = cfg.resourceGroupOverrides;
      tags = cfg.tags;
    } catch (e) {
      const nc = {};
      if (c.cafWorkload && c.cafWorkload.trim()) nc.workload = c.cafWorkload.trim();
      if (c.cafEnv && c.cafEnv.trim()) nc.environment = c.cafEnv.trim();
      if (Object.keys(nc).length > 0) namingConvention = nc;
      try { tags = parseKeyValueMap(c.cafTagsText, 'tags') || undefined; } catch (ignore) { /* ignore */ }
      try { resourceGroupOverrides = parseKeyValueMap(c.cafRgOverridesText, 'resourceGroupOverrides') || undefined; } catch (ignore) { /* ignore */ }
    }
    return { known, prefixes, extraTerms, namingConvention, resourceGroupOverrides, tags };
  }

  function renderReply(elId, res) {
    const el = $(elId);
    clearEl(el);
    el.classList.remove('hidden');
    if (!res.ok) {
      el.appendChild(makeEl('p', { class: 'bl poor' }, 'Could not parse state line'));
      el.appendChild(makeEl('p', null, res.error || 'No valid AVDOPS-STATE line was found in the pasted text.'));
      if (res.fallbackHints && res.fallbackHints.length > 0) {
        const ul = makeEl('ul', { class: 'reply-list' });
        for (const h of res.fallbackHints) ul.appendChild(makeEl('li', null, `${h.code}: ${h.remediationHint}`));
        el.appendChild(ul);
      }
      if (res.parseErrors && res.parseErrors.length > 0) {
        const det = makeEl('details', { class: 'more' });
        det.appendChild(makeEl('summary', null, 'Parse error details (masked)'));
        det.appendChild(makeEl('pre', null, res.parseErrors.join('\n')));
        el.appendChild(det);
      }
      return;
    }

    const st = res.state;
    const cls = st.status === 'ready' || st.status === 'succeeded' ? 'good' : (st.status === 'whatif' || st.status === 'started' ? 'ok' : 'poor');
    el.appendChild(makeEl('p', { class: `bl ${cls}` }, `${st.stage}: ${st.status}`));
    el.appendChild(makeEl('p', null, `Pinned commit observed: ${st.templateRef}. Captured ${st.outputs.createdResourceGroups.length} resource group(s).`));
    if (st.errors.length > 0 || st.warnings.length > 0) {
      const ul = makeEl('ul', { class: 'reply-list' });
      for (const e of st.errors) ul.appendChild(makeEl('li', null, `[Error ${e.code}] ${e.message}${e.remediationHint ? ` — ${e.remediationHint}` : ''}`));
      for (const w of st.warnings) ul.appendChild(makeEl('li', null, `[Warning ${w.code}] ${w.message}${w.remediationHint ? ` — ${w.remediationHint}` : ''}`));
      el.appendChild(ul);
    }
  }

  function mergeOutputs(nextOut) {
    const uniq = (a, b) => [...new Set([...(a || []), ...(b || [])])];
    state.outputs = D.normalizeOutputs({
      hostPoolResourceId: nextOut.hostPoolResourceId || state.outputs.hostPoolResourceId,
      workspaceResourceId: nextOut.workspaceResourceId || state.outputs.workspaceResourceId,
      hostResourceGroupId: nextOut.hostResourceGroupId || state.outputs.hostResourceGroupId,
      vnetResourceId: nextOut.vnetResourceId || state.outputs.vnetResourceId,
      subnetResourceIds: uniq(state.outputs.subnetResourceIds, nextOut.subnetResourceIds),
      logAnalyticsWorkspaceResourceId: nextOut.logAnalyticsWorkspaceResourceId || state.outputs.logAnalyticsWorkspaceResourceId,
      fslogixLocalProfileStorageAccountResourceIds: uniq(state.outputs.fslogixLocalProfileStorageAccountResourceIds, nextOut.fslogixLocalProfileStorageAccountResourceIds),
      createdResourceGroups: uniq(state.outputs.createdResourceGroups, nextOut.createdResourceGroups),
      subscriptionIds: uniq(state.outputs.subscriptionIds, nextOut.subscriptionIds),
      roleAssignmentIds: uniq(state.outputs.roleAssignmentIds, nextOut.roleAssignmentIds),
      policyAssignmentIds: uniq(state.outputs.policyAssignmentIds, nextOut.policyAssignmentIds),
      policyDefinitionIds: uniq(state.outputs.policyDefinitionIds, nextOut.policyDefinitionIds),
      labRunId: nextOut.labRunId || state.outputs.labRunId,
    });
  }

  function handlePaste(textareaId, replyId, stageKey) {
    const ta = $(textareaId);
    const raw = ta.value;
    // Immediately clear paste textarea BEFORE parsing/rendering so sensitive lines do not linger in DOM.
    ta.value = '';
    const res = D.extractState(raw, { approvedSubscriptions: getApprovedSubscriptions() });
    renderReply(replyId, res);
    if (res.ok) {
      state.stageStates[stageKey] = res.state;
      mergeOutputs(res.state.outputs);
      let estimateCanProceed = false;
      try {
        estimateCanProceed = getEstimate().canProceed;
      } catch (err) {
        estimateCanProceed = false;
      }
      if (stageKey === 'predeploy' && res.state.status === 'ready' && estimateCanProceed) {
        state.maxReached = Math.max(state.maxReached, 5);
      }
      if (res.state.status === 'succeeded') {
        state.maxReached = Math.max(state.maxReached, stageKey === 'deploy' ? 7 : state.step + 1);
      }
      renderAll();
    }
  }

  const activeBlobUrls = new Set();

  function revokeAllBlobUrls() {
    for (const u of activeBlobUrls) {
      try { URL.revokeObjectURL(u); } catch (e) { /* already revoked */ }
    }
    activeBlobUrls.clear();
  }

  function downloadJson(filename, obj) {
    const blob = new Blob([JSON.stringify(obj, null, 2) + '\n'], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    activeBlobUrls.add(url);
    const a = makeEl('a', { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => {
      activeBlobUrls.delete(url);
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function downloadText(filename, text, mime) {
    const blob = new Blob([text], { type: mime || 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    activeBlobUrls.add(url);
    const a = makeEl('a', { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => {
      activeBlobUrls.delete(url);
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function updateNavButtons() {
    $('nav-back').disabled = state.step <= 0;
    const isLast = state.step >= STEPS.length - 1;
    const blockedByStep2 = state.step === 2 && !canUnlockDeploy();
    $('nav-next').disabled = isLast || blockedByStep2;
    $('nav-next').textContent = isLast ? 'Done' : (state.step === 2 && !canUnlockDeploy() ? 'Complete gate' : 'Next');
    $('nav-where').textContent = `Step ${state.step} of ${STEPS.length - 1} · ${STEPS[state.step].label}`;
  }

  function goToStep(nextStep) {
    if (nextStep < 0 || nextStep >= STEPS.length) return;
    if (nextStep >= 3 && nextStep <= 5 && !canUnlockDeploy() && nextStep > state.maxReached) return;
    state.step = nextStep;
    state.maxReached = Math.max(state.maxReached, nextStep);
    document.querySelectorAll('.wz-stage').forEach((sec) => {
      sec.classList.toggle('hidden', Number(sec.getAttribute('data-step')) !== state.step);
    });
    renderProgress();
    updateNavButtons();
    renderCommands();
    if (state.step === 6) renderHandoff();
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  function syncFormFromState() {
    const c = state.config;
    if ($('cfg-host-placement')) $('cfg-host-placement').value = c.hostPlacement || 'azure';
    const radio = document.querySelector(`input[name="deploy-path"][value="${c.path}"]`);
    if (radio) radio.checked = true;
    $('cfg-cloud').value = c.cloud;
    $('cfg-identity').value = c.identitySolution;
    $('cfg-vnet-mode').value = c.vnetMode;
    $('cfg-existing-vnet').value = c.existingVnetResourceId;
    $('cfg-subnet-id').value = c.virtualMachineSubnetResourceId;
    $('cfg-image-source').value = c.imageSource;
    $('cfg-disk-keys').value = c.keyManagementDisks;
    $('cfg-is-lab').checked = c.isLab;
    $('cfg-reuse-kv').checked = c.reuseExistingKeyVault;
    $('cfg-sub').value = c.subscriptionId;
    $('cfg-tenant').value = c.tenantId;
    $('cfg-approved-subs').value = c.approvedSubscriptionsText;
    $('cfg-location').value = c.location;
    $('cfg-runid').value = c.labRunId;
    $('cfg-identifier').value = c.identifier;
    $('cfg-vmprefix').value = c.virtualMachineNamePrefix;
    $('cfg-vmsize').value = c.virtualMachineSize;
    $('cfg-hostcount').value = String(c.sessionHostCount);
    $('cfg-storage').value = c.storageBackend;
    $('cfg-deadline').value = c.teardownDeadlineUtc;
    $('cfg-autoshutdown').value = c.autoShutdownUtc;
    $('cfg-monitoring').checked = c.enableMonitoring;
    $('cfg-fslogix').checked = c.deployFSLogixStorage;
    $('cfg-hsm-days').value = String(c.hsmRetentionDays);
    $('cfg-routing').value = c.defaultRouting;
    if ($('cfg-nva-ip')) $('cfg-nva-ip').value = c.nvaIpAddress;
    if ($('cfg-hub-vnet-id')) $('cfg-hub-vnet-id').value = c.hubVnetResourceId || '';
    if ($('cfg-custom-dns-servers')) $('cfg-custom-dns-servers').value = c.customDnsServersText || '';
    if ($('cfg-include-avd-bypass')) $('cfg-include-avd-bypass').checked = Boolean(c.includeAvdBypassRoutes);
    $('cfg-skip-shared').checked = c.skipSharedServices;
    $('cfg-s4-helper').checked = c.enableHelperVm;
    $('cfg-s4-dj').checked = c.domainJoinOperations;
    $('cfg-appgroups').value = c.appGroupSecurityGroupsText;
    $('cfg-use-kv-lookup').checked = c.useKeyVaultLookup;
    $('cfg-kv-name').value = c.keyVaultName;
    $('cfg-kv-admin-user').value = c.kvAdminUserSecret;
    $('cfg-kv-admin-pass').value = c.kvAdminPassSecret;
    $('cfg-local-param-networking').value = c.localParamNetworking;
    $('cfg-local-param-hostpool').value = c.localParamHostpool;
    $('cfg-export-mode').value = c.exportMode;
    $('cfg-ext-attach').checked = c.externalAttachEligible;
    $('cfg-discard-last-copy').checked = c.discardLastCopy;
    $('cfg-teardown-execute').checked = c.teardownExecute;
    $('s3-whatif').checked = c.whatIf3;
    $('s4-whatif').checked = c.whatIf4;
    $('s5-whatif').checked = c.whatIf5;
    $('cfg-consent').checked = c.informedConsentChecked;
    $('cfg-headless-device').checked = state.headlessDeviceCode;
    if ($('cfg-caf-workload')) $('cfg-caf-workload').value = c.cafWorkload;
    if ($('cfg-caf-env')) $('cfg-caf-env').value = c.cafEnv;
    if ($('cfg-caf-delimiter')) $('cfg-caf-delimiter').value = c.cafDelimiter;
    if ($('cfg-caf-req-tags')) $('cfg-caf-req-tags').value = c.cafRequiredTagKeysText;
    if ($('cfg-caf-tags')) $('cfg-caf-tags').value = c.cafTagsText;
    if ($('cfg-rg-overrides')) $('cfg-rg-overrides').value = c.cafRgOverridesText;
    if ($('cfg-mon-sub')) $('cfg-mon-sub').value = c.monitoringSubscriptionId;
    if ($('cfg-dns-sub')) $('cfg-dns-sub').value = c.privateDnsZonesSubscriptionId;
    if ($('cfg-ro-subs')) $('cfg-ro-subs').value = c.readOnlyPlatformSubscriptionsText;
    if ($('cfg-audit-retention')) $('cfg-audit-retention').value = c.auditRetentionDays === '' ? '' : String(c.auditRetentionDays);
    if ($('cfg-ingestion-gb')) $('cfg-ingestion-gb').value = c.estimatedMonthlyIngestionGb === '' ? '' : String(c.estimatedMonthlyIngestionGb);

    const rKey = ENGINE.runin.platformKey(state.runIn);
    const runInRadio = document.querySelector(`input[name="runin"][value="${rKey}"]`);
    if (runInRadio) runInRadio.checked = true;

    if (THEME) {
      const tMode = THEME.getMode();
      const tRadio = document.querySelector(`input[name="theme-mode"][value="${tMode}"]`);
      if (tRadio) tRadio.checked = true;
      $('cfg-devmode').checked = THEME.isDev();
    }
  }

  function renderAll() {
    syncMatrixControls();
    renderProgress();
    renderCost();
    renderCommands();
    if (state.step === 6) renderHandoff();
    updateNavButtons();
  }

  function refreshReportPreview() {
    const desc = $('report-desc').value || '';
    const includeSummary = $('report-include-summary').checked;
    const summaryObj = {
      path: state.config.path,
      cloud: state.config.cloud,
      identitySolution: state.config.identitySolution,
      step: state.step,
      federalAvdRef: (DATA.snapshot && DATA.snapshot.ref) || D.PINNED_SHA,
      exportMode: 'public-redacted',
    };
    const raw = [
      desc.trim(),
      includeSummary ? `\n\n--- Step summary ---\n${JSON.stringify(summaryObj, null, 2)}` : '',
    ].join('');
    const ctx = buildRedactionContext();
    const res = D.redactForPublicReport(raw, ctx);
    $('report-preview').value = res.text;
    $('report-warnings').textContent = res.shortPrefixWarnings.length > 0
      ? `Warning: ${res.shortPrefixWarnings.join(' ')}`
      : 'Redaction complete. Review carefully before opening GitHub.';
  }

  // Modern Web Guidance: Copy button via Invoker Commands (+ fallback without double-firing)
  const copyTimers = new WeakMap();
  let lastCopyMsg = '';

  function legacyCopy(text) {
    const prev = document.activeElement;
    const field = makeEl('textarea', { readonly: '', class: 'visually-hidden' });
    field.value = text;
    document.body.appendChild(field);
    field.select();
    try {
      return document.execCommand('copy');
    } finally {
      field.remove();
      if (prev && prev.focus) prev.focus({ preventScroll: true });
    }
  }

  function reportCopy(button, ok) {
    const tip = button.nextElementSibling;
    if (!tip) return;
    clearTimeout(copyTimers.get(button));
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    let msg = ok ? 'Copied' : 'Copy failed';
    if (msg === lastCopyMsg) msg += '\u00A0';
    lastCopyMsg = msg;
    tip.textContent = '';
    void button.offsetWidth;
    button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
    requestAnimationFrame(() => { tip.textContent = msg; });
    copyTimers.set(button, setTimeout(() => {
      button.removeAttribute('data-copied');
      button.removeAttribute('data-failed');
      tip.textContent = '';
    }, 2000));
  }

  async function runCopy(button, target) {
    if (!target) return;
    const text = target.matches('input, textarea') ? target.value : (target.textContent || '').trim();
    if (!text) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else if (!legacyCopy(text)) {
        throw new Error('Copy unavailable');
      }
      reportCopy(button, true);
    } catch (e) {
      if (legacyCopy(text)) reportCopy(button, true);
      else reportCopy(button, false);
    }
  }

  if ('CommandEvent' in window) {
    document.addEventListener('command', (event) => {
      if (event.command === '--copy') runCopy(event.source, event.target);
    }, true);
  } else {
    document.addEventListener('click', (event) => {
      if (event.defaultPrevented) return;
      const btn = event.target.closest('button[command="--copy"]');
      if (!btn) return;
      const target = document.getElementById(btn.getAttribute('commandfor'));
      if (target) runCopy(btn, target);
    });
  }

  // Fallback for dialog closedby="any" where not natively supported (Safari)
  if (typeof HTMLDialogElement !== 'undefined' && !('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      let downOut = false;
      dialog.addEventListener('pointerdown', (e) => { downOut = outside(e, dialog); });
      dialog.addEventListener('pointerup', (e) => { if (downOut && outside(e, dialog)) dialog.close(); });
    });
  }

  // Invoker fallback for declarative show-modal / close buttons when CommandEvent is absent
  if (!('commandForElement' in HTMLButtonElement.prototype)) {
    document.addEventListener('click', (event) => {
      const btn = event.target.closest('button[command="show-modal"], button[command="close"]');
      if (!btn) return;
      const dlg = document.getElementById(btn.getAttribute('commandfor'));
      if (!dlg || typeof dlg.showModal !== 'function') return;
      if (btn.getAttribute('command') === 'show-modal' && !dlg.open) dlg.showModal();
      if (btn.getAttribute('command') === 'close' && dlg.open) dlg.close();
    });
  }

  // Accessible :user-invalid <-> aria-invalid + single polite announcer
  const announcer = $('aria-announcer');
  const flagged = new WeakSet();
  const announced = new WeakSet();
  let announceTimer = null;

  function linkError(el, shown) {
    const errId = el.dataset.error;
    if (!errId) return;
    const ids = (el.getAttribute('aria-describedby') || '').split(/\s+/).filter((id) => id && id !== errId);
    if (shown) ids.push(errId);
    if (ids.length) el.setAttribute('aria-describedby', ids.join(' '));
    else el.removeAttribute('aria-describedby');
  }

  function syncAria(el, announce) {
    if (!el || !el.matches || !el.matches('input, select, textarea')) return;
    const supportsUserInvalid = typeof CSS !== 'undefined' && CSS.supports && CSS.supports('selector(:user-invalid)');
    const invalid = supportsUserInvalid ? el.matches(':user-invalid') : (el.dataset.interacted === '1' && !el.validity.valid);
    if (invalid) {
      if (announce && !announced.has(el) && announcer) {
        const errEl = el.dataset.error ? $(el.dataset.error) : null;
        if (errEl) {
          clearTimeout(announceTimer);
          announcer.textContent = '';
          announceTimer = setTimeout(() => { announcer.textContent = errEl.textContent; }, 400);
        }
        announced.add(el);
      }
      el.setAttribute('aria-invalid', 'true');
      linkError(el, true);
      flagged.add(el);
    } else if (flagged.has(el) || el.getAttribute('aria-invalid') !== 'true') {
      el.setAttribute('aria-invalid', 'false');
      linkError(el, false);
      flagged.delete(el);
      announced.delete(el);
    }
  }

  document.querySelectorAll('input, select, textarea').forEach((el) => syncAria(el, false));
  document.addEventListener('blur', (e) => {
    if (e.target && e.target.dataset) e.target.dataset.interacted = '1';
    syncAria(e.target, true);
  }, true);
  document.addEventListener('input', (e) => {
    if (e.target && e.target.hasAttribute && e.target.hasAttribute('aria-invalid')) syncAria(e.target, false);
  });
  document.addEventListener('change', (e) => syncAria(e.target, true), true);

  function bindEvents() {
    // Header theme button
    $('header-theme-btn').addEventListener('click', () => {
      if (!THEME) return;
      const mode = THEME.toggleHeaderTheme();
      const radio = document.querySelector(`input[name="theme-mode"][value="${mode}"]`);
      if (radio) radio.checked = true;
    });

    // Open Settings shortcuts
    document.querySelectorAll('.open-settings').forEach((btn) => {
      btn.addEventListener('click', () => {
        const dlg = $('settings-dialog');
        if (dlg && !dlg.open) dlg.showModal();
      });
    });

    // One-click local pwsh switches on Step 5
    $('switch-local-pwsh').addEventListener('click', () => {
      state.runIn = { where: 'windows', shell: 'pwsh' };
      saveRunIn(state.runIn);
      syncFormFromState();
      renderAll();
    });
    $('switch-local-macos').addEventListener('click', () => {
      state.runIn = { where: 'macos', shell: 'pwsh' };
      saveRunIn(state.runIn);
      syncFormFromState();
      renderAll();
    });

    // Settings controls
    document.querySelectorAll('input[name="runin"]').forEach((r) => {
      r.addEventListener('change', (e) => {
        const v = e.target.value;
        state.runIn = v === 'cloudshell-bash'
          ? { where: 'cloudshell', shell: 'bash' }
          : (v === 'windows' ? { where: 'windows', shell: 'pwsh' } : (v === 'macos' ? { where: 'macos', shell: 'pwsh' } : { where: 'cloudshell', shell: 'pwsh' }));
        saveRunIn(state.runIn);
        renderAll();
      });
    });
    $('cfg-headless-device').addEventListener('change', (e) => {
      state.headlessDeviceCode = e.target.checked;
      renderCommands();
    });
    document.querySelectorAll('input[name="theme-mode"]').forEach((r) => {
      r.addEventListener('change', (e) => {
        if (THEME) THEME.setMode(e.target.value);
      });
    });
    $('cfg-devmode').addEventListener('change', (e) => {
      if (THEME) THEME.setDev(e.target.checked);
    });

    // Local JSON save/load/reset
    $('state-save').addEventListener('click', () => {
      downloadJson('federalavd-deploy-state.json', {
        schema: 'avdops-deploy-state/v1',
        config: state.config,
        unknownCeilings: state.unknownCeilings,
        outputs: state.outputs,
        stageStates: state.stageStates,
      });
      $('state-status').textContent = 'State saved locally.';
    });
    $('state-load-file').addEventListener('change', async (e) => {
      const file = e.target.files && e.target.files[0];
      e.target.value = '';
      if (!file) return;
      try {
        const parsed = D.parseJsonSafe(await file.text());
        if (parsed.schema !== 'avdops-deploy-state/v1') throw new Error('Unexpected state schema.');
        if (parsed.config && typeof parsed.config === 'object') {
          Object.assign(state.config, parsed.config);
          if (state.config.storageBackend === 'azurefiles') state.config.storageBackend = 'azureFiles';
        }
        if (parsed.unknownCeilings && typeof parsed.unknownCeilings === 'object') state.unknownCeilings = parsed.unknownCeilings;
        if (parsed.outputs) state.outputs = D.normalizeOutputs(parsed.outputs);
        if (parsed.stageStates && typeof parsed.stageStates === 'object') Object.assign(state.stageStates, parsed.stageStates);
        syncFormFromState();
        renderAll();
        $('state-status').textContent = 'State loaded into memory.';
      } catch (err) {
        $('state-status').textContent = `Load failed: ${err.message}`;
      }
    });
    $('state-reset').addEventListener('click', () => {
      state = createInitialState();
      syncFormFromState();
      goToStep(0);
      renderAll();
      $('state-status').textContent = 'In-memory state cleared.';
    });

    // Step 0 intake upload
    const handleIntakeFile = async (file) => {
      $('intake-error').textContent = '';
      if (!file) return;
      try {
        const text = await file.text();
        const hints = D.parseIntake(text);
        state.intake = hints;
        if (hints.hostPlacement) state.config.hostPlacement = hints.hostPlacement;
        else state.config.hostPlacement = 'azure';
        if (hints.connectivity) state.config.connectivity = hints.connectivity;
        else state.config.connectivity = 'connected';
        if (hints.profileStorageType) state.config.profileStorageType = hints.profileStorageType;
        if (hints.cloud) state.config.cloud = hints.cloud;
        if (hints.path) state.config.path = hints.path;
        if (hints.identitySolution) state.config.identitySolution = hints.identitySolution;
        if (hints.location) state.config.location = hints.location;
        if (hints.existingVnetResourceId) {
          state.config.vnetMode = 'existing';
          state.config.existingVnetResourceId = hints.existingVnetResourceId;
        }
        if (hints.virtualMachineSize) state.config.virtualMachineSize = hints.virtualMachineSize;
        if (hints.sessionHostCount) state.config.sessionHostCount = hints.sessionHostCount;
        $('intake-file-name').textContent = `${file.name} (${file.size} bytes)`;
        const kv = $('intake-kv');
        clearEl(kv);
        const entries = Object.entries(hints);
        if (entries.length === 0) {
          kv.appendChild(makeEl('p', { class: 'muted' }, 'Valid JSON read, but no recognized intake hint fields matched.'));
        } else {
          for (const [k, v] of entries) {
            const box = makeEl('div', { class: 'kv-item' });
            box.appendChild(makeEl('span', { class: 'k' }, k));
            box.appendChild(makeEl('span', { class: 'v' }, String(v)));
            kv.appendChild(box);
          }
        }
        $('intake-preview').classList.remove('hidden');
        syncFormFromState();
        renderAll();
      } catch (err) {
        $('intake-error').textContent = `Rejected intake file: ${err.message}`;
      }
    };
    $('intake-file').addEventListener('change', (e) => {
      const f = e.target.files && e.target.files[0];
      e.target.value = '';
      return handleIntakeFile(f);
    });
    $('intake-clear').addEventListener('click', () => {
      state.intake = null;
      $('intake-file-name').textContent = '';
      $('intake-preview').classList.add('hidden');
    });

    // Step 0 C37 CAF bindings (in-memory only)
    const renderCafPreview = (merged) => {
      const kv = $('caf-kv');
      if (!kv) return;
      clearEl(kv);
      const ctx = {
        namingConvention: merged.namingConvention,
        resourceGroupOverrides: merged.resourceGroupOverrides,
        tags: merged.tags,
      };
      const maskVal = (v) => D.redactForPublicReport(String(v), ctx).text;
      const rows = [
        ['Org binding', state.cafOrgBinding ? maskVal(state.cafOrgBinding.profileName || 'loaded') : '(none)'],
        ['Stamp binding', state.cafStampBinding ? maskVal(state.cafStampBinding.profileName || 'loaded') : '(none)'],
        ['Naming components', merged.namingConvention && merged.namingConvention.components ? merged.namingConvention.components.join(', ') : '(default)'],
        ['Required tag keys', String((merged.requiredTagKeys || []).length)],
        ['Tag entries', String(merged.tags ? Object.keys(merged.tags).length : 0)],
        ['RG overrides', String(merged.resourceGroupOverrides ? Object.keys(merged.resourceGroupOverrides).length : 0)],
        ['Read-only platform subs', String((merged.readOnlyPlatformSubscriptions || []).length)],
      ];
      for (const [k, v] of rows) {
        const box = makeEl('div', { class: 'kv-item' });
        box.appendChild(makeEl('span', { class: 'k' }, k));
        box.appendChild(makeEl('span', { class: 'v' }, v));
        kv.appendChild(box);
      }
      if ($('caf-preview')) $('caf-preview').classList.toggle('hidden', !state.cafOrgBinding && !state.cafStampBinding);
    };

    const handleCafFile = async (file, expectedLayer, nameElId) => {
      if ($('caf-error')) $('caf-error').textContent = '';
      if (!file) return;
      try {
        const parsed = D.parseCafBinding(await file.text());
        if (parsed.layer !== expectedLayer) {
          throw new Error(`Expected layer="${expectedLayer}" in this slot, got "${parsed.layer}".`);
        }
        const nextOrg = expectedLayer === 'org' ? parsed : state.cafOrgBinding;
        const nextStamp = expectedLayer === 'stamp' ? parsed : state.cafStampBinding;
        const merged = D.mergeCafBindings(nextOrg, nextStamp, {
          isLab: state.config.isLab,
          approvedSubscriptions: getApprovedSubscriptions(),
          deployFSLogixStorage: state.config.deployFSLogixStorage,
          storageBackend: state.config.storageBackend,
          location: state.config.location,
        });
        state.cafOrgBinding = nextOrg;
        state.cafStampBinding = nextStamp;

        if (merged.tenantId) state.config.tenantId = merged.tenantId;
        if (Array.isArray(merged.approvedSubscriptions) && merged.approvedSubscriptions.length > 0) {
          state.config.approvedSubscriptionsText = merged.approvedSubscriptions.join(', ');
        }
        if (merged.targetSubscriptionId) state.config.subscriptionId = merged.targetSubscriptionId;
        if (merged.identifier) state.config.identifier = merged.identifier;
        if (merged.virtualMachineNamePrefix) state.config.virtualMachineNamePrefix = merged.virtualMachineNamePrefix;
        if (merged.existingVnetResourceId) {
          state.config.vnetMode = 'existing';
          state.config.existingVnetResourceId = merged.existingVnetResourceId;
        }
        if (merged.existingSubnetResourceId) {
          state.config.vnetMode = 'existing';
          state.config.virtualMachineSubnetResourceId = merged.existingSubnetResourceId;
        }
        if (merged.namingConvention) {
          state.config.cafWorkload = merged.namingConvention.workload || '';
          state.config.cafEnv = merged.namingConvention.environment || '';
          state.config.cafDelimiter = merged.namingConvention.delimiter !== undefined ? merged.namingConvention.delimiter : '__unset__';
        }
        state.config.cafRequiredTagKeysText = Array.isArray(merged.requiredTagKeys) ? merged.requiredTagKeys.join(', ') : '';
        state.config.cafTagsText = merged.tags ? Object.entries(merged.tags).map(([k, v]) => `${k}=${v}`).join('\n') : '';
        state.config.cafRgOverridesText = merged.resourceGroupOverrides ? Object.entries(merged.resourceGroupOverrides).map(([k, v]) => `${k}=${v}`).join('\n') : '';
        state.config.monitoringSubscriptionId = merged.monitoringSubscriptionId || '';
        state.config.privateDnsZonesSubscriptionId = merged.privateDnsZonesSubscriptionId || '';
        state.config.readOnlyPlatformSubscriptionsText = Array.isArray(merged.readOnlyPlatformSubscriptions) ? merged.readOnlyPlatformSubscriptions.join(', ') : '';

        if ($(nameElId)) $(nameElId).textContent = `${file.name} (${file.size} bytes)`;
        renderCafPreview(merged);
        syncFormFromState();
        renderAll();
      } catch (err) {
        if ($('caf-error')) $('caf-error').textContent = `Rejected CAF binding: ${err.message}`;
      }
    };

    if ($('caf-org-file')) {
      $('caf-org-file').addEventListener('change', (e) => {
        const f = e.target.files && e.target.files[0];
        e.target.value = '';
        return handleCafFile(f, 'org', 'caf-org-file-name');
      });
    }
    if ($('caf-stamp-file')) {
      $('caf-stamp-file').addEventListener('change', (e) => {
        const f = e.target.files && e.target.files[0];
        e.target.value = '';
        return handleCafFile(f, 'stamp', 'caf-stamp-file-name');
      });
    }
    if ($('caf-clear')) {
      $('caf-clear').addEventListener('click', () => {
        state.cafOrgBinding = null;
        state.cafStampBinding = null;
        if ($('caf-org-file-name')) $('caf-org-file-name').textContent = '';
        if ($('caf-stamp-file-name')) $('caf-stamp-file-name').textContent = '';
        if ($('caf-error')) $('caf-error').textContent = '';
        if ($('caf-kv')) clearEl($('caf-kv'));
        if ($('caf-preview')) $('caf-preview').classList.add('hidden');
        state.config.cafWorkload = '';
        state.config.cafEnv = '';
        state.config.cafDelimiter = '__unset__';
        state.config.cafRequiredTagKeysText = '';
        state.config.cafTagsText = '';
        state.config.cafRgOverridesText = '';
        state.config.monitoringSubscriptionId = '';
        state.config.privateDnsZonesSubscriptionId = '';
        state.config.readOnlyPlatformSubscriptionsText = '';
        syncFormFromState();
        renderAll();
      });
    }

    // Step 0 avd-workload-plan/v1 import & export (in-memory only, WebCrypto catalog ceiling recomputation)
    const renderWorkloadPlanPreview = () => {
      const preview = $('workload-plan-preview');
      const badgesEl = $('workload-plan-badges');
      const kv = $('workload-plan-kv');
      const cohortsEl = $('workload-plan-cohorts');
      const seedWrap = $('workload-plan-seed-wrap');
      const seedSelect = $('workload-plan-seed-select');
      const applyBtn = $('workload-plan-apply');
      if (!preview) return;
      const plan = state.workloadPlan;
      const meta = state.workloadPlanMeta;
      if (!plan) {
        preview.classList.add('hidden');
        if (badgesEl) clearEl(badgesEl);
        if (kv) clearEl(kv);
        if (cohortsEl) clearEl(cohortsEl);
        if (seedSelect) {
          clearEl(seedSelect);
          seedSelect.value = '';
        }
        if (seedWrap) seedWrap.classList.add('hidden');
        state.selectedWorkloadSeedIndex = null;
        if (applyBtn) applyBtn.disabled = true;
        return;
      }
      preview.classList.remove('hidden');
      const seedCohorts = (plan.cohorts || []).filter((c) => c.handoff && c.handoff.type === 'deploy-config-seed');
      if (badgesEl) {
        clearEl(badgesEl);
        if (plan.customOverridesApplied || plan.exportable === false) {
          badgesEl.appendChild(makeEl('span', { class: 'pill warn-pill' }, 'customOverridesApplied: true (local-override; exact dollars omitted)'));
        }
        if (meta && meta.stalePriceSnapshot) {
          badgesEl.appendChild(makeEl('span', { class: 'pill warn-pill' }, 'stale_price_snapshot (pricing guard: unknown)'));
        }
        if (seedCohorts.length > 1) {
          badgesEl.appendChild(makeEl('span', { class: 'pill warn-pill' }, `Multiple IaaS seeds (${seedCohorts.length} cohorts) - select one cohort to apply (1 host pool per run)`));
        }
        badgesEl.appendChild(makeEl('span', { class: plan.exportMode === 'local-attach' ? 'pill bad' : 'pill good' }, `exportMode: ${plan.exportMode}`));
      }
      const ceilingLabel = !meta || !meta.recomputedEstimates || meta.recomputedEstimates.length === 0
        ? 'n/a (non-IaaS or no seed)'
        : (meta.stalePriceSnapshot || typeof meta.recomputedCeilingUsd !== 'number'
            ? 'unknown (stale)'
            : `$${meta.recomputedCeilingUsd.toFixed(2)}`);
      if (kv) {
        clearEl(kv);
        const rows = [
          ['Schema', plan.schema],
          ['Cloud / Region', `${plan.cloudEnvironment} / ${plan.region}`],
          ['Pricing basis', plan.pricingBasis],
          ['Small cohorts suppressed (k < 10)', String(Boolean(plan.hasSuppressedSmallCohorts))],
          ['Plan fingerprint', plan.planFingerprint],
          ['Verified Step 2 ceiling (744h recomputed)', ceilingLabel],
        ];
        for (const [k, v] of rows) {
          const box = makeEl('div', { class: 'kv-item' });
          box.appendChild(makeEl('span', { class: 'k' }, k));
          box.appendChild(makeEl('span', { class: 'v' }, v));
          kv.appendChild(box);
        }
      }
      if (cohortsEl) {
        clearEl(cohortsEl);
        for (const c of (plan.cohorts || [])) {
          const hType = c.handoff ? c.handoff.type : 'unknown';
          const recId = c.recommendation ? (c.recommendation.primaryCandidateId || 'none') : 'none';
          cohortsEl.appendChild(makeEl('li', null, `${c.cohortId || 'cohort'} (${c.personaId}) -> ${recId} [${hType}]`));
        }
      }
      if (seedSelect) clearEl(seedSelect);
      if (seedCohorts.length === 0) {
        if (seedWrap) seedWrap.classList.add('hidden');
        if (seedSelect) seedSelect.value = '';
        state.selectedWorkloadSeedIndex = null;
        if (applyBtn) applyBtn.disabled = true;
      } else if (seedCohorts.length === 1) {
        if (seedWrap) seedWrap.classList.add('hidden');
        if (seedSelect) seedSelect.value = '';
        state.selectedWorkloadSeedIndex = 0;
        if (applyBtn) applyBtn.disabled = false;
      } else {
        if (seedWrap) seedWrap.classList.remove('hidden');
        if (seedSelect) {
          seedSelect.appendChild(makeEl('option', { value: '' }, 'Choose a cohort seed to apply...'));
          seedCohorts.forEach((c, idx) => {
            const skuLabel = (c.handoff && c.handoff.vmSku) || 'SKU';
            const hostLabel = (c.handoff && c.handoff.hostCount !== undefined && c.handoff.hostCount !== null) ? c.handoff.hostCount : '?';
            seedSelect.appendChild(makeEl('option', { value: String(idx) }, `${c.cohortId || `cohort-${idx}`} (${c.personaId}) - ${skuLabel} x ${hostLabel}`));
          });
          seedSelect.value = '';
        }
        state.selectedWorkloadSeedIndex = null;
        if (applyBtn) applyBtn.disabled = true;
      }
    };

    const handleWorkloadPlanFile = async (file) => {
      const seq = ++workloadPlanImportSeq;
      if ($('workload-plan-error')) $('workload-plan-error').textContent = '';
      if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = '';
      if (!file) return;
      try {
        await ensureVerifiedRetailPrices();
        if (seq !== workloadPlanImportSeq) return;
        if (catalogVerifyError || !verifiedRetailPrices) {
          throw new D.CatalogIntegrityError(catalogVerifyError || 'Verified retail catalog unavailable.');
        }
        const rawInput = typeof file.arrayBuffer === 'function'
          ? new Uint8Array(await file.arrayBuffer())
          : await file.text();
        if (seq !== workloadPlanImportSeq) return;
        const target = D.inspectWorkloadPlanRegion(rawInput);
        const regionSlice = await ensureVerifiedRegionSlice(target.cloudKey, target.region);
        if (seq !== workloadPlanImportSeq) return;
        if (!regionSlice) {
          throw new D.CatalogIntegrityError(`No verified offline pricing catalog slice is bundled for "${target.regionKey}".`);
        }
        const parsed = D.parseWorkloadPlan(rawInput, {
          retailPrices: verifiedRetailPrices,
          regionSlice,
          catalogSha256: PIN.CATALOG_SHA256,
        });
        state.workloadPlan = parsed;
        state.workloadPlanMeta = D.getWorkloadPlanMeta(parsed);
        if ($('workload-plan-file-name')) $('workload-plan-file-name').textContent = `${file.name} (${file.size} bytes)`;
        renderWorkloadPlanPreview();
      } catch (err) {
        if (seq !== workloadPlanImportSeq) return;
        state.workloadPlan = null;
        state.workloadPlanMeta = null;
        state.workloadPlanComputeMeter = null;
        state.selectedWorkloadSeedIndex = null;
        if ($('workload-plan-error')) $('workload-plan-error').textContent = `Rejected workload plan: ${err.message}`;
        renderWorkloadPlanPreview();
      }
    };

    if ($('workload-plan-file')) {
      $('workload-plan-file').addEventListener('change', (e) => {
        const f = e.target.files && e.target.files[0];
        e.target.value = '';
        return handleWorkloadPlanFile(f);
      });
    }
    if ($('workload-plan-seed-select')) {
      $('workload-plan-seed-select').addEventListener('change', (e) => {
        const rawVal = e.target.value;
        state.selectedWorkloadSeedIndex = rawVal === '' ? null : Number(rawVal);
        if ($('workload-plan-apply')) {
          $('workload-plan-apply').disabled = state.selectedWorkloadSeedIndex === null;
        }
      });
    }
    if ($('workload-plan-apply')) {
      $('workload-plan-apply').addEventListener('click', () => {
        const plan = state.workloadPlan;
        if (!plan) return;
        const seedCohorts = (plan.cohorts || []).filter((c) => c.handoff && c.handoff.type === 'deploy-config-seed');
        if (seedCohorts.length === 0) return;
        const idx = seedCohorts.length === 1 ? 0 : state.selectedWorkloadSeedIndex;
        if (typeof idx !== 'number' || !Number.isInteger(idx) || idx < 0 || idx >= seedCohorts.length) {
          if ($('workload-plan-export-status')) {
            $('workload-plan-export-status').textContent = 'Select a single IaaS seed cohort before applying; multi-cohort plans deploy one host pool per run.';
          }
          return;
        }
        const seedCohort = seedCohorts[idx];
        const seed = D.mapWorkloadCohortToDeploySeed(plan, seedCohort, {});
        const recEst = (state.workloadPlanMeta && Array.isArray(state.workloadPlanMeta.recomputedEstimates))
          ? state.workloadPlanMeta.recomputedEstimates.find((e) => e.cohortId === (seedCohort.cohortId || 'cohort-0'))
          : null;
        state.workloadPlanComputeMeter = recEst && recEst.computeMeterName ? recEst.computeMeterName : null;
        state.config.hostPlacement = 'azure';
        state.config.cloud = seed.cloud;
        state.config.location = seed.location;
        state.config.virtualMachineSize = seed.virtualMachineSize;
        state.config.sessionHostCount = seed.sessionHostCount;
        state.config.defaultRouting = seed.defaultRouting;
        if ($('workload-plan-export-status')) {
          const multiNote = seedCohorts.length > 1 ? ` (${idx + 1} of ${seedCohorts.length} IaaS cohorts; repeat per cohort)` : '';
          $('workload-plan-export-status').textContent = `Applied ${seedCohort.cohortId || 'cohort'} seed${multiNote} (${seed.virtualMachineSize} x ${seed.sessionHostCount}); Step 2 ceiling recomputed from verified catalog.`;
        }
        syncFormFromState();
        ensureVerifiedSliceForConfig(buildCoreConfig()).then(() => renderAll()).catch(() => {});
        renderAll();
      });
    }
    if ($('dl-workload-plan-json')) {
      $('dl-workload-plan-json').addEventListener('click', () => {
        try {
          const pubPlan = D.exportWorkloadPlanPublic(state.workloadPlan);
          downloadJson('workload-plan-public.json', pubPlan);
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = 'Exported public-redacted workload-plan-public.json.';
        } catch (err) {
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('dl-workload-plan-md')) {
      $('dl-workload-plan-md').addEventListener('click', () => {
        try {
          const md = D.buildWorkloadPlanMarkdown(state.workloadPlan);
          downloadText('workload-plan.md', md, 'text/markdown;charset=utf-8');
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = 'Exported raw-HTML-free workload-plan.md.';
        } catch (err) {
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('dl-workload-plan-csv')) {
      $('dl-workload-plan-csv').addEventListener('click', () => {
        try {
          const csv = D.buildWorkloadPlanCsv(state.workloadPlan);
          downloadText('workload-plan.csv', csv, 'text/csv;charset=utf-8');
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = 'Exported formula-neutralized workload-plan.csv.';
        } catch (err) {
          if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('workload-plan-clear')) {
      $('workload-plan-clear').addEventListener('click', () => {
        workloadPlanImportSeq += 1;
        state.workloadPlan = null;
        state.workloadPlanMeta = null;
        state.workloadPlanComputeMeter = null;
        state.selectedWorkloadSeedIndex = null;
        if ($('workload-plan-file-name')) $('workload-plan-file-name').textContent = '';
        if ($('workload-plan-error')) $('workload-plan-error').textContent = '';
        if ($('workload-plan-export-status')) $('workload-plan-export-status').textContent = '';
        renderWorkloadPlanPreview();
      });
    }

    // Step 1 bindings
    document.querySelectorAll('input[name="deploy-path"]').forEach((r) => {
      r.addEventListener('change', (e) => {
        const nextPath = e.target.value;
        state.config.path = nextPath;
        const mat = D.PATH_MATRIX[nextPath];
        if (mat) {
          state.config.keyManagementDisks = mat.defaultKeyManagementDisks;
          state.config.deployFSLogixStorage = Boolean(mat.defaultDeployFSLogixStorage);
          state.config.enableMonitoring = Boolean(mat.defaultEnableMonitoring);
        }
        syncFormFromState();
        renderAll();
      });
    });
    const bindField = (id, key, isBool, isNum) => {
      const el = $(id);
      if (!el) return;
      const evt = el.type === 'checkbox' || el.tagName === 'SELECT' ? 'change' : 'input';
      el.addEventListener(evt, (e) => {
        state.config[key] = isBool ? e.target.checked : (isNum ? Number(e.target.value) : e.target.value);
        if (key === 'cloud' || key === 'location') {
          state.workloadPlanComputeMeter = null;
          ensureVerifiedSliceForConfig(buildCoreConfig()).then(() => renderAll()).catch(() => {});
        }
        renderAll();
      });
    };
    bindField('cfg-host-placement', 'hostPlacement');
    bindField('cfg-cloud', 'cloud');
    bindField('cfg-identity', 'identitySolution');
    bindField('cfg-vnet-mode', 'vnetMode');
    bindField('cfg-existing-vnet', 'existingVnetResourceId');
    bindField('cfg-subnet-id', 'virtualMachineSubnetResourceId');
    bindField('cfg-image-source', 'imageSource');
    bindField('cfg-disk-keys', 'keyManagementDisks');
    bindField('cfg-is-lab', 'isLab', true);
    bindField('cfg-reuse-kv', 'reuseExistingKeyVault', true);
    bindField('cfg-sub', 'subscriptionId');
    bindField('cfg-tenant', 'tenantId');
    bindField('cfg-approved-subs', 'approvedSubscriptionsText');
    bindField('cfg-location', 'location');
    bindField('cfg-runid', 'labRunId');
    bindField('cfg-identifier', 'identifier');
    bindField('cfg-vmprefix', 'virtualMachineNamePrefix');
    bindField('cfg-vmsize', 'virtualMachineSize');
    bindField('cfg-hostcount', 'sessionHostCount', false, true);
    bindField('cfg-storage', 'storageBackend');
    bindField('cfg-deadline', 'teardownDeadlineUtc');
    bindField('cfg-autoshutdown', 'autoShutdownUtc');
    bindField('cfg-monitoring', 'enableMonitoring', true);
    bindField('cfg-fslogix', 'deployFSLogixStorage', true);
    bindField('cfg-hsm-days', 'hsmRetentionDays', false, true);
    bindField('cfg-routing', 'defaultRouting');
    bindField('cfg-nva-ip', 'nvaIpAddress');
    bindField('cfg-hub-vnet-id', 'hubVnetResourceId');
    bindField('cfg-custom-dns-servers', 'customDnsServersText');
    bindField('cfg-include-avd-bypass', 'includeAvdBypassRoutes', true);
    bindField('cfg-skip-shared', 'skipSharedServices', true);
    bindField('cfg-s4-helper', 'enableHelperVm', true);
    bindField('cfg-s4-dj', 'domainJoinOperations', true);
    bindField('cfg-appgroups', 'appGroupSecurityGroupsText');
    bindField('cfg-use-kv-lookup', 'useKeyVaultLookup', true);
    bindField('cfg-kv-name', 'keyVaultName');
    bindField('cfg-kv-admin-user', 'kvAdminUserSecret');
    bindField('cfg-kv-admin-pass', 'kvAdminPassSecret');
    bindField('cfg-local-param-networking', 'localParamNetworking');
    bindField('cfg-local-param-hostpool', 'localParamHostpool');
    bindField('cfg-export-mode', 'exportMode');
    bindField('cfg-ext-attach', 'externalAttachEligible', true);
    bindField('cfg-discard-last-copy', 'discardLastCopy', true);
    bindField('cfg-teardown-execute', 'teardownExecute', true);
    bindField('s3-whatif', 'whatIf3', true);
    bindField('s4-whatif', 'whatIf4', true);
    bindField('s5-whatif', 'whatIf5', true);
    bindField('cfg-consent', 'informedConsentChecked', true);
    bindField('cfg-caf-workload', 'cafWorkload');
    bindField('cfg-caf-env', 'cafEnv');
    bindField('cfg-caf-delimiter', 'cafDelimiter');
    bindField('cfg-caf-req-tags', 'cafRequiredTagKeysText');
    bindField('cfg-caf-tags', 'cafTagsText');
    bindField('cfg-rg-overrides', 'cafRgOverridesText');
    bindField('cfg-mon-sub', 'monitoringSubscriptionId');
    bindField('cfg-dns-sub', 'privateDnsZonesSubscriptionId');
    bindField('cfg-ro-subs', 'readOnlyPlatformSubscriptionsText');
    bindField('cfg-audit-retention', 'auditRetentionDays');
    bindField('cfg-ingestion-gb', 'estimatedMonthlyIngestionGb');

    // Paste parsing actions
    $('parse-preflight').addEventListener('click', () => handlePaste('paste-preflight', 'reply-preflight', 'predeploy'));
    $('clear-paste-preflight').addEventListener('click', () => { $('paste-preflight').value = ''; });
    $('parse-networking').addEventListener('click', () => handlePaste('paste-networking', 'reply-networking', 'networking'));
    $('parse-shared').addEventListener('click', () => handlePaste('paste-shared', 'reply-shared', 'sharedServices'));
    $('parse-hostpool').addEventListener('click', () => handlePaste('paste-hostpool', 'reply-hostpool', 'deploy'));
    $('parse-cleanup').addEventListener('click', () => handlePaste('paste-cleanup', 'reply-cleanup', 'cleanup'));

    // CLI config export (deploy-config/v2)
    if ($('dl-cli-config')) {
      $('dl-cli-config').addEventListener('click', () => {
        try {
          const cliCfg = D.buildDeployConfig(buildCoreConfig());
          downloadJson('deploy-config.json', cliCfg);
          $('cli-config-status').textContent = 'Exported deploy-config.json (deploy-config/v2).';
        } catch (err) {
          $('cli-config-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('dl-byo-handoff')) {
      $('dl-byo-handoff').addEventListener('click', () => {
        try {
          const handoff = D.buildByoDeployerHandoff({
            hostPlacement: state.config.hostPlacement,
            cloud: state.config.cloud,
            connectivity: state.config.connectivity,
            profileStorageType: state.config.profileStorageType || (state.config.storageBackend === 'azurefiles' ? 'azure-files' : (state.config.storageBackend === 'azureFiles' ? 'azure-files' : state.config.storageBackend)),
          }, state.intake);
          downloadJson('byo-deployer-handoff.json', handoff);
          if ($('byo-handoff-status')) $('byo-handoff-status').textContent = 'Exported byo-deployer-handoff.json (byo-deployer-handoff/v1).';
        } catch (err) {
          if ($('byo-handoff-status')) $('byo-handoff-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }

    // Wave 1 (ADR 0072) stakeholder & deployment artifact downloads
    const syncWave1MethodButtons = () => {
      const dm = $('cfg-deploy-method') ? $('cfg-deploy-method').value : 'interactive';
      const showOidc = dm === 'github-actions-oidc';
      if ($('dl-oidc-workflow')) $('dl-oidc-workflow').classList.toggle('hidden', !showOidc);
      if ($('dl-oidc-checklist')) $('dl-oidc-checklist').classList.toggle('hidden', !showOidc);
    };
    if ($('cfg-deploy-method')) {
      $('cfg-deploy-method').addEventListener('change', syncWave1MethodButtons);
      syncWave1MethodButtons();
    }
    const buildWave1Cfg = () => {
      const cfg = buildCoreConfig();
      const vnetCidr = $('cfg-vnet-cidr') ? $('cfg-vnet-cidr').value.trim() : '';
      const snetCidr = $('cfg-existing-subnet-cidr') ? $('cfg-existing-subnet-cidr').value.trim() : '';
      const hubId = $('cfg-hub-vnet-id') ? $('cfg-hub-vnet-id').value.trim() : '';
      const expHrs = $('cfg-expected-hrs') ? $('cfg-expected-hrs').value.trim() : '';
      if (vnetCidr) cfg.vnetAddressPrefix = vnetCidr;
      if (snetCidr) cfg.existingSubnetPrefix = snetCidr;
      if (hubId) cfg.hubVnetResourceId = hubId;
      if (expHrs) cfg.expectedMonthlyActiveHoursPerHost = Number(expHrs);
      if ($('cfg-disk-sku') && $('cfg-disk-sku').value) cfg.diskSku = $('cfg-disk-sku').value;
      if ($('cfg-sub-topology') && $('cfg-sub-topology').value) cfg.subscriptionTopology = $('cfg-sub-topology').value;
      if ($('cfg-deploy-method') && $('cfg-deploy-method').value) cfg.deploymentMethod = $('cfg-deploy-method').value;
      return cfg;
    };
    const wireWave1Dl = (id, fn) => {
      const btn = $(id);
      if (!btn) return;
      btn.addEventListener('click', () => {
        try {
          fn(buildWave1Cfg());
          if ($('wave1-export-status')) $('wave1-export-status').textContent = `Downloaded ${btn.textContent.trim()}.`;
        } catch (err) {
          if ($('wave1-export-status')) $('wave1-export-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    };
    const requireVerifiedPrices = (cfg) => getVerifiedPricesForConfig(cfg);
    wireWave1Dl('dl-exec-summary', (cfg) => downloadText('EXECUTIVE-SUMMARY.md', D.buildExecutiveSummaryMarkdown(cfg, requireVerifiedPrices(cfg), null), 'text/markdown;charset=utf-8'));
    wireWave1Dl('dl-cost-comparison', (cfg) => downloadText('cost-comparison.json', D.buildCostComparisonJson(cfg, requireVerifiedPrices(cfg)), 'application/json;charset=utf-8'));
    wireWave1Dl('dl-pricing-csv', (cfg) => downloadText('azure-pricing-calculator-inputs.csv', D.buildPricingCalculatorCsv(cfg, D.buildCostComparison(cfg, requireVerifiedPrices(cfg))), 'text/csv;charset=utf-8'));
    wireWave1Dl('dl-deployment-guide', (cfg) => downloadText('DEPLOYMENT-GUIDE.md', D.buildDeploymentGuideMarkdown(cfg, requireVerifiedPrices(cfg)), 'text/markdown;charset=utf-8'));
    wireWave1Dl('dl-oidc-workflow', (cfg) => downloadText('deploy-federalavd.yml', D.buildDeployWorkflowYaml(cfg), 'text/yaml;charset=utf-8'));
    wireWave1Dl('dl-oidc-checklist', () => downloadText('OIDC-BOOTSTRAP-CHECKLIST.md', D.buildOidcBootstrapChecklist(), 'text/markdown;charset=utf-8'));

    // Parameter & handoff downloads
    $('dl-params-networking').addEventListener('click', () => {
      try { downloadJson('networking.parameters.json', D.buildParametersJson('networking', buildCoreConfig())); }
      catch (err) { $('reply-networking').classList.remove('hidden'); $('reply-networking').textContent = err.message; }
    });
    $('dl-params-shared').addEventListener('click', () => {
      try { downloadJson('sharedServices.parameters.json', D.buildParametersJson('sharedServices', buildCoreConfig())); }
      catch (err) { $('reply-shared').classList.remove('hidden'); $('reply-shared').textContent = err.message; }
    });
    $('dl-params-hostpool').addEventListener('click', () => {
      try {
        const cfg = buildCoreConfig();
        downloadJson(`${cfg.path}.parameters.json`, D.buildParametersJson(cfg.path, cfg));
      } catch (err) { $('reply-hostpool').classList.remove('hidden'); $('reply-hostpool').textContent = err.message; }
    });
    $('dl-handoff').addEventListener('click', () => {
      try {
        const cfg = buildCoreConfig();
        const handoff = D.buildHandoffExport(cfg, state.outputs, state.config.exportMode, buildRedactionContext());
        downloadJson(`federalavd-handoff-${handoff.exportMode}.json`, handoff);
      } catch (err) { $('handoff-status').textContent = err.message; }
    });

    // Bottom nav
    $('nav-back').addEventListener('click', () => goToStep(state.step - 1));
    $('nav-next').addEventListener('click', () => goToStep(state.step + 1));

    // Report dialog wiring
    $('report-link').addEventListener('click', refreshReportPreview);
    $('report-refresh').addEventListener('click', refreshReportPreview);
    $('report-desc').addEventListener('input', refreshReportPreview);
    $('report-terms').addEventListener('input', refreshReportPreview);
    $('report-include-summary').addEventListener('change', refreshReportPreview);
    $('report-preview').addEventListener('input', () => {
      const txt = $('report-preview').value || '';
      const hasGuid = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i.test(txt);
      const hasEmail = /[A-Za-z0-9._%+#-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b/.test(txt);
      const hasTenant = /\bonmicrosoft\.(?:com|us)\b/i.test(txt);
      if (hasGuid || hasEmail || hasTenant) {
        $('report-warnings').textContent = 'Warning: your edited preview still looks like it contains a GUID, email, or onmicrosoft domain. Remove it before opening GitHub.';
      } else {
        $('report-warnings').textContent = 'No raw GUIDs, emails, or onmicrosoft domains detected in preview.';
      }
    });
    $('report-confirm').addEventListener('change', (e) => {
      $('report-open').disabled = !e.target.checked;
    });
    $('report-open').addEventListener('click', () => {
      try {
        const res = D.buildIssueUrl(
          'https://github.com/avd-ops/avd-ops',
          `[deploy-stepper] Issue on step ${state.step}`,
          $('report-preview').value,
          buildRedactionContext(),
          { previewConfirmed: $('report-confirm').checked }
        );
        const url = typeof res === 'string' ? res : res.url;
        window.open(url, '_blank', 'noopener,noreferrer');
        $('report-status').textContent = res.trimmed ? 'Issue URL opened (body trimmed to fit URL limit).' : 'Issue URL opened in a new tab.';
      } catch (err) {
        $('report-status').textContent = `Refused: ${err.message}`;
      }
    });

    // Top-level mode switch (Platform LZ MissionLZ | AVD Workload FederalAVD)
    const setMode = (mode) => {
      const next = mode === 'mlz' ? 'mlz' : 'avd';
      state.activeMode = next;
      const tabMlz = $('mode-tab-mlz');
      const tabAvd = $('mode-tab-avd');
      const wsMlz = $('mlz-workspace');
      const wsAvd = $('main');
      const nav = document.querySelector ? document.querySelector('nav.wz-nav') : null;
      if (tabMlz) {
        tabMlz.setAttribute('aria-selected', next === 'mlz' ? 'true' : 'false');
        tabMlz.setAttribute('tabindex', next === 'mlz' ? '0' : '-1');
      }
      if (tabAvd) {
        tabAvd.setAttribute('aria-selected', next === 'avd' ? 'true' : 'false');
        tabAvd.setAttribute('tabindex', next === 'avd' ? '0' : '-1');
      }
      if (wsMlz) wsMlz.classList.toggle('hidden', next !== 'mlz');
      if (wsAvd) wsAvd.classList.toggle('hidden', next !== 'avd');
      if (nav) nav.classList.toggle('hidden', next !== 'avd');
      if (next === 'mlz') renderMlzAll();
    };

    const buildMlzCfgSafe = () => D.buildMissionLzConfig(state.mlzConfig, { mlzData: MLZ_DATA });

    const getMlzGateStatus = () => {
      const mc = state.mlzConfig;
      let cfg;
      let est;
      try {
        cfg = buildMlzCfgSafe();
        const check = D.validateMissionLzConfig(cfg, { mlzData: MLZ_DATA, topology: mc.topology });
        if (!check.valid) {
          return { ok: false, reason: `Config invalid: ${check.errors.join(' ')}` };
        }
        est = D.estimateMissionLzCost(cfg, MLZ_DATA.retailPrices, { informedConsentChecked: mc.informedConsentChecked });
        if (!est.canApproveGoBatch) {
          const parts = [];
          if (est.missingMeters && est.missingMeters.length > 0) parts.push(`missing meters (${est.missingMeters.join(', ')})`);
          if (est.isStaleSnapshot) parts.push('retail price snapshot is stale');
          return { ok: false, reason: `Cost gate blocked: ${parts.join('; ') || 'snapshot unavailable'}.` };
        }
        if (!mc.informedConsentChecked || !est.canProceed) {
          return { ok: false, reason: 'Check the informed-consent cost ceiling acknowledgment box in Step P2 before continuing.' };
        }
        return { ok: true, reason: '', cfg, est };
      } catch (err) {
        return { ok: false, reason: err.message };
      }
    };

    const hasCompleteMlzHubOutputs = (cfg) => {
      const disc = state.mlzDiscovered || {};
      const hubId = String(disc.hubVnetResourceId || disc.hubVirtualNetworkResourceId || '').trim();
      const nvaIp = String(disc.nvaIpAddress || '').trim();
      const cloud = cfg && cfg.cloud === 'usgov' ? 'usgov' : 'commercial';
      const templates = (MLZ_DATA.contract && MLZ_DATA.contract.privateDnsZoneNameTemplates && MLZ_DATA.contract.privateDnsZoneNameTemplates[cloud]) || {};
      const expectedKeys = Object.keys(templates);
      const zones = disc.privateDnsZoneResourceIds && typeof disc.privateDnsZoneResourceIds === 'object' ? disc.privateDnsZoneResourceIds : {};
      return Boolean(hubId && nvaIp && expectedKeys.length > 0 && expectedKeys.every((k) => Boolean(zones[k])));
    };

    const goToMlzStep = (stepNum) => {
      const target = Math.max(1, Math.min(4, stepNum));
      if (target >= 3) {
        const gate = getMlzGateStatus();
        if (!gate.ok) {
          if ($('mlz-cost-missing-error')) $('mlz-cost-missing-error').textContent = gate.reason;
          state.mlzStep = Math.min(state.mlzStep || 2, 2);
          for (let i = 1; i <= 4; i++) {
            const pane = $(`mlz-step-${i}`);
            const btn = $(`mlz-step-btn-${i}`);
            if (pane) pane.classList.toggle('hidden', i !== state.mlzStep);
            if (btn) {
              if (i === state.mlzStep) btn.setAttribute('aria-current', 'step');
              else btn.removeAttribute('aria-current');
            }
          }
          return;
        }
      }
      state.mlzStep = target;
      for (let i = 1; i <= 4; i++) {
        const pane = $(`mlz-step-${i}`);
        const btn = $(`mlz-step-btn-${i}`);
        if (pane) pane.classList.toggle('hidden', i !== state.mlzStep);
        if (btn) {
          if (i === state.mlzStep) btn.setAttribute('aria-current', 'step');
          else btn.removeAttribute('aria-current');
        }
      }
      renderMlzAll();
    };

    const renderMlzCost = () => {
      const mc = state.mlzConfig;
      let est = null;
      try {
        const cfg = buildMlzCfgSafe();
        est = D.estimateMissionLzCost(cfg, MLZ_DATA.retailPrices, { informedConsentChecked: mc.informedConsentChecked });
      } catch (err) {
        if ($('mlz-cost-missing-error')) $('mlz-cost-missing-error').textContent = err.message;
        return;
      }
      const fmt = (v) => (v === null || v === undefined ? 'MISSING' : `$${Number(v).toFixed(2)}`);
      if ($('mlz-cost-horizon')) $('mlz-cost-horizon').textContent = fmt(est.totalCeilingUsd);
      if ($('mlz-cost-744h')) $('mlz-cost-744h').textContent = fmt(est.monthly744hCeilingUsd);
      if ($('mlz-cost-overrun')) $('mlz-cost-overrun').textContent = fmt(est.logAnalyticsOverrunUsd);
      if ($('mlz-cost-snapshot-pill')) {
        const ageText = est.snapshotAgeDays === null ? 'unknown' : `${est.snapshotAgeDays}d`;
        $('mlz-cost-snapshot-pill').textContent = est.isStaleSnapshot ? `Snapshot stale (${ageText})` : `Snapshot age: ${ageText}`;
        $('mlz-cost-snapshot-pill').className = est.isStaleSnapshot ? 'pill bad' : 'pill good';
      }
      if ($('mlz-cost-missing-error')) {
        const msgs = [];
        if (est.missingMeters.length > 0) msgs.push(`Fail-closed: missing retail meters for ${est.cloud}/${est.region}: ${est.missingMeters.join(', ')}.`);
        if (est.isStaleSnapshot) msgs.push('Fail-closed: retail price snapshot is stale or missing pricedAtUtc.');
        $('mlz-cost-missing-error').textContent = msgs.join(' ');
      }
      const calloutsUl = $('mlz-cost-callouts');
      if (calloutsUl) {
        clearEl(calloutsUl);
        for (const c of est.expensiveCallouts) {
          calloutsUl.appendChild(makeEl('li', null, `${c.component}: ${c.note}`));
        }
      }
      const tbody = $('mlz-cost-rows');
      if (tbody) {
        clearEl(tbody);
        for (const li of est.lineItems) {
          const tr = makeEl('tr');
          tr.appendChild(makeEl('td', null, li.name));
          tr.appendChild(makeEl('td', null, li.meterKey));
          tr.appendChild(makeEl('td', null, String(li.quantity)));
          tr.appendChild(makeEl('td', null, li.missing ? 'MISSING' : `$${Number(li.horizonUsd).toFixed(2)}`));
          tr.appendChild(makeEl('td', null, li.missing ? 'MISSING' : `$${Number(li.monthly744hUsd).toFixed(2)}`));
          tbody.appendChild(tr);
        }
      }
    };

    const renderMlzCommands = () => {
      const mc = state.mlzConfig;
      const cfg = buildMlzCfgSafe();
      const cmds = D.buildMissionLzCommands(cfg, { whatIf: mc.whatIf });
      if ($('mlz-cmd-preflight')) $('mlz-cmd-preflight').textContent = cmds.preflight;
      if ($('mlz-cmd-deploy-local')) $('mlz-cmd-deploy-local').textContent = cmds.deploy;
      if ($('mlz-cmd-deploy-cloudshell')) $('mlz-cmd-deploy-cloudshell').textContent = cmds.cloudshellDeploy;
      if ($('mlz-cmd-pause')) $('mlz-cmd-pause').textContent = cmds.pause;
      if ($('mlz-cmd-resume')) $('mlz-cmd-resume').textContent = cmds.resumePaused;
      if ($('mlz-cmd-teardown-dry')) $('mlz-cmd-teardown-dry').textContent = cmds.teardownDryRun;
      if ($('mlz-cmd-teardown-exec')) $('mlz-cmd-teardown-exec').textContent = cmds.teardownExecute;
      if ($('mlz-cloudshell-advisory')) {
        const p = $('mlz-cloudshell-advisory').firstChild;
        if (p && !p.textContent) p.textContent = cmds.cloudShellTimeoutAdvisory;
      }
    };

    const syncMlzControls = () => {
      const mc = state.mlzConfig;
      const isMulti = mc.topology === 'scca-multi-sub';
      ['mlz-ops-sub-wrap', 'mlz-svcs-sub-wrap', 'mlz-id-sub-wrap'].forEach((id) => {
        if ($(id)) $(id).classList.toggle('hidden', !isMulti);
      });
      const envSel = $('mlz-env');
      if (envSel && envSel.querySelector) {
        const prodOpt = envSel.querySelector('option[value="prod"]');
        if (prodOpt) prodOpt.disabled = Boolean(mc.isLab);
      }
      if (mc.isLab && mc.environmentAbbreviation === 'prod') {
        mc.environmentAbbreviation = 'dev';
        if (envSel) envSel.value = 'dev';
      }
      const policySel = $('mlz-policy');
      if (policySel && policySel.querySelector) {
        const il5Opt = policySel.querySelector('option[value="IL5"]');
        if (il5Opt) il5Opt.disabled = mc.cloud !== 'usgov';
      }
      if (mc.cloud !== 'usgov' && mc.policy === 'IL5') {
        mc.policy = 'NISTRev4';
        if (policySel) policySel.value = 'NISTRev4';
      }
      const idpsSel = $('mlz-idps');
      if (idpsSel) {
        const isStd = mc.firewallSkuTier !== 'Premium';
        idpsSel.disabled = isStd;
        if (isStd) {
          mc.firewallIntrusionDetectionMode = 'Off';
          idpsSel.value = 'Off';
        }
      }
      if ($('mlz-adds-domain-wrap')) $('mlz-adds-domain-wrap').classList.toggle('hidden', !mc.deployActiveDirectoryDomainServices);
      if ($('mlz-nat-prefix-wrap')) $('mlz-nat-prefix-wrap').classList.toggle('hidden', !mc.deployHubNatGateway);
      if ($('mlz-nat-zone-wrap')) $('mlz-nat-zone-wrap').classList.toggle('hidden', !mc.deployHubNatGateway);
      if ($('mlz-stage-nat')) $('mlz-stage-nat').classList.toggle('hidden', !mc.deployHubNatGateway);
      if ($('mlz-vpn-sku-wrap')) $('mlz-vpn-sku-wrap').classList.toggle('hidden', !mc.deployVpnGateway);
      if ($('mlz-vpn-ip-wrap')) $('mlz-vpn-ip-wrap').classList.toggle('hidden', !mc.deployVpnGateway);
      if ($('mlz-vpn-prefixes-wrap')) $('mlz-vpn-prefixes-wrap').classList.toggle('hidden', !mc.deployVpnGateway);
      if ($('mlz-stage-vpn')) $('mlz-stage-vpn').classList.toggle('hidden', !mc.deployVpnGateway);
      if ($('mlz-lab-handoff-notice')) $('mlz-lab-handoff-notice').classList.toggle('hidden', !mc.isLab);
      if ($('mlz-lab-hub-sub-display')) $('mlz-lab-hub-sub-display').textContent = mc.hubSubscriptionId || '(enter Hub subscription ID in Step P1)';

      const gate = getMlzGateStatus();
      ['mlz-next-2', 'mlz-step-btn-3', 'mlz-step-btn-4'].forEach((id) => {
        const btn = $(id);
        if (btn) {
          btn.disabled = !gate.ok;
          btn.setAttribute('aria-disabled', gate.ok ? 'false' : 'true');
        }
      });
      if ($('mlz-dl-params-vpn')) {
        const hasLaw = Boolean(state.mlzDiscovered && state.mlzDiscovered.logAnalyticsWorkspaceResourceId);
        const vpnReady = !mc.deployVpnGateway || (hasLaw && Boolean(mc.vpnLocalGatewayIpAddress) && Boolean(mc.vpnLocalAddressPrefixesText));
        $('mlz-dl-params-vpn').disabled = !vpnReady;
      }
      let hubReady = false;
      try { hubReady = hasCompleteMlzHubOutputs(buildMlzCfgSafe()); } catch { hubReady = false; }
      ['mlz-dl-caf', 'mlz-load-into-avd'].forEach((id) => {
        if ($(id)) {
          $(id).disabled = !hubReady;
          $(id).setAttribute('aria-disabled', hubReady ? 'false' : 'true');
        }
      });
    };

    const renderMlzAll = () => {
      syncMlzControls();
      renderMlzCost();
      renderMlzCommands();
    };

    const bindMlzField = (id, key, isBool, isNum) => {
      const el = $(id);
      if (!el) return;
      const evt = el.type === 'checkbox' || el.tagName === 'SELECT' ? 'change' : 'input';
      el.addEventListener(evt, (e) => {
        state.mlzConfig[key] = isBool ? e.target.checked : (isNum ? Number(e.target.value) : e.target.value);
        if (key === 'cloud' && state.mlzConfig.cloud === 'usgov' && state.mlzConfig.location === 'eastus2') {
          state.mlzConfig.location = 'usgovvirginia';
          if ($('mlz-location')) $('mlz-location').value = 'usgovvirginia';
        } else if (key === 'cloud' && state.mlzConfig.cloud === 'commercial' && state.mlzConfig.location === 'usgovvirginia') {
          state.mlzConfig.location = 'eastus2';
          if ($('mlz-location')) $('mlz-location').value = 'eastus2';
        }
        if (key === 'enableAvdFirewallRules' && state.mlzConfig.enableAvdFirewallRules) {
          state.mlzConfig.enableProxy = true;
        }
        if (key === 'deployActiveDirectoryDomainServices' && state.mlzConfig.deployActiveDirectoryDomainServices) {
          state.mlzConfig.deployIdentity = true;
          if ($('mlz-identity')) $('mlz-identity').checked = true;
        }
        renderMlzAll();
      });
    };

    if ($('mode-tab-mlz')) {
      $('mode-tab-mlz').addEventListener('click', () => setMode('mlz'));
      $('mode-tab-mlz').addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          setMode('avd');
          if ($('mode-tab-avd') && $('mode-tab-avd').focus) $('mode-tab-avd').focus();
        }
      });
    }
    if ($('mode-tab-avd')) {
      $('mode-tab-avd').addEventListener('click', () => setMode('avd'));
      $('mode-tab-avd').addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          setMode('mlz');
          if ($('mode-tab-mlz') && $('mode-tab-mlz').focus) $('mode-tab-mlz').focus();
        }
      });
    }
    if ($('mlz-jump-c37')) {
      $('mlz-jump-c37').addEventListener('click', () => {
        setMode('avd');
        goToStep(0);
      });
    }
    for (let i = 1; i <= 4; i++) {
      const btn = $(`mlz-step-btn-${i}`);
      if (btn) btn.addEventListener('click', () => goToMlzStep(i));
    }
    if ($('mlz-next-1')) $('mlz-next-1').addEventListener('click', () => goToMlzStep(2));
    if ($('mlz-back-2')) $('mlz-back-2').addEventListener('click', () => goToMlzStep(1));
    if ($('mlz-next-2')) $('mlz-next-2').addEventListener('click', () => goToMlzStep(3));
    if ($('mlz-back-3')) $('mlz-back-3').addEventListener('click', () => goToMlzStep(2));
    if ($('mlz-next-3')) $('mlz-next-3').addEventListener('click', () => goToMlzStep(4));
    if ($('mlz-back-4')) $('mlz-back-4').addEventListener('click', () => goToMlzStep(3));

    bindMlzField('mlz-cloud', 'cloud');
    bindMlzField('mlz-location', 'location');
    bindMlzField('mlz-topology', 'topology');
    bindMlzField('mlz-identifier', 'identifier');
    bindMlzField('mlz-env', 'environmentAbbreviation');
    bindMlzField('mlz-tenant', 'tenantId');
    bindMlzField('mlz-hub-sub', 'hubSubscriptionId');
    bindMlzField('mlz-ops-sub', 'operationsSubscriptionId');
    bindMlzField('mlz-svcs-sub', 'sharedServicesSubscriptionId');
    bindMlzField('mlz-id-sub', 'identitySubscriptionId');
    bindMlzField('mlz-supernet', 'firewallSupernetIPAddress');
    bindMlzField('mlz-hub-cidr', 'hubVirtualNetworkAddressPrefix');
    bindMlzField('mlz-spoke-cidr', 'plannedAvdSpokePrefixesText');
    bindMlzField('mlz-is-lab', 'isLab', true);
    bindMlzField('mlz-lab-runid', 'labRunId');
    bindMlzField('mlz-horizon-hours', 'horizonHours', false, true);
    bindMlzField('mlz-fw-sku', 'firewallSkuTier');
    bindMlzField('mlz-idps', 'firewallIntrusionDetectionMode');
    bindMlzField('mlz-add-fw-pips', 'additionalFwPipCount', false, true);
    bindMlzField('mlz-policy', 'policy');
    bindMlzField('mlz-avd-rules', 'enableAvdFirewallRules', true);
    bindMlzField('mlz-entra-rules', 'enableEntraJoinRules', true);
    bindMlzField('mlz-turn-rule', 'enableShortpathTurnRule', true);
    bindMlzField('mlz-wu-rules', 'enableWindowsUpdateRules', true);
    bindMlzField('mlz-bastion', 'deployBastion', true);
    bindMlzField('mlz-win-vm', 'deployWindowsVirtualMachine', true);
    bindMlzField('mlz-lin-vm', 'deployLinuxVirtualMachine', true);
    bindMlzField('mlz-identity', 'deployIdentity', true);
    bindMlzField('mlz-adds', 'deployActiveDirectoryDomainServices', true);
    bindMlzField('mlz-adds-domain', 'addsDomainName');
    bindMlzField('mlz-policy-deploy', 'deployPolicy', true);
    bindMlzField('mlz-sentinel', 'deploySentinel', true);
    bindMlzField('mlz-traffic-analytics', 'deployNetworkWatcherTrafficAnalytics', true);
    bindMlzField('mlz-nat-gw', 'deployHubNatGateway', true);
    bindMlzField('mlz-nat-prefix-len', 'natGatewayPublicIpPrefixLength', false, true);
    bindMlzField('mlz-nat-zone', 'natGatewayZone');
    bindMlzField('mlz-vpn-gw', 'deployVpnGateway', true);
    bindMlzField('mlz-vpn-sku', 'vpnGatewaySku');
    bindMlzField('mlz-vpn-ip', 'vpnLocalGatewayIpAddress');
    bindMlzField('mlz-vpn-prefixes', 'vpnLocalAddressPrefixesText');
    bindMlzField('mlz-consent', 'informedConsentChecked', true);
    bindMlzField('mlz-whatif', 'whatIf', true);
    bindMlzField('mlz-confirm-lab-handoff', 'confirmLabHandoff', true);
    bindMlzField('mlz-avd-target-sub', 'avdTargetSubscriptionId');

    if ($('mlz-dl-config')) {
      $('mlz-dl-config').addEventListener('click', () => {
        try {
          const cfg = buildMlzCfgSafe();
          const check = D.validateMissionLzConfig(cfg, { mlzData: MLZ_DATA, topology: state.mlzConfig.topology });
          if (!check.valid) throw new Error(check.errors.join(' '));
          downloadJson('missionlz-config.json', cfg);
          if ($('mlz-config-status')) $('mlz-config-status').textContent = 'Downloaded missionlz-config.json.';
        } catch (err) {
          if ($('mlz-config-status')) $('mlz-config-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('mlz-dl-params-core')) {
      $('mlz-dl-params-core').addEventListener('click', () => {
        try { downloadJson('mlzCore.parameters.json', D.buildMissionLzParametersJson('mlzCore', buildMlzCfgSafe(), state.mlzDiscovered)); }
        catch (err) { if ($('mlz-paste-status')) $('mlz-paste-status').textContent = `Blocked: ${err.message}`; }
      });
    }
    if ($('mlz-dl-params-nat')) {
      $('mlz-dl-params-nat').addEventListener('click', () => {
        try { downloadJson('natGateway.parameters.json', D.buildMissionLzParametersJson('natGateway', buildMlzCfgSafe(), state.mlzDiscovered)); }
        catch (err) { if ($('mlz-paste-status')) $('mlz-paste-status').textContent = `Blocked: ${err.message}`; }
      });
    }
    if ($('mlz-dl-params-vpn')) {
      $('mlz-dl-params-vpn').addEventListener('click', () => {
        try { downloadJson('vpnGateway.parameters.json', D.buildMissionLzParametersJson('vpnGateway', buildMlzCfgSafe(), state.mlzDiscovered)); }
        catch (err) { if ($('mlz-paste-status')) $('mlz-paste-status').textContent = `Blocked: ${err.message}`; }
      });
    }
    if ($('mlz-parse-paste')) {
      $('mlz-parse-paste').addEventListener('click', () => {
        const box = $('mlz-paste-output');
        const raw = box ? box.value : '';
        if (box) box.value = '';
        try {
          const parsed = D.parseMissionLzPasteBack(raw);
          state.mlzDiscovered = { ...state.mlzDiscovered, ...parsed };
          const keys = Object.keys(parsed);
          if ($('mlz-paste-status')) $('mlz-paste-status').textContent = `Parsed ${keys.length} Hub output field(s): ${keys.join(', ')}.`;
          syncMlzControls();
        } catch (err) {
          if ($('mlz-paste-status')) $('mlz-paste-status').textContent = `Rejected paste-back: ${err.message}`;
        }
      });
    }
    if ($('mlz-clear-paste')) {
      $('mlz-clear-paste').addEventListener('click', () => {
        if ($('mlz-paste-output')) $('mlz-paste-output').value = '';
        if ($('mlz-paste-status')) $('mlz-paste-status').textContent = '';
      });
    }
    if ($('mlz-dl-caf')) {
      $('mlz-dl-caf').addEventListener('click', () => {
        try {
          const binding = D.buildMissionLzCafBinding(buildMlzCfgSafe(), state.mlzDiscovered, getApprovedSubscriptions());
          downloadJson('missionlz-caf-binding.json', binding);
          if ($('mlz-handoff-status')) $('mlz-handoff-status').textContent = 'Downloaded local-only avd-caf-binding/v1 JSON.';
        } catch (err) {
          if ($('mlz-handoff-status')) $('mlz-handoff-status').textContent = `Export blocked: ${err.message}`;
        }
      });
    }
    if ($('mlz-load-into-avd')) {
      $('mlz-load-into-avd').addEventListener('click', () => {
        try {
          const cfg = buildMlzCfgSafe();
          const explicitTargetSub = String(state.mlzConfig.avdTargetSubscriptionId || state.config.subscriptionId || '').trim();
          const avdSubsForExport = explicitTargetSub
            ? Array.from(new Set([...getApprovedSubscriptions(), explicitTargetSub]))
            : getApprovedSubscriptions();
          const binding = D.buildMissionLzCafBinding(cfg, state.mlzDiscovered, avdSubsForExport);
          if (binding.isLab === true && !state.mlzConfig.confirmLabHandoff) {
            if ($('mlz-handoff-status')) {
              $('mlz-handoff-status').textContent = `Refused silent org-default override for lab Hub subscription ${cfg.hubSubscriptionId || '(unset)'}. Check the confirmation box above to load.`;
            }
            return;
          }
          const resolvedTargetSub = explicitTargetSub
            || (Array.isArray(binding.approvedSubscriptions) && binding.approvedSubscriptions.length > 0 ? binding.approvedSubscriptions[0] : '');
          if (!resolvedTargetSub || !D.PATTERNS.guid.test(resolvedTargetSub)) {
            if ($('mlz-handoff-status')) {
              $('mlz-handoff-status').textContent = 'Handoff blocked: enter a valid AVD Workload target subscription ID above (or configure approved subscriptions).';
            }
            return;
          }
          const mergedApproved = Array.from(new Set([...(Array.isArray(binding.approvedSubscriptions) ? binding.approvedSubscriptions : []), resolvedTargetSub]));
          const merged = D.mergeCafBindings(binding, state.cafStampBinding, {
            isLab: Boolean(binding.isLab),
            approvedSubscriptions: mergedApproved,
            location: cfg.location,
          });
          state.cafOrgBinding = binding;
          state.config.isLab = Boolean(binding.isLab);
          state.config.subscriptionId = resolvedTargetSub;
          state.config.approvedSubscriptionsText = mergedApproved.join(', ');
          state.config.tenantId = binding.tenantId;
          state.config.cloud = cfg.cloud;
          state.config.location = cfg.location;
          state.config.vnetMode = 'new';
          state.config.defaultRouting = 'nva';
          const pr = binding.platformReferences || {};
          if (pr.hubVnetResourceId) state.config.hubVnetResourceId = pr.hubVnetResourceId;
          if (pr.nvaIpAddress) state.config.nvaIpAddress = pr.nvaIpAddress;
          if (Array.isArray(pr.hubDnsServers) && pr.hubDnsServers.length > 0) {
            state.config.customDnsServersText = pr.hubDnsServers.join(', ');
          }
          if (pr.existingLogAnalyticsWorkspaceResourceId) {
            state.config.existingLogAnalyticsWorkspaceResourceId = pr.existingLogAnalyticsWorkspaceResourceId;
          }
          if (typeof pr.virtualNetworkGatewayOnHub === 'boolean') {
            state.config.virtualNetworkGatewayOnHub = pr.virtualNetworkGatewayOnHub;
          }
          if (pr.privateDnsZoneResourceIds && typeof pr.privateDnsZoneResourceIds === 'object') {
            state.config.existingPrivateDnsZoneResourceIds = pr.privateDnsZoneResourceIds;
          }
          if (Array.isArray(merged.readOnlyPlatformSubscriptions) && merged.readOnlyPlatformSubscriptions.length > 0) {
            state.config.readOnlyPlatformSubscriptionsText = merged.readOnlyPlatformSubscriptions.join(', ');
          }
          if (binding.privateDnsZonesSubscription) {
            state.config.privateDnsZonesSubscriptionId = binding.privateDnsZonesSubscription.subscriptionId;
          }
          if (binding.monitoringSubscription) {
            state.config.monitoringSubscriptionId = binding.monitoringSubscription.subscriptionId;
          }
          if ($('mlz-handoff-status')) $('mlz-handoff-status').textContent = 'Loaded MissionLZ C37 binding into AVD Workload Step 0 (in-memory only).';
          renderCafPreview(merged);
          syncFormFromState();
          setMode('avd');
          goToStep(0);
          renderAll();
        } catch (err) {
          if ($('mlz-handoff-status')) $('mlz-handoff-status').textContent = `Handoff blocked: ${err.message}`;
        }
      });
    }

    // Wipe ALL sensitive/CAF form fields, MissionLZ state, file inputs, status previews, blob URLs, and in-memory state on pagehide.
    const wipeTransientState = () => {
      [
        'cfg-sub', 'cfg-tenant', 'cfg-approved-subs', 'cfg-existing-vnet', 'cfg-subnet-id',
        'cfg-nva-ip', 'cfg-hub-vnet-id', 'cfg-custom-dns-servers',
        'cfg-appgroups', 'cfg-kv-name', 'cfg-kv-admin-user', 'cfg-kv-admin-pass',
        'cfg-identifier', 'cfg-vmprefix', 'cfg-runid',
        'cfg-caf-workload', 'cfg-caf-env', 'cfg-caf-req-tags', 'cfg-caf-tags', 'cfg-rg-overrides',
        'cfg-mon-sub', 'cfg-dns-sub', 'cfg-ro-subs', 'cfg-audit-retention', 'cfg-ingestion-gb',
        'paste-preflight', 'paste-networking', 'paste-shared', 'paste-hostpool', 'paste-cleanup',
        'mlz-tenant', 'mlz-hub-sub', 'mlz-ops-sub', 'mlz-svcs-sub', 'mlz-id-sub',
        'mlz-adds-domain', 'mlz-vpn-ip', 'mlz-vpn-prefixes', 'mlz-paste-output', 'mlz-avd-target-sub',
        'report-desc', 'report-terms', 'report-preview',
      ].forEach((id) => {
        const el = $(id);
        if (!el) return;
        if ('value' in el) el.value = '';
        else el.textContent = '';
      });
      if ($('cfg-include-avd-bypass')) $('cfg-include-avd-bypass').checked = false;
      if ($('mlz-confirm-lab-handoff')) $('mlz-confirm-lab-handoff').checked = false;
      if ($('mlz-consent')) $('mlz-consent').checked = false;
      if ($('cfg-caf-delimiter')) $('cfg-caf-delimiter').value = '__unset__';
      if ($('cfg-host-placement')) $('cfg-host-placement').value = 'azure';
      ['intake-file', 'state-load-file', 'caf-org-file', 'caf-stamp-file', 'workload-plan-file'].forEach((id) => {
        const el = $(id);
        if (el) el.value = '';
      });
      [
        'intake-file-name', 'intake-error', 'caf-org-file-name', 'caf-stamp-file-name',
        'caf-error', 'caf-config-error', 'workload-plan-file-name', 'workload-plan-error',
        'workload-plan-export-status', 'state-status', 'handoff-status', 'handoff-preview',
        'byo-handoff-status', 'byo-handoff-preview', 'byo-l3-error',
        'cli-config-status', 'report-status', 'report-warnings',
        'mlz-config-status', 'mlz-paste-status', 'mlz-handoff-status', 'mlz-cost-missing-error',
        'mlz-lab-hub-sub-display',
      ].forEach((id) => {
        const el = $(id);
        if (el) el.textContent = '';
      });
      [
        'intake-kv', 'caf-kv', 'workload-plan-kv', 'workload-plan-badges', 'workload-plan-cohorts',
        'workload-plan-seed-select', 'teardown-inventory', 'byo-billing-list', 'byo-teardown-list',
        'byo-arc-checklist', 'byo-learn-links', 'reply-preflight', 'reply-networking', 'reply-shared',
        'reply-hostpool', 'reply-cleanup', 'mlz-cost-rows', 'mlz-cost-callouts',
      ].forEach((id) => {
        const el = $(id);
        if (el) clearEl(el);
      });
      if ($('workload-plan-seed-select')) $('workload-plan-seed-select').value = '';
      ['intake-preview', 'caf-preview', 'workload-plan-preview', 'workload-plan-seed-wrap', 'byo-handoff-panel', 'byo-l3-error', 'reply-preflight', 'reply-networking', 'reply-shared', 'reply-hostpool', 'reply-cleanup', 'mlz-lab-handoff-notice'].forEach((id) => {
        const el = $(id);
        if (el) el.classList.add('hidden');
      });
      [
        'cmd-preflight', 'cmd-resume-3', 'cmd-resume-4', 'cmd-resume-5', 'cmd-networking',
        'cmd-shared', 'cmd-hostpool', 'cmd-teardown',
        'mlz-cmd-preflight', 'mlz-cmd-deploy-local', 'mlz-cmd-deploy-cloudshell',
        'mlz-cmd-pause', 'mlz-cmd-resume', 'mlz-cmd-teardown-dry', 'mlz-cmd-teardown-exec',
      ].forEach((id) => {
        const el = $(id);
        if (el) el.textContent = '';
      });

      workloadPlanImportSeq += 1;
      revokeAllBlobUrls();
      state.intake = null;
      state.workloadPlan = null;
      state.workloadPlanMeta = null;
      state.workloadPlanComputeMeter = null;
      state.selectedWorkloadSeedIndex = null;
      verifiedRegionSlices = Object.create(null);
      verifiedRegionSlicePromises = Object.create(null);
      state.cafOrgBinding = null;
      state.cafStampBinding = null;
      state.mlzDiscovered = {};
      state.mlzConfig = createInitialMlzConfig();
      state.outputs = D.normalizeOutputs({});
      state.stageStates = { predeploy: null, networking: null, sharedServices: null, deploy: null, cleanup: null };
      state.unknownCeilings = {};
      state.config.hostPlacement = 'azure';
      state.config.connectivity = 'connected';
      state.config.profileStorageType = '';
      state.config.subscriptionId = '';
      state.config.tenantId = '';
      state.config.approvedSubscriptionsText = '';
      state.config.existingVnetResourceId = '';
      state.config.virtualMachineSubnetResourceId = '';
      state.config.nvaIpAddress = '';
      state.config.hubVnetResourceId = '';
      state.config.customDnsServersText = '';
      state.config.includeAvdBypassRoutes = false;
      state.config.virtualNetworkGatewayOnHub = undefined;
      state.config.existingLogAnalyticsWorkspaceResourceId = '';
      state.config.existingPrivateDnsZoneResourceIds = null;
      state.config.appGroupSecurityGroupsText = '';
      state.config.keyVaultName = '';
      state.config.kvAdminUserSecret = '';
      state.config.kvAdminPassSecret = '';
      state.config.identifier = 'avdlab';
      state.config.virtualMachineNamePrefix = 'avdl';
      state.config.labRunId = 'lab-001';
      state.config.cafWorkload = '';
      state.config.cafEnv = '';
      state.config.cafDelimiter = '__unset__';
      state.config.cafRequiredTagKeysText = '';
      state.config.cafTagsText = '';
      state.config.cafRgOverridesText = '';
      state.config.monitoringSubscriptionId = '';
      state.config.privateDnsZonesSubscriptionId = '';
      state.config.readOnlyPlatformSubscriptionsText = '';
      state.config.auditRetentionDays = '';
      state.config.estimatedMonthlyIngestionGb = '';
      setMode('avd');
    };

    window.addEventListener('pagehide', wipeTransientState);
    window.addEventListener('pageshow', (event) => {
      if (event.persisted) {
        workloadPlanImportSeq += 1;
        catalogVerifyPromise = null;
        verifiedRetailPrices = null;
        verifiedRegionSlices = Object.create(null);
        verifiedRegionSlicePromises = Object.create(null);
        ensureVerifiedRetailPrices()
          .then(() => ensureVerifiedSliceForConfig(buildCoreConfig()))
          .then(() => renderAll())
          .catch(() => renderAll());
        syncFormFromState();
        renderAll();
      }
    });

    // Legacy portal reference sanity
    if (!LEGACY_PORTAL_URL) return;
  }

  $('pinned-sha-label').textContent = (DATA.snapshot && DATA.snapshot.ref) || D.PINNED_SHA;
  updatePublicHostBanner();
  syncFormFromState();
  bindEvents();
  renderAll();
  ensureVerifiedRetailPrices()
    .then(() => ensureVerifiedSliceForConfig(buildCoreConfig()))
    .then(() => renderAll())
    .catch(() => renderAll());
})();
