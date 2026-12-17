<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Activity, GripVertical, HardDrive, Pencil, RefreshCw, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { parseStatsWidgetConfig } from '../utils/widgetConfig'

const PREVIEW_STATUS = Object.freeze({
  cpu_percent: 24.5,
  memory_percent: 58.2,
  disk_percent: 64.0,
  disk_free_gb: 512.4,
})

const props = defineProps({
  item: { type: Object, required: true },
  editMode: { type: Boolean, default: false },
  preview: { type: Boolean, default: false },
})

const emit = defineEmits(['edit', 'delete'])

const status = ref(props.preview ? { ...PREVIEW_STATUS } : null)
const refreshing = ref(false)
const confirmingDelete = ref(false)

let pollTimer = null
let confirmTimer = null
let inFlight = false

const parsedConfig = computed(() => parseStatsWidgetConfig(props.item?.widget_config))
const refreshInterval = computed(() => parsedConfig.value.refresh_interval)

const displayStatus = computed(() => (props.preview ? PREVIEW_STATUS : status.value))

function clampPercent(val) {
  if (val == null || Number.isNaN(Number(val))) return 0
  return Math.max(0, Math.min(100, Number(val)))
}

function formatPercent(val) {
  if (val == null || Number.isNaN(Number(val))) return '--'
  return `${Number(val).toFixed(1)}%`
}

function getMetricTone(val) {
  if (val == null || Number.isNaN(Number(val))) {
    return {
      fill: 'transparent',
      textClass: 'text-slate-400 dark:text-slate-500',
    }
  }
  const n = Number(val)
  if (n > 90) {
    return {
      fill: '#EF4444',
      textClass: 'text-red-500 dark:text-red-400',
    }
  }
  if (n >= 75) {
    return {
      fill: '#F59E0B',
      textClass: 'text-amber-600 dark:text-amber-400',
    }
  }
  return {
    fill: '#3B82F6',
    textClass: 'text-slate-800 dark:text-slate-100',
  }
}

const metrics = computed(() => {
  const s = displayStatus.value
  const list = [
    { key: 'cpu', label: 'CPU 占用', value: s?.cpu_percent ?? null },
    { key: 'mem', label: '内存占用', value: s?.memory_percent ?? null },
    { key: 'disk', label: '存储空间', value: s?.disk_percent ?? null },
  ]
  return list.map((m) => ({
    ...m,
    percent: clampPercent(m.value),
    formatted: formatPercent(m.value),
    tone: getMetricTone(m.value),
  }))
})

const diskFreeText = computed(() => {
  const free = displayStatus.value?.disk_free_gb
  if (free == null || Number.isNaN(Number(free))) {
    return '存储可用 -- GB'
  }
  return `存储可用 ${free} GB`
})

const iconDockStyle = {
  background:
    'linear-gradient(145deg, rgba(59, 130, 246, 0.20) 0%, rgba(59, 130, 246, 0.09) 100%)',
  borderColor: 'rgba(59, 130, 246, 0.22)',
  boxShadow:
    'inset 0 1px 0 rgba(255, 255, 255, 0.22), 0 2px 8px -3px rgba(59, 130, 246, 0.28)',
  color: '#3B82F6',
}

const cardAuraStyle = {
  background:
    'radial-gradient(120% 95% at 0% 0%, rgba(59, 130, 246, 0.12) 0%, rgba(59, 130, 246, 0.03) 45%, transparent 72%)',
}

