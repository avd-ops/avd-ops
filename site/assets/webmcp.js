/* avd-ops WebMCP browser tool registration for https://avd-ops.app/ (hub and customizer).
   Registers read-only discovery and adopter-theme CSS generation tools using window.toolManager
   with document.modelContext fallback. Makes zero network requests.
   Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. */
import {
  PALETTE_PRESETS,
  FONT_PRESETS,
  resolveThemeTokens,
  evaluatePaletteContrast,
  generateAdopterCss,
} from './customizer-core.js';

const DEFAULT_PORTALS = [
  { prefix: '/deploy/', title: 'Deploy', repo: 'avd-ops', summary: 'Zero-credential Azure/FederalAVD paste-back deployment stepper (Cloud Shell first, spend gate, and multi-RG teardown).' },
  { prefix: '/assess/', title: 'Assess', repo: 'avd-current-state', summary: 'Inspect a Contoso sample estate across Entra, Intune, M365, Azure, and Power Platform.' },
  { prefix: '/interrogate/', title: 'Interrogate', repo: 'avd-current-state', summary: 'Run the zero-LLM deterministic AVD design interrogation workbench (WebCrypto SHA-256 verified rule pack).' },
  { prefix: '/status/', title: 'Status', repo: 'avd-current-state', summary: 'View the redacted five-plane estate status dashboard on static sample data.' },
  { prefix: '/benchmark/', title: 'Benchmark', repo: 'avd-benchmark', summary: 'Explore Tier 1 AVD benchmark profiles and reference corpus results.' },
  { prefix: '/linecheck/', title: 'Linecheck', repo: 'avd-ops', summary: 'Run the browser-only network reachability, RTT, jitter, and download check.' },
  { prefix: '/workbench/', title: 'AVD Workbench', repo: 'avd-swarm', summary: 'Single-pane-of-glass AVD operations workbench (0-token-first posture, plan & gate, and evidence views).' },
  { prefix: '/customizer/', title: 'Customizer', repo: 'avd-ops', summary: 'Customize color palettes, typography pairings, and brand marks, then export adopter-theme.css.' },
];

const HEX_RE = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;
const LABEL_RE = /^[\w .,&+:()/-]*$/;
const MAX_LABEL_LEN = 80;
const PRESET_IDS = new Set(PALETTE_PRESETS.map((p) => p.id));
const FONT_IDS = new Set(FONT_PRESETS.map((f) => f.id));

function validateCustomizerInput(input) {
  if (input === undefined || input === null) return {};
  if (typeof input !== 'object' || Array.isArray(input)) throw new Error('Input must be an object.');
  const out = {};
  if (input.presetId !== undefined) {
    if (typeof input.presetId !== 'string' || !PRESET_IDS.has(input.presetId)) throw new Error('Invalid presetId.');
    out.presetId = input.presetId;
  }
  if (input.fontId !== undefined) {
    if (typeof input.fontId !== 'string' || !FONT_IDS.has(input.fontId)) throw new Error('Invalid fontId.');
    out.fontId = input.fontId;
  }
  for (const key of ['lightAccent', 'darkAccent', 'brand', 'shell']) {
    if (input[key] === undefined) continue;
    if (typeof input[key] !== 'string' || input[key].length > 7 || !HEX_RE.test(input[key])) {
      throw new Error(`Invalid hex color for ${key}.`);
    }
    out[key] = input[key];
  }
  for (const key of ['wordmark', 'tagline']) {
    if (input[key] === undefined) continue;
    if (typeof input[key] !== 'string' || input[key].length > MAX_LABEL_LEN || !LABEL_RE.test(input[key])) {
      throw new Error(`Invalid characters or length for ${key}.`);
    }
    out[key] = input[key];
  }
  return out;
}

