<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Check,
  Globe,
  Home,
  Maximize2,
  Moon,
  Pencil,
  Search,
  Settings,
  Sun,
  X,
} from 'lucide-vue-next'

const props = defineProps({
  siteTitle: { type: String, default: 'catpapadog-navpanel' },
  searchQuery: { type: String, default: '' },
  hasLocalMatch: { type: Boolean, default: false },
  theme: { type: String, default: 'dark' },
  editMode: { type: Boolean, default: false },
  paused: { type: Boolean, default: false },
  networkMode: { type: String, default: 'lan' },
  isAutoNetwork: { type: Boolean, default: true },
  effectiveRemoteHost: { type: String, default: '' },
})

const emit = defineEmits([
  'update:searchQuery',
  'submit-search',
  'toggle-theme',
  'toggle-network-mode',
  'open-settings',
  'toggle-edit',
  'open-clock',
])

const searchInputRef = ref(null)
const now = ref(new Date())
let clockTimer = null

const formattedHours = computed(() => {
  return String(now.value.getHours()).padStart(2, '0')
})

const formattedMinutes = computed(() => {
  return String(now.value.getMinutes()).padStart(2, '0')
})

const formattedSeconds = computed(() => {
  return String(now.value.getSeconds()).padStart(2, '0')
})

const formattedTime = computed(() => {
  return `${formattedHours.value}:${formattedMinutes.value}:${formattedSeconds.value}`
})

const formattedDate = computed(() => {
  const d = now.value
  const month = d.getMonth() + 1
  const day = d.getDate()
  const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  return `${month}月${day}日 · ${weekdays[d.getDay()]}`
})

const hasQuery = computed(() => props.searchQuery.trim().length > 0)
const isRemoteMode = computed(() => props.networkMode === 'remote')

const networkModeTitle = computed(() => {
  const sourceLabel = props.isAutoNetwork ? '自动识别' : '手动切换'
  if (isRemoteMode.value) {
    const hostHint = props.effectiveRemoteHost ? ` · 目标 ${props.effectiveRemoteHost}` : ''
    return `当前：远程 / Tailscale 模式（${sourceLabel}${hostHint}），点击切回内网模式`
  }
  return `当前：局域网内网模式（${sourceLabel}），点击切换为远程 / Tailscale 模式`
})

function handleKeydown(e) {
  const activeTag = document.activeElement?.tagName?.toLowerCase()
  const isTyping =
    activeTag === 'input' ||
    activeTag === 'textarea' ||
    activeTag === 'select' ||
    document.activeElement?.isContentEditable
  const hasModalOpen = Boolean(
    document.querySelector('dialog[open], [role="dialog"][aria-modal="true"]')
  )

  if (e.key === '/' && !isTyping && !hasModalOpen) {
    e.preventDefault()
    searchInputRef.value?.focus()
  }
}

function handleInputKeydown(e) {
  if (e.key === 'Escape') {
    searchInputRef.value?.blur()
    return
  }
  if (e.key === 'Enter') {
    e.preventDefault()
    emit('submit-search', { forceWeb: e.shiftKey })
  }
}

function clearSearch() {
  emit('update:searchQuery', '')
  searchInputRef.value?.focus()
}

function stopClock() {
  if (clockTimer !== null) {
    window.clearInterval(clockTimer)
    clockTimer = null
  }
}

function startClock() {
  stopClock()
  if (props.paused || document.visibilityState === 'hidden') return
  now.value = new Date()
  clockTimer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
}

function handleVisibilityChange() {
  if (document.visibilityState === 'hidden') {
    stopClock()
  } else {
    startClock()
  }
}

watch(
  () => props.paused,
  (isPaused) => {
    if (isPaused) {
      stopClock()
    } else {
      startClock()
    }
  }
)

