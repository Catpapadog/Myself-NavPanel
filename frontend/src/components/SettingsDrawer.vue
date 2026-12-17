<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import Sortable from 'sortablejs'
import {
  ArrowDown,
  ArrowUp,
  Check,
  CheckCircle2,
  Download,
  FolderPlus,
  GripVertical,
  Loader2,
  Pencil,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-vue-next'
import { api } from '../api'
import { useConfirmAction } from '../composables/useConfirmAction'
import { useTopLayerDialog } from '../composables/useTopLayerDialog'
import { isLanOrLocalHost, isTailscaleHost, normalizeHost } from '../utils/networkMode'

const props = defineProps({
  open: { type: Boolean, default: false },
  groups: { type: Array, default: () => [] },
  groupCountMap: { type: Object, default: () => new Map() },
  settings: { type: Object, required: true },
})

const emit = defineEmits(['close', 'updated', 'notify'])

const dialogRef = ref(null)
const importInputRef = ref(null)

const SEARCH_PRESETS = [
  { label: 'Google', url: 'https://www.google.com/search?q=' },
  { label: 'Bing', url: 'https://www.bing.com/search?q=' },
  { label: '百度', url: 'https://www.baidu.com/s?wd=' },
  { label: 'DuckDuckGo', url: 'https://duckduckgo.com/?q=' },
]

const localSettings = reactive({
  site_title: 'catpapadog-navpanel',
  density: 'compact',
  search_engine: 'https://www.google.com/search?q=',
  lan_host: '',
  remote_host: '',
})

const savingSettings = ref(false)
const savingNetworkSettings = ref(false)

const currentBrowserHost =
  typeof window !== 'undefined' ? normalizeHost(window.location.hostname) : ''
const canFillCurrentAsLan = computed(
  () =>
    Boolean(currentBrowserHost) &&
    currentBrowserHost !== 'localhost' &&
    currentBrowserHost !== '127.0.0.1' &&
    currentBrowserHost !== '::1' &&
    isLanOrLocalHost(currentBrowserHost)
)
const canFillCurrentAsRemote = computed(
  () =>
    Boolean(currentBrowserHost) &&
    currentBrowserHost !== 'localhost' &&
    currentBrowserHost !== '127.0.0.1' &&
    currentBrowserHost !== '::1' &&
    (isTailscaleHost(currentBrowserHost) || !isLanOrLocalHost(currentBrowserHost))
)

// Group management state
const groupListRef = ref(null)
const editGroupInputRef = ref(null)
const localGroups = ref([])
const newGroupName = ref('')
const addingGroup = ref(false)
const editingGroupId = ref(null)
const editingGroupName = ref('')
const savingGroupId = ref(null)
const reorderingGroups = ref(false)
let groupSortable = null
const {
  confirmingKey: confirmingDeleteId,
  trigger: triggerDeleteConfirm,
  reset: resetDeleteConfirm,
} = useConfirmAction(3000)

const canDragGroups = computed(
  () =>
    localGroups.value.length > 1 &&
    editingGroupId.value === null &&
    !addingGroup.value &&
    !reorderingGroups.value &&
    savingGroupId.value === null
)

// Backup & Restore state
const MAX_ARCHIVE_UPLOAD_BYTES = 100 * 1024 * 1024
const MAX_JSON_UPLOAD_BYTES = 16 * 1024 * 1024
const exporting = ref(false)
const exportingJson = ref(false)
const importing = ref(false)
const pendingImport = ref(null)
const importError = ref('')
const importSuccess = ref('')

// Orphan icon storage cleanup state
const loadingOrphans = ref(false)
const cleaningOrphans = ref(false)
const orphanLoadError = ref(false)
const orphanIconCount = ref(0)
const orphanIconBytes = ref(0)

function syncFromProps() {
  localSettings.site_title = props.settings.site_title || 'catpapadog-navpanel'
  localSettings.density = props.settings.density === 'comfortable' ? 'comfortable' : 'compact'
  localSettings.search_engine =
    props.settings.search_engine || 'https://www.google.com/search?q='
  localSettings.lan_host = props.settings.lan_host || ''
  localSettings.remote_host = props.settings.remote_host || ''
}

function resetTransientStates() {
  editingGroupId.value = null
  editingGroupName.value = ''
  resetDeleteConfirm()
  pendingImport.value = null
  importError.value = ''
  importSuccess.value = ''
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
  onOpen: () => {
    syncFromProps()
    resetTransientStates()
    fetchOrphanStorage()
  },
  onClose: () => {
    resetTransientStates()
    if (props.open) emit('close')
  },
})

watch(
  () => props.groups,
  (nextGroups) => {
    if (!reorderingGroups.value) {
      localGroups.value = Array.isArray(nextGroups) ? [...nextGroups] : []
    }
  },
  { immediate: true }
)

function destroyGroupSortable() {
  if (groupSortable) {
    groupSortable.destroy()
    groupSortable = null
  }
}