function buildTools({ portals = DEFAULT_PORTALS, includeCustomizer = false } = {}) {
  const tools = [
    {
      name: 'list_demo_portals',
      title: 'List avd-ops Demo Portals',
      description: 'List the zero-auth static Contoso demo portals hosted on avd-ops.app.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      outputSchema: {
        type: 'object',
        properties: {
          mode: { type: 'string' },
          portals: { type: 'array', items: { type: 'object' } },
        },
        required: ['mode', 'portals'],
      },
      annotations: { readOnlyHint: true, openWorldHint: false },
      execute: async () => ({
        mode: 'static-sample',
        portals: portals.map((p) => ({
          url: `https://avd-ops.app${p.prefix}`,
          title: p.title,
          repo: `https://github.com/avd-ops/${p.repo}`,
          summary: p.summary,
        })),
      }),
    },
    {
      name: 'get_site_discovery',
      title: 'Get avd-ops Discovery URLs',
      description: 'Return canonical machine-readable discovery endpoints for avd-ops.app and avd-ops.dev.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      outputSchema: {
        type: 'object',
        properties: {
          app: { type: 'object' },
          docs: { type: 'object' },
        },
        required: ['app', 'docs'],
      },
      annotations: { readOnlyHint: true, openWorldHint: false },
      execute: async () => ({
        app: {
          origin: 'https://avd-ops.app',
          llmsTxt: 'https://avd-ops.app/llms.txt',
          markdown: 'https://avd-ops.app/index.md',
          aiCatalog: 'https://avd-ops.app/.well-known/ai-catalog.json',
          agentSkills: 'https://avd-ops.app/.well-known/agent-skills/index.json',
          sitemap: 'https://avd-ops.app/sitemap.xml',
        },
        docs: {
          origin: 'https://avd-ops.dev',
          llmsTxt: 'https://avd-ops.dev/llms.txt',
          llmsFullTxt: 'https://avd-ops.dev/llms-full.txt',
          markdown: 'https://avd-ops.dev/index.md',
          aiCatalog: 'https://avd-ops.dev/.well-known/ai-catalog.json',
          agentSkills: 'https://avd-ops.dev/.well-known/agent-skills/index.json',
          sitemap: 'https://avd-ops.dev/sitemap.xml',
        },
      }),
    },
  ];

  if (includeCustomizer) {
    tools.push(
      {
        name: 'list_theme_presets',
        title: 'List Adopter Theme Presets',
        description: 'Return curated WCAG AA color palette presets and zero-CDN font pairings for adopter-theme.css.',
        inputSchema: { type: 'object', properties: {}, additionalProperties: false },
        outputSchema: {
          type: 'object',
          properties: {
            palettes: { type: 'array', items: { type: 'object' } },
            fonts: { type: 'array', items: { type: 'object' } },
          },
          required: ['palettes', 'fonts'],
        },
        annotations: { readOnlyHint: true, openWorldHint: false },
        execute: async () => ({
          palettes: PALETTE_PRESETS.map((p) => ({
            id: p.id,
            name: p.name,
            lightAccent: p.light.accent,
            darkAccent: p.dark.accent,
            brand: p.light.brand,
          })),
          fonts: FONT_PRESETS.map((f) => ({
            id: f.id,
            name: f.name,
          })),
        }),
      },
      {
        name: 'generate_adopter_theme_css',
        title: 'Generate adopter-theme.css',
        description: 'Generate token-only adopter-theme.css and WCAG AA contrast results for an avd-ops fork or portal.',
        inputSchema: {
          type: 'object',
          properties: {
            presetId: { type: 'string', enum: PALETTE_PRESETS.map((p) => p.id), description: 'Palette preset id (e.g., teal, cobalt, slate, forest, amber).' },
            fontId: { type: 'string', enum: FONT_PRESETS.map((f) => f.id), description: 'Font pairing id (e.g., grotesk-inter, grotesk-plex, system-sans).' },
            lightAccent: { type: 'string', maxLength: 7, pattern: '^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', description: 'Optional custom light-mode --accent hex color.' },
            darkAccent: { type: 'string', maxLength: 7, pattern: '^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', description: 'Optional custom dark-mode --accent hex color.' },
            brand: { type: 'string', maxLength: 7, pattern: '^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', description: 'Optional custom --brand hex color.' },
            shell: { type: 'string', maxLength: 7, pattern: '^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', description: 'Optional custom --shell hex color.' },
            wordmark: { type: 'string', maxLength: MAX_LABEL_LEN, pattern: '^[\\w .,&+:()/-]*$', description: 'Optional brand wordmark label.' },
            tagline: { type: 'string', maxLength: MAX_LABEL_LEN, pattern: '^[\\w .,&+:()/-]*$', description: 'Optional brand tagline label.' },
          },
          additionalProperties: false,
        },
        outputSchema: {
          type: 'object',
          properties: {
            css: { type: 'string' },
            contrast: { type: 'object' },
          },
          required: ['css', 'contrast'],
        },
        annotations: { readOnlyHint: true, openWorldHint: false },
        execute: async (input = {}) => {
          const safeInput = validateCustomizerInput(input);
          const config = {
            presetId: safeInput.presetId || PALETTE_PRESETS[0].id,
            fontId: safeInput.fontId || FONT_PRESETS[0].id,
            ...(safeInput.lightAccent ? { lightAccent: safeInput.lightAccent } : {}),
            ...(safeInput.darkAccent ? { darkAccent: safeInput.darkAccent } : {}),
            ...(safeInput.brand ? { brand: safeInput.brand } : {}),
            ...(safeInput.shell ? { shell: safeInput.shell } : {}),
            ...(safeInput.wordmark ? { wordmark: safeInput.wordmark } : {}),
            ...(safeInput.tagline ? { tagline: safeInput.tagline } : {}),
          };
          const resolved = resolveThemeTokens(config);
          return {
            css: generateAdopterCss(config),
            contrast: evaluatePaletteContrast(resolved),
          };
        },
      }
    );
  }

  return tools;
}

