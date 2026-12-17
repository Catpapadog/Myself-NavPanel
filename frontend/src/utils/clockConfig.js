export const DEFAULT_CLOCK_CONFIG = {
  style: 'flip',
  wallpaperType: 'preset', // 'preset' | 'image'
  wallpaperPreset: 'aurora',
  wallpaperUrl: '',
  overlayOpacity: 32, // 0 - 85 (%)
  backgroundBlur: 0, // 0 - 24 (px)
  use24Hour: true,
  showSeconds: true,
  showDate: true,
  showSiteBadge: true,
  clockScale: 'lg', // 'sm' | 'md' | 'lg' | 'xl'
  accentColor: '#FFFFFF',
  burnInProtection: false,
  keepAwake: true,
}

export const CLOCK_STYLES = [
  {
    id: 'flip',
    name: '机械翻页',
    desc: '经典 Fliqlo 立体翻页',
  },
  {
    id: 'minimal',
    name: '极简大字',
    desc: '通透居中数字时钟',
  },
  {
    id: 'stacked',
    name: '堆叠海报',
    desc: '双行锁屏艺术排版',
  },
  {
    id: 'analog',
    name: '瑞士表盘',
    desc: '极简工业指针模拟表',
  },
  {
    id: 'neon',
    name: '赛博霓虹',
    desc: '发光数码与秒级进度',
  },
  {
    id: 'ring',
    name: '玻璃环表',
    desc: '双轨光环时间仪表',
  },
]

export const CLOCK_SCALES = [
  { id: 'sm', label: '小', factor: 0.78 },
  { id: 'md', label: '中', factor: 0.9 },
  { id: 'lg', label: '大', factor: 1.0 },
  { id: 'xl', label: '超大', factor: 1.16 },
]

export const CLOCK_ACCENTS = [
  { id: '#FFFFFF', label: '纯净白', swatch: '#FFFFFF' },
  { id: '#60A5FA', label: '冰川蓝', swatch: '#60A5FA' },
  { id: '#FBBF24', label: '琥珀金', swatch: '#FBBF24' },
  { id: '#34D399', label: '翡翠青', swatch: '#34D399' },
  { id: '#F472B6', label: '暮光粉', swatch: '#F472B6' },
  { id: '#FB923C', label: '珊瑚橙', swatch: '#FB923C' },
]

export const WALLPAPER_PRESETS = [
  {
    id: 'oled',
    name: '纯黑 OLED',
    isLight: false,
    className: 'clock-bg-oled',
    previewStyle: { background: '#050507' },
  },
  {
    id: 'aurora',
    name: '午夜极光',
    isLight: false,
    className: 'clock-bg-aurora',
    previewStyle: {
      background:
        'radial-gradient(circle at 20% 20%, rgba(56, 189, 248, 0.55), transparent 55%), radial-gradient(circle at 80% 75%, rgba(139, 92, 246, 0.55), transparent 55%), linear-gradient(135deg, #070B19 0%, #0F172A 55%, #121026 100%)',
    },
  },
  {
    id: 'sunset',
    name: '日落余晖',
    isLight: false,
    className: 'clock-bg-sunset',
    previewStyle: {
      background:
        'radial-gradient(circle at 25% 25%, rgba(251, 146, 60, 0.55), transparent 55%), radial-gradient(circle at 78% 72%, rgba(236, 72, 153, 0.45), transparent 55%), linear-gradient(135deg, #1A0B14 0%, #2B1222 50%, #120B1C 100%)',
    },
  },
  {
    id: 'ocean',
    name: '深海静谧',
    isLight: false,
    className: 'clock-bg-ocean',
    previewStyle: {
      background:
        'radial-gradient(circle at 30% 20%, rgba(14, 165, 233, 0.45), transparent 55%), radial-gradient(circle at 75% 80%, rgba(20, 184, 166, 0.4), transparent 55%), linear-gradient(145deg, #04131E 0%, #072030 55%, #040D16 100%)',
    },
  },
  {
    id: 'forest',
    name: '森林薄雾',
    isLight: false,
    className: 'clock-bg-forest',
    previewStyle: {
      background:
        'radial-gradient(circle at 22% 28%, rgba(16, 185, 129, 0.4), transparent 58%), radial-gradient(circle at 78% 74%, rgba(101, 163, 13, 0.3), transparent 55%), linear-gradient(145deg, #06130E 0%, #0C1F17 55%, #050B08 100%)',
    },
  },
  {
    id: 'nebula',
    name: '深空星尘',
    isLight: false,
    className: 'clock-bg-nebula',
    previewStyle: {
      background:
        'radial-gradient(circle at 50% 25%, rgba(99, 102, 241, 0.42), transparent 58%), radial-gradient(circle at 80% 80%, rgba(236, 72, 153, 0.28), transparent 50%), #070712',
    },
  },
  {
    id: 'grid',
    name: '极客网格',
    isLight: false,
    className: 'clock-bg-grid',
    previewStyle: {
      backgroundColor: '#0B0D12',
      backgroundImage:
        'linear-gradient(rgba(255,255,255,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.08) 1px, transparent 1px)',
      backgroundSize: '12px 12px',
    },
  },
  {
    id: 'paper',
    name: '暖纸极简',
    isLight: true,
    className: 'clock-bg-paper',
    previewStyle: {
      background:
        'radial-gradient(circle at 20% 20%, rgba(255, 255, 255, 0.9), transparent 55%), linear-gradient(145deg, #F6F4EF 0%, #ECE8DF 100%)',
    },
  },
]

