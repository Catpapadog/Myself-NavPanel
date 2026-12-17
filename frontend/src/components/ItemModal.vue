<script setup>
import { computed, reactive, ref } from 'vue'
import { Activity, Download, Globe, Loader2, Upload, X } from 'lucide-vue-next'
import { api } from '../api'
import { useTopLayerDialog } from '../composables/useTopLayerDialog'
import { ICON_LIST, ICON_MAP, PRESET_COLORS, getLucideIcon } from '../utils/icons'
import { isSafeHttpUrl } from '../utils/networkMode'
import { REFRESH_INTERVAL_OPTIONS, parseStatsWidgetConfig } from '../utils/widgetConfig'
import ServiceCard from './ServiceCard.vue'
import WidgetStatsCard from './WidgetStatsCard.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  item: { default: null },
  groups: { type: Array, default: () => [] },
  defaultGroupId: { default: undefined },
})

const emit = defineEmits(['close', 'saved'])

const dialogRef = ref(null)
const fileInputRef = ref(null)
const saving = ref(false)
const fetchingIcon = ref(false)
const uploadingIcon = ref(false)
const errorMsg = ref('')

const form = reactive({
  card_type: 'service',
  title: '',
  subtitle: '',
  url: '',
  alt_url: '',
  group_id: null,
  icon_type: 'lucide',
  lucide_icon: 'Server',
  local_icon: '',
  icon_color: '#3B82F6',
  size: '1x1',
  check_status: 1,
  open_in_new_tab: 1,
  refresh_interval: 10,
})

const SIZE_OPTIONS = [
  { value: '1x1', shortLabel: '1×1', fullLabel: '1 × 1 标准', previewClass: 'w-[224px] h-[88px]' },
  { value: '2x1', shortLabel: '2×1', fullLabel: '2 × 1 宽卡', previewClass: 'w-full max-w-[440px] h-[88px]' },
  { value: '1x2', shortLabel: '1×2', fullLabel: '1 × 2 竖卡', previewClass: 'w-[224px] h-[188px]' },
  { value: '2x2', shortLabel: '2×2', fullLabel: '2 × 2 大卡', previewClass: 'w-full max-w-[440px] h-[188px]' },
]

const WIDGET_SIZE_OPTIONS = [
  { value: '1x2', shortLabel: '1×2 竖卡', fullLabel: '1 × 2 竖卡', previewClass: 'w-[224px] h-[188px]' },
  { value: '5x1', shortLabel: '5×1 横条', fullLabel: '5 × 1 满宽横条', previewClass: 'w-full h-[140px] sm:h-[88px]' },
]

const isEditing = computed(() => Boolean(props.item?.id))
const isWidget = computed(() => form.card_type === 'widget_stats')

const currentSizeOption = computed(() => {
  if (isWidget.value) {
    return WIDGET_SIZE_OPTIONS.find((opt) => opt.value === form.size) || WIDGET_SIZE_OPTIONS[0]
  }
  return SIZE_OPTIONS.find((opt) => opt.value === form.size) || SIZE_OPTIONS[0]
})

const PreviewIcon = computed(() => getLucideIcon(form.lucide_icon))

const previewItem = computed(() => ({
  id: props.item?.id || 0,
  card_type: form.card_type,
  title: form.title.trim() || (isWidget.value ? '系统状态' : '未命名服务'),
  subtitle: form.subtitle.trim(),
  url: isWidget.value ? '' : normalizeUrlInput(form.url),
  icon_type: isWidget.value ? 'lucide' : form.icon_type,
  icon_value: isWidget.value
    ? 'Activity'
    : form.icon_type === 'local'
      ? form.local_icon.trim()
      : form.lucide_icon || 'Server',
  icon_color: isWidget.value ? '#3B82F6' : form.icon_color || '#3B82F6',
  size: isWidget.value ? (form.size === '5x1' ? '5x1' : '1x2') : form.size,
  check_status: isWidget.value ? 0 : form.check_status ? 1 : 0,
  open_in_new_tab: isWidget.value ? 0 : form.open_in_new_tab ? 1 : 0,
  widget_config: isWidget.value
    ? JSON.stringify({ refresh_interval: Number(form.refresh_interval) })
    : '{}',
}))

