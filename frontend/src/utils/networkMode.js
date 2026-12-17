/**
 * Pure URL & network environment utilities for LAN / Remote (Tailscale) switching.
 * Zero Vue or DOM mutation side effects so it stays decoupled and fast.
 */

export function isSafeHttpUrl(rawUrl) {
  const trimmed = String(rawUrl || '').trim()
  if (!trimmed || /[\u0000-\u001F\u007F]/.test(trimmed)) return false
  try {
    const parsed = new URL(trimmed)
    return (
      (parsed.protocol === 'http:' || parsed.protocol === 'https:') &&
      Boolean(parsed.hostname)
    )
  } catch {
    return false
  }
}

const VALID_HOSTNAME_RE = /^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$/
const VALID_IPV6_RE = /^[0-9a-f:.]+$/

/**
 * Extract a normalized lowercase hostname without brackets, scheme, port, or path.
 * Accepts plain IP/domain ("192.168.1.10"), host:port, bare IPv6, or full URLs.
 */
export function normalizeHost(raw) {
  const trimmed = String(raw || '').trim()
  if (!trimmed || /[\u0000-\u001F\u007F]/.test(trimmed)) return ''

  let candidate = trimmed
  if (!candidate.includes('://')) {
    // Wrap bare IPv6 (multiple colons without brackets) before URL parsing
    if (!candidate.startsWith('[') && (candidate.match(/:/g) || []).length >= 2) {
      candidate = `http://[${candidate}]`
    } else {
      candidate = `http://${candidate}`
    }
  }

  try {
    const parsed = new URL(candidate)
    const host = (parsed.hostname || '').trim().toLowerCase().replace(/^\[|\]$/g, '')
    if (!host) return ''
    if (host.includes(':')) {
      return VALID_IPV6_RE.test(host) ? host : ''
    }
    if (host.includes('..') || !VALID_HOSTNAME_RE.test(host)) {
      return ''
    }
    return host
  } catch {
    return ''
  }
}

function parseIpv4Octets(hostname) {
  const parts = hostname.split('.')
  if (parts.length !== 4) return null
  const nums = []
  for (const part of parts) {
    if (!/^\d{1,3}$/.test(part)) return null
    const n = Number(part)
    if (n < 0 || n > 255) return null
    nums.push(n)
  }
  return nums
}

/**
 * Detect Tailscale CGNAT IPv4 (100.64.0.0/10), MagicDNS (*.ts.net), or Tailscale IPv6 ULA.
 */
export function isTailscaleHost(rawHostname) {
  const host = normalizeHost(rawHostname)
  if (!host) return false
  if (host.endsWith('.ts.net')) return true
  if (host.startsWith('fd7a:115c:a1e0:')) return true

  const octets = parseIpv4Octets(host)
  if (octets) {
    return octets[0] === 100 && octets[1] >= 64 && octets[1] <= 127
  }
  return false
}

/**
 * Detect standard private LAN / loopback hosts (excluding Tailscale ranges).
 */
export function isLanOrLocalHost(rawHostname) {
  const host = normalizeHost(rawHostname)
  if (!host) return true
  if (isTailscaleHost(host)) return false

  if (
    host === 'localhost' ||
    host === '::1' ||
    host.endsWith('.local') ||
    host.endsWith('.lan') ||
    host.endsWith('.home') ||
    host.endsWith('.internal')
  ) {
    return true
  }

  if (host.startsWith('fe80:') || host.startsWith('fc') || host.startsWith('fd')) {
    return true
  }

  const octets = parseIpv4Octets(host)
  if (octets) {
    const [a, b] = octets
    if (a === 127 || a === 10) return true
    if (a === 192 && b === 168) return true
    if (a === 172 && b >= 16 && b <= 31) return true
    if (a === 169 && b === 254) return true
    return false
  }

  // Single-label local hostname without dot or colon (e.g. "synology")
  if (!host.includes('.') && !host.includes(':')) {
    return true
  }

  return false
}

/**
 * Determine the automatic network mode from the current browser hostname and settings.
 */
export function detectAutoNetworkMode({ currentHostname = '', lanHost = '', remoteHost = '' } = {}) {
  const current = normalizeHost(currentHostname)
  const lan = normalizeHost(lanHost)
  const remote = normalizeHost(remoteHost)

  if (!current) return 'lan'
  if (lan && current === lan) return 'lan'
  if (remote && current === remote) return 'remote'
  if (isTailscaleHost(current)) return 'remote'
  if (isLanOrLocalHost(current)) return 'lan'
  return 'remote'
}

/**
 * Compute the effective remote host used for global LAN->Remote host replacement.
 * Falls back to current browser hostname when remoteHost is left empty and current != lanHost.
 */
export function getEffectiveRemoteHost({ currentHostname = '', lanHost = '', remoteHost = '' } = {}) {
  const explicitRemote = normalizeHost(remoteHost)
  if (explicitRemote) return explicitRemote

  const current = normalizeHost(currentHostname)
  const lan = normalizeHost(lanHost)
  if (current && current !== lan && current !== 'localhost' && current !== '127.0.0.1' && current !== '::1') {
    return current
  }
  return ''
}

/**
 * Resolve the effective URL for a service card under the given network mode:
 * - LAN mode: always returns item.url
 * - Remote mode:
 *   1. Prefer item.alt_url when explicitly configured
 *   2. Otherwise if item.url host matches lanHost, rewrite host -> effectiveRemoteHost (preserving port/path/query)
 *   3. Fallback to item.url
 */
export function resolveServiceUrl(
  item,
  { mode = 'lan', lanHost = '', remoteHost = '', currentHostname = '' } = {}
) {
  if (!item || (item.card_type || 'service') !== 'service') return ''
  const baseUrl = String(item.url || '').trim()
  if (!baseUrl) return ''

  if (mode !== 'remote') {
    return baseUrl
  }

  const altUrl = String(item.alt_url || '').trim()
  if (altUrl && isSafeHttpUrl(altUrl)) {
    return altUrl
  }

  const normalizedLan = normalizeHost(lanHost)
  if (!normalizedLan) {
    return baseUrl
  }

  const targetHost = getEffectiveRemoteHost({ currentHostname, lanHost: normalizedLan, remoteHost })
  if (!targetHost || targetHost === normalizedLan) {
    return baseUrl
  }

  try {
    const parsed = new URL(baseUrl)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return baseUrl
    }
    const itemHost = normalizeHost(parsed.hostname)
    if (itemHost !== normalizedLan) {
      return baseUrl
    }
    parsed.hostname = targetHost.includes(':') ? `[${targetHost}]` : targetHost
    return parsed.href
  } catch {
    return baseUrl
  }
}