const VALID_STYLES = new Set(CLOCK_STYLES.map((s) => s.id))
const VALID_PRESETS = new Set(WALLPAPER_PRESETS.map((p) => p.id))
const VALID_SCALES = new Set(CLOCK_SCALES.map((s) => s.id))

function clampNumber(val, min, max, fallback) {
  const n = Number(val)
  if (!Number.isFinite(n)) return fallback
  return Math.min(max, Math.max(min, Math.round(n)))
}

export function sanitizeWallpaperUrl(raw) {
  if (typeof raw !== 'string') return ''
  const trimmed = raw.trim()
  if (!trimmed || trimmed.length > 2048) return ''
  if (/[\u0000-\u001F\u007F]/.test(trimmed)) return ''
  // Allow same-origin absolute path (e.g. /uploads/wallpapers/...) but disallow protocol-relative //
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) {
    return trimmed
  }
  try {
    const parsed = new URL(trimmed)
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return parsed.href
    }
  } catch {
    return ''
  }
  return ''
}

export function parseClockConfig(raw) {
  let parsed = {}
  if (typeof raw === 'string' && raw.trim()) {
    try {
      const obj = JSON.parse(raw)
      if (obj && typeof obj === 'object') parsed = obj
    } catch {
      parsed = {}
    }
  } else if (raw && typeof raw === 'object') {
    parsed = raw
  }

  const style = VALID_STYLES.has(parsed.style) ? parsed.style : DEFAULT_CLOCK_CONFIG.style
  const wallpaperType = parsed.wallpaperType === 'image' ? 'image' : 'preset'
  const wallpaperPreset = VALID_PRESETS.has(parsed.wallpaperPreset)
    ? parsed.wallpaperPreset
    : DEFAULT_CLOCK_CONFIG.wallpaperPreset
  const wallpaperUrl = sanitizeWallpaperUrl(parsed.wallpaperUrl)
  const clockScale = VALID_SCALES.has(parsed.clockScale)
    ? parsed.clockScale
    : DEFAULT_CLOCK_CONFIG.clockScale
  const accentColor =
    typeof parsed.accentColor === 'string' && /^#[0-9A-Fa-f]{6}$/.test(parsed.accentColor)
      ? parsed.accentColor
      : DEFAULT_CLOCK_CONFIG.accentColor

  return {
    style,
    wallpaperType,
    wallpaperPreset,
    wallpaperUrl,
    overlayOpacity: clampNumber(parsed.overlayOpacity, 0, 85, DEFAULT_CLOCK_CONFIG.overlayOpacity),
    backgroundBlur: clampNumber(parsed.backgroundBlur, 0, 24, DEFAULT_CLOCK_CONFIG.backgroundBlur),
    use24Hour: parsed.use24Hour !== undefined ? Boolean(parsed.use24Hour) : DEFAULT_CLOCK_CONFIG.use24Hour,
    showSeconds:
      parsed.showSeconds !== undefined ? Boolean(parsed.showSeconds) : DEFAULT_CLOCK_CONFIG.showSeconds,
    showDate: parsed.showDate !== undefined ? Boolean(parsed.showDate) : DEFAULT_CLOCK_CONFIG.showDate,
    showSiteBadge:
      parsed.showSiteBadge !== undefined
        ? Boolean(parsed.showSiteBadge)
        : DEFAULT_CLOCK_CONFIG.showSiteBadge,
    clockScale,
    accentColor,
    burnInProtection:
      parsed.burnInProtection !== undefined
        ? Boolean(parsed.burnInProtection)
        : DEFAULT_CLOCK_CONFIG.burnInProtection,
    keepAwake: parsed.keepAwake !== undefined ? Boolean(parsed.keepAwake) : DEFAULT_CLOCK_CONFIG.keepAwake,
  }
}

export function serializeClockConfig(config) {
  return JSON.stringify(parseClockConfig(config))
}

export function getPresetById(id) {
  return WALLPAPER_PRESETS.find((p) => p.id === id) || WALLPAPER_PRESETS[1]
}

export function getScaleFactor(scaleId) {
  return CLOCK_SCALES.find((s) => s.id === scaleId)?.factor || 1.0
}
