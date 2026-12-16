<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ArrowUpRight, GripVertical, Pencil, Trash2 } from 'lucide-vue-next'
import { getLucideIcon } from '../utils/icons'

const props = defineProps({
  item: { type: Object, required: true },
  editMode: { type: Boolean, default: false },
  online: { default: null },
  isTopMatch: { type: Boolean, default: false },
  preview: { type: Boolean, default: false },
})

const emit = defineEmits(['edit', 'delete', 'toggle-size'])

const confirmingDelete = ref(false)
let confirmTimer = null

const isWide = computed(() => props.item.size === '2x1')
const LucideIcon = computed(() => getLucideIcon(props.item.icon_value))

function parseHexRgb(color) {
  const raw = (color || '').trim()
  const m6 = /^#([0-9a-fA-F]{6})$/.exec(raw)
  if (m6) {
    const num = parseInt(m6[1], 16)
    return [(num >> 16) & 255, (num >> 8) & 255, num & 255]
  }
  const m3 = /^#([0-9a-fA-F]{3})$/.exec(raw)
  if (m3) {
    return m3[1].split('').map((c) => parseInt(c + c, 16))
  }
  return [59, 130, 246]
}

const accentRgb = computed(() => parseHexRgb(props.item.icon_color || '#3B82F6'))

const cardAuraStyle = computed(() => {
  const [r, g, b] = accentRgb.value
  return {
    background: `radial-gradient(120% 95% at 0% 0%, rgba(${r}, ${g}, ${b}, 0.13) 0%, rgba(${r}, ${g}, ${b}, 0.03) 45%, transparent 72%)`,
  }
})

const iconDockStyle = computed(() => {
  const hex = props.item.icon_color || '#3B82F6'
  const [r, g, b] = accentRgb.value
  return {
    background: `linear-gradient(145deg, rgba(${r}, ${g}, ${b}, 0.20) 0%, rgba(${r}, ${g}, ${b}, 0.09) 100%)`,
    borderColor: `rgba(${r}, ${g}, ${b}, 0.22)`,
    boxShadow: `inset 0 1px 0 rgba(255, 255, 255, 0.22), 0 2px 8px -3px rgba(${r}, ${g}, ${b}, 0.28)`,
    color: hex,
  }
})

const hostnameHint = computed(() => {
  if (!props.item.url) return '192.168.1.10'
  try {
    const u = new URL(props.item.url)
    return u.host
  } catch {
    return props.item.url
  }
})

