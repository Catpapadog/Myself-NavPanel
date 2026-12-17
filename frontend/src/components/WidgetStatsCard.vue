<script setup>
import { computed } from 'vue'
import { Activity, HardDrive, Pencil, RefreshCw } from 'lucide-vue-next'
import CardEditToolbar from './CardEditToolbar.vue'
import { useSystemStatus } from '../composables/useSystemStatus'
import { parseStatsWidgetConfig } from '../utils/widgetConfig'

const PREVIEW_STATUS = Object.freeze({
  cpu_percent: 24.5,
  memory_percent: 58.2,
  disk_percent: 64.0,
  disk_free_gb: 512.4,
  disks: [{ name: '存储空间', percent: 64.0, free_gb: 512.4, total_gb: 1423.3 }],
})

const props = defineProps({
  item: { type: Object, required: true },
  editMode: { type: Boolean, default: false },
  preview: { type: Boolean, default: false },
  paused: { type: Boolean, default: false },
})

const emit = defineEmits(['edit', 'delete', 'toggle-size'])

const isWideBar = computed(() => props.item?.size === '5x1')
const gridSpanClass = computed(() =>
  isWideBar.value
    ? 'col-span-2 sm:col-span-3 md:col-span-4 lg:col-span-5 row-span-2 sm:row-span-1'
    : 'col-span-1 row-span-2'
)

const parsedConfig = computed(() => parseStatsWidgetConfig(props.item?.widget_config))
const refreshInterval = computed(() => parsedConfig.value.refresh_interval)
const isPaused = computed(() => props.paused)
const isPreview = computed(() => props.preview)

const { status, refreshing, manualRefresh } = useSystemStatus({
  intervalSec: refreshInterval,
  paused: isPaused,
  preview: isPreview,
})

const displayStatus = computed(() => (props.preview ? PREVIEW_STATUS : status.value))

function clampPercent(val) {
  if (val == null || Number.isNaN(Number(val))) return 0
  return Math.max(0, Math.min(100, Number(val)))
}

function formatPercent(val) {
  if (val == null || Number.isNaN(Number(val))) return '--'
  return `${Number(val).toFixed(1)}%`
}

