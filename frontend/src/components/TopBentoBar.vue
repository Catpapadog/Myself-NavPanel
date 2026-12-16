<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  Check,
  Cpu,
  HardDrive,
  MemoryStick,
  Moon,
  Pencil,
  RefreshCw,
  Search,
  Settings,
  Sun,
  X,
} from 'lucide-vue-next'

const props = defineProps({
  siteTitle: { type: String, default: 'BentoNAS' },
  searchQuery: { type: String, default: '' },
  hasLocalMatch: { type: Boolean, default: false },
  theme: { type: String, default: 'dark' },
  editMode: { type: Boolean, default: false },
  showStats: { type: Boolean, default: true },
  systemStatus: { default: null },
  refreshing: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:searchQuery',
  'submit-search',
  'toggle-theme',
  'open-settings',
  'toggle-edit',
  'refresh-system',
])

const searchInputRef = ref(null)
const now = ref(new Date())
let clockTimer = null

const formattedHourMin = computed(() => {
  const d = now.value
  const h = String(d.getHours()).padStart(2, '0')
  const m = String(d.getMinutes()).padStart(2, '0')
  return `${h}:${m}`
})

const formattedSeconds = computed(() => {
  return String(now.value.getSeconds()).padStart(2, '0')
})

const formattedDate = computed(() => {
  const d = now.value
  const month = d.getMonth() + 1
  const day = d.getDate()
  const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  return `${month}月${day}日 · ${weekdays[d.getDay()]}`
})

const hasQuery = computed(() => props.searchQuery.trim().length > 0)

function clampPercent(val) {
  if (val == null || Number.isNaN(Number(val))) return 0
  return Math.max(0, Math.min(100, Number(val)))
}

function loadToneClass(percent, healthyIconClass, healthyBarClass) {
  if (percent == null || Number.isNaN(Number(percent))) {
    return { icon: 'text-slate-400 dark:text-slate-500', bar: 'bg-slate-400/40' }
  }
  const n = Number(percent)
  if (n >= 85) {
    return { icon: 'text-rose-500', bar: 'bg-rose-500' }
  }
  if (n >= 65) {
    return { icon: 'text-amber-500', bar: 'bg-amber-500' }
  }
  return { icon: healthyIconClass, bar: healthyBarClass }
}

const cpuTone = computed(() =>
  loadToneClass(props.systemStatus?.cpu_percent, 'text-blue-500', 'bg-blue-500')
)
const memTone = computed(() =>
  loadToneClass(props.systemStatus?.memory_percent, 'text-emerald-500', 'bg-emerald-500')
)
const diskTone = computed(() =>
  loadToneClass(props.systemStatus?.disk_percent, 'text-sky-500', 'bg-sky-500')
)

const cpuBarWidth = computed(() => `${clampPercent(props.systemStatus?.cpu_percent)}%`)
const memBarWidth = computed(() => `${clampPercent(props.systemStatus?.memory_percent)}%`)
const diskBarWidth = computed(() => `${clampPercent(props.systemStatus?.disk_percent)}%`)

