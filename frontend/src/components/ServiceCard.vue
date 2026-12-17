<script setup>
import { computed } from 'vue'
import { ArrowUpRight, Pencil } from 'lucide-vue-next'
import CardEditToolbar from './CardEditToolbar.vue'
import ServiceIcon from './ServiceIcon.vue'

const SIZE_ORDER = ['1x1', '2x1', '1x2', '2x2']
const SIZE_LABELS = {
  '1x1': '1×1',
  '2x1': '2×1',
  '1x2': '1×2',
  '2x2': '2×2',
}

const props = defineProps({
  item: { type: Object, required: true },
  resolvedUrl: { type: String, default: '' },
  editMode: { type: Boolean, default: false },
  online: { default: null },
  isTopMatch: { type: Boolean, default: false },
  preview: { type: Boolean, default: false },
})

const emit = defineEmits(['edit', 'delete', 'toggle-size'])

const effectiveUrl = computed(() => (props.resolvedUrl || props.item.url || '').trim())

const parsedEffectiveUrl = computed(() => {
  const raw = effectiveUrl.value
  if (!raw) return null
  try {
    return new URL(raw)
  } catch {
    return null
  }
})

const safeHref = computed(() => {
  if (props.preview || props.editMode) return undefined
  const parsed = parsedEffectiveUrl.value
  if (!parsed) return undefined
  if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
    return parsed.href
  }
  return undefined
})

const cardSize = computed(() =>
  SIZE_ORDER.includes(props.item.size) ? props.item.size : '1x1'
)
const isWide = computed(() => cardSize.value === '2x1')
const isTall = computed(() => cardSize.value === '1x2')
const isLarge = computed(() => cardSize.value === '2x2')
const isFeatured = computed(() => cardSize.value !== '1x1')

const sizeLabel = computed(() => SIZE_LABELS[cardSize.value] || '1×1')
const nextSizeLabel = computed(() => {
  const idx = SIZE_ORDER.indexOf(cardSize.value)
  const next = SIZE_ORDER[(idx + 1) % SIZE_ORDER.length]
  return SIZE_LABELS[next]
})

const gridSpanClass = computed(() => {
  switch (cardSize.value) {
    case '2x1':
      return 'col-span-2 row-span-1'
    case '1x2':
      return 'col-span-1 row-span-2'
    case '2x2':
      return 'col-span-2 row-span-2'
    default:
      return 'col-span-1 row-span-1'
  }
})

const cardLayoutClass = computed(() => {
  if (isLarge.value) {
    return 'flex-col justify-between p-4 gap-2'
  }
  if (isTall.value) {
    return props.editMode
      ? 'flex-col pt-10 pb-3 px-3.5'
      : 'flex-col p-3.5'
  }
  if (isWide.value) {
    return 'flex-col justify-center gap-2 p-3.5'
  }
  return props.editMode
    ? 'flex-col justify-center pt-10 pb-2.5 px-3'
    : 'flex-col justify-center gap-1.5 p-3 sm:p-3.5'
})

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
  if (!effectiveUrl.value) return ''
  return parsedEffectiveUrl.value?.host || effectiveUrl.value
})

function handleEditClick(e) {
  e?.preventDefault()
  e?.stopPropagation()
  emit('edit', props.item)
}

function handleCardClick(e) {
  if (props.editMode || props.preview) {
    e.preventDefault()
  }
}
</script>

