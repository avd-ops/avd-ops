// Strict HTTPS origin validation and environment override helpers for self-hosted builds (ADR 0080).
// Defaults to https://avd-ops.dev and https://avd-ops.app when AVD_OPS_SITE_ORIGIN / AVD_OPS_APP_ORIGIN are unset.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.

export const DEFAULT_SITE_ORIGIN = 'https://avd-ops.dev';
export const DEFAULT_APP_ORIGIN = 'https://avd-ops.app';

const DNS_HOSTNAME_RE = /^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;

export function parseHttpsOrigin(raw, fallback) {
  if (raw === undefined || raw === null || String(raw).trim() === '') {
    return new URL(fallback).origin;
  }
  const str = String(raw);
  let parsed;
  try {
    parsed = new URL(str);
  } catch {
    throw new Error(`Invalid HTTPS origin: ${str}`);
  }
  if (
    parsed.protocol !== 'https:'
    || parsed.origin !== str
    || parsed.username !== ''
    || parsed.password !== ''
    || !DNS_HOSTNAME_RE.test(parsed.hostname)
  ) {
    throw new Error(`Origin must be a bare HTTPS DNS origin without path, query, hash, or credentials: ${str}`);
  }
  return parsed.origin;
}

export function getSiteOrigins(env = process.env) {
  const siteOrigin = parseHttpsOrigin(env?.AVD_OPS_SITE_ORIGIN, DEFAULT_SITE_ORIGIN);
  const appOrigin = parseHttpsOrigin(env?.AVD_OPS_APP_ORIGIN, DEFAULT_APP_ORIGIN);
  return {
    siteOrigin,
    appOrigin,
    siteHost: new URL(siteOrigin).hostname,
  };
}