function handleKeydown(e) {
  const activeTag = document.activeElement?.tagName?.toLowerCase()
  const isTyping =
    activeTag === 'input' ||
    activeTag === 'textarea' ||
    activeTag === 'select' ||
    document.activeElement?.isContentEditable
  const hasModalOpen = Boolean(document.querySelector('dialog[open]'))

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

onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  if (clockTimer) window.clearInterval(clockTimer)
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <header class="grid grid-cols-1 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
    <!-- Card 1: Brand Title + Minimal Digital Clock (+ Mobile Actions) -->
    <div
      class="bento-surface rounded-2xl px-4 py-3.5 sm:py-3.5 sm:min-h-[92px] flex items-center justify-between sm:justify-center gap-3"
    >
      <div class="flex flex-col items-start sm:items-center gap-1.5 min-w-0">
        <div class="flex items-center gap-1.5 max-w-full leading-snug">
          <span
            class="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_6px_rgba(59,130,246,0.7)] shrink-0"
            aria-hidden="true"
          />
          <span class="text-[11px] font-semibold tracking-wide text-slate-500 dark:text-slate-400 truncate">
            {{ siteTitle || 'BentoNAS' }}
          </span>
        </div>

        <div class="flex items-baseline gap-0.5 tabular-nums leading-[1.1]">
          <span class="text-[22px] sm:text-[23px] font-semibold tracking-tight text-slate-900 dark:text-white">
            {{ formattedHourMin }}
          </span>
          <span class="text-xs font-medium text-slate-400 dark:text-slate-500">
            :{{ formattedSeconds }}
          </span>
        </div>

        <div class="text-[11px] text-slate-500 dark:text-slate-400 tabular-nums leading-snug">
          {{ formattedDate }}
        </div>
      </div>

      <!-- Mobile Action Buttons (hidden on sm+) -->
      <div class="flex sm:hidden items-center gap-1.5 shrink-0">
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-white/[0.05] hover:bg-slate-200/70 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          :title="theme === 'dark' ? '切换浅色模式' : '切换深色模式'"
          aria-label="切换深浅色主题"
          @click="emit('toggle-theme')"
        >
          <Sun v-if="theme === 'dark'" class="w-4 h-4" />
          <Moon v-else class="w-4 h-4" />
        </button>
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-white/[0.05] hover:bg-slate-200/70 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          title="面板设置"
          aria-label="打开面板设置"
          @click="emit('open-settings')"
        >
          <Settings class="w-4 h-4" />
        </button>
        <button
          type="button"
          class="h-9 px-2.5 rounded-xl flex items-center justify-center gap-1 text-xs font-medium transition-all cursor-pointer bento-focus"
          :class="
            editMode
              ? 'bg-blue-500 text-white shadow-[0_2px_10px_-2px_rgba(59,130,246,0.55)]'
              : 'bg-slate-100/80 dark:bg-white/[0.05] text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-white/10'
          "
          :title="editMode ? '完成编辑' : '进入编辑模式'"
          aria-label="切换编辑模式"
          @click="emit('toggle-edit')"
        >
          <Check v-if="editMode" class="w-3.5 h-3.5" />
          <Pencil v-else class="w-3.5 h-3.5" />
          <span v-if="editMode">完成</span>
        </button>
      </div>
    </div>

    <!-- Card 2: Smart Search Box + Upgraded Status Capsule + Desktop Actions -->
    <div
      class="bento-surface rounded-2xl px-3.5 py-3 sm:px-5 sm:py-3 sm:min-h-[92px] sm:col-span-2 md:col-span-3 lg:col-span-4 min-w-0 flex items-center justify-between gap-3 sm:gap-4"
    >
      <!-- Center: Smart Search Box (max-width constrained for visual balance) -->
      <div class="relative flex-1 min-w-0 sm:max-w-[420px] group/search">
        <Search
          class="w-4 h-4 text-slate-400 dark:text-slate-500 group-focus-within/search:text-blue-500 transition-colors absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
        />
        <input
          ref="searchInputRef"
          type="text"
          :value="searchQuery"
          placeholder="搜索本地服务，或按 Enter 网页搜索..."
          aria-label="搜索服务或网页"
          class="w-full h-10 pl-10 pr-28 rounded-xl text-sm bg-slate-100/85 dark:bg-white/[0.045] border border-black/[0.04] dark:border-white/[0.06] hover:border-black/[0.08] dark:hover:border-white/[0.10] focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/15 focus:bg-white dark:focus:bg-[#1C1C22] text-slate-900 dark:text-slate-100 placeholder:text-slate-400 dark:placeholder:text-slate-500 outline-none transition-all"
          @input="emit('update:searchQuery', $event.target.value)"
          @keydown="handleInputKeydown"
        />
        <div class="absolute right-2.5 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
          <button
            v-if="hasQuery"
            type="button"
            class="p-1 rounded-md text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer"
            aria-label="清空搜索"
            @click="clearSearch"
          >
            <X class="w-3.5 h-3.5" />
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
            class="hidden sm:inline-flex items-center justify-center min-w-[22px] h-5 px-1.5 text-[11px] font-mono rounded-md bg-white/80 dark:bg-white/[0.07] border border-black/[0.07] dark:border-white/[0.09] text-slate-400 dark:text-slate-400 shadow-[0_1px_0_rgba(0,0,0,0.04)] select-none"
          >
            /
          </kbd>
        </div>
      </div>

      <!-- Right (Desktop): Upgraded NAS Status Capsule + Action Buttons -->
      <div class="hidden sm:flex items-center gap-2 shrink-0">
        <!-- Optional NAS Status Capsule with Micro Progress Bars (Desktop lg+) -->
        <div
          v-if="showStats"
          class="hidden lg:flex items-center gap-3 px-3 h-10 rounded-xl bg-slate-100/80 dark:bg-white/[0.035] border border-black/[0.045] dark:border-white/[0.065] text-xs text-slate-700 dark:text-slate-200 tabular-nums"
        >
          <!-- CPU -->
          <div
            class="flex flex-col gap-1 min-w-[48px] cursor-default"
            :title="
              systemStatus?.cpu_percent != null
                ? `CPU 占用率：${systemStatus.cpu_percent}%`
                : 'CPU 占用率'
            "
          >
            <div class="flex items-center gap-1 leading-none">
              <Cpu class="w-3 h-3 shrink-0 transition-colors" :class="cpuTone.icon" />
              <span class="text-[11.5px] font-medium whitespace-nowrap">
                {{ systemStatus?.cpu_percent != null ? `${systemStatus.cpu_percent}%` : '--' }}
              </span>
            </div>
            <div class="w-full h-[3px] rounded-full bg-black/[0.07] dark:bg-white/[0.09] overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-300"
                :class="cpuTone.bar"
                :style="{ width: cpuBarWidth }"
              />
            </div>
          </div>

          <span class="w-px h-5 bg-black/[0.07] dark:bg-white/[0.08]" aria-hidden="true" />

          <!-- Memory -->
          <div
            class="flex flex-col gap-1 min-w-[48px] cursor-default"
            :title="
              systemStatus?.memory_percent != null
                ? `内存占用率：${systemStatus.memory_percent}%`
                : '内存占用率'
            "
          >
            <div class="flex items-center gap-1 leading-none">
              <MemoryStick class="w-3 h-3 shrink-0 transition-colors" :class="memTone.icon" />
              <span class="text-[11.5px] font-medium whitespace-nowrap">
                {{ systemStatus?.memory_percent != null ? `${systemStatus.memory_percent}%` : '--' }}
              </span>
            </div>
            <div class="w-full h-[3px] rounded-full bg-black/[0.07] dark:bg-white/[0.09] overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-300"
                :class="memTone.bar"
                :style="{ width: memBarWidth }"
              />
            </div>
          </div>

          <span class="w-px h-5 bg-black/[0.07] dark:bg-white/[0.08]" aria-hidden="true" />

          <!-- Disk -->
          <div
            class="flex flex-col gap-1 min-w-[66px] cursor-default"
            :title="
              systemStatus?.disk_free_gb != null
                ? `磁盘剩余空间：${systemStatus.disk_free_gb}G${
                    systemStatus?.disk_percent != null ? `（已用 ${systemStatus.disk_percent}%）` : ''
                  }`
                : '磁盘剩余空间'
            "
          >
            <div class="flex items-center gap-1 leading-none">
              <HardDrive class="w-3 h-3 shrink-0 transition-colors" :class="diskTone.icon" />
              <span class="text-[11.5px] font-medium whitespace-nowrap">
                {{ systemStatus?.disk_free_gb != null ? `余 ${systemStatus.disk_free_gb}G` : '--' }}
              </span>
            </div>
            <div class="w-full h-[3px] rounded-full bg-black/[0.07] dark:bg-white/[0.09] overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-300"
                :class="diskTone.bar"
                :style="{ width: diskBarWidth }"
              />
            </div>
          </div>

          <button
            type="button"
            class="-mr-1 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-100 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] transition-colors cursor-pointer bento-focus"
            title="手动刷新系统状态与服务探活"
            aria-label="刷新系统状态与服务探活"
            @click="emit('refresh-system')"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': refreshing }" />
          </button>
        </div>

        <!-- Theme Toggle -->
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white transition-all cursor-pointer bento-focus"
          :title="theme === 'dark' ? '切换浅色模式' : '切换深色模式'"
          aria-label="切换深浅色主题"
          @click="emit('toggle-theme')"
        >
          <Sun v-if="theme === 'dark'" class="w-4 h-4" />
          <Moon v-else class="w-4 h-4" />
        </button>

        <!-- Settings Drawer Trigger -->
        <button
          type="button"
          class="w-9 h-9 rounded-xl flex items-center justify-center text-slate-600 dark:text-slate-300 bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white transition-all cursor-pointer bento-focus"
          title="面板设置"
          aria-label="打开面板设置"
          @click="emit('open-settings')"
        >
          <Settings class="w-4 h-4" />
        </button>

        <!-- Edit Mode Toggle -->
        <button
          type="button"
          class="h-9 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium border transition-all cursor-pointer bento-focus"
          :class="
            editMode
              ? 'bg-blue-500 border-blue-400/50 text-white shadow-[0_4px_14px_-4px_rgba(59,130,246,0.65)] hover:bg-blue-600'
              : 'bg-slate-100/70 dark:bg-white/[0.035] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white'
          "
          :title="editMode ? '完成编辑' : '编辑卡片布局'"
          @click="emit('toggle-edit')"
        >
          <Check v-if="editMode" class="w-3.5 h-3.5" />
          <Pencil v-else class="w-3.5 h-3.5" />
          <span>{{ editMode ? '完成' : '编辑' }}</span>
        </button>
      </div>
    </div>
  </header>
</template>
