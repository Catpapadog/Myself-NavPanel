import { computed, ref } from 'vue'
import {
  detectAutoNetworkMode,
  getEffectiveRemoteHost,
  normalizeHost,
  resolveServiceUrl,
} from '../utils/networkMode'

const SESSION_OVERRIDE_KEY = 'catpapadog-navpanel-network-mode-override'

function readSessionOverride() {
  try {
    const raw = sessionStorage.getItem(SESSION_OVERRIDE_KEY)
    return raw === 'lan' || raw === 'remote' ? raw : null
  } catch {
    return null
  }
}

function writeSessionOverride(mode) {
  try {
    if (mode === 'lan' || mode === 'remote') {
      sessionStorage.setItem(SESSION_OVERRIDE_KEY, mode)
    } else {
      sessionStorage.removeItem(SESSION_OVERRIDE_KEY)
    }
  } catch {
    // Ignore privacy mode / storage errors
  }
}

/**
 * Manages LAN / Remote (Tailscale) network mode detection, session-scoped manual toggle,
 * and memoized per-card URL resolution so search/hover never re-runs URL parsing.
 */
export function useNetworkMode({ settings, items }) {
  const currentHostname =
    typeof window !== 'undefined' ? normalizeHost(window.location.hostname) : ''

  const manualOverride = ref(readSessionOverride())

  const autoMode = computed(() =>
    detectAutoNetworkMode({
      currentHostname,
      lanHost: settings.value?.lan_host || '',
      remoteHost: settings.value?.remote_host || '',
    })
  )

  const networkMode = computed(() => manualOverride.value || autoMode.value)
  const isAutoDetected = computed(() => manualOverride.value === null)

  const effectiveRemoteHost = computed(() =>
    getEffectiveRemoteHost({
      currentHostname,
      lanHost: settings.value?.lan_host || '',
      remoteHost: settings.value?.remote_host || '',
    })
  )

  // Memoized Map<itemId, resolvedUrl>: recomputes only when items, mode, or host settings change
  const resolvedUrlMap = computed(() => {
    const map = new Map()
    const mode = networkMode.value
    const lanHost = settings.value?.lan_host || ''
    const remoteHost = settings.value?.remote_host || ''

    for (const item of items.value || []) {
      if ((item.card_type || 'service') !== 'service') continue
      map.set(
        item.id,
        resolveServiceUrl(item, {
          mode,
          lanHost,
          remoteHost,
          currentHostname,
        })
      )
    }
    return map
  })

  function getResolvedUrl(item) {
    if (!item) return ''
    return resolvedUrlMap.value.get(item.id) ?? item.url ?? ''
  }

  function toggleNetworkMode() {
    const nextMode = networkMode.value === 'remote' ? 'lan' : 'remote'
    if (nextMode === autoMode.value) {
      manualOverride.value = null
      writeSessionOverride(null)
    } else {
      manualOverride.value = nextMode
      writeSessionOverride(nextMode)
    }
    return nextMode
  }

  return {
    currentHostname,
    autoMode,
    networkMode,
    isAutoDetected,
    effectiveRemoteHost,
    resolvedUrlMap,
    getResolvedUrl,
    toggleNetworkMode,
  }
}