async function commitGroupOrder(nextOrder, prevOrder, activeGroupId = null) {
  if (reorderingGroups.value) return
  reorderingGroups.value = true
  if (activeGroupId !== null) savingGroupId.value = activeGroupId
  localGroups.value = nextOrder
  try {
    await api.reorderGroups(nextOrder.map((g, idx) => ({ id: g.id, sort_order: idx })))
    emit('updated', { reloadMetrics: false })
  } catch (err) {
    localGroups.value = prevOrder
    emit('notify', { text: err.message || '分类排序失败', type: 'error' })
  } finally {
    reorderingGroups.value = false
    if (activeGroupId !== null) savingGroupId.value = null
  }
}

function initGroupSortable(el) {
  destroyGroupSortable()
  if (!el || !props.open) return

  groupSortable = Sortable.create(el, {
    animation: 160,
    delay: 180,
    delayOnTouchOnly: true,
    touchStartThreshold: 6,
    draggable: '.sortable-group-row',
    filter: 'button, input, textarea, select, a, .no-group-drag',
    preventOnFilter: false,
    ghostClass: 'sortable-group-ghost',
    chosenClass: 'sortable-group-chosen',
    disabled: !canDragGroups.value,
    onStart: () => {
      resetDeleteConfirm()
    },
    onEnd: async (evt) => {
      const { oldIndex, newIndex, from, item } = evt
      if (
        oldIndex == null ||
        newIndex == null ||
        oldIndex === newIndex ||
        !from ||
        !item ||
        item.parentNode !== from
      ) {
        return
      }

      // Restore raw DOM position before Vue patches the keyed v-for children
      const referenceNode = from.children[oldIndex]
      if (newIndex < oldIndex) {
        from.insertBefore(item, from.children[oldIndex + 1] || null)
      } else {
        from.insertBefore(item, referenceNode || null)
      }

      if (oldIndex >= localGroups.value.length || newIndex >= localGroups.value.length) {
        return
      }

      const prevOrder = [...localGroups.value]
      const nextOrder = [...localGroups.value]
      const [moved] = nextOrder.splice(oldIndex, 1)
      if (!moved) return
      nextOrder.splice(newIndex, 0, moved)

      await commitGroupOrder(nextOrder, prevOrder)
    },
  })
}

watch(
  [() => props.open, groupListRef],
  ([open, el]) => {
    if (open && el) {
      initGroupSortable(el)
    } else {
      destroyGroupSortable()
    }
  },
  { flush: 'post', immediate: true }
)

watch(canDragGroups, (enabled) => {
  if (groupSortable) {
    groupSortable.option('disabled', !enabled)
  }
})

onBeforeUnmount(() => {
  destroyGroupSortable()
})

watch(
  () => props.settings,
  () => {
    if (props.open) syncFromProps()
  },
  { deep: true }
)

async function patchSetting(payload, successMsg) {
  try {
    await api.updateSettings(payload)
    emit('updated', { reloadMetrics: false })
    if (successMsg) emit('notify', { text: successMsg, type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '设置保存失败', type: 'error' })
  }
}

async function handleSelectDensity(mode) {
  if (localSettings.density === mode) return
  localSettings.density = mode
  await patchSetting(
    { density: mode },
    mode === 'compact' ? '已切换为紧凑布局' : '已切换为舒适布局'
  )
}

async function handleSaveGeneralSettings() {
  savingSettings.value = true
  try {
    await api.updateSettings({
      site_title: localSettings.site_title.trim() || 'catpapadog-navpanel',
      search_engine:
        localSettings.search_engine.trim() || 'https://www.google.com/search?q=',
    })
    emit('updated', { reloadMetrics: false })
    emit('notify', { text: '偏好设置已保存', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '保存设置失败', type: 'error' })
  } finally {
    savingSettings.value = false
  }
}

async function handleSaveNetworkSettings() {
  savingNetworkSettings.value = true
  try {
    const cleanedLan = localSettings.lan_host.trim() ? normalizeHost(localSettings.lan_host) : ''
    const cleanedRemote = localSettings.remote_host.trim()
      ? normalizeHost(localSettings.remote_host)
      : ''
    if (localSettings.lan_host.trim() && !cleanedLan) {
      emit('notify', { text: '内网主机地址格式无效，请填写有效 IP 或域名', type: 'error' })
      return
    }
    if (localSettings.remote_host.trim() && !cleanedRemote) {
      emit('notify', { text: '远程主机地址格式无效，请填写有效 IP 或域名', type: 'error' })
      return
    }
    await api.updateSettings({
      lan_host: cleanedLan,
      remote_host: cleanedRemote,
    })
    localSettings.lan_host = cleanedLan
    localSettings.remote_host = cleanedRemote
    emit('updated', { reloadMetrics: false })
    emit('notify', { text: '双地址映射配置已保存', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '保存双地址配置失败', type: 'error' })
  } finally {
    savingNetworkSettings.value = false
  }
}

// Group CRUD
async function handleAddGroup() {
  const name = newGroupName.value.trim()
  if (!name || addingGroup.value) return
  addingGroup.value = true
  try {
    await api.createGroup({ name })
    newGroupName.value = ''
    emit('updated', { reloadMetrics: false })
    emit('notify', { text: `已添加分类「${name}」`, type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '创建分类失败', type: 'error' })
  } finally {
    addingGroup.value = false
  }
}