function formatStorageSize(gb) {
  if (gb == null || Number.isNaN(Number(gb))) return '--'
  const n = Math.max(0, Number(gb))
  if (n >= 1024) {
    const tb = n / 1024
    return `${tb >= 10 ? tb.toFixed(1) : tb.toFixed(2)} TB`
  }
  return `${n.toFixed(1)} GB`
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

function buildMetricItem(key, label, value, extra = {}) {
  return {
    key,
    label,
    value,
    percent: clampPercent(value),
    formatted: formatPercent(value),
    tone: getMetricTone(value),
    ...extra,
  }
}

const rawDisks = computed(() => {
  const list = displayStatus.value?.disks
  return Array.isArray(list) ? list : []
})

const isMultiDisk = computed(() => rawDisks.value.length > 1)

const useCompactCpuMem = computed(
  () => isMultiDisk.value && (rawDisks.value.length > 2 || (props.editMode && !props.preview))
)

const cpuMemMetrics = computed(() => {
  const s = displayStatus.value
  return [
    buildMetricItem('cpu', useCompactCpuMem.value ? 'CPU' : 'CPU 占用', s?.cpu_percent ?? null),
    buildMetricItem('mem', useCompactCpuMem.value ? '内存' : '内存占用', s?.memory_percent ?? null),
  ]
})

const diskMetrics = computed(() => {
  const s = displayStatus.value
  if (rawDisks.value.length === 0) {
    return [buildMetricItem('disk-0', '存储空间', s?.disk_percent ?? null)]
  }
  return rawDisks.value.map((d, idx) => {
    const name = (d?.name || '').trim() || (rawDisks.value.length > 1 ? `存储 ${idx + 1}` : '存储空间')
    const freeText = formatStorageSize(d?.free_gb)
    const totalText = formatStorageSize(d?.total_gb)
    return buildMetricItem(`disk-${idx}-${name}`, name, d?.percent ?? null, {
      freeText,
      totalText,
      tooltip: `${name}：已用 ${formatPercent(d?.percent)}，可用 ${freeText}${d?.total_gb != null ? ` / 共 ${totalText}` : ''}`,
    })
  })
})

const singleDiskAllMetrics = computed(() => [...cpuMemMetrics.value, ...diskMetrics.value])

const wideBarMetrics = computed(() => {
  const s = displayStatus.value
  return [
    buildMetricItem('cpu', 'CPU 占用', s?.cpu_percent ?? null),
    buildMetricItem('mem', '内存占用', s?.memory_percent ?? null),
    ...diskMetrics.value,
  ]
})

const wideBarGridClass = computed(() => {
  const count = wideBarMetrics.value.length
  if (count <= 3) return 'grid-cols-2 sm:grid-cols-3 gap-x-4 sm:gap-x-5 gap-y-2'
  if (count === 4) return 'grid-cols-2 sm:grid-cols-4 gap-x-4 lg:gap-x-5 gap-y-2'
  return 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-x-3.5 gap-y-1.5'
})

const diskFreeText = computed(() => {
  const free = displayStatus.value?.disk_free_gb
  if (free == null || Number.isNaN(Number(free))) {
    return isMultiDisk.value ? '总可用 --' : '存储可用 -- GB'
  }
  const formatted = formatStorageSize(free)
  return isMultiDisk.value ? `总可用 ${formatted}` : `存储可用 ${formatted}`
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

async function handleManualRefresh(e) {
  e.preventDefault()
  e.stopPropagation()
  if (props.preview) return
  await manualRefresh()
}

function handleEditClick(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('edit', props.item)
}
</script>

<template>
  <div
    class="relative h-full"
    :class="[!preview ? 'sortable-item' : '', gridSpanClass]"
    :data-id="item.id"
  >
    <!-- ==================== 5x1 Full-Width Horizontal Dashboard Bar ==================== -->
    <article
      v-if="isWideBar"
      class="group relative flex flex-col sm:flex-row sm:items-center h-full w-full rounded-2xl bento-surface select-none overflow-hidden gap-2.5 sm:gap-4 px-3.5 sm:px-4 py-3"
      :class="[
        editMode && !preview
          ? 'pt-10 sm:pt-3 sm:pr-36 cursor-grab active:cursor-grabbing ring-1 ring-blue-500/25 dark:ring-blue-400/25'
          : 'cursor-default',
      ]"
    >
      <!-- Subtle Brand-Tinted Corner Aura -->
      <div
        class="pointer-events-none absolute inset-0 opacity-40 dark:opacity-55 transition-opacity duration-300"
        :style="cardAuraStyle"
        aria-hidden="true"
      />

      <!-- Left Identity & Total Available Storage -->
      <div class="relative z-[1] flex items-center justify-between sm:justify-start gap-2.5 shrink-0 sm:min-w-[124px]">
        <div class="flex items-center gap-2.5 min-w-0">
          <div
            class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 border"
            :style="iconDockStyle"
          >
            <Activity class="w-[18px] h-[18px]" :stroke-width="2.1" />
          </div>
          <div class="min-w-0">
            <h3 class="text-[14px] font-semibold tracking-[-0.015em] text-slate-900 dark:text-slate-50 truncate leading-tight">
              {{ item.title || '系统状态' }}
            </h3>
            <div class="flex items-center gap-1 mt-0.5 text-[11px] font-medium tabular-nums text-slate-500 dark:text-slate-400">
              <HardDrive class="w-3 h-3 text-slate-400 dark:text-slate-500 shrink-0" />
              <span class="truncate">{{ diskFreeText }}</span>
            </div>
          </div>
        </div>

        <!-- Mobile Actions (shown on < sm in normal mode) -->
        <div v-if="!editMode" class="flex sm:hidden items-center gap-0.5 shrink-0">
          <button
            v-if="!preview"
            type="button"
            class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 transition-colors cursor-pointer bento-focus"
            title="修改组件信息"
            aria-label="修改组件信息"
            @click="handleEditClick"
          >
            <Pencil class="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-100 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] transition-colors bento-focus"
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

      <!-- Hairline Vertical Divider (Desktop/Tablet) -->
      <div
        class="hidden sm:block relative z-[1] w-px self-stretch my-1 bg-black/[0.06] dark:bg-white/[0.08] shrink-0"
        aria-hidden="true"
      />

      <!-- Center Horizontal Metrics Grid -->
      <div
        class="relative z-[1] flex-1 min-w-0 grid items-center"
        :class="wideBarGridClass"
      >
        <div
          v-for="metric in wideBarMetrics"
          :key="metric.key"
          class="space-y-1.5 min-w-0"
          :title="metric.tooltip || undefined"
        >
          <div class="flex items-center justify-between gap-1.5 text-[11px] leading-none">
            <span class="font-medium text-slate-500 dark:text-slate-400 truncate">
              {{ metric.label }}
            </span>
            <span class="inline-flex items-center gap-1 tabular-nums shrink-0">
              <span
                v-if="metric.freeText"
                class="hidden md:inline text-[10px] text-slate-400 dark:text-slate-500"
              >
                {{ metric.freeText }}
              </span>
              <span class="font-semibold" :class="metric.tone.textClass">
                {{ metric.formatted }}
              </span>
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

      <!-- Right Desktop Actions (Normal Mode Only) -->
      <div v-if="!editMode" class="hidden sm:flex relative z-[1] items-center gap-0.5 shrink-0">
        <button
          v-if="!preview"
          type="button"
          class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-all duration-150 cursor-pointer bento-focus"
          title="修改组件信息"
          aria-label="修改组件信息"
          @click="handleEditClick"
        >
          <Pencil class="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-100 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] transition-colors bento-focus"
          :class="preview ? 'pointer-events-none opacity-65' : 'cursor-pointer'"
          :tabindex="preview ? -1 : undefined"
          title="手动刷新系统状态"
          aria-label="手动刷新系统状态"
          @click="handleManualRefresh"
        >
          <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': refreshing }" />
        </button>
      </div>
    </article>

    <!-- ==================== 1x2 Tall Vertical Bento Widget ==================== -->
    <article
      v-else
      class="group relative flex flex-col h-full w-full rounded-2xl bento-surface select-none overflow-hidden"
      :class="[
        editMode && !preview
          ? 'pt-10 pb-2.5 px-3.5 cursor-grab active:cursor-grabbing ring-1 ring-blue-500/25 dark:ring-blue-400/25'
          : 'p-3.5 cursor-default',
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

      <!-- Middle Section: CPU / Memory / Disk(s) Progress Bars -->
      <div
        v-if="!isMultiDisk"
        class="relative z-[1] flex-1 flex flex-col justify-center min-h-0"
        :class="editMode && !preview ? 'gap-1.5 my-1.5' : 'gap-2.5 my-2'"
      >
        <div
          v-for="metric in singleDiskAllMetrics"
          :key="metric.key"
          class="space-y-1"
          :title="metric.tooltip || undefined"
        >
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

      <div
        v-else
        class="relative z-[1] flex-1 flex flex-col min-h-0 gap-1.5 my-1.5 overflow-y-auto no-scrollbar"
        :class="diskMetrics.length > 3 ? 'justify-start' : 'justify-center'"
      >
        <!-- CPU & Memory: side-by-side when 3+ disks or in edit mode, stacked when 2 disks normal mode -->
        <div
          :class="useCompactCpuMem ? 'grid grid-cols-2 gap-2.5 shrink-0' : 'flex flex-col gap-1.5 shrink-0'"
        >
          <div v-for="metric in cpuMemMetrics" :key="metric.key" class="space-y-0.5 min-w-0">
            <div class="flex items-center justify-between gap-1.5 text-[10.5px] leading-none">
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
              class="bento-progress !h-[5px]"
              :value="metric.percent"
              max="100"
              :aria-label="`${metric.label} ${metric.formatted}`"
              :style="{ '--progress-bar-fill': metric.tone.fill }"
            />
          </div>
        </div>

        <!-- Per-disk Independent Progress Rows -->
        <div
          v-for="disk in diskMetrics"
          :key="disk.key"
          class="space-y-0.5 shrink-0"
          :title="disk.tooltip"
        >
          <div class="flex items-center justify-between gap-1.5 text-[10.5px] leading-none">
            <span class="font-medium text-slate-500 dark:text-slate-400 truncate">
              {{ disk.label }}
            </span>
            <span class="inline-flex items-center gap-1 tabular-nums shrink-0">
              <span class="text-[10px] text-slate-400 dark:text-slate-500">
                {{ disk.freeText }}
              </span>
              <span class="font-semibold" :class="disk.tone.textClass">
                {{ disk.formatted }}
              </span>
            </span>
          </div>
          <progress
            class="bento-progress !h-[5px]"
            :value="disk.percent"
            max="100"
            :aria-label="`${disk.label} ${disk.formatted}，可用 ${disk.freeText}`"
            :style="{ '--progress-bar-fill': disk.tone.fill }"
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

    <!-- Edit Mode Toolbar (Shared with ServiceCard.vue) -->
    <CardEditToolbar
      v-if="editMode && !preview"
      :size-label="isWideBar ? '5×1' : '1×2'"
      :next-size-label="isWideBar ? '1×2' : '5×1'"
      :active="editMode"
      edit-title="编辑组件"
      delete-title="删除组件"
      @toggle-size="emit('toggle-size', item)"
      @edit="emit('edit', item)"
      @delete="emit('delete', item)"
    />
  </div>
</template>