<template>
  <div
    class="group/card group-card relative h-full"
    :class="[!preview ? 'sortable-item' : '', gridSpanClass]"
    :data-id="item.id"
  >
    <a
      :href="safeHref"
      :target="preview || editMode || !safeHref ? undefined : item.open_in_new_tab ? '_blank' : '_self'"
      :rel="!preview && !editMode && safeHref && item.open_in_new_tab ? 'noopener noreferrer' : undefined"
      :tabindex="preview ? -1 : undefined"
      class="group relative flex h-full w-full rounded-2xl bento-surface select-none overflow-hidden bento-focus"
      :class="[
        cardLayoutClass,
        preview
          ? 'cursor-default'
          : editMode
            ? 'cursor-grab active:cursor-grabbing ring-1 ring-blue-500/25 dark:ring-blue-400/25'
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
          isFeatured
            ? 'opacity-40 dark:opacity-55 group-hover:opacity-90 dark:group-hover:opacity-100'
            : 'opacity-0 group-hover:opacity-80 dark:group-hover:opacity-100'
        "
        :style="cardAuraStyle"
        aria-hidden="true"
      />

      <!-- ==================== 2x2 Large Hero Bento Card ==================== -->
      <template v-if="isLarge">
        <div class="relative z-[1] flex flex-col gap-2 min-w-0">
          <!-- Top Row: Hero Icon Dock + Aligned Title on Right + Status Pill -->
          <div
            class="flex items-center justify-between gap-2.5 min-w-0"
            :class="{ 'pr-36': editMode }"
          >
            <div class="flex items-center gap-3 min-w-0 flex-1">
              <ServiceIcon
                :icon-type="item.icon_type"
                :icon-value="item.icon_value"
                :title="item.title"
                :icon-dock-style="iconDockStyle"
                box-class="w-11 h-11 rounded-2xl"
                glyph-class="w-5 h-5"
              />

              <h3
                class="text-[17px] sm:text-[18.5px] font-semibold tracking-[-0.02em] text-slate-900 dark:text-slate-50 truncate leading-tight"
              >
                {{ item.title || '未命名服务' }}
              </h3>
            </div>

            <div v-if="!editMode" class="flex items-center gap-1.5 shrink-0">
              <span
                v-if="isTopMatch"
                class="text-[10.5px] font-medium px-2 py-0.5 rounded-md bg-blue-500/15 text-blue-600 dark:text-blue-400 border border-blue-500/20"
              >
                ↵ 直达
              </span>
              <span
                v-if="item.check_status === 1 && online !== null"
                class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium border"
                :class="
                  online
                    ? 'bg-emerald-500/[0.09] text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                    : 'bg-slate-100 dark:bg-white/[0.05] text-slate-500 dark:text-slate-400 border-black/[0.05] dark:border-white/[0.07]'
                "
                :title="online ? '服务在线' : '服务离线或不可达'"
              >
                <span
                  class="w-1.5 h-1.5 rounded-full"
                  :class="
                    online
                      ? 'bg-emerald-500 shadow-[0_0_6px_rgba(16,185,129,0.7)]'
                      : 'bg-slate-400 dark:bg-white/30'
                  "
                />
                <span>{{ online ? '在线' : '离线' }}</span>
              </span>
            </div>
          </div>

          <!-- Subtitle -->
          <p
            v-if="item.subtitle"
            class="text-[12.5px] text-slate-500 dark:text-slate-400 line-clamp-3 leading-relaxed"
          >
            {{ item.subtitle }}
          </p>
        </div>

        <!-- Bottom Footer: Host Chip + Subtle Open Hint (No harsh divider) -->
        <div
          v-if="hostnameHint || (!editMode && !preview)"
          class="relative z-[1] flex items-center justify-between gap-2 mt-auto pt-1"
        >
          <span
            v-if="hostnameHint"
            class="text-[11px] font-mono px-2 py-0.5 rounded-md bg-slate-100/90 dark:bg-white/[0.05] border border-black/[0.04] dark:border-white/[0.06] text-slate-500 dark:text-slate-400 truncate max-w-[240px]"
            :title="hostnameHint"
          >
            {{ hostnameHint }}
          </span>
          <span
            v-if="!editMode && !preview"
            class="hidden sm:inline-flex items-center gap-1 text-[11px] font-medium text-slate-400 opacity-75 group-hover:opacity-100 group-hover:text-slate-600 dark:group-hover:text-slate-200 transition-all shrink-0 ml-auto"
          >
            <span>打开服务</span>
            <ArrowUpRight class="w-3.5 h-3.5 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </span>
        </div>
      </template>

      <!-- ==================== 1x2 Tall Vertical Bento Card ==================== -->
      <template v-else-if="isTall">
        <!-- Top Row: Icon Box + Aligned Title on Right + Online Status Dot -->
        <div class="relative z-[1] flex items-center justify-between gap-2 min-w-0 shrink-0">
          <div class="flex items-center gap-2.5 min-w-0 flex-1">
            <ServiceIcon
              :icon-type="item.icon_type"
              :icon-value="item.icon_value"
              :title="item.title"
              :icon-dock-style="iconDockStyle"
              :box-class="editMode ? 'w-8 h-8 rounded-xl' : 'w-10 h-10 rounded-xl'"
              :glyph-class="editMode ? 'w-4 h-4' : 'w-5 h-5'"
            />

            <h3
              class="font-semibold tracking-[-0.015em] text-slate-900 dark:text-slate-50 line-clamp-2 leading-tight"
              :class="editMode ? 'text-[14.5px]' : 'text-[15.5px]'"
            >
              {{ item.title || '未命名服务' }}
            </h3>
          </div>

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
          </div>
        </div>

        <!-- Middle: Multi-line Subtitle (line-clamp-3) -->
        <p
          v-if="item.subtitle"
          class="relative z-[1] text-xs text-slate-500 dark:text-slate-400 leading-relaxed"
          :class="editMode ? 'mt-2 line-clamp-2' : 'mt-2.5 line-clamp-3'"
        >
          {{ item.subtitle }}
        </p>

        <!-- Bottom: Host:Port Badge + Subtle Hover Arrow (No harsh divider) -->
        <div
          v-if="hostnameHint || (!editMode && !preview)"
          class="relative z-[1] mt-auto pt-2 flex items-center justify-between gap-1.5 min-w-0"
        >
          <span
            v-if="hostnameHint"
            class="max-w-full text-[10.5px] font-mono px-2 py-0.5 rounded-md bg-slate-100/90 dark:bg-white/[0.05] border border-black/[0.04] dark:border-white/[0.06] text-slate-500 dark:text-slate-400 truncate"
            :title="hostnameHint"
          >
            {{ hostnameHint }}
          </span>
          <ArrowUpRight
            v-if="!editMode && !preview"
            class="w-3.5 h-3.5 shrink-0 text-slate-400 opacity-0 -translate-x-0.5 translate-y-0.5 group-hover:opacity-100 group-hover:translate-x-0 group-hover:translate-y-0 transition-all duration-150 ml-auto"
          />
        </div>
      </template>

      <!-- ==================== 2x1 Wide Bento Card Layout ==================== -->
      <template v-else-if="isWide">
        <!-- Top Row: Icon Dock + Aligned Title on Right + Status Indicator -->
        <div
          class="relative z-[1] flex items-center justify-between gap-2.5 min-w-0"
          :class="{ 'pr-36': editMode }"
        >
          <div class="flex items-center gap-3 min-w-0 flex-1">
            <ServiceIcon
              :icon-type="item.icon_type"
              :icon-value="item.icon_value"
              :title="item.title"
              :icon-dock-style="iconDockStyle"
              box-class="w-9 h-9 rounded-xl"
              glyph-class="w-[18px] h-[18px]"
            />

            <h3
              class="text-[15.5px] font-semibold tracking-[-0.015em] text-slate-900 dark:text-slate-50 truncate leading-tight"
            >
              {{ item.title || '未命名服务' }}
            </h3>
          </div>

          <div v-if="!editMode" class="flex items-center gap-1.5 shrink-0">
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
        </div>

        <!-- Bottom Row: Subtitle + Hostname Chip -->
        <div
          v-if="item.subtitle || (!editMode && hostnameHint)"
          class="relative z-[1] flex items-center justify-between gap-2 min-w-0"
        >
          <p
            v-if="item.subtitle"
            class="text-xs text-slate-500 dark:text-slate-400 truncate leading-tight"
          >
            {{ item.subtitle }}
          </p>
          <span
            v-if="!editMode && hostnameHint"
            class="text-[10.5px] font-mono px-2 py-0.5 rounded-md bg-slate-100/90 dark:bg-white/[0.05] border border-black/[0.04] dark:border-white/[0.06] text-slate-500 dark:text-slate-400 truncate max-w-[140px] sm:max-w-[175px] shrink-0 ml-auto"
          >
            {{ hostnameHint }}
          </span>
        </div>
      </template>

      <!-- ==================== 1x1 Standard Bento Card Layout ==================== -->
      <template v-else>
        <!-- Top Row: Normalized Icon Dock + Aligned Title on Right + Status Dot -->
        <div class="relative z-[1] flex items-center justify-between gap-1.5 sm:gap-2 min-w-0">
          <div class="flex items-center gap-2 sm:gap-2.5 min-w-0 flex-1">
            <ServiceIcon
              :icon-type="item.icon_type"
              :icon-value="item.icon_value"
              :title="item.title"
              :icon-dock-style="iconDockStyle"
              :box-class="editMode ? 'w-8 h-8 rounded-xl' : 'w-8 h-8 sm:w-9 sm:h-9 rounded-xl'"
              :glyph-class="editMode ? 'w-4 h-4' : 'w-4 h-4 sm:w-[18px] sm:h-[18px]'"
            />

            <h3
              class="font-semibold tracking-[-0.01em] text-slate-900 dark:text-slate-50 truncate leading-tight"
              :class="editMode ? 'text-[14px]' : 'text-[14px] sm:text-[15px]'"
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

        <!-- Bottom Row: Subtitle with smooth hover swap to host:port (hidden in 1x1 edit mode) -->
        <div
          v-if="!editMode && (item.subtitle || hostnameHint)"
          class="relative z-[1] h-[16px] overflow-hidden"
        >
          <p
            v-if="item.subtitle"
            class="text-[11.5px] text-slate-500 dark:text-slate-400 truncate leading-[16px] transition-all duration-200 ease-out"
            :class="
              hostnameHint
                ? 'group-hover:opacity-0 motion-safe:group-hover:-translate-y-1 group-focus-visible:opacity-0 motion-safe:group-focus-visible:-translate-y-1'
                : ''
            "
          >
            {{ item.subtitle }}
          </p>
          <p
            v-if="hostnameHint"
            class="absolute inset-0 text-[11px] font-mono text-slate-600 dark:text-slate-300 truncate leading-[16px] opacity-0 motion-safe:translate-y-1 group-hover:opacity-100 motion-safe:group-hover:translate-y-0 group-focus-visible:opacity-100 motion-safe:group-focus-visible:translate-y-0 transition-all duration-200 ease-out"
            :title="hostnameHint"
          >
            {{ hostnameHint }}
          </p>
        </div>
      </template>
    </a>

    <!-- Hover Quick-Edit Button (Normal Mode Only) -->
    <button
      v-if="!editMode && !preview"
      type="button"
      class="absolute top-2 right-2 z-10 w-7 h-7 rounded-xl flex items-center justify-center bg-white/92 dark:bg-[#1E1E25]/92 border border-black/[0.08] dark:border-white/[0.12] text-slate-500 dark:text-slate-300 hover:text-blue-600 dark:hover:text-blue-400 hover:border-blue-500/35 shadow-sm backdrop-blur-md opacity-0 scale-95 pointer-events-none group-hover/card:opacity-100 group-hover/card:scale-100 group-hover/card:pointer-events-auto group-hover/card:motion-safe:-translate-y-0.5 focus-visible:opacity-100 focus-visible:scale-100 focus-visible:pointer-events-auto transition-all duration-150 cursor-pointer bento-focus"
      title="修改卡片信息"
      aria-label="修改卡片信息"
      @click="handleEditClick"
    >
      <Pencil class="w-3.5 h-3.5" />
    </button>

    <!-- Edit Mode Toolbar (Non-overlapping across all 4 Bento sizes) -->
    <CardEditToolbar
      v-if="editMode && !preview"
      :size-label="sizeLabel"
      :next-size-label="nextSizeLabel"
      :active="editMode"
      edit-title="编辑服务"
      delete-title="删除服务"
      @toggle-size="emit('toggle-size', item)"
      @edit="emit('edit', item)"
      @delete="emit('delete', item)"
    />
  </div>
</template>