function startEditGroup(group) {
  resetDeleteConfirm()
  editingGroupId.value = group.id
  editingGroupName.value = group.name
  nextTick(() => {
    const inputEl = Array.isArray(editGroupInputRef.value)
      ? editGroupInputRef.value[0]
      : editGroupInputRef.value
    inputEl?.focus()
    inputEl?.select()
  })
}

function cancelEditGroup() {
  editingGroupId.value = null
  editingGroupName.value = ''
}

async function saveEditGroup(group) {
  const name = editingGroupName.value.trim()
  if (!name) return
  if (name === group.name) {
    cancelEditGroup()
    return
  }
  savingGroupId.value = group.id
  try {
    await api.updateGroup(group.id, { name })
    cancelEditGroup()
    emit('updated', { reloadMetrics: false })
    emit('notify', { text: '分类名称已更新', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '更新分类失败', type: 'error' })
  } finally {
    savingGroupId.value = null
  }
}

async function moveGroup(index, delta) {
  const targetIdx = index + delta
  if (targetIdx < 0 || targetIdx >= localGroups.value.length || reorderingGroups.value) return
  const prevOrder = [...localGroups.value]
  const nextOrder = [...localGroups.value]
  const current = nextOrder[index]
  nextOrder[index] = nextOrder[targetIdx]
  nextOrder[targetIdx] = current
  await commitGroupOrder(nextOrder, prevOrder, current.id)
}

function handleDeleteGroup(group) {
  triggerDeleteConfirm(group.id, async () => {
    savingGroupId.value = group.id
    try {
      await api.deleteGroup(group.id)
      emit('updated', { reloadMetrics: false })
      emit('notify', { text: `已删除分类「${group.name}」`, type: 'success' })
    } catch (err) {
      emit('notify', { text: err.message || '删除分类失败', type: 'error' })
    } finally {
      savingGroupId.value = null
    }
  })
}

// Full ZIP Archive & Legacy JSON Backup Export / Import
function buildBackupTimestamp() {
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function handleExportArchiveBackup() {
  if (exporting.value || exportingJson.value) return
  exporting.value = true
  try {
    const { blob } = await api.exportBackupArchive()
    triggerBlobDownload(blob, `catpapadog-navpanel-backup-${buildBackupTimestamp()}.zip`)
    emit('notify', { text: '已导出完整备份包（含配置、图标与壁纸）', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '导出完整备份失败', type: 'error' })
  } finally {
    exporting.value = false
  }
}

async function handleExportJsonBackup() {
  if (exporting.value || exportingJson.value) return
  exportingJson.value = true
  try {
    const data = await api.exportBackup()
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: 'application/json;charset=utf-8',
    })
    triggerBlobDownload(blob, `catpapadog-navpanel-backup-${buildBackupTimestamp()}.json`)
    emit('notify', { text: '已导出纯 JSON 配置文件', type: 'success' })
  } catch (err) {
    emit('notify', { text: err.message || '导出 JSON 失败', type: 'error' })
  } finally {
    exportingJson.value = false
  }
}

async function isZipArchiveFile(file) {
  if ((file.name || '').toLowerCase().endsWith('.zip')) {
    return true
  }
  try {
    const header = new Uint8Array(await file.slice(0, 4).arrayBuffer())
    if (header.length >= 4 && header[0] === 0x50 && header[1] === 0x4b) {
      const pair = (header[2] << 8) | header[3]
      return pair === 0x0304 || pair === 0x0506 || pair === 0x0708
    }
  } catch {
    // fall back to extension check
  }
  return false
}

function parseBackupJsonText(rawText) {
  const cleaned = String(rawText || '').replace(/^\uFEFF/, '').trim()
  if (!cleaned) {
    throw new Error('文件内容为空')
  }

  try {
    return JSON.parse(cleaned)
  } catch (directErr) {
    // Tolerate AI-copied markdown code fences or trailing citation markers (e.g. ```json ... ```[cite: 8])
    let candidate = cleaned
      .replace(/^```(?:json)?\s*/i, '')
      .replace(/\s*```[\s\S]*$/i, '')
      .trim()

    if (candidate !== cleaned) {
      try {
        return JSON.parse(candidate)
      } catch {
        // fall through to brace extraction
      }
    }

    const firstBrace = candidate.indexOf('{')
    const lastBrace = candidate.lastIndexOf('}')
    if (firstBrace !== -1 && lastBrace > firstBrace) {
      try {
        return JSON.parse(candidate.slice(firstBrace, lastBrace + 1))
      } catch {
        // rethrow original syntax error below
      }
    }

    throw directErr
  }
}