function switchCardType(nextType) {
  if (isEditing.value || form.card_type === nextType) return
  errorMsg.value = ''
  form.card_type = nextType
  if (nextType === 'widget_stats') {
    if (!form.title.trim()) {
      form.title = '系统状态'
    }
    if (form.size !== '1x2' && form.size !== '5x1') {
      form.size = '1x2'
    }
  } else {
    if (form.title.trim() === '系统状态') {
      form.title = ''
    }
    if (form.size === '1x2' || form.size === '5x1') {
      form.size = '1x1'
    }
  }
}

const {
  requestClose,
  handleNativeCancel,
  handleNativeClose,
  handlePointerDown,
  handlePointerUp,
} = useTopLayerDialog({
  dialogRef,
  isOpen: () => props.open,
  onOpen: resetForm,
  onClose: () => {
    if (props.open) emit('close')
  },
})

function normalizeUrlInput(raw) {
  const trimmed = (raw || '').trim()
  if (!trimmed) return ''
  if (!/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(trimmed)) {
    return `http://${trimmed}`
  }
  return trimmed
}

function resetForm() {
  errorMsg.value = ''
  if (props.item) {
    const itemType = props.item.card_type === 'widget_stats' ? 'widget_stats' : 'service'
    const isLocal = props.item.icon_type === 'local'
    const rawVal = props.item.icon_value || ''
    const parsedWidgetCfg = parseStatsWidgetConfig(props.item.widget_config)

    form.card_type = itemType
    form.title = props.item.title || (itemType === 'widget_stats' ? '系统状态' : '')
    form.subtitle = props.item.subtitle || ''
    form.url = props.item.url || ''
    form.alt_url = itemType === 'widget_stats' ? '' : (props.item.alt_url || '')
    form.group_id = props.item.group_id ?? null
    form.icon_type = isLocal ? 'local' : 'lucide'
    form.lucide_icon = !isLocal && ICON_MAP[rawVal] ? rawVal : 'Globe'
    form.local_icon = isLocal ? rawVal : ''
    form.icon_color = props.item.icon_color || '#3B82F6'
    form.size =
      itemType === 'widget_stats'
        ? props.item.size === '5x1'
          ? '5x1'
          : '1x2'
        : props.item.size || '1x1'
    form.check_status = itemType === 'widget_stats' ? 0 : (props.item.check_status ?? 1)
    form.open_in_new_tab = itemType === 'widget_stats' ? 0 : (props.item.open_in_new_tab ?? 1)
    form.refresh_interval = parsedWidgetCfg.refresh_interval
  } else {
    form.card_type = 'service'
    form.title = ''
    form.subtitle = ''
    form.url = ''
    form.alt_url = ''
    form.group_id =
      props.defaultGroupId !== undefined
        ? props.defaultGroupId
        : (props.groups[0]?.id ?? null)
    form.icon_type = 'lucide'
    form.lucide_icon = 'Server'
    form.local_icon = ''
    form.icon_color = '#3B82F6'
    form.size = '1x1'
    form.check_status = 1
    form.open_in_new_tab = 1
    form.refresh_interval = 10
  }
}

async function handleFetchIcon() {
  errorMsg.value = ''
  const normalizedUrl = normalizeUrlInput(form.url)
  if (!normalizedUrl || !isSafeHttpUrl(normalizedUrl)) {
    errorMsg.value = '请先填写有效的 http/https 服务地址再抓取图标'
    return
  }
  form.url = normalizedUrl
  fetchingIcon.value = true
  try {
    const res = await api.fetchIcon(normalizedUrl)
    form.icon_type = 'local'
    form.local_icon = res.icon_url
  } catch (err) {
    errorMsg.value = err.message || '自动抓取图标失败，请尝试手动上传'
  } finally {
    fetchingIcon.value = false
  }
}

async function handleFileChange(e) {
  const file = e.target.files?.[0]
  if (!file) return
  errorMsg.value = ''
  uploadingIcon.value = true
  try {
    const res = await api.uploadIcon(file)
    form.icon_type = 'local'
    form.local_icon = res.icon_url
  } catch (err) {
    errorMsg.value = err.message || '图标上传失败'
  } finally {
    uploadingIcon.value = false
    if (fileInputRef.value) fileInputRef.value.value = ''
  }
}

