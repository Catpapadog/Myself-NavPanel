<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Image as ImageIcon,
  Link2,
  Loader2,
  Maximize,
  Minimize,
  Monitor,
  Palette,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-vue-next'
import { api } from '../api'
import FlipDigitCard from './FlipDigitCard.vue'
import {
  CLOCK_ACCENTS,
  CLOCK_SCALES,
  CLOCK_STYLES,
  getPresetById,
  getScaleFactor,
  parseClockConfig,
  sanitizeWallpaperUrl,
  serializeClockConfig,
  WALLPAPER_PRESETS,
} from '../utils/clockConfig'

const props = defineProps({
  open: { type: Boolean, default: false },
  siteTitle: { type: String, default: 'BentoNAS' },
  rawConfig: { type: String, default: '' },
})

const emit = defineEmits(['close', 'save-config', 'notify'])

const containerRef = ref(null)
const fileInputRef = ref(null)

const config = reactive(parseClockConfig(props.rawConfig))
const now = ref(new Date())
const settingsOpen = ref(false)
const hudVisible = ref(true)
const isFullscreen = ref(false)
const styleToast = ref('')
const burnOffset = reactive({ x: 0, y: 0 })

// Wallpaper management state
const uploadedWallpapers = ref([])
const loadingWallpapers = ref(false)
const uploadingWallpaper = ref(false)
const customUrlInput = ref('')
const imageLoadError = ref(false)
const savingIndicator = ref(false)

let clockTimer = null
let hudTimer = null
let saveTimer = null
let savingHideTimer = null
let styleToastTimer = null
let burnInTimer = null
let wakeLockSentinel = null
let wakeLockRequestSeq = 0
let lastSavedSerialized = ''
let previousBodyOverflow = ''

const activePreset = computed(() => getPresetById(config.wallpaperPreset))
const isUsingImage = computed(() => config.wallpaperType === 'image' && Boolean(config.wallpaperUrl) && !imageLoadError.value)
const isLightSurface = computed(() => !isUsingImage.value && activePreset.value.isLight)

const effectiveTextColor = computed(() => {
  if (isLightSurface.value && config.accentColor.toUpperCase() === '#FFFFFF') {
    return '#111827'
  }
  return config.accentColor
})

const secondaryTextColor = computed(() =>
  isLightSurface.value ? 'rgba(15, 23, 42, 0.58)' : 'rgba(255, 255, 255, 0.68)'
)

const mutedSurfaceBg = computed(() =>
  isLightSurface.value ? 'rgba(15, 23, 42, 0.06)' : 'rgba(255, 255, 255, 0.08)'
)

const mutedSurfaceBorder = computed(() =>
  isLightSurface.value ? 'rgba(15, 23, 42, 0.12)' : 'rgba(255, 255, 255, 0.14)'
)

const scaleFactor = computed(() => getScaleFactor(config.clockScale))

const stageTransformStyle = computed(() => ({
  transform: `translate3d(${burnOffset.x}px, ${burnOffset.y}px, 0) scale(${scaleFactor.value})`,
}))

const imageLayerStyle = computed(() => ({
  filter: config.backgroundBlur > 0 ? `blur(${config.backgroundBlur}px)` : 'none',
  transform: config.backgroundBlur > 0 ? 'scale(1.07)' : 'scale(1)',
}))

const overlayLayerStyle = computed(() => {
  const alpha = (config.overlayOpacity / 100).toFixed(2)
  if (isLightSurface.value) {
    return { backgroundColor: `rgba(15, 23, 42, ${((config.overlayOpacity / 100) * 0.55).toFixed(2)})` }
  }
  return { backgroundColor: `rgba(4, 6, 12, ${alpha})` }
})

// Time parts
const rawHours = computed(() => now.value.getHours())
const displayHours = computed(() => {
  const h = rawHours.value
  if (config.use24Hour) return String(h).padStart(2, '0')
  const h12 = h % 12 || 12
  return String(h12).padStart(2, '0')
})
const displayMinutes = computed(() => String(now.value.getMinutes()).padStart(2, '0'))
const displaySeconds = computed(() => String(now.value.getSeconds()).padStart(2, '0'))
const meridiem = computed(() => (config.use24Hour ? '' : rawHours.value >= 12 ? 'PM' : 'AM'))

const formattedDateFull = computed(() => {
  const d = now.value
  const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 · ${weekdays[d.getDay()]}`
})

const formattedDateShort = computed(() => {
  const d = now.value
  const weekdays = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${m}/${day} · ${weekdays[d.getDay()]}`
})

// Smooth angles for Analog & Ring clocks
const smoothSeconds = computed(() => now.value.getSeconds() + now.value.getMilliseconds() / 1000)
const smoothMinutes = computed(() => now.value.getMinutes() + smoothSeconds.value / 60)
const smoothHours = computed(() => (now.value.getHours() % 12) + smoothMinutes.value / 60)

const analogSecondDeg = computed(() => smoothSeconds.value * 6)
const analogMinuteDeg = computed(() => smoothMinutes.value * 6)
const analogHourDeg = computed(() => smoothHours.value * 30)

const ANALOG_TICKS = Array.from({ length: 60 }, (_, i) => ({
  index: i,
  major: i % 5 === 0,
  angle: i * 6,
}))

const RING_OUTER_R = 148
const RING_OUTER_C = 2 * Math.PI * RING_OUTER_R
const RING_INNER_R = 132
const RING_INNER_C = 2 * Math.PI * RING_INNER_R

const ringSecondOffset = computed(() => RING_OUTER_C * (1 - smoothSeconds.value / 60))
const ringMinuteOffset = computed(() => RING_INNER_C * (1 - smoothMinutes.value / 60))
const neonSecondProgress = computed(() => `${((smoothSeconds.value / 60) * 100).toFixed(2)}%`)

const neonGlowStyle = computed(() => {
  const color = effectiveTextColor.value
  if (isLightSurface.value) {
    return { color }
  }
  return {
    color,
    textShadow: `0 0 18px ${color}66, 0 0 42px ${color}33`,
  }
})

// Sync config from parent props when opened or updated externally
function syncFromProps() {
  const parsed = parseClockConfig(props.rawConfig)
  Object.assign(config, parsed)
  customUrlInput.value = parsed.wallpaperUrl
  lastSavedSerialized = serializeClockConfig(parsed)
  imageLoadError.value = false
}

function flushPendingSave() {
  if (saveTimer) {
    window.clearTimeout(saveTimer)
    saveTimer = null
  }
  const serialized = serializeClockConfig(config)
  if (serialized === lastSavedSerialized) return
  lastSavedSerialized = serialized
  emit('save-config', serialized)
  savingIndicator.value = false
}