async function handleImportFileChange(e) {
  const file = e.target.files?.[0]
  if (importInputRef.value) importInputRef.value.value = ''
  if (!file) return

  importError.value = ''
  importSuccess.value = ''
  pendingImport.value = null

  if (file.size === 0) {
    importError.value = '所选备份文件为空'
    emit('notify', { text: importError.value, type: 'error' })
    return
  }

  if (await isZipArchiveFile(file)) {
    if (!props.open) return
    if (file.size > MAX_ARCHIVE_UPLOAD_BYTES) {
      importError.value = '完整备份包大小不能超过 100MB'
      emit('notify', { text: importError.value, type: 'error' })
      return
    }
    pendingImport.value = {
      kind: 'archive',
      file,
      fileName: file.name,
      fileSize: file.size,
    }
    return
  }

  if (!props.open) return
  if (file.size > MAX_JSON_UPLOAD_BYTES) {
    importError.value = 'JSON 备份文件过大（不能超过 16MB），若为完整备份请选择 .zip 文件'
    emit('notify', { text: importError.value, type: 'error' })
    return
  }

  const reader = new FileReader()
  reader.onload = () => {
    if (!props.open) return
    try {
      const parsed = parseBackupJsonText(reader.result)
      if (
        !parsed ||
        typeof parsed !== 'object' ||
        !Array.isArray(parsed.groups) ||
        !Array.isArray(parsed.items)
      ) {
        importError.value = '无效的 catpapadog-navpanel 备份 JSON 文件（缺少 groups 或 items 数组）'
        emit('notify', { text: importError.value, type: 'error' })
        return
      }
      pendingImport.value = {
        kind: 'json',
        fileName: file.name,
        payload: {
          version: parsed.version ?? 1,
          groups: parsed.groups,
          items: parsed.items,
          settings: parsed.settings && typeof parsed.settings === 'object' ? parsed.settings : {},
        },
        groupCount: parsed.groups.length,
        itemCount: parsed.items.length,
      }
    } catch (err) {
      importError.value = `JSON 解析失败：${err.message || '请检查文件格式是否包含多余字符'}`
      emit('notify', { text: 'JSON 解析失败，请检查文件格式', type: 'error' })
    }
  }
  reader.onerror = () => {
    if (!props.open) return
    importError.value = '读取本地备份文件失败，请重试'
    emit('notify', { text: importError.value, type: 'error' })
  }
  reader.readAsText(file, 'utf-8')
}