async function handleSubmit() {
  errorMsg.value = ''
  if (!form.title.trim()) {
    errorMsg.value = isWidget.value ? '请填写组件名称' : '请填写服务名称'
    return
  }

  let payload
  if (isWidget.value) {
    const interval = Number(form.refresh_interval)
    const safeInterval = Number.isFinite(interval) && interval >= 0 ? interval : 10
    payload = {
      card_type: 'widget_stats',
      title: form.title.trim(),
      subtitle: '',
      url: '',
      alt_url: '',
      group_id: form.group_id === '' ? null : form.group_id,
      icon_type: 'lucide',
      icon_value: 'Activity',
      icon_color: '#3B82F6',
      size: form.size === '5x1' ? '5x1' : '1x2',
      check_status: 0,
      open_in_new_tab: 0,
      widget_config: JSON.stringify({ refresh_interval: safeInterval }),
    }
  } else {
    const normalizedUrl = normalizeUrlInput(form.url)
    if (!normalizedUrl || !isSafeHttpUrl(normalizedUrl)) {
      errorMsg.value = '请填写有效的 http/https 服务地址'
      return
    }
    form.url = normalizedUrl

    let normalizedAltUrl = ''
    if (form.alt_url.trim()) {
      normalizedAltUrl = normalizeUrlInput(form.alt_url)
      if (!isSafeHttpUrl(normalizedAltUrl)) {
        errorMsg.value = '请填写有效的 http/https 远程地址，或留空自动跟随全局映射'
        return
      }
      form.alt_url = normalizedAltUrl
    }

    if (form.icon_type === 'local' && !form.local_icon.trim()) {
      errorMsg.value = '请先上传本地图标、抓取 Favicon，或切换为内置图标'
      return
    }

    const resolvedIconValue =
      form.icon_type === 'local'
        ? form.local_icon.trim()
        : form.lucide_icon || 'Globe'

    payload = {
      card_type: 'service',
      title: form.title.trim(),
      subtitle: form.subtitle.trim(),
      url: normalizedUrl,
      alt_url: normalizedAltUrl,
      group_id: form.group_id === '' ? null : form.group_id,
      icon_type: form.icon_type,
      icon_value: resolvedIconValue,
      icon_color: form.icon_color || '#3B82F6',
      size: form.size,
      check_status: form.check_status ? 1 : 0,
      open_in_new_tab: form.open_in_new_tab ? 1 : 0,
      widget_config: '{}',
    }
  }

  saving.value = true
  try {
    if (isEditing.value) {
      await api.updateItem(props.item.id, payload)
    } else {
      await api.createItem(payload)
    }
    emit('saved')
    requestClose()
  } catch (err) {
    errorMsg.value = err.message || '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <dialog
    ref="dialogRef"
    class="bento-dialog"
    closedby="any"
    aria-labelledby="item-modal-title"
    @cancel="handleNativeCancel"
    @close="handleNativeClose"
    @pointerdown="handlePointerDown"
    @pointerup="handlePointerUp"
  >
    <div
      class="w-[min(540px,calc(100vw-2rem))] max-h-[90vh] flex flex-col rounded-2xl bg-white dark:bg-[#16161A] border border-black/[0.08] dark:border-white/[0.10] shadow-2xl overflow-hidden text-slate-900 dark:text-slate-100"
    >
      <!-- Header -->
      <div class="shrink-0 flex items-center justify-between px-5 py-3 border-b border-black/[0.06] dark:border-white/[0.07]">
        <div>
          <h1 id="item-modal-title" class="text-[15px] font-semibold leading-tight">
            {{
              isEditing
                ? isWidget
                  ? '编辑系统组件'
                  : '编辑服务卡片'
                : isWidget
                  ? '添加系统组件'
                  : '添加服务卡片'
            }}
          </h1>
          <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
            {{
              isWidget
                ? '宿主机 CPU / 内存 / 多存储池监控组件，支持 1×2 竖卡与 5×1 满宽横条'
                : '配置局域网服务入口与 Bento 视觉样式'
            }}
          </p>
        </div>
        <button
          type="button"
          class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          aria-label="关闭弹窗"
          @click="requestClose"
        >
          <X class="w-4 h-4" />
        </button>
      </div>

      <!-- Form Shell with Scrollable Body + Always-Visible Pinned Footer -->
      <form class="flex-1 min-h-0 flex flex-col overflow-hidden" @submit.prevent="handleSubmit">
        <div class="flex-1 min-h-0 overflow-y-auto px-5 py-3 space-y-3">
        <!-- Card Type Switcher (Locked when editing existing item) -->
        <div class="flex items-center justify-between gap-2">
          <div
            class="grid grid-cols-2 gap-1 p-1 rounded-xl bg-slate-100 dark:bg-white/[0.06] border border-black/[0.04] dark:border-white/[0.06] flex-1"
            :class="{ 'opacity-70': isEditing }"
          >
            <button
              type="button"
              :disabled="isEditing"
              class="h-8 px-3 rounded-lg text-xs font-medium inline-flex items-center justify-center gap-1.5 transition-all bento-focus"
              :class="[
                !isWidget
                  ? 'bg-white dark:bg-[#24242C] text-slate-900 dark:text-white shadow-sm'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200',
                isEditing ? 'cursor-not-allowed' : 'cursor-pointer',
              ]"
              @click="switchCardType('service')"
            >
              <Globe class="w-3.5 h-3.5" />
              <span>服务入口</span>
            </button>
            <button
              type="button"
              :disabled="isEditing"
              class="h-8 px-3 rounded-lg text-xs font-medium inline-flex items-center justify-center gap-1.5 transition-all bento-focus"
              :class="[
                isWidget
                  ? 'bg-white dark:bg-[#24242C] text-slate-900 dark:text-white shadow-sm'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200',
                isEditing ? 'cursor-not-allowed' : 'cursor-pointer',
              ]"
              @click="switchCardType('widget_stats')"
            >
              <Activity class="w-3.5 h-3.5" />
              <span>系统组件</span>
            </button>
          </div>
          <span
            v-if="isEditing"
            class="text-[11px] text-slate-400 dark:text-slate-500 shrink-0 select-none"
          >
            类型已锁定
          </span>
        </div>

        <div
          v-if="errorMsg"
          class="px-3.5 py-2 rounded-xl text-xs bg-red-500/10 text-red-600 dark:text-red-400 border border-red-500/20"
        >
          {{ errorMsg }}
        </div>

        <!-- Live Bento Card Preview Stage -->
        <div
          class="rounded-2xl p-2.5 bg-[#F4F5F7] dark:bg-[#0B0B0D] border border-black/[0.05] dark:border-white/[0.06]"
        >
          <div class="flex items-center justify-between mb-1.5 px-0.5">
            <span class="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              {{ isWidget ? '组件实时预览' : '卡片实时预览' }}
            </span>
            <span class="text-[10.5px] font-mono text-slate-400 dark:text-slate-500">
              {{ currentSizeOption.fullLabel }}
            </span>
          </div>
          <div class="flex justify-center">
            <div
              class="transition-all duration-200"
              :class="currentSizeOption.previewClass"
            >
              <WidgetStatsCard
                v-if="isWidget"
                :item="previewItem"
                preview
              />
              <ServiceCard
                v-else
                :item="previewItem"
                :online="form.check_status ? true : null"
                preview
              />
            </div>
          </div>
        </div>

        <!-- ==================== System Stats Widget Fields ==================== -->
        <template v-if="isWidget">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <label for="widget-title" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                组件名称 *
              </label>
              <input
                id="widget-title"
                v-model="form.title"
                type="text"
                required
                autofocus
                placeholder="系统状态"
                class="w-full h-9 px-3 rounded-xl text-sm bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
              />
            </div>

            <div>
              <label for="widget-group" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                所属分类
              </label>
              <select
                id="widget-group"
                v-model="form.group_id"
                class="w-full h-9 px-3 rounded-xl text-sm bg-slate-100/80 dark:bg-[#1E1E24] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all cursor-pointer"
              >
                <option :value="null">未分组</option>
                <option v-for="g in groups" :key="g.id" :value="g.id">
                  {{ g.name }}
                </option>
              </select>
            </div>
          </div>

          <div>
            <span class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              组件形态
            </span>
            <div class="grid grid-cols-2 gap-1.5">
              <button
                v-for="opt in WIDGET_SIZE_OPTIONS"
                :key="opt.value"
                type="button"
                class="h-9 rounded-xl text-xs font-medium border transition-all cursor-pointer bento-focus"
                :class="
                  form.size === opt.value
                    ? 'bg-blue-500/[0.12] border-blue-500 text-blue-600 dark:text-blue-400'
                    : 'bg-slate-100/70 dark:bg-white/[0.04] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-white/[0.07]'
                "
                @click="form.size = opt.value"
              >
                {{ opt.shortLabel }}
              </button>
            </div>
          </div>

          <div>
            <span class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              自动刷新频率
            </span>
            <div class="grid grid-cols-4 gap-1.5">
              <button
                v-for="opt in REFRESH_INTERVAL_OPTIONS"
                :key="opt.value"
                type="button"
                class="h-9 rounded-xl text-xs font-medium border transition-all cursor-pointer bento-focus"
                :class="
                  form.refresh_interval === opt.value
                    ? 'bg-blue-500/[0.12] border-blue-500 text-blue-600 dark:text-blue-400'
                    : 'bg-slate-100/70 dark:bg-white/[0.04] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-white/[0.07]'
                "
                @click="form.refresh_interval = opt.value"
              >
                {{ opt.label }}
              </button>
            </div>
            <p class="mt-1.5 text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
              切到后台标签页时自动暂停轮询；磁盘容量后端带 60 秒缓存，避免影响 NAS 机械硬盘休眠。
            </p>
          </div>
        </template>

        <!-- ==================== Standard Service Card Fields ==================== -->
        <template v-else>
        <!-- Title & Subtitle -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="item-title" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              服务名称 *
            </label>
            <input
              id="item-title"
              v-model="form.title"
              type="text"
              required
              autofocus
              placeholder="如 Jellyfin"
              class="w-full h-9 px-3 rounded-xl text-sm bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
            />
          </div>
          <div>
            <label for="item-subtitle" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              副标题
            </label>
            <input
              id="item-subtitle"
              v-model="form.subtitle"
              type="text"
              placeholder="如 家庭影院媒体库"
              class="w-full h-9 px-3 rounded-xl text-sm bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
            />
          </div>
        </div>

        <!-- URL with LAN IP Hint -->
        <div>
          <label for="item-url" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
            访问地址 *
          </label>
          <input
            id="item-url"
            v-model="form.url"
            type="text"
            inputmode="url"
            required
            placeholder="http://192.168.1.10:8096"
            class="w-full h-9 px-3 rounded-xl text-sm font-mono bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
          />
          <p class="mt-1 text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
            建议填写 NAS 局域网 IP（如 <code class="font-mono text-slate-700 dark:text-slate-300">http://192.168.1.10:8096</code>），请勿填写 <code class="font-mono">localhost</code>，避免 Docker 容器探活指向自身。
          </p>
        </div>

        <!-- Optional Remote / Tailscale Override URL -->
        <div>
          <label for="item-alt-url" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
            远程 / Tailscale 地址
            <span class="font-normal text-slate-400 dark:text-slate-500">（可选，特例覆盖）</span>
          </label>
          <input
            id="item-alt-url"
            v-model="form.alt_url"
            type="text"
            inputmode="url"
            placeholder="留空自动跟随全局远程映射（如 https://... 或 http://100.x.x.x:端口）"
            class="w-full h-9 px-3 rounded-xl text-sm font-mono bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
          />
        </div>

        <!-- Group & Card Size -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="item-group" class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              所属分类
            </label>
            <select
              id="item-group"
              v-model="form.group_id"
              class="w-full h-9 px-3 rounded-xl text-sm bg-slate-100/80 dark:bg-[#1E1E24] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all cursor-pointer"
            >
              <option :value="null">未分组</option>
              <option v-for="g in groups" :key="g.id" :value="g.id">
                {{ g.name }}
              </option>
            </select>
          </div>
          <div>
            <span class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              卡片尺寸
            </span>
            <div class="grid grid-cols-4 gap-1.5">
              <button
                v-for="opt in SIZE_OPTIONS"
                :key="opt.value"
                type="button"
                class="h-9 rounded-xl text-xs font-mono font-medium border transition-all cursor-pointer bento-focus"
                :class="
                  form.size === opt.value
                    ? 'bg-blue-500/[0.12] border-blue-500 text-blue-600 dark:text-blue-400'
                    : 'bg-slate-100/70 dark:bg-white/[0.04] border-black/[0.04] dark:border-white/[0.06] text-slate-600 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-white/[0.07]'
                "
                :title="opt.fullLabel"
                @click="form.size = opt.value"
              >
                {{ opt.shortLabel }}
              </button>
            </div>
          </div>
        </div>

        <!-- Icon Mode Switcher -->
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-xs font-medium text-slate-600 dark:text-slate-300">
              图标设置
            </span>
            <div class="inline-flex p-0.5 rounded-xl bg-slate-100 dark:bg-white/[0.06] border border-black/[0.04] dark:border-white/[0.05] text-xs">
              <button
                type="button"
                class="px-2.5 py-1 rounded-lg transition-all cursor-pointer"
                :class="
                  form.icon_type === 'lucide'
                    ? 'bg-white dark:bg-[#24242C] text-slate-900 dark:text-white shadow-sm font-medium'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200'
                "
                @click="form.icon_type = 'lucide'"
              >
                内置图标
              </button>
              <button
                type="button"
                class="px-2.5 py-1 rounded-lg transition-all cursor-pointer"
                :class="
                  form.icon_type === 'local'
                    ? 'bg-white dark:bg-[#24242C] text-slate-900 dark:text-white shadow-sm font-medium'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200'
                "
                @click="form.icon_type = 'local'"
              >
                上传 / 抓取
              </button>
            </div>
          </div>

          <!-- Lucide Icon Picker -->
          <div v-if="form.icon_type === 'lucide'" class="space-y-2.5">
            <div class="grid grid-cols-8 gap-1 p-2 rounded-xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06]">
              <button
                v-for="ic in ICON_LIST"
                :key="ic.key"
                type="button"
                class="h-8 rounded-lg flex items-center justify-center transition-all cursor-pointer"
                :class="
                  form.lucide_icon === ic.key
                    ? 'text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-black/[0.06] dark:hover:bg-white/10'
                "
                :style="
                  form.lucide_icon === ic.key
                    ? { backgroundColor: form.icon_color || '#3B82F6' }
                    : undefined
                "
                :title="ic.label"
                :aria-label="ic.label"
                @click="form.lucide_icon = ic.key"
              >
                <component :is="ic.component" class="w-4 h-4" />
              </button>
            </div>

            <!-- Theme Color Picker -->
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 flex-wrap">
                <button
                  v-for="color in PRESET_COLORS"
                  :key="color"
                  type="button"
                  class="w-6 h-6 rounded-full transition-all cursor-pointer"
                  :class="
                    form.icon_color === color
                      ? 'ring-2 ring-offset-2 ring-slate-900 dark:ring-white dark:ring-offset-[#16161A] scale-110'
                      : 'hover:scale-105 opacity-90 hover:opacity-100'
                  "
                  :style="{ backgroundColor: color }"
                  :aria-label="`选择颜色 ${color}`"
                  @click="form.icon_color = color"
                />
              </div>
              <input
                v-model="form.icon_color"
                type="color"
                aria-label="自定义图标颜色"
                class="w-7 h-7 rounded-lg border-0 bg-transparent cursor-pointer shrink-0"
              />
            </div>
          </div>

          <!-- Local Upload / Favicon Fetch -->
          <div
            v-else
            class="flex items-center gap-3 p-2.5 rounded-xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06]"
          >
            <div
              class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 bg-white dark:bg-white/[0.08] border border-black/[0.06] dark:border-white/[0.08] overflow-hidden"
            >
              <img
                v-if="form.local_icon"
                :src="form.local_icon"
                alt="图标预览"
                class="w-full h-full p-1.5 object-contain"
              />
              <component v-else :is="PreviewIcon" class="w-5 h-5 text-slate-400" />
            </div>

            <div class="flex flex-wrap items-center gap-2 flex-1">
              <input
                ref="fileInputRef"
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.svg,.ico"
                class="hidden"
                @change="handleFileChange"
              />
              <button
                type="button"
                class="h-8 px-3 rounded-lg text-xs font-medium bg-white dark:bg-white/10 border border-black/10 dark:border-white/10 hover:bg-slate-50 dark:hover:bg-white/15 inline-flex items-center gap-1.5 transition-colors cursor-pointer"
                :disabled="uploadingIcon"
                @click="fileInputRef?.click()"
              >
                <Loader2 v-if="uploadingIcon" class="w-3.5 h-3.5 animate-spin" />
                <Upload v-else class="w-3.5 h-3.5" />
                <span>上传本地图标</span>
              </button>

              <button
                type="button"
                class="h-8 px-3 rounded-lg text-xs font-medium bg-blue-500/[0.12] text-blue-600 dark:text-blue-400 hover:bg-blue-500/20 inline-flex items-center gap-1.5 transition-colors cursor-pointer"
                :disabled="fetchingIcon"
                @click="handleFetchIcon"
              >
                <Loader2 v-if="fetchingIcon" class="w-3.5 h-3.5 animate-spin" />
                <Download v-else class="w-3.5 h-3.5" />
                <span>尝试抓取 Favicon</span>
              </button>
            </div>
          </div>
        </div>

        <!-- Refined Accessible Toggle Switches -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <label
            class="flex items-center justify-between gap-3 px-3 py-2 rounded-xl bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] cursor-pointer select-none"
          >
            <span class="text-xs font-medium text-slate-700 dark:text-slate-200">
              按需探测在线状态
            </span>
            <span class="relative inline-flex items-center shrink-0">
              <input
                type="checkbox"
                switch
                role="switch"
                :checked="Boolean(form.check_status)"
                class="sr-only peer"
                @change="form.check_status = $event.target.checked ? 1 : 0"
              />
              <span
                class="w-9 h-5 rounded-full bg-slate-300 dark:bg-white/15 peer-checked:bg-blue-500 peer-focus-visible:ring-2 peer-focus-visible:ring-blue-500/60 peer-focus-visible:ring-offset-2 dark:peer-focus-visible:ring-offset-[#16161A] transition-colors"
              />
              <span
                class="pointer-events-none absolute left-0.5 top-0.5 w-4 h-4 rounded-full bg-white shadow-sm transition-transform peer-checked:translate-x-4"
              />
            </span>
          </label>

          <label
            class="flex items-center justify-between gap-3 px-3 py-2 rounded-xl bg-slate-100/70 dark:bg-white/[0.035] border border-black/[0.04] dark:border-white/[0.06] cursor-pointer select-none"
          >
            <span class="text-xs font-medium text-slate-700 dark:text-slate-200">
              新标签页打开
            </span>
            <span class="relative inline-flex items-center shrink-0">
              <input
                type="checkbox"
                switch
                role="switch"
                :checked="Boolean(form.open_in_new_tab)"
                class="sr-only peer"
                @change="form.open_in_new_tab = $event.target.checked ? 1 : 0"
              />
              <span
                class="w-9 h-5 rounded-full bg-slate-300 dark:bg-white/15 peer-checked:bg-blue-500 peer-focus-visible:ring-2 peer-focus-visible:ring-blue-500/60 peer-focus-visible:ring-offset-2 dark:peer-focus-visible:ring-offset-[#16161A] transition-colors"
              />
              <span
                class="pointer-events-none absolute left-0.5 top-0.5 w-4 h-4 rounded-full bg-white shadow-sm transition-transform peer-checked:translate-x-4"
              />
            </span>
          </label>
        </div>
        </template>
        </div>

        <!-- Pinned Footer -->
        <div class="shrink-0 flex items-center justify-end gap-2 px-5 py-3 border-t border-black/[0.06] dark:border-white/[0.07] bg-white dark:bg-[#16161A]">
          <button
            type="button"
            class="h-9 px-4 rounded-xl text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
            @click="requestClose"
          >
            取消
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="h-9 px-4 rounded-xl text-xs font-medium bg-blue-500 text-white hover:bg-blue-600 shadow-sm disabled:opacity-60 inline-flex items-center gap-1.5 transition-colors cursor-pointer bento-focus"
          >
            <Loader2 v-if="saving" class="w-3.5 h-3.5 animate-spin" />
            <span>{{ isEditing ? '保存修改' : isWidget ? '添加组件' : '添加服务' }}</span>
          </button>
        </div>
      </form>
    </div>
  </dialog>
</template>