function scheduleSave() {
  const serialized = serializeClockConfig(config)
  if (serialized === lastSavedSerialized) return
  savingIndicator.value = true
  if (saveTimer) window.clearTimeout(saveTimer)
  if (savingHideTimer) window.clearTimeout(savingHideTimer)
  saveTimer = window.setTimeout(() => {
    saveTimer = null
    const latest = serializeClockConfig(config)
    if (latest !== lastSavedSerialized) {
      lastSavedSerialized = latest
      emit('save-config', latest)
    }
    savingHideTimer = window.setTimeout(() => {
      savingIndicator.value = false
      savingHideTimer = null
    }, 450)
  }, 320)
}

function updateConfig(patch) {
  Object.assign(config, patch)
  scheduleSave()
}

function showStyleBanner(styleName) {
  styleToast.value = styleName
  if (styleToastTimer) window.clearTimeout(styleToastTimer)
  styleToastTimer = window.setTimeout(() => {
    styleToast.value = ''
  }, 1500)
}

function selectStyle(styleId, notifyBanner = false) {
  if (config.style === styleId) return
  updateConfig({ style: styleId })
  if (notifyBanner) {
    const found = CLOCK_STYLES.find((s) => s.id === styleId)
    if (found) showStyleBanner(found.name)
  }
}

function cycleStyle(delta) {
  const idx = CLOCK_STYLES.findIndex((s) => s.id === config.style)
  const nextIdx = (idx + delta + CLOCK_STYLES.length) % CLOCK_STYLES.length
  selectStyle(CLOCK_STYLES[nextIdx].id, true)
}

// Wallpaper helpers
async function fetchWallpapers() {
  loadingWallpapers.value = true
  try {
    const res = await api.listWallpapers()
    uploadedWallpapers.value = Array.isArray(res?.items) ? res.items : []
  } catch {
    uploadedWallpapers.value = []
  } finally {
    loadingWallpapers.value = false
  }
}

function selectPreset(presetId) {
  imageLoadError.value = false
  updateConfig({ wallpaperType: 'preset', wallpaperPreset: presetId })
}

function applyCustomImageUrl() {
  const raw = customUrlInput.value.trim()
  if (!raw) {
    updateConfig({ wallpaperType: 'preset', wallpaperUrl: '' })
    return
  }
  const safeUrl = sanitizeWallpaperUrl(raw)
  if (!safeUrl) {
    emit('notify', { text: '请输入有效的 http://、https:// 或站内 / 开头图片地址', type: 'error' })
    return
  }
  customUrlInput.value = safeUrl
  imageLoadError.value = false
  updateConfig({ wallpaperType: 'image', wallpaperUrl: safeUrl })
}

function selectUploadedWallpaper(url) {
  customUrlInput.value = url
  imageLoadError.value = false
  updateConfig({ wallpaperType: 'image', wallpaperUrl: url })
}

async function handleWallpaperFileChange(e) {
  const file = e.target.files?.[0]
  if (fileInputRef.value) fileInputRef.value.value = ''
  if (!file) return

  uploadingWallpaper.value = true
  try {
    const res = await api.uploadWallpaper(file)
    if (res?.wallpaper_url) {
      customUrlInput.value = res.wallpaper_url
      imageLoadError.value = false
      updateConfig({ wallpaperType: 'image', wallpaperUrl: res.wallpaper_url })
      await fetchWallpapers()
      emit('notify', { text: '壁纸上传成功并已应用', type: 'success' })
    }
  } catch (err) {
    emit('notify', { text: err.message || '壁纸上传失败', type: 'error' })
  } finally {
    uploadingWallpaper.value = false
  }
}

async function handleDeleteWallpaper(item) {
  try {
    await api.deleteWallpaper(item.filename)
    uploadedWallpapers.value = uploadedWallpapers.value.filter((w) => w.filename !== item.filename)
    if (config.wallpaperUrl === item.url) {
      customUrlInput.value = ''
      updateConfig({ wallpaperType: 'preset', wallpaperUrl: '' })
    }
    emit('notify', { text: '已删除本地壁纸', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '删除壁纸失败', type: 'error' })
  }
}

function handleWallpaperLoad() {
  imageLoadError.value = false
}

function handleWallpaperError() {
  if (config.wallpaperType === 'image' && config.wallpaperUrl) {
    imageLoadError.value = true
  }
}

watch(
  () => [config.wallpaperType, config.wallpaperUrl],
  () => {
    imageLoadError.value = false
  }
)

// HUD auto-hide
function revealHud() {
  hudVisible.value = true
  if (hudTimer) window.clearTimeout(hudTimer)
  if (!settingsOpen.value) {
    hudTimer = window.setTimeout(() => {
      if (!settingsOpen.value) {
        hudVisible.value = false
      }
    }, 3200)
  }
}

watch(settingsOpen, (isOpen) => {
  if (isOpen) {
    hudVisible.value = true
    if (hudTimer) window.clearTimeout(hudTimer)
  } else {
    revealHud()
  }
})

// Fullscreen API helpers
function syncFullscreenState() {
  isFullscreen.value = Boolean(document.fullscreenElement)
}

async function toggleFullscreen() {
  try {
    if (!document.fullscreenElement) {
      const target = document.documentElement || containerRef.value
      if (target?.requestFullscreen) {
        await target.requestFullscreen()
      }
    } else if (document.exitFullscreen) {
      await document.exitFullscreen()
    }
  } catch {
    // Browser may restrict fullscreen in certain contexts; ignore gracefully
  }
}

async function handleExit() {
  flushPendingSave()
  settingsOpen.value = false
  if (document.fullscreenElement && document.exitFullscreen) {
    try {
      await document.exitFullscreen()
    } catch {
      // ignore
    }
  }
  emit('close')
}

// Wake Lock API (guarded against async races & duplicate locks)
async function acquireWakeLock() {
  if (!props.open || !config.keepAwake) return
  if (typeof navigator === 'undefined' || !navigator.wakeLock?.request) return
  if (wakeLockSentinel && !wakeLockSentinel.released) return

  const reqId = ++wakeLockRequestSeq
  try {
    const sentinel = await navigator.wakeLock.request('screen')
    if (reqId !== wakeLockRequestSeq || !props.open || !config.keepAwake) {
      try {
        await sentinel.release()
      } catch {
        // ignore
      }
      return
    }
    sentinel.addEventListener('release', () => {
      if (wakeLockSentinel === sentinel) {
        wakeLockSentinel = null
      }
    })
    wakeLockSentinel = sentinel
  } catch {
    if (reqId === wakeLockRequestSeq) {
      wakeLockSentinel = null
    }
  }
}