async function confirmImportBackup() {
  const currentPending = pendingImport.value
  if (!currentPending || importing.value) return
  importing.value = true
  importError.value = ''
  importSuccess.value = ''
  const targetFileName = currentPending.fileName
  try {
    let summary = ''
    if (currentPending.kind === 'archive') {
      const res = await api.importBackupArchive(currentPending.file)
      const details = [`${res.groups ?? 0} 个分类`, `${res.items ?? 0} 张卡片`]
      if ((res.icons_restored ?? 0) > 0) details.push(`${res.icons_restored} 个图标`)
      if ((res.wallpapers_restored ?? 0) > 0) details.push(`${res.wallpapers_restored} 张壁纸`)
      const skippedNote =
        (res.skipped_files ?? 0) > 0 ? `（跳过 ${res.skipped_files} 个非标准文件）` : ''
      summary = `已恢复完整备份「${targetFileName}」：${details.join('、')}${skippedNote}`
    } else {
      const res = await api.importBackup(currentPending.payload)
      summary = `已恢复 JSON 备份「${targetFileName}」：${res.groups ?? 0} 个分类、${res.items ?? 0} 张卡片`
    }
    pendingImport.value = null
    importSuccess.value = summary
    emit('updated', { reloadMetrics: true, reloadAssets: true })
    fetchOrphanStorage()
    emit('notify', {
      text: summary,
      type: 'success',
    })
  } catch (err) {
    importError.value = err.message || '导入备份失败'
    emit('notify', { text: importError.value, type: 'error' })
  } finally {
    importing.value = false
  }
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(2)} MB`
}

async function fetchOrphanStorage() {
  loadingOrphans.value = true
  orphanLoadError.value = false
  try {
    const res = await api.getOrphanStorage()
    orphanIconCount.value = Number(res?.orphan_icon_count) || 0
    orphanIconBytes.value = Number(res?.orphan_icon_bytes) || 0
  } catch {
    orphanLoadError.value = true
    orphanIconCount.value = 0
    orphanIconBytes.value = 0
  } finally {
    loadingOrphans.value = false
  }
}

async function handleCleanupOrphanIcons() {
  if (cleaningOrphans.value || orphanIconCount.value === 0) return
  cleaningOrphans.value = true
  try {
    const res = await api.cleanupOrphanIcons()
    const deleted = Number(res?.deleted_count) || 0
    const freed = Number(res?.freed_bytes) || 0
    await fetchOrphanStorage()
    emit('notify', {
      text: deleted > 0 ? `已清理 ${deleted} 个冗余图标，释放 ${formatBytes(freed)}` : '暂无可清理的冗余图标',
      type: 'success',
    })
  } catch (err) {
    emit('notify', { text: err.message || '清理冗余图标失败', type: 'error' })
  } finally {
    cleaningOrphans.value = false
  }
}
</script>

<template>
  <dialog
    ref="dialogRef"
    class="bento-drawer"
    closedby="any"
    aria-labelledby="settings-drawer-title"
    @cancel="handleNativeCancel"
    @close="handleNativeClose"
    @pointerdown="handlePointerDown"
    @pointerup="handlePointerUp"
  >
    <div
      class="h-full w-full flex flex-col bg-white dark:bg-[#141418] border-l border-black/[0.08] dark:border-white/[0.09] shadow-2xl text-slate-900 dark:text-slate-100"
    >
      <!-- Header -->
      <div
        class="shrink-0 flex items-center justify-between px-5 py-4 border-b border-black/[0.06] dark:border-white/[0.07]"
      >
        <div>
          <h2 id="settings-drawer-title" class="text-[15px] font-semibold leading-tight">
            面板设置
          </h2>
          <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
            管理分类、双地址与完整备份恢复
          </p>
        </div>
        <button
          type="button"
          class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
          aria-label="关闭设置抽屉"
          @click="requestClose"
        >
          <X class="w-4 h-4" />
        </button>
      </div>

      <!-- Scrollable Content -->
      <div class="flex-1 min-h-0 overflow-y-auto px-5 py-4 space-y-6">
        <!-- Section 1: Display Density & Appearance -->
        <section class="space-y-3">
          <h3 class="text-[11.5px] font-semibold tracking-wider text-slate-500 dark:text-slate-400 uppercase">
            界面与密度
          </h3>

          <!-- Density Segmented Control -->
          <div
            class="p-3 rounded-2xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06] space-y-2.5"
          >
            <div class="flex items-center justify-between">
              <span class="text-xs font-medium text-slate-700 dark:text-slate-200">
                网格行高密度
              </span>
              <span class="text-[11px] text-slate-400 dark:text-slate-500">
                {{ localSettings.density === 'compact' ? '88px 紧凑' : '96px 舒适' }}
              </span>
            </div>
            <div class="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-black/[0.04] dark:bg-white/[0.05]">
              <button
                type="button"
                class="h-8 rounded-lg text-xs font-medium transition-all cursor-pointer bento-focus"
                :class="
                  localSettings.density === 'compact'
                    ? 'bg-white dark:bg-[#22222A] text-slate-900 dark:text-white shadow-sm'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
                "
                @click="handleSelectDensity('compact')"
              >
                紧凑模式
              </button>
              <button
                type="button"
                class="h-8 rounded-lg text-xs font-medium transition-all cursor-pointer bento-focus"
                :class="
                  localSettings.density === 'comfortable'
                    ? 'bg-white dark:bg-[#22222A] text-slate-900 dark:text-white shadow-sm'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
                "
                @click="handleSelectDensity('comfortable')"
              >
                舒适模式
              </button>
            </div>
          </div>

          <!-- Site Title & Search Engine Form -->
          <form
            class="p-3.5 rounded-2xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06] space-y-3"
            @submit.prevent="handleSaveGeneralSettings"
          >
            <div>
              <label
                for="setting-site-title"
                class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5"
              >
                站点标题
              </label>
              <input
                id="setting-site-title"
                v-model="localSettings.site_title"
                type="text"
                maxlength="40"
                placeholder="catpapadog-navpanel"
                class="w-full h-9 px-3 rounded-xl text-xs bg-white dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
              />
            </div>

            <div>
              <label
                for="setting-search-engine"
                class="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5"
              >
                默认搜索引擎
              </label>
              <div class="flex flex-wrap gap-1.5 mb-2">
                <button
                  v-for="preset in SEARCH_PRESETS"
                  :key="preset.label"
                  type="button"
                  class="px-2 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer"
                  :class="
                    localSettings.search_engine === preset.url
                      ? 'bg-blue-500/[0.12] border-blue-500/50 text-blue-600 dark:text-blue-400'
                      : 'bg-white/80 dark:bg-white/[0.04] border-black/[0.06] dark:border-white/[0.07] text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-white/[0.08]'
                  "
                  @click="localSettings.search_engine = preset.url"
                >
                  {{ preset.label }}
                </button>
              </div>
              <input
                id="setting-search-engine"
                v-model="localSettings.search_engine"
                type="text"
                inputmode="url"
                placeholder="https://www.google.com/search?q="
                class="w-full h-9 px-3 rounded-xl text-xs font-mono bg-white dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
              />
            </div>

            <div class="flex justify-end">
              <button
                type="submit"
                :disabled="savingSettings"
                class="h-8 px-3.5 rounded-xl text-xs font-medium bg-blue-500 text-white hover:bg-blue-600 disabled:opacity-60 inline-flex items-center gap-1.5 shadow-sm transition-colors cursor-pointer bento-focus"
              >
                <Loader2 v-if="savingSettings" class="w-3.5 h-3.5 animate-spin" />
                <span>保存站点与搜索配置</span>
              </button>
            </div>
          </form>
        </section>

        <!-- Section 1.5: Dual-Address / Tailscale Network Mapping -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <h3 class="text-[11.5px] font-semibold tracking-wider text-slate-500 dark:text-slate-400 uppercase">
              双地址与远程访问
            </h3>
            <span class="text-[11px] text-slate-400 dark:text-slate-500">
              Tailscale / 异地自动切换
            </span>
          </div>

          <form
            class="p-3.5 rounded-2xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06] space-y-3"
            @submit.prevent="handleSaveNetworkSettings"
          >
            <p class="text-[11.5px] text-slate-500 dark:text-slate-400 leading-relaxed">
              填写群晖内网 IP 后，远程模式下所有匹配该 IP 的卡片将自动替换为远程 / Tailscale 主机并保留原端口；个别特殊服务可在卡片内单独覆盖。
            </p>

            <div>
              <div class="flex items-center justify-between mb-1.5">
                <label
                  for="setting-lan-host"
                  class="text-xs font-medium text-slate-600 dark:text-slate-300"
                >
                  NAS 内网主机 / IP
                </label>
                <button
                  v-if="canFillCurrentAsLan"
                  type="button"
                  class="text-[11px] font-medium text-blue-600 dark:text-blue-400 hover:underline cursor-pointer"
                  @click="localSettings.lan_host = currentBrowserHost"
                >
                  填入当前 ({{ currentBrowserHost }})
                </button>
              </div>
              <input
                id="setting-lan-host"
                v-model="localSettings.lan_host"
                type="text"
                placeholder="例如 192.168.1.10"
                class="w-full h-9 px-3 rounded-xl text-xs font-mono bg-white dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
              />
            </div>

            <div>
              <div class="flex items-center justify-between mb-1.5">
                <label
                  for="setting-remote-host"
                  class="text-xs font-medium text-slate-600 dark:text-slate-300"
                >
                  远程 / Tailscale 主机
                  <span class="font-normal text-slate-400 dark:text-slate-500">（可选）</span>
                </label>
                <button
                  v-if="canFillCurrentAsRemote"
                  type="button"
                  class="text-[11px] font-medium text-emerald-600 dark:text-emerald-400 hover:underline cursor-pointer"
                  @click="localSettings.remote_host = currentBrowserHost"
                >
                  填入当前 ({{ currentBrowserHost }})
                </button>
              </div>
              <input
                id="setting-remote-host"
                v-model="localSettings.remote_host"
                type="text"
                placeholder="留空则自动跟随当前浏览器访问地址（如 100.x.x.x）"
                class="w-full h-9 px-3 rounded-xl text-xs font-mono bg-white dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
              />
            </div>

            <div class="flex justify-end">
              <button
                type="submit"
                :disabled="savingNetworkSettings"
                class="h-8 px-3.5 rounded-xl text-xs font-medium bg-blue-500 text-white hover:bg-blue-600 disabled:opacity-60 inline-flex items-center gap-1.5 shadow-sm transition-colors cursor-pointer bento-focus"
              >
                <Loader2 v-if="savingNetworkSettings" class="w-3.5 h-3.5 animate-spin" />
                <span>保存双地址配置</span>
              </button>
            </div>
          </form>
        </section>

        <!-- Section 2: Category Management -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <h3 class="text-[11.5px] font-semibold tracking-wider text-slate-500 dark:text-slate-400 uppercase">
              分类管理
            </h3>
            <span class="text-[11px] text-slate-400 dark:text-slate-500">
              按住左键拖动排序 · 删除归入未分组
            </span>
          </div>

          <!-- Add Group Row -->
          <form class="flex items-center gap-2" @submit.prevent="handleAddGroup">
            <input
              v-model="newGroupName"
              type="text"
              maxlength="64"
              placeholder="输入新分类名称..."
              aria-label="新分类名称"
              class="flex-1 min-w-0 h-9 px-3 rounded-xl text-xs bg-slate-100/80 dark:bg-white/[0.05] border border-black/[0.06] dark:border-white/[0.08] focus:border-blue-500/60 focus:ring-2 focus:ring-blue-500/15 outline-none transition-all"
            />
            <button
              type="submit"
              :disabled="!newGroupName.trim() || addingGroup"
              class="h-9 px-3 rounded-xl text-xs font-medium bg-slate-900 text-white dark:bg-white dark:text-slate-950 hover:opacity-90 disabled:opacity-40 inline-flex items-center gap-1.5 shrink-0 transition-opacity cursor-pointer bento-focus"
            >
              <Loader2 v-if="addingGroup" class="w-3.5 h-3.5 animate-spin" />
              <FolderPlus v-else class="w-3.5 h-3.5" />
              <span>添加</span>
            </button>
          </form>

          <!-- Group List -->
          <div
            v-if="localGroups.length > 0"
            ref="groupListRef"
            class="divide-y divide-black/[0.05] dark:divide-white/[0.06] rounded-2xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06] overflow-hidden"
          >
            <div
              v-for="(group, index) in localGroups"
              :key="group.id"
              :data-group-id="group.id"
              class="sortable-group-row flex items-center justify-between gap-2 px-3 py-2.5 transition-colors"
              :class="
                editingGroupId === group.id
                  ? ''
                  : canDragGroups
                    ? 'select-none cursor-grab active:cursor-grabbing hover:bg-black/[0.025] dark:hover:bg-white/[0.03]'
                    : 'select-none'
              "
            >
              <template v-if="editingGroupId === group.id">
                <input
                  ref="editGroupInputRef"
                  v-model="editingGroupName"
                  type="text"
                  maxlength="64"
                  aria-label="修改分类名称"
                  class="flex-1 min-w-0 h-8 px-2.5 rounded-lg text-xs bg-white dark:bg-white/[0.07] border border-blue-500/60 focus:ring-2 focus:ring-blue-500/20 outline-none"
                  @keydown.enter.prevent="saveEditGroup(group)"
                  @keydown.esc.prevent="cancelEditGroup"
                />
                <div class="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    class="w-7 h-7 rounded-lg flex items-center justify-center bg-blue-500 text-white hover:bg-blue-600 transition-colors cursor-pointer bento-focus"
                    title="保存名称"
                    aria-label="保存分类名称"
                    @click="saveEditGroup(group)"
                  >
                    <Check class="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer bento-focus"
                    title="取消"
                    aria-label="取消重命名"
                    @click="cancelEditGroup"
                  >
                    <X class="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              </template>

              <template v-else>
                <div class="flex items-center gap-2 min-w-0 flex-1">
                  <GripVertical
                    class="w-3.5 h-3.5 shrink-0 transition-colors"
                    :class="
                      canDragGroups
                        ? 'text-slate-400 dark:text-slate-500'
                        : 'text-slate-300 dark:text-slate-600 opacity-50'
                    "
                    aria-hidden="true"
                  />
                  <span class="text-xs font-medium text-slate-800 dark:text-slate-100 truncate">
                    {{ group.name }}
                  </span>
                  <span
                    class="text-[10.5px] tabular-nums px-1.5 py-0.5 rounded-md bg-black/[0.05] dark:bg-white/[0.06] text-slate-500 dark:text-slate-400 shrink-0"
                  >
                    {{ groupCountMap.get(group.id) || 0 }}
                  </span>
                </div>

                <div class="no-group-drag flex items-center gap-0.5 shrink-0">
                  <button
                    type="button"
                    :disabled="index === 0 || reorderingGroups || savingGroupId === group.id"
                    class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] disabled:opacity-25 transition-colors cursor-pointer"
                    title="上移"
                    aria-label="上移分类"
                    @click="moveGroup(index, -1)"
                  >
                    <ArrowUp class="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    :disabled="index === localGroups.length - 1 || reorderingGroups || savingGroupId === group.id"
                    class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/[0.05] dark:hover:bg-white/[0.08] disabled:opacity-25 transition-colors cursor-pointer"
                    title="下移"
                    aria-label="下移分类"
                    @click="moveGroup(index, 1)"
                  >
                    <ArrowDown class="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    :disabled="reorderingGroups"
                    class="w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 disabled:opacity-35 transition-colors cursor-pointer"
                    title="重命名"
                    aria-label="重命名分类"
                    @click="startEditGroup(group)"
                  >
                    <Pencil class="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    :disabled="reorderingGroups"
                    class="rounded-lg flex items-center justify-center transition-all cursor-pointer disabled:opacity-35"
                    :class="
                      confirmingDeleteId === group.id
                        ? 'h-7 px-2 bg-red-500 text-white text-[11px] font-medium hover:bg-red-600'
                        : 'w-7 h-7 text-slate-400 hover:text-red-500 hover:bg-red-500/10'
                    "
                    :title="confirmingDeleteId === group.id ? '再次点击确认删除' : '删除分类'"
                    aria-label="删除分类"
                    @click="handleDeleteGroup(group)"
                  >
                    <span v-if="confirmingDeleteId === group.id">确认?</span>
                    <Trash2 v-else class="w-3.5 h-3.5" />
                  </button>
                </div>
              </template>
            </div>
          </div>

          <p
            v-else
            class="text-xs text-slate-400 dark:text-slate-500 text-center py-4 rounded-2xl bg-slate-100/60 dark:bg-white/[0.025] border border-dashed border-black/[0.07] dark:border-white/[0.08]"
          >
            暂无自定义分类
          </p>
        </section>

        <!-- Section 3: Full ZIP & Legacy JSON Backup / Restore -->
        <section class="space-y-3 pb-2">
          <h3 class="text-[11.5px] font-semibold tracking-wider text-slate-500 dark:text-slate-400 uppercase">
            数据备份与恢复
          </h3>

          <div
            class="p-3.5 rounded-2xl bg-slate-100/70 dark:bg-white/[0.03] border border-black/[0.05] dark:border-white/[0.06] space-y-3"
          >
            <p class="text-[11.5px] text-slate-500 dark:text-slate-400 leading-relaxed">
              默认导出包含全部分类、卡片、配置、本地图标与屏保壁纸的完整 ZIP 备份包；导入同时兼容 <span class="font-mono">.zip</span> 完整备份与旧版 <span class="font-mono">.json</span> 配置，异常自动回滚。
            </p>

            <input
              ref="importInputRef"
              type="file"
              accept=".zip,.json,application/zip,application/x-zip-compressed,application/json"
              class="hidden"
              @change="handleImportFileChange"
            />

            <div class="grid grid-cols-2 gap-2">
              <button
                type="button"
                :disabled="exporting || exportingJson"
                class="h-9 px-3 rounded-xl text-xs font-medium bg-white dark:bg-white/[0.07] border border-black/[0.07] dark:border-white/[0.09] hover:bg-slate-50 dark:hover:bg-white/[0.12] disabled:opacity-60 inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer bento-focus"
                @click="handleExportArchiveBackup"
              >
                <Loader2 v-if="exporting" class="w-3.5 h-3.5 animate-spin" />
                <Download v-else class="w-3.5 h-3.5 text-blue-500" />
                <span>导出完整备份</span>
              </button>

              <button
                type="button"
                :disabled="importing"
                class="h-9 px-3 rounded-xl text-xs font-medium bg-white dark:bg-white/[0.07] border border-black/[0.07] dark:border-white/[0.09] hover:bg-slate-50 dark:hover:bg-white/[0.12] disabled:opacity-60 inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer bento-focus"
                @click="importInputRef?.click()"
              >
                <Loader2 v-if="importing" class="w-3.5 h-3.5 animate-spin" />
                <Upload v-else class="w-3.5 h-3.5 text-emerald-500" />
                <span>导入备份</span>
              </button>
            </div>

            <div class="flex items-center justify-between text-[11px] text-slate-400 dark:text-slate-500">
              <span>支持 .zip 完整包与 .json 配置</span>
              <button
                type="button"
                :disabled="exporting || exportingJson"
                class="text-slate-500 dark:text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 hover:underline disabled:opacity-50 inline-flex items-center gap-1 transition-colors cursor-pointer"
                @click="handleExportJsonBackup"
              >
                <Loader2 v-if="exportingJson" class="w-3 h-3 animate-spin" />
                <span>仅导出纯 JSON</span>
              </button>
            </div>

            <!-- Inline Import Success Banner (Visible inside top-layer dialog) -->
            <div
              v-if="importSuccess"
              role="status"
              class="flex items-start gap-2 px-3 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-700 dark:text-emerald-300 leading-relaxed"
            >
              <CheckCircle2 class="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              <span>{{ importSuccess }}</span>
            </div>

            <!-- Inline Import Error Banner (Visible inside top-layer dialog) -->
            <div
              v-if="importError"
              role="alert"
              class="px-3 py-2.5 rounded-xl bg-red-500/10 border border-red-500/25 text-xs text-red-600 dark:text-red-400 leading-relaxed break-all"
            >
              {{ importError }}
            </div>

            <!-- Inline Import Confirmation Banner -->
            <div
              v-if="pendingImport"
              class="p-3 rounded-xl bg-amber-500/[0.09] border border-amber-500/25 space-y-2.5"
            >
              <div class="text-xs text-amber-800 dark:text-amber-300 leading-relaxed">
                <template v-if="pendingImport.kind === 'archive'">
                  即将用完整备份包 <span class="font-mono font-medium">{{ pendingImport.fileName }}</span>（{{ formatBytes(pendingImport.fileSize) }}）覆盖现有数据，并同步恢复本地图标与屏保壁纸。
                </template>
                <template v-else>
                  即将用 <span class="font-mono font-medium">{{ pendingImport.fileName }}</span> 覆盖现有数据（含
                  <span class="font-semibold">{{ pendingImport.groupCount }}</span> 个分类、
                  <span class="font-semibold">{{ pendingImport.itemCount }}</span> 个服务；纯 JSON 不包含图标与壁纸文件）。
                </template>
              </div>
              <div class="flex items-center justify-end gap-2">
                <button
                  type="button"
                  :disabled="importing"
                  class="h-7 px-2.5 rounded-lg text-[11px] font-medium text-slate-600 dark:text-slate-300 hover:bg-black/5 dark:hover:bg-white/10 disabled:opacity-50 transition-colors cursor-pointer"
                  @click="pendingImport = null"
                >
                  取消
                </button>
                <button
                  type="button"
                  :disabled="importing"
                  class="h-7 px-3 rounded-lg text-[11px] font-medium bg-amber-500 text-white hover:bg-amber-600 disabled:opacity-60 inline-flex items-center gap-1 transition-colors cursor-pointer"
                  @click="confirmImportBackup"
                >
                  <Loader2 v-if="importing" class="w-3 h-3 animate-spin" />
                  <span>确认覆盖导入</span>
                </button>
              </div>
            </div>

            <!-- Local Orphan Icon Storage Cleanup -->
            <div class="pt-2.5 border-t border-black/[0.05] dark:border-white/[0.06] flex items-center justify-between gap-2.5">
              <div class="min-w-0">
                <div class="text-xs font-medium text-slate-700 dark:text-slate-200">
                  本地图标存储清理
                </div>
                <p class="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
                  <template v-if="loadingOrphans">正在扫描未引用的图标文件...</template>
                  <template v-else-if="orphanLoadError">扫描失败，请稍后重新打开设置</template>
                  <template v-else-if="orphanIconCount > 0">
                    发现 {{ orphanIconCount }} 个未引用图标（共 {{ formatBytes(orphanIconBytes) }}）
                  </template>
                  <template v-else>存储目录很干净，暂无未引用图标</template>
                </p>
              </div>
              <button
                type="button"
                :disabled="loadingOrphans || cleaningOrphans || orphanIconCount === 0"
                class="h-8 px-2.5 rounded-xl text-[11.5px] font-medium border transition-colors shrink-0 inline-flex items-center gap-1.5 bento-focus"
                :class="
                  orphanIconCount > 0
                    ? 'bg-white dark:bg-white/[0.08] border-black/[0.08] dark:border-white/[0.12] text-slate-700 dark:text-slate-100 hover:border-blue-500/40 hover:text-blue-600 dark:hover:text-blue-400 cursor-pointer'
                    : 'bg-transparent border-black/[0.05] dark:border-white/[0.06] text-slate-400 dark:text-slate-500 opacity-60 cursor-not-allowed'
                "
                @click="handleCleanupOrphanIcons"
              >
                <Loader2 v-if="cleaningOrphans" class="w-3.5 h-3.5 animate-spin" />
                <Sparkles v-else class="w-3.5 h-3.5" />
                <span>清理</span>
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  </dialog>
</template>
