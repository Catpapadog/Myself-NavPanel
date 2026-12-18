<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { api } from '../api'
import ClockBottomHud from './clock/ClockBottomHud.vue'
import ClockDisplayStage from './clock/ClockDisplayStage.vue'
import ClockSettingsDrawer from './clock/ClockSettingsDrawer.vue'
import {
  CLOCK_STYLES,
  getPresetById,
  getScaleFactor,
  parseClockConfig,
  sanitizeWallpaperUrl,
  serializeClockConfig,
} from '../utils/clockConfig'

const props = defineProps({
  open: { type: Boolean, default: false },
  siteTitle: { type: String, default: 'catpapadog-navpanel' },
  rawConfig: { type: String, default: '' },
})

const emit = defineEmits(['close', 'save-config', 'notify'])

const containerRef = ref(null)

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
let clockTimerKind = null // 'timeout' | 'interval'
let hudTimer = null
let lastHudRevealAt = 0
let saveTimer = null
let savingHideTimer = null
let styleToastTimer = null
let burnInTimer = null
let wakeLockSentinel = null
let wakeLockRequestSeq = 0
let lastSavedSerialized = ''
let previouslyFocusedEl = null
let backgroundInertApplied = false
let scrollLocked = false
let prevHtmlOverflow = ''
let prevBodyPaddingRight = ''

function setAppBackgroundInert(enabled) {
  const appRoot = document.getElementById('app')
  if (!appRoot) return
  if (enabled) {
    appRoot.inert = true
    backgroundInertApplied = true
  } else if (backgroundInertApplied) {
    appRoot.inert = false
    backgroundInertApplied = false
  }
}

function lockBackgroundScroll() {
  if (scrollLocked) return
  const docEl = document.documentElement
  const scrollbarWidth = Math.max(0, window.innerWidth - docEl.clientWidth)
  prevHtmlOverflow = docEl.style.overflow
  prevBodyPaddingRight = document.body.style.paddingRight
  docEl.style.overflow = 'hidden'
  if (scrollbarWidth > 0) {
    document.body.style.paddingRight = `${scrollbarWidth}px`
  }
  scrollLocked = true
}

function unlockBackgroundScroll() {
  if (!scrollLocked) return
  document.documentElement.style.overflow = prevHtmlOverflow
  document.body.style.paddingRight = prevBodyPaddingRight
  scrollLocked = false
}

const activePreset = computed(() => getPresetById(config.wallpaperPreset))
const isUsingImage = computed(
  () => config.wallpaperType === 'image' && Boolean(config.wallpaperUrl) && !imageLoadError.value
)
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
    return {
      backgroundColor: `rgba(15, 23, 42, ${((config.overlayOpacity / 100) * 0.55).toFixed(2)})`,
    }
  }
  return { backgroundColor: `rgba(4, 6, 12, ${alpha})` }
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