async function releaseWakeLock() {
  wakeLockRequestSeq++
  const current = wakeLockSentinel
  wakeLockSentinel = null
  if (current && !current.released) {
    try {
      await current.release()
    } catch {
      // ignore
    }
  }
}

function handleVisibilityChange() {
  if (document.visibilityState === 'visible' && props.open && config.keepAwake) {
    acquireWakeLock()
  }
}

watch(
  () => config.keepAwake,
  (enabled) => {
    if (!props.open) return
    if (enabled) acquireWakeLock()
    else releaseWakeLock()
  }
)

// Burn-in protection drift
function startBurnInTimer() {
  stopBurnInTimer()
  if (!config.burnInProtection) {
    burnOffset.x = 0
    burnOffset.y = 0
    return
  }
  burnInTimer = window.setInterval(() => {
    burnOffset.x = Math.round((Math.random() - 0.5) * 28)
    burnOffset.y = Math.round((Math.random() - 0.5) * 24)
  }, 45000)
}

function stopBurnInTimer() {
  if (burnInTimer) {
    window.clearInterval(burnInTimer)
    burnInTimer = null
  }
}

watch(
  () => config.burnInProtection,
  () => {
    if (props.open) startBurnInTimer()
  }
)

// Clock tick management (higher frame cadence only for smooth sweep styles)
function startClockTimer() {
  stopClockTimer()
  const needsSmoothTick = ['analog', 'ring', 'neon'].includes(config.style)
  const interval = needsSmoothTick ? 100 : 250
  now.value = new Date()
  clockTimer = window.setInterval(() => {
    now.value = new Date()
  }, interval)
}

function stopClockTimer() {
  if (clockTimer) {
    window.clearInterval(clockTimer)
    clockTimer = null
  }
}

watch(
  () => config.style,
  () => {
    if (props.open) startClockTimer()
  }
)

// Keyboard shortcuts while screensaver is open
function handleKeydown(e) {
  if (!props.open || e.isComposing) return
  const activeTag = document.activeElement?.tagName?.toLowerCase()
  const isTyping = activeTag === 'input' || activeTag === 'textarea' || activeTag === 'select'

  if (e.key === 'Escape') {
    e.preventDefault()
    if (settingsOpen.value) {
      settingsOpen.value = false
    } else {
      handleExit()
    }
    return
  }

  if (isTyping) return

  if (e.key === 'f' || e.key === 'F') {
    e.preventDefault()
    toggleFullscreen()
  } else if (e.key === 's' || e.key === 'S') {
    e.preventDefault()
    settingsOpen.value = !settingsOpen.value
  } else if (e.key === 'ArrowRight') {
    e.preventDefault()
    cycleStyle(1)
  } else if (e.key === 'ArrowLeft') {
    e.preventDefault()
    cycleStyle(-1)
  }
}

// Lifecycle when `open` changes
watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      syncFromProps()
      settingsOpen.value = false
      startClockTimer()
      startBurnInTimer()
      acquireWakeLock()
      revealHud()
      fetchWallpapers()
      previousBodyOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
    } else {
      flushPendingSave()
      stopClockTimer()
      stopBurnInTimer()
      releaseWakeLock()
      if (hudTimer) window.clearTimeout(hudTimer)
      document.body.style.overflow = previousBodyOverflow
    }
  }
)

watch(
  () => props.rawConfig,
  () => {
    if (!props.open) syncFromProps()
  }
)

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  document.addEventListener('fullscreenchange', syncFullscreenState)
  document.addEventListener('visibilitychange', handleVisibilityChange)
  if (props.open) {
    syncFromProps()
    startClockTimer()
    startBurnInTimer()
    acquireWakeLock()
    revealHud()
    fetchWallpapers()
    previousBodyOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
  }
})

onBeforeUnmount(() => {
  flushPendingSave()
  window.removeEventListener('keydown', handleKeydown)
  document.removeEventListener('fullscreenchange', syncFullscreenState)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  stopClockTimer()
  stopBurnInTimer()
  releaseWakeLock()
  if (hudTimer) window.clearTimeout(hudTimer)
  if (saveTimer) window.clearTimeout(saveTimer)
  if (savingHideTimer) window.clearTimeout(savingHideTimer)
  if (styleToastTimer) window.clearTimeout(styleToastTimer)
  if (props.open) {
    document.body.style.overflow = previousBodyOverflow
  }
})
</script>

