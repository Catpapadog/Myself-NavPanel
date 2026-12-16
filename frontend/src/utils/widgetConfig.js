export const DEFAULT_STATS_WIDGET_CONFIG = Object.freeze({
  refresh_interval: 10,
})

export const REFRESH_INTERVAL_OPTIONS = [
  { value: 0, label: '手动刷新' },
  { value: 5, label: '5 秒' },
  { value: 10, label: '10 秒' },
  { value: 30, label: '30 秒' },
]

/**
 * Safely parse item.widget_config JSON string.
 * Falls back to { refresh_interval: 10 } on empty string, malformed JSON, or invalid fields.
 */
export function parseStatsWidgetConfig(raw) {
  if (!raw || typeof raw !== 'string') {
    return { ...DEFAULT_STATS_WIDGET_CONFIG }
  }
  try {
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return { ...DEFAULT_STATS_WIDGET_CONFIG }
    }
    const rawInterval = parsed.refresh_interval
    const hasValidType =
      typeof rawInterval === 'number' ||
      (typeof rawInterval === 'string' && rawInterval.trim() !== '')
    const interval = hasValidType ? Number(rawInterval) : NaN
    if (!Number.isFinite(interval) || interval < 0) {
      return { ...DEFAULT_STATS_WIDGET_CONFIG }
    }
    return {
      refresh_interval: interval,
    }
  } catch {
    return { ...DEFAULT_STATS_WIDGET_CONFIG }
  }
}