onMounted(() => {
  startClock()
  window.addEventListener('keydown', handleKeydown)
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onBeforeUnmount(() => {
  stopClock()
  window.removeEventListener('keydown', handleKeydown)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
})
</script>

<template>
  <header class="grid grid-cols-1 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
    <!-- Card 1: Brand Title + Minimal Digital Clock (Click for Fullscreen Clock Screensaver) (+ Mobile Actions) -->
    <div
      class="bento-surface bento-card-interactive group/clock relative rounded-2xl pr-3.5 sm:pr-0 sm:min-h-[92px] flex items-center justify-between sm:justify-center gap-2 sm:gap-0 focus-within:ring-2 focus-within:ring-blue-500/60"
    >
      <button
        type="button"
        class="flex flex-col items-start sm:items-center justify-center gap-1.5 min-w-0 flex-1 sm:w-full h-full pl-4 py-3.5 sm:px-4 sm:py-3.5 text-left sm:text-center cursor-pointer rounded-2xl focus:outline-none"
        title="点击进入全屏电子时钟屏保"
        aria-label="进入全屏电子时钟屏保"
        @click="emit('open-clock')"
      >
        <div class="flex items-center gap-1.5 max-w-full leading-snug">
          <span
            class="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_6px_rgba(59,130,246,0.7)] shrink-0"
            aria-hidden="true"
          />
          <span class="text-[11px] font-semibold tracking-wide text-slate-500 dark:text-slate-400 truncate">
            {{ siteTitle || 'catpapadog-navpanel' }}
          </span>
        </div>

        <time
          :datetime="formattedTime"
          class="inline-flex items-center text-[22px] sm:text-[23px] font-semibold tracking-tight tabular-nums leading-[1.1] text-slate-900 dark:text-white group-hover/clock:text-blue-600 dark:group-hover/clock:text-blue-400 transition-colors"
        >
          <span>{{ formattedHours }}</span>
          <span class="inline-flex items-center mx-[0.03em] -translate-y-[0.06em]">:</span>
          <span>{{ formattedMinutes }}</span>
          <span class="inline-flex items-center mx-[0.03em] -translate-y-[0.06em]">:</span>
          <span>{{ formattedSeconds }}</span>
        </time>

        <div class="text-[11px] text-slate-500 dark:text-slate-400 tabular-nums leading-snug">
          {{ formattedDate }}
        </div>
      </button>

      <!-- Subtle Fullscreen Hint Badge (Desktop Hover) -->
      <span
        class="hidden sm:flex items-center justify-center w-6 h-6 rounded-lg absolute top-2.5 right-2.5 text-slate-400 dark:text-slate-500 opacity-0 group-hover/clock:opacity-100 group-hover/clock:text-blue-500 dark:group-hover/clock:text-blue-400 bg-slate-100/80 dark:bg-white/[0.06] transition-all pointer-events-none"
        aria-hidden="true"
      >
        <Maximize2 class="w-3 h-3" />
      </span>

      <!-- Mobile Action Buttons (hidden on sm+) -->
      <div class="flex sm:hidden items-center gap-1 shrink-0">
        <button
          type="button"
          :aria-pressed="isRemoteMode"
          class="w-8 h-8 rounded-xl flex items-center justify-center transition-colors cursor-pointer bento-focus"
          :class="
            isRemoteMode
              ? 'bg-emerald-500/[0.14] text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
              : 'text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-white/[0.05] hover:bg-slate-200/70 dark:hover:bg-white/10'
          "
          :title="networkModeTitle"
          :aria-label="isRemoteMode ? '当前远程模式，点击切换内网模式' : '当前内网模式，点击切换远程模式'"
          @click="emit('toggle-network-mode')"
        >
          <Globe v-if="isRemoteMode" class="w-4 h-4" aria-hidden="true" />
          <Home v-else class="w-4 h-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-white/[0.05] hover:bg-slate-200/70 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          title="面板设置"
          aria-label="打开面板设置"
          @click="emit('open-settings')"
        >
          <Settings class="w-4 h-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-white/[0.05] hover:bg-slate-200/70 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          :title="theme === 'dark' ? '切换浅色模式' : '切换深色模式'"
          aria-label="切换深浅色主题"
          @click="emit('toggle-theme')"
        >
          <Sun v-if="theme === 'dark'" class="w-4 h-4" aria-hidden="true" />
          <Moon v-else class="w-4 h-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          :aria-pressed="editMode"
          class="h-8 px-2 rounded-xl flex items-center justify-center gap-1 text-xs font-medium transition-all cursor-pointer bento-focus"
          :class="
            editMode
              ? 'bg-blue-500 text-white shadow-[0_2px_10px_-2px_rgba(59,130,246,0.55)]'
              : 'bg-slate-100/80 dark:bg-white/[0.05] text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-white/10'
          "
          :title="editMode ? '完成编辑' : '进入编辑模式'"
          aria-label="切换编辑模式"
          @click="emit('toggle-edit')"
        >
          <Check v-if="editMode" class="w-3.5 h-3.5" aria-hidden="true" />
          <Pencil v-else class="w-3.5 h-3.5" aria-hidden="true" />
          <span v-if="editMode">完成</span>
        </button>
      </div>
    </div>

    <!-- Card 2: Smart Search Box + Desktop Actions -->
    <div
      class="bento-surface rounded-2xl px-3.5 py-3 sm:px-5 sm:py-3 sm:min-h-[92px] sm:col-span-2 md:col-span-3 lg:col-span-4 min-w-0 flex items-center justify-between gap-3 sm:gap-4"
    >
      <!-- Center: Smart Search Box -->
      <div class="relative flex-1 min-w-0 group/search">
        <Search
          class="w-4 h-4 text-slate-500 dark:text-slate-500 group-focus-within/search:text-blue-500 transition-colors absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
          aria-hidden="true"
        />
        <input
          ref="searchInputRef"
          type="search"
          :value="searchQuery"
          placeholder="搜索本地服务，或按 Enter 网页搜索..."
          aria-label="搜索服务或网页"
          class="w-full h-10 pl-10 pr-28 rounded-xl text-sm bg-slate-100/85 dark:bg-white/[0.045] border border-black/[0.05] dark:border-white/[0.06] hover:border-black/[0.09] dark:hover:border-white/[0.10] focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/15 focus:bg-white dark:focus:bg-[#1C1C22] text-slate-900 dark:text-slate-100 placeholder:text-slate-500 dark:placeholder:text-slate-500 outline-none transition-all [&::-webkit-search-cancel-button]:hidden"
          @input="emit('update:searchQuery', $event.target.value)"
          @keydown="handleInputKeydown"
        />
        <div class="absolute right-2.5 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
          <button
            v-if="hasQuery"
            type="button"
            class="p-1 rounded-md text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
            aria-label="清空搜索"
            @click="clearSearch"
          >
            <X class="w-3.5 h-3.5" aria-hidden="true" />
          </button>
          <span
            v-if="hasQuery && hasLocalMatch"
            class="text-[11px] font-medium px-2 py-0.5 rounded-md bg-blue-500/[0.12] text-blue-600 dark:text-blue-400 border border-blue-500/20 select-none whitespace-nowrap"
            title="按 Enter 直达首个匹配服务，Shift+Enter 强制网页搜索"
          >
            ↵ 直达
          </span>
          <span
            v-else-if="hasQuery"
            class="text-[11px] font-medium px-2 py-0.5 rounded-md bg-slate-200/80 dark:bg-white/10 text-slate-600 dark:text-slate-300 select-none whitespace-nowrap"
          >
            ↵ 网页搜索
          </span>
          <kbd
            v-else
            class="hidden sm:inline-flex items-center justify-center min-w-[22px] h-5 px-1.5 text-[11px] font-mono rounded-md bg-white/90 dark:bg-white/[0.07] border border-black/[0.08] dark:border-white/[0.09] text-slate-500 dark:text-slate-400 shadow-[0_1px_0_rgba(0,0,0,0.04)] select-none"
          >
            /
          </kbd>
        </div>
      </div>

      <!-- Right (Desktop): Action Buttons -->
      <div class="hidden sm:flex items-center gap-2 shrink-0">
        <!-- Network Mode Toggle (LAN / Remote Tailscale) -->
        <button
          type="button"
          :aria-pressed="isRemoteMode"
          class="h-9 px-2.5 rounded-xl flex items-center gap-1.5 text-xs font-medium border transition-all cursor-pointer bento-focus"
          :class="
            isRemoteMode
              ? 'bg-emerald-500/[0.12] border-emerald-500/30 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/[0.18]'
              : 'bg-slate-100/70 dark:bg-white/[0.035] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white'
          "
          :title="networkModeTitle"
          :aria-label="isRemoteMode ? '当前远程模式，点击切换内网模式' : '当前内网模式，点击切换远程模式'"
          @click="emit('toggle-network-mode')"
        >
          <Globe v-if="isRemoteMode" class="w-3.5 h-3.5" aria-hidden="true" />
          <Home v-else class="w-3.5 h-3.5" aria-hidden="true" />
          <span>{{ isRemoteMode ? '远程' : '内网' }}</span>
        </button>

        <!-- Settings Drawer Trigger -->
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white transition-all cursor-pointer bento-focus"
          title="面板设置"
          aria-label="打开面板设置"
          @click="emit('open-settings')"
        >
          <Settings class="w-4 h-4" aria-hidden="true" />
        </button>

        <!-- Theme Toggle -->
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white transition-all cursor-pointer bento-focus"
          :title="theme === 'dark' ? '切换浅色模式' : '切换深色模式'"
          aria-label="切换深浅色主题"
          @click="emit('toggle-theme')"
        >
          <Sun v-if="theme === 'dark'" class="w-4 h-4" aria-hidden="true" />
          <Moon v-else class="w-4 h-4" aria-hidden="true" />
        </button>

        <!-- Edit Mode Toggle -->
        <button
          type="button"
          :aria-pressed="editMode"
          class="h-9 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium border transition-all cursor-pointer bento-focus"
          :class="
            editMode
              ? 'bg-blue-500 border-blue-400/50 text-white shadow-[0_4px_14px_-4px_rgba(59,130,246,0.65)] hover:bg-blue-600'
              : 'bg-slate-100/70 dark:bg-white/[0.035] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white'
          "
          :title="editMode ? '完成编辑' : '编辑卡片布局'"
          @click="emit('toggle-edit')"
        >
          <Check v-if="editMode" class="w-3.5 h-3.5" aria-hidden="true" />
          <Pencil v-else class="w-3.5 h-3.5" aria-hidden="true" />
          <span>{{ editMode ? '完成' : '编辑' }}</span>
        </button>
      </div>
    </div>
  </header>
</template>