<template>
  <Teleport to="body">
    <Transition name="screensaver-fade">
      <div
        v-if="open"
        ref="containerRef"
        role="dialog"
        aria-modal="true"
        aria-label="全屏电子时钟屏保"
        class="fixed inset-0 z-50 overflow-hidden select-none flex items-center justify-center"
        :class="[
          !hudVisible && !settingsOpen ? 'cursor-none' : 'cursor-default',
          activePreset.className,
        ]"
        @mousemove="revealHud"
        @pointerdown="revealHud"
        @dblclick.self="toggleFullscreen"
      >
        <!-- Layer 1: Custom Wallpaper Image (native <img> prevents CSS url() injection & double requests) -->
        <img
          v-if="config.wallpaperType === 'image' && config.wallpaperUrl && !imageLoadError"
          :src="config.wallpaperUrl"
          alt=""
          class="absolute inset-0 w-full h-full object-cover transition-all duration-500 pointer-events-none"
          :style="imageLayerStyle"
          aria-hidden="true"
          @load="handleWallpaperLoad"
          @error="handleWallpaperError"
        />

        <!-- Layer 2: Adjustable Contrast Overlay -->
        <div
          class="absolute inset-0 transition-colors duration-300 pointer-events-none"
          :style="overlayLayerStyle"
          aria-hidden="true"
        />

        <!-- Optional Subtle Top-Left Site Badge -->
        <div
          v-if="config.showSiteBadge"
          class="absolute top-6 left-7 z-10 flex items-center gap-2 px-3 py-1.5 rounded-full backdrop-blur-md transition-opacity duration-500 pointer-events-none"
          :style="{
            backgroundColor: mutedSurfaceBg,
            border: `1px solid ${mutedSurfaceBorder}`,
            color: secondaryTextColor,
          }"
        >
          <span
            class="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.8)]"
            aria-hidden="true"
          />
          <span class="text-xs font-medium tracking-wider">{{ siteTitle || 'BentoNAS' }}</span>
        </div>

        <!-- Style Switch Toast Indicator -->
        <Transition name="hud-fade">
          <div
            v-if="styleToast"
            class="absolute top-6 left-1/2 -translate-x-1/2 z-20 px-4 py-1.5 rounded-full bg-black/65 text-white text-xs font-medium tracking-wide backdrop-blur-md border border-white/15 shadow-xl pointer-events-none"
          >
            {{ styleToast }}
          </div>
        </Transition>

        <!-- Layer 3: Clock Display Stage -->
        <main
          class="relative z-10 flex flex-col items-center justify-center px-6 max-w-full transition-transform duration-[2000ms] ease-in-out"
          :style="stageTransformStyle"
          @dblclick.stop="toggleFullscreen"
        >
          <!-- Style 1: Mechanical Flip Clock -->
          <div v-if="config.style === 'flip'" class="flex flex-col items-center gap-7">
            <div class="flex items-center justify-center gap-2.5 sm:gap-5 md:gap-6">
              <FlipDigitCard
                :value="displayHours"
                :triple="config.showSeconds"
                :light-surface="isLightSurface"
                :accent-color="effectiveTextColor"
                :badge="meridiem"
              />
              <FlipDigitCard
                :value="displayMinutes"
                :triple="config.showSeconds"
                :light-surface="isLightSurface"
                :accent-color="effectiveTextColor"
              />
              <FlipDigitCard
                v-if="config.showSeconds"
                :value="displaySeconds"
                :triple="config.showSeconds"
                :light-surface="isLightSurface"
                :accent-color="effectiveTextColor"
              />
            </div>

            <div
              v-if="config.showDate"
              class="text-sm sm:text-base md:text-lg font-medium tracking-[0.14em] tabular-nums"
              :style="{ color: secondaryTextColor }"
            >
              {{ formattedDateFull }}
            </div>
          </div>

          <!-- Style 2: Ultra Minimal Digital (Apple StandBy inspired) -->
          <div v-else-if="config.style === 'minimal'" class="flex flex-col items-center gap-5">
            <div
              v-if="config.showDate"
              class="text-sm sm:text-lg md:text-xl font-medium tracking-[0.16em] uppercase"
              :style="{ color: secondaryTextColor }"
            >
              {{ formattedDateFull }}
            </div>

            <div
              class="flex items-center justify-center font-bold tracking-tight tabular-nums leading-none"
              :class="
                config.showSeconds
                  ? 'text-[clamp(3.1rem,13.5vw,11.2rem)]'
                  : 'text-[clamp(4.8rem,18vw,14rem)]'
              "
              :style="{ color: effectiveTextColor }"
            >
              <span>{{ displayHours }}</span>
              <span
                class="inline-flex items-center justify-center mx-1 sm:mx-2.5 leading-none -translate-y-[0.07em] clock-colon-pulse"
                aria-hidden="true"
              >
                :
              </span>
              <span>{{ displayMinutes }}</span>
              <template v-if="config.showSeconds">
                <span
                  class="inline-flex items-center justify-center mx-1 sm:mx-2.5 leading-none -translate-y-[0.07em] clock-colon-pulse"
                  aria-hidden="true"
                >
                  :
                </span>
                <span>{{ displaySeconds }}</span>
              </template>
              <span
                v-if="meridiem"
                class="text-[0.22em] font-semibold ml-3 sm:ml-5 tracking-widest opacity-65 self-end mb-[0.55em]"
              >
                {{ meridiem }}
              </span>
            </div>
          </div>

          <!-- Style 3: Editorial Stacked Poster -->
          <div
            v-else-if="config.style === 'stacked'"
            class="flex flex-col sm:flex-row items-center gap-6 sm:gap-10"
          >
            <div
              class="flex flex-col items-center leading-[0.86] font-black tracking-tighter tabular-nums"
              :class="
                config.showSeconds
                  ? 'text-[clamp(4.4rem,16vh,9.6rem)]'
                  : 'text-[clamp(6.2rem,22vmin,14.5rem)]'
              "
              :style="{ color: effectiveTextColor }"
            >
              <span>{{ displayHours }}</span>
              <span class="opacity-85">{{ displayMinutes }}</span>
              <span v-if="config.showSeconds" class="opacity-70">{{ displaySeconds }}</span>
            </div>

            <div
              v-if="meridiem || config.showDate"
              class="flex sm:flex-col items-center sm:items-start gap-4 sm:gap-5 sm:pl-8 sm:border-l"
              :style="{ borderColor: mutedSurfaceBorder }"
            >
              <div v-if="meridiem" class="text-sm sm:text-base font-bold tracking-[0.25em]" :style="{ color: secondaryTextColor }">
                {{ meridiem }}
              </div>

              <div
                v-if="config.showDate"
                class="flex flex-col items-center sm:items-start gap-1"
                :style="{ color: secondaryTextColor }"
              >
                <span class="text-xs sm:text-sm font-semibold tracking-[0.2em]">
                  {{ formattedDateShort }}
                </span>
                <span class="text-xs sm:text-sm opacity-80">
                  {{ formattedDateFull }}
                </span>
              </div>
            </div>
          </div>

          <!-- Style 4: Swiss Minimalist Analog Dial -->
          <div v-else-if="config.style === 'analog'" class="flex flex-col items-center gap-6">
            <div
              class="relative w-[clamp(240px,42vmin,390px)] h-[clamp(240px,42vmin,390px)] rounded-full backdrop-blur-md shadow-2xl flex items-center justify-center"
              :style="{
                backgroundColor: isLightSurface ? 'rgba(255, 255, 255, 0.78)' : 'rgba(15, 17, 24, 0.55)',
                border: `1.5px solid ${mutedSurfaceBorder}`,
              }"
            >
              <svg viewBox="0 0 240 240" class="w-full h-full">
                <!-- 60 Dial Ticks -->
                <line
                  v-for="tick in ANALOG_TICKS"
                  :key="tick.index"
                  x1="120"
                  :y1="tick.major ? 14 : 18"
                  x2="120"
                  :y2="tick.major ? 29 : 24"
                  :stroke="effectiveTextColor"
                  :stroke-width="tick.major ? 2.6 : 1.1"
                  :stroke-opacity="tick.major ? 0.9 : 0.35"
                  stroke-linecap="round"
                  :transform="`rotate(${tick.angle} 120 120)`"
                />

                <!-- Hour Hand -->
                <line
                  x1="120"
                  y1="134"
                  x2="120"
                  y2="64"
                  :stroke="effectiveTextColor"
                  stroke-width="5.5"
                  stroke-linecap="round"
                  :transform="`rotate(${analogHourDeg} 120 120)`"
                />

                <!-- Minute Hand -->
                <line
                  x1="120"
                  y1="138"
                  x2="120"
                  y2="38"
                  :stroke="effectiveTextColor"
                  stroke-width="3.6"
                  stroke-linecap="round"
                  :transform="`rotate(${analogMinuteDeg} 120 120)`"
                />

                <!-- Second Hand (Swiss Red Accent) -->
                <g v-if="config.showSeconds" :transform="`rotate(${analogSecondDeg} 120 120)`">
                  <line
                    x1="120"
                    y1="146"
                    x2="120"
                    y2="28"
                    stroke="#EF4444"
                    stroke-width="1.8"
                    stroke-linecap="round"
                  />
                  <circle cx="120" cy="40" r="3.4" fill="#EF4444" />
                </g>

                <!-- Center Pivot -->
                <circle cx="120" cy="120" r="5.5" :fill="effectiveTextColor" />
                <circle cx="120" cy="120" r="2.2" fill="#EF4444" />
              </svg>
            </div>

            <div class="flex flex-col items-center gap-1.5">
              <div
                class="inline-flex items-center text-xl sm:text-2xl font-semibold tracking-[0.14em] tabular-nums leading-none"
                :style="{ color: effectiveTextColor }"
              >
                <span>{{ displayHours }}</span>
                <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
                <span>{{ displayMinutes }}</span>
                <template v-if="config.showSeconds">
                  <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
                  <span>{{ displaySeconds }}</span>
                </template>
                <span v-if="meridiem" class="text-xs ml-2 opacity-65">{{ meridiem }}</span>
              </div>
              <div
                v-if="config.showDate"
                class="text-xs sm:text-sm tracking-[0.14em]"
                :style="{ color: secondaryTextColor }"
              >
                {{ formattedDateFull }}
              </div>
            </div>
          </div>

          <!-- Style 5: Cyber Neon Digital -->
          <div v-else-if="config.style === 'neon'" class="flex flex-col items-center gap-6">
            <div
              class="px-6 sm:px-12 py-6 sm:py-9 rounded-3xl backdrop-blur-md flex flex-col items-center gap-5"
              :style="{
                backgroundColor: isLightSurface ? 'rgba(255,255,255,0.68)' : 'rgba(8, 10, 18, 0.56)',
                border: `1px solid ${mutedSurfaceBorder}`,
                boxShadow: isLightSurface
                  ? '0 24px 60px -24px rgba(15,23,42,0.18)'
                  : `0 0 60px -20px ${effectiveTextColor}44, inset 0 1px 0 rgba(255,255,255,0.08)`,
              }"
            >
              <div
                class="font-mono font-bold tracking-wider tabular-nums leading-none flex items-center justify-center"
                :class="
                  config.showSeconds
                    ? 'text-[clamp(2.3rem,10.2vw,8rem)]'
                    : 'text-[clamp(3.6rem,13vw,9.5rem)]'
                "
                :style="neonGlowStyle"
              >
                <span>{{ displayHours }}</span>
                <span
                  class="inline-flex items-center justify-center mx-1 sm:mx-2 leading-none -translate-y-[0.07em] clock-colon-pulse"
                  aria-hidden="true"
                >
                  :
                </span>
                <span>{{ displayMinutes }}</span>
                <template v-if="config.showSeconds">
                  <span
                    class="inline-flex items-center justify-center mx-1 sm:mx-2 leading-none -translate-y-[0.07em] clock-colon-pulse"
                    aria-hidden="true"
                  >
                    :
                  </span>
                  <span>{{ displaySeconds }}</span>
                </template>
                <span v-if="meridiem" class="text-[0.26em] ml-3 opacity-75 self-end mb-[0.45em]">{{ meridiem }}</span>
              </div>

              <!-- Real-time 60-Second Smooth Progress Bar -->
              <div class="w-full space-y-2">
                <div
                  class="w-full h-1.5 rounded-full overflow-hidden"
                  :style="{ backgroundColor: mutedSurfaceBg }"
                >
                  <div
                    class="h-full rounded-full"
                    :class="smoothSeconds < 0.25 ? '' : 'transition-[width] duration-100 ease-linear'"
                    :style="{
                      width: neonSecondProgress,
                      backgroundColor: effectiveTextColor,
                      boxShadow: isLightSurface ? 'none' : `0 0 14px ${effectiveTextColor}`,
                    }"
                  />
                </div>
                <div
                  v-if="config.showDate"
                  class="flex items-center justify-between text-xs sm:text-sm font-mono tracking-widest"
                  :style="{ color: secondaryTextColor }"
                >
                  <span>{{ formattedDateFull }}</span>
                  <span class="opacity-70">{{ displaySeconds }} / 60s</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Style 6: Glass Orbital Ring -->
          <div v-else-if="config.style === 'ring'" class="flex flex-col items-center">
            <div
              class="relative w-[clamp(270px,48vmin,430px)] h-[clamp(270px,48vmin,430px)] rounded-full backdrop-blur-xl flex items-center justify-center shadow-2xl"
              :style="{
                backgroundColor: isLightSurface ? 'rgba(255, 255, 255, 0.72)' : 'rgba(12, 15, 24, 0.5)',
                border: `1px solid ${mutedSurfaceBorder}`,
              }"
            >
              <svg viewBox="0 0 340 340" class="absolute inset-0 w-full h-full -rotate-90">
                <!-- Outer Track (Seconds) -->
                <circle
                  cx="170"
                  cy="170"
                  :r="RING_OUTER_R"
                  fill="none"
                  :stroke="effectiveTextColor"
                  stroke-opacity="0.12"
                  stroke-width="4"
                />
                <circle
                  v-if="config.showSeconds"
                  cx="170"
                  cy="170"
                  :r="RING_OUTER_R"
                  fill="none"
                  :stroke="effectiveTextColor"
                  stroke-width="4.5"
                  stroke-linecap="round"
                  :stroke-dasharray="RING_OUTER_C"
                  :stroke-dashoffset="ringSecondOffset"
                />

                <!-- Inner Track (Minutes) -->
                <circle
                  cx="170"
                  cy="170"
                  :r="RING_INNER_R"
                  fill="none"
                  :stroke="effectiveTextColor"
                  stroke-opacity="0.08"
                  stroke-width="2.5"
                />
                <circle
                  cx="170"
                  cy="170"
                  :r="RING_INNER_R"
                  fill="none"
                  :stroke="effectiveTextColor"
                  stroke-opacity="0.52"
                  stroke-width="2.5"
                  stroke-linecap="round"
                  :stroke-dasharray="RING_INNER_C"
                  :stroke-dashoffset="ringMinuteOffset"
                />
              </svg>

              <div class="relative z-10 flex flex-col items-center text-center px-6">
                <span
                  v-if="meridiem"
                  class="text-xs font-semibold tracking-[0.24em] mb-1.5"
                  :style="{ color: secondaryTextColor }"
                >
                  {{ meridiem }}
                </span>
                <div
                  class="inline-flex items-center justify-center font-bold tracking-tight tabular-nums leading-none"
                  :class="
                    config.showSeconds
                      ? 'text-[clamp(2.1rem,6.8vmin,3.8rem)]'
                      : 'text-[clamp(2.8rem,9vmin,5.4rem)]'
                  "
                  :style="{ color: effectiveTextColor }"
                >
                  <span>{{ displayHours }}</span>
                  <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
                  <span>{{ displayMinutes }}</span>
                  <template v-if="config.showSeconds">
                    <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
                    <span>{{ displaySeconds }}</span>
                  </template>
                </div>
                <div
                  v-if="config.showDate"
                  class="mt-3.5 text-xs sm:text-[13px] font-medium tracking-wider"
                  :style="{ color: secondaryTextColor }"
                >
                  {{ formattedDateShort }}
                </div>
              </div>
            </div>
          </div>
        </main>

        <!-- Layer 4: Auto-hiding Floating Bottom HUD -->
        <Transition name="hud-fade">
          <div
            v-if="hudVisible || settingsOpen"
            class="fixed bottom-6 left-1/2 -translate-x-1/2 z-30 flex items-center gap-1.5 sm:gap-2 px-2.5 py-2 rounded-2xl bg-[#111218]/78 text-slate-100 backdrop-blur-xl border border-white/15 shadow-[0_20px_50px_-12px_rgba(0,0,0,0.65)] max-w-[calc(100vw-1.5rem)]"
          >
            <!-- Quick Style Switcher -->
            <button
              type="button"
              class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
              title="上一个时钟样式 (←)"
              aria-label="上一个时钟样式"
              @click="cycleStyle(-1)"
            >
              <ChevronLeft class="w-4 h-4" />
            </button>

            <div class="hidden md:flex items-center gap-1">
              <button
                v-for="item in CLOCK_STYLES"
                :key="item.id"
                type="button"
                class="h-8 px-2.5 rounded-xl text-xs font-medium transition-all cursor-pointer whitespace-nowrap"
                :class="
                  config.style === item.id
                    ? 'bg-white text-slate-950 shadow-sm'
                    : 'text-slate-300 hover:text-white hover:bg-white/10'
                "
                @click="selectStyle(item.id)"
              >
                {{ item.name }}
              </button>
            </div>

            <span class="md:hidden text-xs font-medium px-2 text-white whitespace-nowrap">
              {{ CLOCK_STYLES.find((s) => s.id === config.style)?.name }}
            </span>

            <button
              type="button"
              class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
              title="下一个时钟样式 (→)"
              aria-label="下一个时钟样式"
              @click="cycleStyle(1)"
            >
              <ChevronRight class="w-4 h-4" />
            </button>

            <div class="w-px h-5 bg-white/15 mx-0.5" aria-hidden="true" />

            <!-- Customize Panel Toggle -->
            <button
              type="button"
              class="h-8 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap"
              :class="
                settingsOpen
                  ? 'bg-blue-500 text-white shadow-sm'
                  : 'text-slate-200 hover:text-white hover:bg-white/10'
              "
              title="壁纸与时钟设置 (S)"
              @click="settingsOpen = !settingsOpen"
            >
              <SlidersHorizontal class="w-3.5 h-3.5" />
              <span class="hidden sm:inline">自定义</span>
            </button>

            <!-- Native Fullscreen Toggle -->
            <button
              type="button"
              class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-200 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
              :title="isFullscreen ? '退出浏览器全屏 (F)' : '进入浏览器全屏 (F)'"
              :aria-label="isFullscreen ? '退出浏览器全屏' : '进入浏览器全屏'"
              @click="toggleFullscreen"
            >
              <Minimize v-if="isFullscreen" class="w-4 h-4" />
              <Maximize v-else class="w-4 h-4" />
            </button>

            <!-- Exit Screensaver -->
            <button
              type="button"
              class="h-8 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium bg-white/10 hover:bg-red-500/85 text-white transition-colors cursor-pointer whitespace-nowrap"
              title="退出屏保返回面板 (Esc)"
              @click="handleExit"
            >
              <X class="w-3.5 h-3.5" />
              <span class="hidden sm:inline">退出</span>
            </button>
          </div>
        </Transition>

        <!-- Layer 5: Glassmorphism Customization Side Drawer -->
        <Transition name="drawer-slide">
          <aside
            v-if="settingsOpen"
            aria-label="时钟屏保设置"
            class="fixed top-4 right-4 bottom-4 z-40 w-[min(390px,calc(100vw-2rem))] rounded-3xl bg-[#12131A]/88 text-slate-100 backdrop-blur-2xl border border-white/12 shadow-[0_24px_80px_-16px_rgba(0,0,0,0.8)] flex flex-col overflow-hidden"
          >
            <!-- Drawer Header -->
            <div class="shrink-0 flex items-center justify-between px-5 py-4 border-b border-white/10">
              <div>
                <div class="flex items-center gap-2">
                  <Sparkles class="w-4 h-4 text-blue-400" />
                  <h2 class="text-sm font-semibold">屏保与壁纸设置</h2>
                </div>
                <p class="text-[11px] text-slate-400 mt-0.5">
                  {{ savingIndicator ? '正在自动保存...' : '所有修改实时预览并自动保存' }}
                </p>
              </div>
              <button
                type="button"
                class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
                aria-label="关闭屏保设置"
                @click="settingsOpen = false"
              >
                <X class="w-4 h-4" />
              </button>
            </div>

            <!-- Scrollable Controls -->
            <div class="flex-1 min-h-0 overflow-y-auto px-5 py-4 space-y-6">
              <!-- Section A: Clock Style Picker -->
              <section class="space-y-2.5">
                <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Monitor class="w-3.5 h-3.5" />
                  <span>时钟样式</span>
                </h3>
                <div class="grid grid-cols-2 gap-2">
                  <button
                    v-for="item in CLOCK_STYLES"
                    :key="item.id"
                    type="button"
                    class="p-2.5 rounded-2xl border text-left transition-all cursor-pointer"
                    :class="
                      config.style === item.id
                        ? 'bg-blue-500/20 border-blue-400/70 text-white shadow-[0_0_0_1px_rgba(96,165,250,0.3)]'
                        : 'bg-white/[0.04] border-white/[0.08] text-slate-200 hover:bg-white/[0.08]'
                    "
                    @click="selectStyle(item.id)"
                  >
                    <div class="flex items-center justify-between">
                      <span class="text-xs font-semibold">{{ item.name }}</span>
                      <Check v-if="config.style === item.id" class="w-3.5 h-3.5 text-blue-400" />
                    </div>
                    <p class="text-[10.5px] text-slate-400 mt-0.5 truncate">{{ item.desc }}</p>
                  </button>
                </div>
              </section>

              <!-- Section B: Wallpaper Source & Library -->
              <section class="space-y-3">
                <div class="flex items-center justify-between">
                  <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                    <ImageIcon class="w-3.5 h-3.5" />
                    <span>屏保壁纸</span>
                  </h3>
                  <div class="inline-flex p-0.5 rounded-xl bg-white/[0.06] border border-white/10">
                    <button
                      type="button"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors cursor-pointer"
                      :class="
                        config.wallpaperType === 'preset'
                          ? 'bg-white text-slate-950'
                          : 'text-slate-300 hover:text-white'
                      "
                      @click="updateConfig({ wallpaperType: 'preset' })"
                    >
                      内置氛围
                    </button>
                    <button
                      type="button"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors cursor-pointer"
                      :class="
                        config.wallpaperType === 'image'
                          ? 'bg-white text-slate-950'
                          : 'text-slate-300 hover:text-white'
                      "
                      @click="updateConfig({ wallpaperType: 'image' })"
                    >
                      自定义图片
                    </button>
                  </div>
                </div>

                <!-- Built-in Ambient Presets -->
                <div v-if="config.wallpaperType === 'preset'" class="grid grid-cols-4 gap-2">
                  <button
                    v-for="preset in WALLPAPER_PRESETS"
                    :key="preset.id"
                    type="button"
                    class="group flex flex-col items-center gap-1.5 cursor-pointer"
                    @click="selectPreset(preset.id)"
                  >
                    <span
                      class="w-full aspect-[4/3] rounded-xl border-2 transition-all relative overflow-hidden flex items-center justify-center"
                      :class="
                        config.wallpaperPreset === preset.id
                          ? 'border-blue-400 scale-[1.02] shadow-lg'
                          : 'border-white/15 group-hover:border-white/40'
                      "
                      :style="preset.previewStyle"
                    >
                      <Check
                        v-if="config.wallpaperPreset === preset.id"
                        class="w-4 h-4 drop-shadow"
                        :class="preset.isLight ? 'text-slate-900' : 'text-white'"
                      />
                    </span>
                    <span class="text-[10.5px] text-slate-300 truncate max-w-full">
                      {{ preset.name }}
                    </span>
                  </button>
                </div>

                <!-- Custom Image Upload & URL -->
                <div v-else class="space-y-3">
                  <input
                    ref="fileInputRef"
                    type="file"
                    accept="image/png,image/jpeg,image/webp,image/gif,image/avif"
                    class="hidden"
                    @change="handleWallpaperFileChange"
                  />

                  <button
                    type="button"
                    :disabled="uploadingWallpaper"
                    class="w-full h-10 rounded-2xl bg-blue-500 hover:bg-blue-600 disabled:opacity-60 text-white text-xs font-medium flex items-center justify-center gap-2 transition-colors cursor-pointer"
                    @click="fileInputRef?.click()"
                  >
                    <Loader2 v-if="uploadingWallpaper" class="w-4 h-4 animate-spin" />
                    <Upload v-else class="w-4 h-4" />
                    <span>{{ uploadingWallpaper ? '正在上传壁纸...' : '上传本地壁纸（最大 15MB）' }}</span>
                  </button>

                  <!-- External URL Input -->
                  <form class="flex items-center gap-1.5" @submit.prevent="applyCustomImageUrl">
                    <div class="relative flex-1 min-w-0">
                      <Link2 class="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <input
                        v-model="customUrlInput"
                        type="text"
                        placeholder="或输入网络图片 URL..."
                        aria-label="自定义壁纸图片链接"
                        class="w-full h-9 pl-8 pr-2.5 rounded-xl text-xs bg-white/[0.06] border border-white/10 focus:border-blue-400/70 outline-none text-white placeholder:text-slate-500"
                      />
                    </div>
                    <button
                      type="submit"
                      class="h-9 px-3 rounded-xl text-xs font-medium bg-white/10 hover:bg-white/20 text-white transition-colors cursor-pointer shrink-0"
                    >
                      应用
                    </button>
                  </form>

                  <p v-if="imageLoadError" class="text-[11px] text-amber-400">
                    当前图片链接无法加载，已自动回退显示预设背景，请检查图片地址。
                  </p>

                  <!-- Uploaded Wallpaper Gallery -->
                  <div class="space-y-2">
                    <div class="flex items-center justify-between text-[11px] text-slate-400">
                      <span>已上传的壁纸</span>
                      <span v-if="loadingWallpapers">加载中...</span>
                      <span v-else>{{ uploadedWallpapers.length }} 张</span>
                    </div>

                    <div v-if="uploadedWallpapers.length > 0" class="grid grid-cols-3 gap-2">
                      <div
                        v-for="item in uploadedWallpapers"
                        :key="item.filename"
                        class="group relative aspect-[16/10] rounded-xl overflow-hidden border-2 transition-all cursor-pointer"
                        :class="
                          config.wallpaperUrl === item.url
                            ? 'border-blue-400 shadow-lg'
                            : 'border-white/10 hover:border-white/35'
                        "
                        @click="selectUploadedWallpaper(item.url)"
                      >
                        <img
                          :src="item.url"
                          alt="已上传屏保壁纸"
                          class="w-full h-full object-cover"
                          loading="lazy"
                        />
                        <button
                          type="button"
                          class="absolute top-1 right-1 w-6 h-6 rounded-lg bg-black/70 text-slate-200 hover:bg-red-500 hover:text-white flex items-center justify-center opacity-90 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100 transition-opacity cursor-pointer"
                          title="删除壁纸"
                          aria-label="删除壁纸"
                          @click.stop="handleDeleteWallpaper(item)"
                        >
                          <Trash2 class="w-3 h-3" />
                        </button>
                      </div>
                    </div>

                    <p
                      v-else-if="!loadingWallpapers"
                      class="text-[11px] text-slate-500 text-center py-3 rounded-xl border border-dashed border-white/10"
                    >
                      暂未上传本地壁纸，点击上方按钮上传即可永久保存
                    </p>
                  </div>
                </div>

                <!-- Overlay Dim & Blur Sliders -->
                <div class="p-3.5 rounded-2xl bg-white/[0.04] border border-white/[0.07] space-y-3">
                  <div class="space-y-1.5">
                    <div class="flex items-center justify-between text-xs">
                      <label for="clock-overlay-slider" class="text-slate-300">背景暗度遮罩</label>
                      <span class="tabular-nums text-slate-400">{{ config.overlayOpacity }}%</span>
                    </div>
                    <input
                      id="clock-overlay-slider"
                      type="range"
                      min="0"
                      max="85"
                      step="1"
                      :value="config.overlayOpacity"
                      class="w-full accent-blue-500 cursor-pointer"
                      @input="updateConfig({ overlayOpacity: Number($event.target.value) })"
                    />
                  </div>

                  <div v-if="config.wallpaperType === 'image'" class="space-y-1.5">
                    <div class="flex items-center justify-between text-xs">
                      <label for="clock-blur-slider" class="text-slate-300">背景柔化模糊</label>
                      <span class="tabular-nums text-slate-400">{{ config.backgroundBlur }}px</span>
                    </div>
                    <input
                      id="clock-blur-slider"
                      type="range"
                      min="0"
                      max="24"
                      step="1"
                      :value="config.backgroundBlur"
                      class="w-full accent-blue-500 cursor-pointer"
                      @input="updateConfig({ backgroundBlur: Number($event.target.value) })"
                    />
                  </div>
                </div>
              </section>

              <!-- Section C: Accent Color & Scale -->
              <section class="space-y-3">
                <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Palette class="w-3.5 h-3.5" />
                  <span>尺寸与配色</span>
                </h3>

                <div class="p-3.5 rounded-2xl bg-white/[0.04] border border-white/[0.07] space-y-3.5">
                  <div class="space-y-2">
                    <span class="text-xs text-slate-300 block">时钟缩放</span>
                    <div class="grid grid-cols-4 gap-1.5 p-1 rounded-xl bg-black/30">
                      <button
                        v-for="item in CLOCK_SCALES"
                        :key="item.id"
                        type="button"
                        class="h-7 rounded-lg text-xs font-medium transition-colors cursor-pointer"
                        :class="
                          config.clockScale === item.id
                            ? 'bg-white text-slate-950 shadow-sm'
                            : 'text-slate-400 hover:text-white'
                        "
                        @click="updateConfig({ clockScale: item.id })"
                      >
                        {{ item.label }}
                      </button>
                    </div>
                  </div>

                  <div class="space-y-2">
                    <span class="text-xs text-slate-300 block">时钟强调色</span>
                    <div class="flex items-center gap-2.5 flex-wrap">
                      <button
                        v-for="color in CLOCK_ACCENTS"
                        :key="color.id"
                        type="button"
                        class="w-7 h-7 rounded-full flex items-center justify-center transition-transform cursor-pointer border-2"
                        :class="
                          config.accentColor.toUpperCase() === color.id
                            ? 'border-blue-400 scale-110'
                            : 'border-white/25 hover:scale-105'
                        "
                        :style="{ backgroundColor: color.swatch }"
                        :title="color.label"
                        :aria-label="color.label"
                        @click="updateConfig({ accentColor: color.id })"
                      >
                        <Check
                          v-if="config.accentColor.toUpperCase() === color.id"
                          class="w-3.5 h-3.5 text-slate-950"
                        />
                      </button>
                    </div>
                  </div>
                </div>
              </section>

              <!-- Section D: Display Toggles -->
              <section class="space-y-2 pb-2">
                <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  显示与护屏选项
                </h3>
                <div class="rounded-2xl bg-white/[0.04] border border-white/[0.07] divide-y divide-white/[0.06]">
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <span class="text-xs text-slate-200">24 小时制</span>
                    <input
                      type="checkbox"
                      :checked="config.use24Hour"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                      @change="updateConfig({ use24Hour: $event.target.checked })"
                    />
                  </label>
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <span class="text-xs text-slate-200">显示秒数 / 秒针</span>
                    <input
                      type="checkbox"
                      :checked="config.showSeconds"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                      @change="updateConfig({ showSeconds: $event.target.checked })"
                    />
                  </label>
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <span class="text-xs text-slate-200">显示日期与星期</span>
                    <input
                      type="checkbox"
                      :checked="config.showDate"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                      @change="updateConfig({ showDate: $event.target.checked })"
                    />
                  </label>
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <span class="text-xs text-slate-200">左上角站点徽标</span>
                    <input
                      type="checkbox"
                      :checked="config.showSiteBadge"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                      @change="updateConfig({ showSiteBadge: $event.target.checked })"
                    />
                  </label>
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <div>
                      <span class="text-xs text-slate-200 block">防烧屏微移</span>
                      <span class="text-[10.5px] text-slate-500">定时轻微移动时钟位置保护 OLED 屏幕</span>
                    </div>
                    <input
                      type="checkbox"
                      :checked="config.burnInProtection"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer shrink-0"
                      @change="updateConfig({ burnInProtection: $event.target.checked })"
                    />
                  </label>
                  <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
                    <div>
                      <span class="text-xs text-slate-200 block">保持屏幕常亮</span>
                      <span class="text-[10.5px] text-slate-500">通过 Wake Lock 阻止自动息屏</span>
                    </div>
                    <input
                      type="checkbox"
                      :checked="config.keepAwake"
                      class="w-4 h-4 rounded accent-blue-500 cursor-pointer shrink-0"
                      @change="updateConfig({ keepAwake: $event.target.checked })"
                    />
                  </label>
                </div>

                <p class="text-[10.5px] text-slate-500 pt-1 leading-relaxed">
                  快捷键：<kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">← / →</kbd> 切样式 ·
                  <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">F</kbd> 或双击切真全屏 ·
                  <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">S</kbd> 开设置 ·
                  <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">Esc</kbd> 退出
                </p>
              </section>
            </div>
          </aside>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.screensaver-fade-enter-active,
.screensaver-fade-leave-active {
  transition: opacity 0.28s ease;
}
.screensaver-fade-enter-from,
.screensaver-fade-leave-to {
  opacity: 0;
}

.hud-fade-enter-active,
.hud-fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.hud-fade-enter-from,
.hud-fade-leave-to {
  opacity: 0;
  transform: translate(-50%, 10px);
}

.drawer-slide-enter-active,
.drawer-slide-leave-active {
  transition: opacity 0.24s ease, transform 0.28s cubic-bezier(0.16, 1, 0.3, 1);
}
.drawer-slide-enter-from,
.drawer-slide-leave-to {
  opacity: 0;
  transform: translateX(28px);
}
</style>