async function handleWallpaperFileUpload(file) {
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

// HUD auto-hide (throttled while already visible to avoid per-pixel timer churn)
function revealHud(force = false) {
  const nowMs = Date.now()
  if (!force && hudVisible.value && nowMs - lastHudRevealAt < 150) {
    return
  }
  lastHudRevealAt = nowMs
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
    revealHud(true)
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
  if (!props.open) return
  if (document.visibilityState === 'hidden') {
    stopClockTimer()
    stopBurnInTimer()
  } else {
    startClockTimer()
    startBurnInTimer()
    if (config.keepAwake) {
      acquireWakeLock()
    }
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

// Burn-in protection drift (paused automatically when tab is hidden)
function startBurnInTimer() {
  stopBurnInTimer()
  if (!config.burnInProtection) {
    burnOffset.x = 0
    burnOffset.y = 0
    return
  }
  if (document.visibilityState === 'hidden') return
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

// Adaptive low-power clock tick management
function scheduleAlignedTick(periodMs, bufferMs) {
  const delay = Math.max(25, periodMs - (Date.now() % periodMs) + bufferMs)
  clockTimerKind = 'timeout'
  clockTimer = window.setTimeout(() => {
    clockTimer = null
    clockTimerKind = null
    if (!props.open || document.visibilityState === 'hidden') return
    now.value = new Date()
    scheduleAlignedTick(periodMs, bufferMs)
  }, delay)
}

function startClockTimer() {
  stopClockTimer()
  if (!props.open || document.visibilityState === 'hidden') return

  now.value = new Date()
  const prefersReduced =
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const isSweepStyle = ['analog', 'ring', 'neon'].includes(config.style)
  const needsSubMinuteTick = ['analog', 'ring'].includes(config.style)

  if (isSweepStyle && config.showSeconds && !prefersReduced) {
    clockTimerKind = 'interval'
    clockTimer = window.setInterval(() => {
      now.value = new Date()
    }, 100)
    return
  }

  if (config.showSeconds || needsSubMinuteTick) {
    scheduleAlignedTick(1000, 15)
    return
  }

  scheduleAlignedTick(60000, 30)
}

function stopClockTimer() {
  if (clockTimer !== null) {
    if (clockTimerKind === 'timeout') {
      window.clearTimeout(clockTimer)
    } else {
      window.clearInterval(clockTimer)
    }
    clockTimer = null
    clockTimerKind = null
  }
}

watch(
  () => [config.style, config.showSeconds],
  () => {
    if (props.open) startClockTimer()
  }
)

function handleBackdropWheel(e) {
  if (e.target instanceof Element && e.target.closest('aside')) return
  e.preventDefault()
}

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

function activateScreensaver() {
  syncFromProps()
  settingsOpen.value = false
  previouslyFocusedEl =
    document.activeElement instanceof HTMLElement ? document.activeElement : null
  startClockTimer()
  startBurnInTimer()
  acquireWakeLock()
  revealHud(true)
  fetchWallpapers()
  lockBackgroundScroll()
  setAppBackgroundInert(true)
  nextTick(() => {
    containerRef.value?.focus({ preventScroll: true })
  })
}

function deactivateScreensaver() {
  flushPendingSave()
  stopClockTimer()
  stopBurnInTimer()
  releaseWakeLock()
  if (hudTimer) {
    window.clearTimeout(hudTimer)
    hudTimer = null
  }
  if (styleToastTimer) {
    window.clearTimeout(styleToastTimer)
    styleToastTimer = null
  }
  styleToast.value = ''
  setAppBackgroundInert(false)
  unlockBackgroundScroll()
  const returnTarget = previouslyFocusedEl
  previouslyFocusedEl = null
  if (returnTarget && returnTarget.isConnected) {
    nextTick(() => {
      returnTarget.focus({ preventScroll: true })
    })
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      activateScreensaver()
    } else {
      deactivateScreensaver()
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
    activateScreensaver()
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
  setAppBackgroundInert(false)
  unlockBackgroundScroll()
})
</script>

<template>
  <Teleport to="body">
    <Transition name="screensaver-fade" appear>
      <div
        v-if="open"
        ref="containerRef"
        role="dialog"
        aria-modal="true"
        aria-label="全屏电子时钟屏保"
        tabindex="-1"
        class="fixed inset-0 z-50 overflow-hidden overscroll-contain select-none flex items-center justify-center focus:outline-none"
        :class="[
          !hudVisible && !settingsOpen ? 'cursor-none' : 'cursor-default',
          isUsingImage ? 'clock-bg-oled' : activePreset.className,
        ]"
        @mousemove="revealHud(false)"
        @pointerdown="revealHud(true)"
        @wheel="handleBackdropWheel"
        @dblclick.self="toggleFullscreen"
      >
        <!-- Layer 1: Custom Wallpaper Image -->
        <img
          v-if="config.wallpaperType === 'image' && config.wallpaperUrl && !imageLoadError"
          :src="config.wallpaperUrl"
          alt=""
          class="absolute inset-0 z-[1] w-full h-full object-cover transition-all duration-500 pointer-events-none"
          :style="imageLayerStyle"
          aria-hidden="true"
          @load="handleWallpaperLoad"
          @error="handleWallpaperError"
        />

        <!-- Layer 2: Adjustable Contrast Overlay -->
        <div
          class="absolute inset-0 z-[2] transition-colors duration-300 pointer-events-none"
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
          <span class="text-xs font-medium tracking-wider">{{ siteTitle || 'catpapadog-navpanel' }}</span>
        </div>

        <!-- Style Switch Toast Indicator -->
        <Transition name="toast-fade">
          <div
            v-if="styleToast"
            class="absolute top-6 left-1/2 -translate-x-1/2 z-20 px-4 py-1.5 rounded-full bg-black/65 text-white text-xs font-medium tracking-wide backdrop-blur-md border border-white/15 shadow-xl pointer-events-none"
          >
            {{ styleToast }}
          </div>
        </Transition>

        <!-- Layer 3: Isolated Clock Display Stage (only component re-rendered by high-frequency tick) -->
        <ClockDisplayStage
          :now="now"
          :config="config"
          :is-light-surface="isLightSurface"
          :effective-text-color="effectiveTextColor"
          :secondary-text-color="secondaryTextColor"
          :muted-surface-bg="mutedSurfaceBg"
          :muted-surface-border="mutedSurfaceBorder"
          :stage-transform-style="stageTransformStyle"
          @toggle-fullscreen="toggleFullscreen"
        />

        <!-- Layer 4: Auto-hiding Floating Bottom HUD -->
        <ClockBottomHud
          :visible="hudVisible || settingsOpen"
          :current-style="config.style"
          :settings-open="settingsOpen"
          :is-fullscreen="isFullscreen"
          @cycle-style="cycleStyle"
          @select-style="selectStyle"
          @toggle-settings="settingsOpen = !settingsOpen"
          @toggle-fullscreen="toggleFullscreen"
          @exit="handleExit"
        />

        <!-- Layer 5: Glassmorphism Customization Side Drawer -->
        <ClockSettingsDrawer
          :open="settingsOpen"
          :config="config"
          :saving-indicator="savingIndicator"
          :uploaded-wallpapers="uploadedWallpapers"
          :loading-wallpapers="loadingWallpapers"
          :uploading-wallpaper="uploadingWallpaper"
          :custom-url-input="customUrlInput"
          :image-load-error="imageLoadError"
          @close="settingsOpen = false"
          @select-style="selectStyle"
          @select-preset="selectPreset"
          @update-config="updateConfig"
          @update:custom-url-input="customUrlInput = $event"
          @apply-custom-url="applyCustomImageUrl"
          @select-uploaded-wallpaper="selectUploadedWallpaper"
          @upload-wallpaper-file="handleWallpaperFileUpload"
          @delete-wallpaper="handleDeleteWallpaper"
        />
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

.toast-fade-enter-active,
.toast-fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.toast-fade-enter-from,
.toast-fade-leave-to {
  opacity: 0;
  transform: translate(-50%, 10px);
}

@media (prefers-reduced-motion: reduce) {
  .screensaver-fade-enter-active,
  .screensaver-fade-leave-active,
  .toast-fade-enter-active,
  .toast-fade-leave-active {
    transition: opacity 0.1s ease;
  }
  .toast-fade-enter-from,
  .toast-fade-leave-to {
    transform: translate(-50%, 0);
  }
}
</style>
