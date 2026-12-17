import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api } from '../api'

const sharedStatus = ref(null)
const sharedRefreshing = ref(false)

const subscribers = new Map()
let pollTimer = null
let activeIntervalSec = null
let inFlightPromise = null
let visibilityListening = false

export async function fetchSystemStatus(force = false) {
  if (!force && inFlightPromise) return inFlightPromise
  sharedRefreshing.value = true
  const currentPromise = api
    .getSystemStatus(force)
    .then((res) => {
      sharedStatus.value = res || null
      return sharedStatus.value
    })
    .catch(() => sharedStatus.value)
    .finally(() => {
      if (inFlightPromise === currentPromise) {
        inFlightPromise = null
        sharedRefreshing.value = false
      }
    })
  inFlightPromise = currentPromise
  return currentPromise
}

function stopSharedTimer() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
  activeIntervalSec = null
}

function getEffectiveIntervalSec() {
  if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
    return 0
  }
  let minSec = Infinity
  for (const sub of subscribers.values()) {
    if (!sub.paused && sub.intervalSec > 0 && sub.intervalSec < minSec) {
      minSec = sub.intervalSec
    }
  }
  return Number.isFinite(minSec) ? minSec : 0
}

function reconcilePolling(forceRestart = false) {
  const nextSec = getEffectiveIntervalSec()
  if (nextSec <= 0) {
    stopSharedTimer()
    return
  }
  if (!forceRestart && pollTimer !== null && activeIntervalSec === nextSec) {
    return
  }
  stopSharedTimer()
  activeIntervalSec = nextSec
  pollTimer = window.setInterval(() => {
    fetchSystemStatus()
  }, nextSec * 1000)
}

function hasAnyActiveAutoSubscriber() {
  for (const sub of subscribers.values()) {
    if (!sub.paused && sub.intervalSec > 0) return true
  }
  return false
}

function hasAnyActiveSubscriber() {
  for (const sub of subscribers.values()) {
    if (!sub.paused) return true
  }
  return false
}

function handleVisibilityChange() {
  if (document.visibilityState === 'hidden') {
    stopSharedTimer()
  } else if (hasAnyActiveAutoSubscriber() || (hasAnyActiveSubscriber() && sharedStatus.value === null)) {
    fetchSystemStatus()
    reconcilePolling()
  } else {
    reconcilePolling()
  }
}

function ensureVisibilityListener() {
  if (!visibilityListening && typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', handleVisibilityChange)
    visibilityListening = true
  }
}

function cleanupVisibilityListenerIfUnused() {
  if (visibilityListening && subscribers.size === 0 && typeof document !== 'undefined') {
    document.removeEventListener('visibilitychange', handleVisibilityChange)
    visibilityListening = false
  }
}

export function useSystemStatus({ intervalSec, paused, preview }) {
  const token = Symbol('system-status-sub')

  function syncSubscription() {
    if (preview.value) return
    ensureVisibilityListener()
    subscribers.set(token, {
      intervalSec: Number(intervalSec.value) || 0,
      paused: Boolean(paused.value),
    })
    reconcilePolling()
  }

  async function manualRefresh() {
    if (preview.value) return
    await fetchSystemStatus(true)
    reconcilePolling(true)
  }

  watch(intervalSec, () => {
    syncSubscription()
  })

  watch(paused, (isPaused, wasPaused) => {
    syncSubscription()
    if (
      wasPaused &&
      !isPaused &&
      !preview.value &&
      document.visibilityState !== 'hidden' &&
      (Number(intervalSec.value) > 0 || sharedStatus.value === null)
    ) {
      fetchSystemStatus()
    }
  })

  onMounted(() => {
    if (preview.value) return
    ensureVisibilityListener()
    syncSubscription()
    if (!paused.value && document.visibilityState !== 'hidden') {
      fetchSystemStatus()
    }
  })

  onBeforeUnmount(() => {
    if (subscribers.delete(token)) {
      reconcilePolling()
      cleanupVisibilityListenerIfUnused()
    }
  })

  return {
    status: sharedStatus,
    refreshing: sharedRefreshing,
    manualRefresh,
  }
}