function resetConfirm() {
  confirmingDelete.value = false
  if (confirmTimer) {
    window.clearTimeout(confirmTimer)
    confirmTimer = null
  }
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

function handleEditClick(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('edit', props.item)
}

function handleToggleSize(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('toggle-size', props.item)
}

function handleCardClick(e) {
  if (props.editMode || props.preview) {
    e.preventDefault()
  }
}

watch(
  () => props.editMode,
  (val) => {
    if (!val) resetConfirm()
  }
)

onBeforeUnmount(() => {
  if (confirmTimer) window.clearTimeout(confirmTimer)
})
</script>

<template>
  <div
    class="relative h-full"
    :class="[
      !preview ? 'sortable-item' : '',
      isWide ? 'col-span-2' : 'col-span-1',
    ]"
    :data-id="item.id"
  >
    <a
      :href="preview ? undefined : item.url"
      :target="preview ? undefined : item.open_in_new_tab ? '_blank' : '_self'"
      :rel="!preview && item.open_in_new_tab ? 'noopener noreferrer' : undefined"
      :tabindex="preview ? -1 : undefined"
      class="group relative flex h-full w-full rounded-2xl bento-surface select-none overflow-hidden bento-focus"
      :class="[
        isWide
          ? editMode
            ? 'flex-row items-center gap-3 p-3.5 pr-36'
            : 'flex-row items-center gap-3.5 p-3.5'
          : editMode
            ? 'flex-col justify-start pt-2.5 px-3 pb-9'
            : 'flex-col justify-center gap-2 p-3 sm:p-3.5',
        preview
          ? 'cursor-default'
          : editMode
            ? 'cursor-default ring-1 ring-blue-500/25 dark:ring-blue-400/25'
            : 'bento-card-interactive cursor-pointer',
        isTopMatch && !editMode && !preview
          ? 'ring-2 ring-blue-500/65 dark:ring-blue-400/65 border-blue-500/40'
          : '',
      ]"
      @click="handleCardClick"
    >
      <!-- Subtle Brand-Tinted Corner Aura -->
      <div
        class="pointer-events-none absolute inset-0 transition-opacity duration-300"
        :class="
          isWide
            ? 'opacity-40 dark:opacity-55 group-hover:opacity-90 dark:group-hover:opacity-100'
            : 'opacity-0 group-hover:opacity-80 dark:group-hover:opacity-100'
        "
        :style="cardAuraStyle"
        aria-hidden="true"
      />

      <!-- ==================== 2x1 Wide Bento Card Layout ==================== -->
      <template v-if="isWide">
        <!-- Left: Featured Icon Dock -->
        <div
          v-if="item.icon_type === 'local' && item.icon_value"
          class="relative z-[1] w-11 h-11 rounded-[14px] flex items-center justify-center shrink-0 bg-slate-100/90 dark:bg-white/[0.08] border border-black/[0.06] dark:border-white/[0.09] shadow-sm overflow-hidden"
        >
          <img
            :src="item.icon_value"
            :alt="item.title || '服务图标'"
            class="w-full h-full p-1.5 object-contain"
            loading="lazy"
          />
        </div>
        <div
          v-else
          class="relative z-[1] w-11 h-11 rounded-[14px] flex items-center justify-center shrink-0 border transition-transform duration-200"
          :style="iconDockStyle"
        >
          <component :is="LucideIcon" class="w-5 h-5" :stroke-width="2" />
        </div>

        <!-- Center: Title + Subtitle Stack -->
        <div class="relative z-[1] flex-1 min-w-0 flex flex-col justify-center">
          <h3
            class="text-[15px] font-semibold tracking-[-0.015em] text-slate-900 dark:text-slate-50 truncate leading-snug"
          >
            {{ item.title || '未命名服务' }}
          </h3>
          <p
            v-if="item.subtitle"
            class="text-xs text-slate-500 dark:text-slate-400 truncate leading-snug mt-0.5"
          >
            {{ item.subtitle }}
          </p>
        </div>

        <!-- Right: Status + Hover Arrow + Hostname Chip (Non-edit mode) -->
        <div
          v-if="!editMode"
          class="relative z-[1] flex flex-col items-end justify-between self-stretch py-0.5 shrink-0 gap-1.5"
        >
          <div class="flex items-center gap-1.5">
            <span
              v-if="isTopMatch"
              class="text-[10px] font-medium px-1.5 py-0.5 rounded-md bg-blue-500/15 text-blue-600 dark:text-blue-400 border border-blue-500/20"
            >
              ↵ 直达
            </span>
            <span
              v-if="item.check_status === 1 && online !== null"
              class="w-2 h-2 rounded-full transition-colors"
              :class="
                online
                  ? 'bg-emerald-500 ring-2 ring-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.55)]'
                  : 'bg-slate-300 dark:bg-white/20 ring-2 ring-black/[0.04] dark:ring-white/[0.05]'
              "
              :title="online ? '服务在线' : '服务离线或不可达'"
            />
            <ArrowUpRight
              v-if="!preview"
              class="hidden sm:block w-3.5 h-3.5 text-slate-400 dark:text-slate-400 opacity-0 -translate-x-0.5 translate-y-0.5 group-hover:opacity-100 group-hover:translate-x-0 group-hover:translate-y-0 transition-all duration-150"
            />
          </div>

          <span
            class="text-[10.5px] font-mono px-2 py-0.5 rounded-md bg-slate-100/90 dark:bg-white/[0.05] border border-black/[0.04] dark:border-white/[0.06] text-slate-500 dark:text-slate-400 truncate max-w-[130px] sm:max-w-[160px]"
          >
            {{ hostnameHint }}
          </span>
        </div>
      </template>

      <!-- ==================== 1x1 Standard Bento Card Layout ==================== -->
      <template v-else>
        <!-- Top Row: Normalized Icon Dock + Title + Status Dot -->
        <div class="relative z-[1] flex items-center justify-between gap-1.5 sm:gap-2 min-w-0">
          <div class="flex items-center gap-2 sm:gap-2.5 min-w-0 flex-1">
            <div
              v-if="item.icon_type === 'local' && item.icon_value"
              class="rounded-xl flex items-center justify-center shrink-0 bg-slate-100/90 dark:bg-white/[0.08] border border-black/[0.06] dark:border-white/[0.09] shadow-sm overflow-hidden"
              :class="editMode ? 'w-8 h-8' : 'w-8 h-8 sm:w-9 sm:h-9'"
            >
              <img
                :src="item.icon_value"
                :alt="item.title || '服务图标'"
                class="w-full h-full p-1.5 object-contain"
                loading="lazy"
              />
            </div>
            <div
              v-else
              class="rounded-xl flex items-center justify-center shrink-0 border"
              :class="editMode ? 'w-8 h-8' : 'w-8 h-8 sm:w-9 sm:h-9'"
              :style="iconDockStyle"
            >
              <component
                :is="LucideIcon"
                :class="editMode ? 'w-4 h-4' : 'w-4 h-4 sm:w-[18px] sm:h-[18px]'"
                :stroke-width="2"
              />
            </div>

            <h3
              class="font-semibold tracking-[-0.01em] text-slate-900 dark:text-slate-50 truncate leading-snug"
              :class="editMode ? 'text-[13.5px]' : 'text-[13.5px] sm:text-[14.5px]'"
            >
              {{ item.title || '未命名服务' }}
            </h3>
          </div>

          <!-- Non-edit mode status indicator -->
          <div v-if="!editMode" class="flex items-center gap-1.5 shrink-0">
            <span
              v-if="isTopMatch"
              class="text-[10px] font-medium px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-600 dark:text-blue-400"
            >
              ↵
            </span>
            <span
              v-if="item.check_status === 1 && online !== null"
              class="w-2 h-2 rounded-full transition-colors"
              :class="
                online
                  ? 'bg-emerald-500 ring-2 ring-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.55)]'
                  : 'bg-slate-300 dark:bg-white/20 ring-2 ring-black/[0.04] dark:ring-white/[0.05]'
              "
              :title="online ? '服务在线' : '服务离线或不可达'"
            />
            <ArrowUpRight
              v-if="!preview"
              class="hidden sm:block w-3.5 h-3.5 text-slate-400 opacity-0 -translate-x-0.5 translate-y-0.5 group-hover:opacity-100 group-hover:translate-x-0 group-hover:translate-y-0 transition-all duration-150"
            />
          </div>
        </div>

        <!-- Bottom Row: Subtitle (hidden in 1x1 edit mode so toolbar never covers title) -->
        <p
          v-if="item.subtitle && !editMode"
          class="relative z-[1] text-[11.5px] text-slate-500 dark:text-slate-400 truncate leading-tight"
        >
          {{ item.subtitle }}
        </p>
      </template>
    </a>

    <!-- Edit Mode Toolbar (Non-overlapping: bottom dock on 1x1, right-center dock on 2x1) -->
    <div
      v-if="editMode && !preview"
      class="absolute z-10 flex items-center rounded-xl bg-slate-100/95 dark:bg-[#1E1E25]/95 border border-black/[0.07] dark:border-white/[0.10] shadow-sm backdrop-blur-md"
      :class="
        isWide
          ? 'right-3 top-1/2 -translate-y-1/2 gap-0.5 px-1.5 py-1'
          : 'bottom-2 left-2.5 right-2.5 justify-between px-1.5 py-0.5'
      "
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
        <button
          type="button"
          class="px-1.5 py-0.5 rounded-lg text-[10px] font-mono font-semibold text-slate-600 dark:text-slate-300 hover:bg-black/[0.06] dark:hover:bg-white/10 transition-colors cursor-pointer"
          :title="isWide ? '切换为 1×1' : '切换为 2×1'"
          @click="handleToggleSize"
        >
          {{ isWide ? '2×1' : '1×1' }}
        </button>

        <button
          type="button"
          class="p-1 rounded-lg text-slate-500 dark:text-slate-300 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 transition-colors cursor-pointer"
          title="编辑服务"
          aria-label="编辑服务"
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
          :title="confirmingDelete ? '再次点击确认删除' : '删除服务'"
          aria-label="删除服务"
          @click="handleDeleteClick"
        >
          <span v-if="confirmingDelete">确认?</span>
          <Trash2 v-else class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  </div>
</template>