export function registerAvdOpsWebMcpTools({
  win = typeof window !== 'undefined' ? window : undefined,
  doc = typeof document !== 'undefined' ? document : undefined,
  portals = DEFAULT_PORTALS,
  includeCustomizer,
} = {}) {
  const hasToolManager = typeof win?.toolManager?.registerTool === 'function';
  const hasModelContext = typeof doc?.modelContext?.registerTool === 'function';
  if (!hasToolManager && !hasModelContext) {
    return { registered: [], api: 'none' };
  }

  const shouldIncludeCustomizer = typeof includeCustomizer === 'boolean'
    ? includeCustomizer
    : Boolean(doc?.getElementById?.('customizer-panel'));

  const controller = new AbortController();
  if (typeof win?.addEventListener === 'function') {
    win.addEventListener('pagehide', () => controller.abort(), { once: true });
  }

  const tools = buildTools({ portals, includeCustomizer: shouldIncludeCustomizer });
  const registered = [];
  for (const tool of tools) {
    if (hasToolManager) {
      win.toolManager.registerTool(
        {
          name: tool.name,
          naturalLanguageProperties: {
            title: tool.title,
            description: tool.description,
            inputSchema: tool.inputSchema,
            outputSchema: tool.outputSchema,
            annotations: tool.annotations,
          },
          execute: tool.execute,
        },
        { signal: controller.signal }
      );
    } else {
      doc.modelContext.registerTool(
        {
          name: tool.name,
          title: tool.title,
          description: tool.description,
          inputSchema: tool.inputSchema,
          annotations: tool.annotations,
          execute: tool.execute,
        },
        { signal: controller.signal }
      );
    }
    registered.push(tool.name);
  }

  return { registered, api: hasToolManager ? 'toolManager' : 'modelContext', controller };
}

if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  registerAvdOpsWebMcpTools();
}