async function fetchStatus() {
  if (props.preview || inFlight) return
  inFlight = true
  refreshing.value = true
  try {
    const res = await api.getSystemStatus()
    status.value = res || null
  } catch {
    // Keep last known status or null fallback ('--')
  } finally {
    inFlight = false
    refreshing.value = false
  }
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling() {
  stopPolling()
  if (props.preview) return
  if (refreshInterval.value <= 0) return
  if (document.visibilityState === 'hidden') return

  pollTimer = window.setInterval(() => {
    fetchStatus()
  }, refreshInterval.value * 1000)
}

function handleVisibilityChange() {
  if (props.preview) return
  if (document.visibilityState === 'hidden') {
    stopPolling()
  } else {
    fetchStatus()
    startPolling()
  }
}

async function handleManualRefresh(e) {
  e.preventDefault()
  e.stopPropagation()
  if (props.preview) return
  await fetchStatus()
  startPolling()
}

function resetConfirm() {
  confirmingDelete.value = false
  if (confirmTimer) {
    window.clearTimeout(confirmTimer)
    confirmTimer = null
  }
}

function handleEditClick(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('edit', props.item)
}

function handleDeleteClick(e) {
  e.preventDefault()
  e.stopPropagation()
  if (!confirmingDelete.value) {
    confirmingDelete.value = true
    confirmTimer = window.setTimeout(() => {
      confirmingDelete.value = false
      confirmTimer = null
    }, 3000)
    return
  }
  resetConfirm()
  emit('delete', props.item)
}

watch(refreshInterval, () => {
  if (!props.preview) {
    startPolling()
  }
})

watch(
  () => props.editMode,
  (val) => {
    if (!val) resetConfirm()
  }
)

onMounted(() => {
  if (props.preview) return
  fetchStatus()
  startPolling()
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onBeforeUnmount(() => {
  stopPolling()
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  if (confirmTimer) window.clearTimeout(confirmTimer)
})
</script>

<template>
  <div
    class="relative h-full col-span-1 row-span-2"
    :class="!preview ? 'sortable-item' : ''"
    :data-id="item.id"
  >
    <article
      class="group relative flex flex-col h-full w-full rounded-2xl bento-surface select-none overflow-hidden cursor-default"
      :class="[
        editMode && !preview
          ? 'pt-10 pb-2.5 px-3.5 ring-1 ring-blue-500/25 dark:ring-blue-400/25'
          : 'p-3.5',
      ]"
    >
      <!-- Subtle Brand-Tinted Corner Aura -->
      <div
        class="pointer-events-none absolute inset-0 opacity-40 dark:opacity-55 transition-opacity duration-300"
        :style="cardAuraStyle"
        aria-hidden="true"
      />

      <!-- Top Section: Activity Icon Box + Title + Manual Refresh Button -->
      <div class="relative z-[1] flex items-center justify-between gap-2 min-w-0 shrink-0">
        <div class="flex items-center gap-2 min-w-0 flex-1">
          <div
            class="rounded-xl flex items-center justify-center shrink-0 border"
            :class="editMode && !preview ? 'w-6 h-6 rounded-lg' : 'w-7 h-7'"
            :style="iconDockStyle"
          >
            <Activity
              :class="editMode && !preview ? 'w-3.5 h-3.5' : 'w-3.5 h-3.5'"
              :stroke-width="2.1"
            />
          </div>
          <h3
            class="font-semibold tracking-[-0.015em] text-slate-900 dark:text-slate-50 truncate leading-tight"
            :class="editMode && !preview ? 'text-[13px]' : 'text-[13.5px]'"
          >
            {{ item.title || '系统状态' }}
          </h3>
        </div>

        <div v-if="!editMode" class="flex items-center gap-0.5 shrink-0">
          <button
            v-if="!preview"
            type="button"
            class="w-6 h-6 rounded-lg flex items-center justify-center text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-all duration-150 cursor-pointer bento-focus"
            title="修改组件信息"
            aria-label="修改组件信息"
            @click="handleEditClick"
          >
            <Pencil class="w-3.5 h-3.5" />
          </button>

          <button
            type="button"
            class="w-6 h-6 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-100 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] transition-colors shrink-0 bento-focus"
            :class="preview ? 'pointer-events-none opacity-65' : 'cursor-pointer'"
            :tabindex="preview ? -1 : undefined"
            title="手动刷新系统状态"
            aria-label="手动刷新系统状态"
            @click="handleManualRefresh"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': refreshing }" />
          </button>
        </div>
      </div>

      <!-- Middle Section: CPU / Memory / Disk Progress Bars -->
      <div
        class="relative z-[1] flex-1 flex flex-col justify-center min-h-0"
        :class="editMode && !preview ? 'gap-1.5 my-1.5' : 'gap-2.5 my-2'"
      >
        <div v-for="metric in metrics" :key="metric.key" class="space-y-1">
          <div class="flex items-center justify-between gap-2 text-[11px] leading-none">
            <span class="font-medium text-slate-500 dark:text-slate-400 truncate">
              {{ metric.label }}
            </span>
            <span
              class="font-semibold tabular-nums shrink-0"
              :class="metric.tone.textClass"
            >
              {{ metric.formatted }}
            </span>
          </div>
          <progress
            class="bento-progress"
            :value="metric.percent"
            max="100"
            :aria-label="`${metric.label} ${metric.formatted}`"
            :style="{ '--progress-bar-fill': metric.tone.fill }"
          />
        </div>
      </div>

      <!-- Bottom Section: Available Disk Space -->
      <div
        class="relative z-[1] mt-auto pt-1.5 border-t border-black/[0.05] dark:border-white/[0.06] flex items-center gap-1.5 min-w-0 shrink-0"
      >
        <HardDrive class="w-3 h-3 text-slate-400 dark:text-slate-500 shrink-0" />
        <span class="text-[11px] font-medium tabular-nums text-slate-500 dark:text-slate-400 truncate">
          {{ diskFreeText }}
        </span>
      </div>
    </article>

    <!-- Edit Mode Toolbar (Identical position, drag handle & controls as ServiceCard.vue) -->
    <div
      v-if="editMode && !preview"
      class="absolute z-10 top-2 right-2.5 gap-0.5 px-1.5 py-0.5 flex items-center rounded-xl bg-slate-100/95 dark:bg-[#1E1E25]/95 border border-black/[0.07] dark:border-white/[0.10] shadow-sm backdrop-blur-md"
    >
      <button
        type="button"
        class="drag-handle p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 cursor-grab active:cursor-grabbing transition-colors"
        title="拖拽排序"
        aria-label="拖拽排序"
      >
        <GripVertical class="w-3.5 h-3.5" />
      </button>

      <div class="flex items-center gap-0.5">
        <span
          class="px-1.5 py-0.5 rounded-lg text-[10px] font-mono font-semibold text-slate-400 dark:text-slate-500 select-none cursor-not-allowed"
          title="系统状态组件固定为 1×2"
        >
          1×2
        </span>

        <button
          type="button"
          class="p-1 rounded-lg text-slate-500 dark:text-slate-300 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 transition-colors cursor-pointer"
          title="编辑组件"
          aria-label="编辑组件"
          @click="handleEditClick"
        >
          <Pencil class="w-3.5 h-3.5" />
        </button>

        <button
          type="button"
          class="rounded-lg transition-all flex items-center justify-center cursor-pointer"
          :class="
            confirmingDelete
              ? 'px-2 py-0.5 bg-red-500 text-white text-[11px] font-medium hover:bg-red-600 shadow-sm'
              : 'p-1 text-slate-500 dark:text-slate-300 hover:text-red-500 hover:bg-red-500/10'
          "
          :title="confirmingDelete ? '再次点击确认删除' : '删除组件'"
          aria-label="删除组件"
          @click="handleDeleteClick"
        >
          <span v-if="confirmingDelete">确认?</span>
          <Trash2 v-else class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  </div>
</template>
