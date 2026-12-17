<script setup>
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import Sortable from 'sortablejs'
import { AlertCircle, CheckCircle2, Info, LayoutGrid, Plus, SearchX, X } from 'lucide-vue-next'
import { api } from './api'
import TopBentoBar from './components/TopBentoBar.vue'
import ServiceCard from './components/ServiceCard.vue'
import WidgetStatsCard from './components/WidgetStatsCard.vue'
import { useNetworkMode } from './composables/useNetworkMode'
import { isSafeHttpUrl } from './utils/networkMode'

function createLazyComponent(loader, onLoadFail) {
  return defineAsyncComponent({
    loader,
    onError(err, _retry, fail) {
      onLoadFail?.(err)
      fail()
    },
  })
}

const ItemModal = createLazyComponent(
  () => import('./components/ItemModal.vue'),
  () => {
    itemModalOpen.value = false
    itemModalLoaded.value = false
    showToast('编辑弹窗加载失败，请刷新页面后重试', 'error')
  }
)
const SettingsDrawer = createLazyComponent(
  () => import('./components/SettingsDrawer.vue'),
  () => {
    settingsDrawerOpen.value = false
    settingsDrawerLoaded.value = false
    showToast('设置面板加载失败，请刷新页面后重试', 'error')
  }
)
const ClockScreensaver = createLazyComponent(
  () => import('./components/ClockScreensaver.vue'),
  () => {
    clockScreensaverOpen.value = false
    clockScreensaverLoaded.value = false
    showToast('时钟屏保加载失败，请刷新页面后重试', 'error')
  }
)

const groups = ref([])
const items = ref([])
const settings = ref({
  site_title: 'catpapadog-navpanel',
  theme: 'dark',
  density: 'compact',
  search_engine: 'https://www.google.com/search?q=',
  lan_host: '',
  remote_host: '',
  clock_screensaver: '',
})

const {
  networkMode,
  isAutoDetected: isAutoNetwork,
  effectiveRemoteHost,
  getResolvedUrl,
  toggleNetworkMode,
} = useNetworkMode({ settings, items })

const probeMap = ref({})
const loading = ref(true)
const assetVersion = ref(0)
provide('assetVersion', assetVersion)

const activeGroupId = ref('all')
const searchQuery = ref('')
const editMode = ref(false)

const itemModalOpen = ref(false)
const itemModalLoaded = ref(false)
const editingItem = ref(null)
const modalDefaultGroupId = ref(undefined)
const settingsDrawerOpen = ref(false)
const settingsDrawerLoaded = ref(false)
const clockScreensaverOpen = ref(false)
const clockScreensaverLoaded = ref(false)

const toast = ref(null)
const toastRef = ref(null)
let toastTimer = null
let toastHoverPaused = false

const gridRefs = new Map()
const sortableInstances = new Map()

function syncToastPopover(visible) {
  const el = toastRef.value
  if (!el || typeof el.showPopover !== 'function') return
  try {
    if (visible) {
      if (el.matches(':popover-open')) el.hidePopover()
      el.showPopover()
    } else if (el.matches(':popover-open')) {
      el.hidePopover()
    }
  } catch {
    // Graceful fallback to fixed z-index positioning
  }
}

function dismissToast() {
  if (toastTimer) {
    window.clearTimeout(toastTimer)
    toastTimer = null
  }
  toastHoverPaused = false
  syncToastPopover(false)
  toast.value = null
}

function scheduleToastAutoHide(durationMs) {
  if (toastTimer) window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => {
    if (!toastHoverPaused) {
      dismissToast()
    }
  }, durationMs)
}

function pauseToastTimer() {
  toastHoverPaused = true
  if (toastTimer) {
    window.clearTimeout(toastTimer)
    toastTimer = null
  }
}

function resumeToastTimer() {
  toastHoverPaused = false
  if (!toast.value) return
  scheduleToastAutoHide(toast.value.type === 'error' ? 2500 : 1800)
}

function showToast(text, type = 'info') {
  toastHoverPaused = false
  toast.value = { text, type }
  nextTick(() => syncToastPopover(true))
  scheduleToastAutoHide(type === 'error' ? 4500 : 2800)
}

function applyTheme(theme, persist = true) {
  const isDark = theme !== 'light'
  document.documentElement.classList.toggle('dark', isDark)
  const csMeta = document.querySelector('meta[name="color-scheme"]')
  if (csMeta) {
    csMeta.setAttribute('content', isDark ? 'dark' : 'light')
  }
  if (persist) {
    try {
      localStorage.setItem('catpapadog-navpanel-theme', isDark ? 'dark' : 'light')
    } catch {
      // ignore storage quota/privacy mode failures
    }
  }
}

function handleThemeStorageSync(e) {
  if (e.key !== 'catpapadog-navpanel-theme') return
  if (e.newValue === 'light' || e.newValue === 'dark') {
    settings.value = { ...settings.value, theme: e.newValue }
    applyTheme(e.newValue, false)
  }
}

const isCompact = computed(() => settings.value.density !== 'comfortable')

const normalizedQuery = computed(() => searchQuery.value.trim().toLowerCase())

const groupCountMap = computed(() => {
  const counts = new Map()
  for (const item of items.value) {
    const key = item.group_id === null ? 'ungrouped' : item.group_id
    counts.set(key, (counts.get(key) || 0) + 1)
  }
  return counts
})

const filteredItems = computed(() => {
  const q = normalizedQuery.value
  return items.value.filter((item) => {
    if (activeGroupId.value !== 'all') {
      if (activeGroupId.value === 'ungrouped') {
        if (item.group_id !== null) return false
      } else if (item.group_id !== activeGroupId.value) {
        return false
      }
    }
    if (!q) return true
    const resolved = getResolvedUrl(item)
    return (
      (item.title || '').toLowerCase().includes(q) ||
      (item.subtitle || '').toLowerCase().includes(q) ||
      (item.url || '').toLowerCase().includes(q) ||
      (item.alt_url || '').toLowerCase().includes(q) ||
      resolved.toLowerCase().includes(q)
    )
  })
})

const hasUngrouped = computed(() => items.value.some((i) => i.group_id === null))

const groupedSections = computed(() => {
  const list = filteredItems.value

  if (activeGroupId.value !== 'all') {
    if (list.length === 0 && (!editMode.value || normalizedQuery.value)) {
      return []
    }
    if (activeGroupId.value === 'ungrouped') {
      return [{ key: 'ungrouped', id: null, name: '未分组', items: list }]
    }
    const target = groups.value.find((g) => g.id === activeGroupId.value)
    return [
      {
        key: `group-${activeGroupId.value}`,
        id: activeGroupId.value,
        name: target?.name || '服务列表',
        items: list,
      },
    ]
  }

  const sections = []
  for (const g of groups.value) {
    const gItems = list.filter((item) => item.group_id === g.id)
    if (gItems.length > 0 || (editMode.value && !normalizedQuery.value)) {
      sections.push({
        key: `group-${g.id}`,
        id: g.id,
        name: g.name,
        items: gItems,
      })
    }
  }

  const ungrouped = list.filter((item) => item.group_id === null)
  if (ungrouped.length > 0) {
    sections.push({
      key: 'ungrouped',
      id: null,
      name: '未分组',
      items: ungrouped,
    })
  }

  return sections
})

// First visible matched service card (with safe http/https URL) for Smart Enter highlight & direct launch
const topMatchItem = computed(() => {
  if (!normalizedQuery.value) return null
  for (const section of groupedSections.value) {
    const match = section.items.find(
      (item) => (item.card_type || 'service') === 'service' && isSafeHttpUrl(getResolvedUrl(item))
    )
    if (match) return match
  }
  return null
})

function setGridRef(sectionKey, el) {
  if (el) {
    gridRefs.set(sectionKey, el)
  } else {
    gridRefs.delete(sectionKey)
  }
}

function destroySortables() {
  for (const instance of sortableInstances.values()) {
    instance.destroy()
  }
  sortableInstances.clear()
}

function parseGroupIdAttr(raw) {
  if (raw === undefined || raw === null || raw === '') return null
  const num = Number(raw)
  return Number.isFinite(num) ? num : null
}

function collectSortableIds(container) {
  return Array.from(container.querySelectorAll(':scope > .sortable-item'))
    .map((node) => Number(node.dataset.id))
    .filter((id) => Number.isFinite(id))
}

function initSortables() {
  destroySortables()
  if (!editMode.value || normalizedQuery.value) return

  for (const [sectionKey, el] of gridRefs.entries()) {
    const instance = Sortable.create(el, {
      group: 'bento-cards',
      animation: 180,
      delay: 180,
      delayOnTouchOnly: true,
      touchStartThreshold: 6,
      draggable: '.sortable-item',
      filter: '.no-card-drag, input, textarea, select',
      preventOnFilter: false,
      ghostClass: 'sortable-ghost',
      chosenClass: 'sortable-chosen',
      // Keep the trailing '+ 添加卡片' button pinned at the end while still allowing drops into empty groups
      onMove: (evt) =>
        !evt.related ||
        evt.related.classList.contains('sortable-item') ||
        evt.willInsertAfter === false,
      onEnd: async (evt) => {
        const fromEl = evt.from
        const toEl = evt.to
        if (!fromEl || !toEl) return

        const isCrossGroup = fromEl !== toEl
        const toIds = collectSortableIds(toEl)
        const fromIds = isCrossGroup ? collectSortableIds(fromEl) : []
        const toGroupId = parseGroupIdAttr(toEl.dataset.groupId)

        // Restore raw DOM position before Vue patches keyed v-for children across groups
        if (
          evt.oldIndex != null &&
          evt.newIndex != null &&
          (isCrossGroup || evt.oldIndex !== evt.newIndex)
        ) {
          evt.item.remove()
          fromEl.insertBefore(evt.item, fromEl.children[evt.oldIndex] || null)
        }

        if (!isCrossGroup && evt.oldIndex === evt.newIndex) return
        if (!toIds.length && !fromIds.length) return

        const payload = []
        const updateMap = new Map()

        toIds.forEach((id, idx) => {
          const entry = isCrossGroup
            ? { id, sort_order: idx, group_id: toGroupId }
            : { id, sort_order: idx }
          payload.push(entry)
          updateMap.set(id, entry)
        })

        if (isCrossGroup) {
          fromIds.forEach((id, idx) => {
            const entry = { id, sort_order: idx }
            payload.push(entry)
            updateMap.set(id, entry)
          })
        }

        // Optimistically update local items sort_order (and group_id on cross-group drag)
        items.value = items.value
          .map((it) => {
            const patch = updateMap.get(it.id)
            if (!patch) return it
            return 'group_id' in patch
              ? { ...it, sort_order: patch.sort_order, group_id: patch.group_id }
              : { ...it, sort_order: patch.sort_order }
          })
          .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)

        try {
          await api.reorderItems(payload)
        } catch (err) {
          showToast(err.message || '排序保存失败', 'error')
          await loadCoreData()
        }
      },
    })
    sortableInstances.set(sectionKey, instance)
  }
}

const hasSearchQuery = computed(() => Boolean(normalizedQuery.value))
const sortableSectionSignature = computed(() =>
  groupedSections.value.map((section) => section.key).join('|')
)

watch(
  [editMode, hasSearchQuery, sortableSectionSignature],
  async () => {
    await nextTick()
    initSortables()
  },
  { flush: 'post' }
)

async function loadCoreData() {
  try {
    const [gData, iData, sData] = await Promise.all([
      api.getGroups(),
      api.getItems(),
      api.getSettings(),
    ])
    groups.value = gData
    items.value = iData
    settings.value = sData
    applyTheme(sData.theme)
    document.title = sData.site_title || 'catpapadog-navpanel'

    // If active group no longer exists, reset to all
    if (
      activeGroupId.value !== 'all' &&
      activeGroupId.value !== 'ungrouped' &&
      !gData.some((g) => g.id === activeGroupId.value)
    ) {
      activeGroupId.value = 'all'
    }
  } catch (err) {
    showToast(err.message || '数据加载失败', 'error')
  } finally {
    loading.value = false
  }
}

async function loadSystemMetrics(forceProbe = false) {
  try {
    const probeRes = await api.probeServices(forceProbe)
    probeMap.value = probeRes || {}
  } catch {
    // Silent failure for optional telemetry
  }
}

function handleSmartSearch({ forceWeb }) {
  const q = searchQuery.value.trim()
  if (!q) return

  if (!forceWeb && topMatchItem.value && (topMatchItem.value.card_type || 'service') === 'service') {
    const target = topMatchItem.value
    const targetUrl = getResolvedUrl(target)
    if (isSafeHttpUrl(targetUrl)) {
      if (target.open_in_new_tab) {
        window.open(targetUrl, '_blank', 'noopener,noreferrer')
      } else {
        window.location.href = targetUrl
      }
      return
    }
  }

  const rawEngine = (settings.value.search_engine || '').trim()
  const engine = isSafeHttpUrl(rawEngine)
    ? rawEngine
    : 'https://www.google.com/search?q='
  window.open(`${engine}${encodeURIComponent(q)}`, '_blank', 'noopener,noreferrer')
}

async function handleToggleTheme() {
  const nextTheme = settings.value.theme === 'dark' ? 'light' : 'dark'
  settings.value = { ...settings.value, theme: nextTheme }
  applyTheme(nextTheme)
  try {
    await api.updateSettings({ theme: nextTheme })
  } catch {
    // ignore
  }
}

function handleToggleNetworkMode() {
  const nextMode = toggleNetworkMode()
  if (nextMode === 'remote') {
    const hasGlobalMapping = Boolean(settings.value.lan_host && effectiveRemoteHost.value)
    const hasAnyAltUrl = items.value.some((it) => Boolean((it.alt_url || '').trim()))
    if (!hasGlobalMapping && !hasAnyAltUrl) {
      showToast('已切换远程模式（可在设置中配置 NAS 内网与远程主机）', 'info')
    } else if (effectiveRemoteHost.value) {
      showToast(`已切换为远程模式（${effectiveRemoteHost.value}）`, 'success')
    } else {
      showToast('已切换为远程模式', 'success')
    }
  } else {
    showToast('已切换为局域网内网模式', 'info')
  }
}

function openAddModal(groupId = undefined) {
  itemModalLoaded.value = true
  editingItem.value = null
  modalDefaultGroupId.value = groupId
  itemModalOpen.value = true
}

function openEditModal(item) {
  itemModalLoaded.value = true
  editingItem.value = item
  modalDefaultGroupId.value = item.group_id
  itemModalOpen.value = true
}

function openSettingsDrawer() {
  settingsDrawerLoaded.value = true
  settingsDrawerOpen.value = true
}

function openClockScreensaver() {
  clockScreensaverLoaded.value = true
  clockScreensaverOpen.value = true
}

const CARD_SIZE_ORDER = ['1x1', '2x1', '1x2', '2x2']
const WIDGET_SIZE_ORDER = ['1x2', '5x1']

async function handleToggleSize(item) {
  const isWidgetCard = (item.card_type || 'service') === 'widget_stats'
  const order = isWidgetCard ? WIDGET_SIZE_ORDER : CARD_SIZE_ORDER
  const currentIdx = order.indexOf(item.size)
  const nextSize = order[(currentIdx + 1) % order.length]
  try {
    const updated = await api.updateItem(item.id, { size: nextSize })
    items.value = items.value.map((i) => (i.id === item.id ? updated : i))
  } catch (err) {
    showToast(err.message || '尺寸切换失败', 'error')
  }
}

async function handleDeleteItem(item) {
  try {
    await api.deleteItem(item.id)
    items.value = items.value.filter((i) => i.id !== item.id)
    showToast(`已删除「${item.title}」`, 'success')
  } catch (err) {
    showToast(err.message || '删除失败', 'error')
  }
}

async function handleItemSaved() {
  await loadCoreData()
  // Rely on backend targeted cache invalidation so editing title/color/size/widget won't force re-probing all LAN services
  loadSystemMetrics(false)
  showToast(editingItem.value ? '卡片已更新' : '已添加新卡片', 'success')
}

async function handleSettingsUpdated({ reloadMetrics = false, reloadAssets = false } = {}) {
  await loadCoreData()
  if (reloadAssets) {
    assetVersion.value += 1
  }
  if (reloadMetrics) {
    loadSystemMetrics(true)
  }
}

async function handleSaveClockConfig(serializedConfig) {
  settings.value = { ...settings.value, clock_screensaver: serializedConfig }
  try {
    await api.updateSettings({ clock_screensaver: serializedConfig })
  } catch (err) {
    showToast(err.message || '屏保设置保存失败', 'error')
  }
}

onMounted(async () => {
  window.addEventListener('storage', handleThemeStorageSync)
  await loadCoreData()
  loadSystemMetrics(false)
})

onBeforeUnmount(() => {
  window.removeEventListener('storage', handleThemeStorageSync)
  destroySortables()
  if (toastTimer) window.clearTimeout(toastTimer)
})
</script>

<template>
  <div class="relative min-h-screen overflow-x-clip">
    <!-- Subtle Atmospheric Backdrop -->
    <div class="pointer-events-none fixed inset-0 -z-10 bento-ambient-bg" aria-hidden="true" />

    <div class="max-w-[1220px] mx-auto px-4 sm:px-5 py-5 sm:py-6 space-y-5">
      <!-- Top Bento Bar -->
      <TopBentoBar
        v-model:search-query="searchQuery"
        :site-title="settings.site_title"
        :has-local-match="Boolean(topMatchItem)"
        :theme="settings.theme"
        :edit-mode="editMode"
        :paused="clockScreensaverOpen"
        :network-mode="networkMode"
        :is-auto-network="isAutoNetwork"
        :effective-remote-host="effectiveRemoteHost"
        @submit-search="handleSmartSearch"
        @toggle-theme="handleToggleTheme"
        @toggle-network-mode="handleToggleNetworkMode"
        @open-settings="openSettingsDrawer"
        @toggle-edit="editMode = !editMode"
        @open-clock="openClockScreensaver"
      />

      <!-- Category Pill Bar -->
      <div class="flex items-center justify-between gap-3">
        <nav
          aria-label="服务分类"
          class="flex items-center gap-2 overflow-x-auto py-0.5 no-scrollbar min-w-0"
        >
          <button
            type="button"
            :aria-pressed="activeGroupId === 'all'"
            class="inline-flex items-center gap-1.5 px-3.5 h-8 rounded-full text-xs font-medium whitespace-nowrap transition-all shrink-0 cursor-pointer bento-focus"
            :class="
              activeGroupId === 'all'
                ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-950 shadow-sm'
                : 'bento-surface text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:border-black/[0.10] dark:hover:border-white/[0.14]'
            "
            @click="activeGroupId = 'all'"
          >
            <span>全部</span>
            <span
              class="text-[10.5px] tabular-nums px-1.5 py-0.2 rounded-full"
              :class="
                activeGroupId === 'all'
                  ? 'bg-white/20 text-white dark:bg-slate-900/12 dark:text-slate-800'
                  : 'bg-black/[0.06] dark:bg-white/[0.07] text-slate-600 dark:text-slate-400'
              "
            >
              {{ items.length }}
            </span>
          </button>

          <button
            v-for="group in groups"
            :key="group.id"
            type="button"
            :aria-pressed="activeGroupId === group.id"
            class="inline-flex items-center gap-1.5 px-3.5 h-8 rounded-full text-xs font-medium whitespace-nowrap transition-all shrink-0 cursor-pointer bento-focus"
            :class="
              activeGroupId === group.id
                ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-950 shadow-sm'
                : 'bento-surface text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:border-black/[0.10] dark:hover:border-white/[0.14]'
            "
            @click="activeGroupId = group.id"
          >
            <span>{{ group.name }}</span>
            <span
              class="text-[10.5px] tabular-nums px-1.5 py-0.2 rounded-full"
              :class="
                activeGroupId === group.id
                  ? 'bg-white/20 text-white dark:bg-slate-900/12 dark:text-slate-800'
                  : 'bg-black/[0.06] dark:bg-white/[0.07] text-slate-600 dark:text-slate-400'
              "
            >
              {{ groupCountMap.get(group.id) || 0 }}
            </span>
          </button>

          <button
            v-if="hasUngrouped"
            type="button"
            :aria-pressed="activeGroupId === 'ungrouped'"
            class="inline-flex items-center gap-1.5 px-3.5 h-8 rounded-full text-xs font-medium whitespace-nowrap transition-all shrink-0 cursor-pointer bento-focus"
            :class="
              activeGroupId === 'ungrouped'
                ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-950 shadow-sm'
                : 'bento-surface text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:border-black/[0.10] dark:hover:border-white/[0.14]'
            "
            @click="activeGroupId = 'ungrouped'"
          >
            <span>未分组</span>
            <span
              class="text-[10.5px] tabular-nums px-1.5 py-0.2 rounded-full"
              :class="
                activeGroupId === 'ungrouped'
                  ? 'bg-white/20 text-white dark:bg-slate-900/12 dark:text-slate-800'
                  : 'bg-black/[0.06] dark:bg-white/[0.07] text-slate-600 dark:text-slate-400'
              "
            >
              {{ groupCountMap.get('ungrouped') || 0 }}
            </span>
          </button>
        </nav>

        <!-- Subtle Edit Mode Hint (Only visible in Edit Mode on sm+) -->
        <span
          v-if="editMode"
          class="hidden sm:inline-flex items-center gap-1.5 text-[11px] text-blue-600 dark:text-blue-400 bg-blue-500/[0.09] border border-blue-500/20 px-2.5 h-7 rounded-full shrink-0 select-none"
        >
          <span class="w-1.5 h-1.5 rounded-full bg-blue-500" aria-hidden="true" />
          编辑中 · 按住卡片拖动排序或切换尺寸
        </span>
      </div>

      <!-- Main Bento Service Grids -->
      <main class="space-y-6 pb-10">
        <h1 class="sr-only">{{ settings.site_title || 'catpapadog-navpanel' }}</h1>
        <!-- Refined Bento Skeleton Loader -->
        <div
          v-if="loading"
          class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3 auto-rows-[88px]"
        >
          <div
            v-for="n in 7"
            :key="n"
            class="rounded-2xl bento-surface p-3.5 flex items-center gap-3 animate-pulse"
            :class="n === 1 || n === 4 ? 'col-span-2' : 'col-span-1'"
          >
            <div class="w-9 h-9 rounded-xl bg-slate-200/80 dark:bg-white/[0.06] shrink-0" />
            <div class="flex-1 space-y-2 min-w-0">
              <div class="h-3.5 w-2/3 rounded-md bg-slate-200/80 dark:bg-white/[0.07]" />
              <div class="h-2.5 w-1/2 rounded-md bg-slate-200/60 dark:bg-white/[0.04]" />
            </div>
          </div>
        </div>

        <template v-else-if="groupedSections.length > 0">
          <section
            v-for="section in groupedSections"
            :key="section.key"
            class="space-y-2.5"
          >
            <!-- Refined Section Heading with Full-Width Hairline Divider (shown in '全部' view) -->
            <div
              v-if="activeGroupId === 'all'"
              class="flex items-center gap-2.5 pl-0.5"
            >
              <h2 class="text-[11.5px] font-semibold tracking-wider text-slate-500 dark:text-slate-400 shrink-0">
                {{ section.name }}
              </h2>
              <span
                class="text-[10px] font-medium tabular-nums px-1.5 py-0.5 rounded-md bg-black/[0.05] dark:bg-white/[0.05] text-slate-600 dark:text-slate-400 shrink-0"
              >
                {{ section.items.length }}
              </span>
              <div
                class="flex-1 h-px rounded-full bg-black/[0.07] dark:bg-white/[0.08]"
                aria-hidden="true"
              />
            </div>

            <!-- Compact 5-Column Bento Grid -->
            <div
              :ref="(el) => setGridRef(section.key, el)"
              :data-group-id="section.id === null ? '' : String(section.id)"
              class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 grid-flow-dense gap-3"
              :class="isCompact ? 'auto-rows-[88px]' : 'auto-rows-[96px]'"
            >
              <template v-for="item in section.items" :key="item.id">
                <WidgetStatsCard
                  v-if="item.card_type === 'widget_stats'"
                  :item="item"
                  :edit-mode="editMode"
                  :paused="clockScreensaverOpen"
                  @edit="openEditModal"
                  @delete="handleDeleteItem"
                  @toggle-size="handleToggleSize"
                />
                <ServiceCard
                  v-else
                  :item="item"
                  :resolved-url="getResolvedUrl(item)"
                  :edit-mode="editMode"
                  :online="
                    item.check_status === 1 && Object.prototype.hasOwnProperty.call(probeMap, String(item.id))
                      ? probeMap[String(item.id)]
                      : null
                  "
                  :is-top-match="topMatchItem?.id === item.id"
                  @edit="openEditModal"
                  @delete="handleDeleteItem"
                  @toggle-size="handleToggleSize"
                />
              </template>

              <!-- Dashed '+ 添加卡片' Card (Edit Mode Only, Excluded from SortableJS) -->
              <button
                v-if="editMode && !normalizedQuery"
                type="button"
                class="col-span-1 h-full rounded-2xl border border-dashed border-slate-300 dark:border-white/15 hover:border-blue-500/60 dark:hover:border-blue-400/60 hover:bg-blue-500/[0.05] text-slate-400 dark:text-slate-500 hover:text-blue-600 dark:hover:text-blue-400 flex flex-col items-center justify-center gap-1.5 transition-all cursor-pointer bento-focus"
                @click="openAddModal(section.id)"
              >
                <div class="w-7 h-7 rounded-lg bg-black/[0.03] dark:bg-white/[0.04] flex items-center justify-center">
                  <Plus class="w-4 h-4" />
                </div>
                <span class="text-xs font-medium">添加卡片</span>
              </button>
            </div>
          </section>
        </template>

        <!-- Refined Empty State -->
        <div
          v-else
          class="bento-surface rounded-2xl py-14 px-6 flex flex-col items-center justify-center text-center gap-2.5"
        >
          <div
            class="w-11 h-11 rounded-2xl bg-slate-100 dark:bg-white/[0.05] border border-black/[0.05] dark:border-white/[0.08] flex items-center justify-center text-slate-400 dark:text-slate-500 mb-1"
          >
            <SearchX v-if="normalizedQuery" class="w-5 h-5" />
            <LayoutGrid v-else class="w-5 h-5" />
          </div>
          <p class="text-sm font-medium text-slate-700 dark:text-slate-200">
            {{ normalizedQuery ? `未找到匹配「${searchQuery}」的本地服务` : '当前分类暂无服务' }}
          </p>
          <p v-if="normalizedQuery" class="text-xs text-slate-500 dark:text-slate-400">
            按
            <kbd class="mx-0.5 px-1.5 py-0.5 rounded-md bg-black/[0.06] dark:bg-white/10 font-mono text-[11px]">
              Enter
            </kbd>
            直接使用默认搜索引擎查询
          </p>
          <button
            v-else-if="editMode"
            type="button"
            class="mt-1 inline-flex items-center gap-1.5 px-4 h-9 rounded-xl text-xs font-medium bg-blue-500 text-white hover:bg-blue-600 shadow-sm transition-colors cursor-pointer bento-focus"
            @click="
              openAddModal(
                activeGroupId === 'all'
                  ? undefined
                  : activeGroupId === 'ungrouped'
                    ? null
                    : activeGroupId
              )
            "
          >
            <Plus class="w-3.5 h-3.5" />
            <span>添加服务</span>
          </button>
        </div>
      </main>
    </div>

    <!-- Add / Edit Service Modal (Lazy Loaded) -->
    <ItemModal
      v-if="itemModalLoaded"
      :open="itemModalOpen"
      :item="editingItem"
      :groups="groups"
      :default-group-id="modalDefaultGroupId"
      @close="itemModalOpen = false"
      @saved="handleItemSaved"
    />

    <!-- Settings Drawer (Categories, Density, Backup/Restore, Lazy Loaded) -->
    <SettingsDrawer
      v-if="settingsDrawerLoaded"
      :open="settingsDrawerOpen"
      :groups="groups"
      :group-count-map="groupCountMap"
      :settings="settings"
      @close="settingsDrawerOpen = false"
      @updated="handleSettingsUpdated"
      @notify="({ text, type }) => showToast(text, type)"
    />

    <!-- Fullscreen Digital Clock Screensaver (Lazy Loaded) -->
    <ClockScreensaver
      v-if="clockScreensaverLoaded"
      :open="clockScreensaverOpen"
      :site-title="settings.site_title"
      :raw-config="settings.clock_screensaver"
      @close="clockScreensaverOpen = false"
      @save-config="handleSaveClockConfig"
      @notify="({ text, type }) => showToast(text, type)"
    />

    <!-- Toast Notification (Teleported to body so #app[inert] never blocks it; popover="manual" keeps it above modal dialogs) -->
    <Teleport to="body">
      <div
        ref="toastRef"
        popover="manual"
        :role="toast?.type === 'error' ? 'alert' : 'status'"
        :aria-live="toast?.type === 'error' ? 'assertive' : 'polite'"
        aria-atomic="true"
        class="bento-toast pointer-events-none"
      >
        <Transition
          enter-active-class="motion-safe:transition motion-safe:duration-200 motion-safe:ease-out"
          enter-from-class="opacity-0 motion-safe:translate-y-2 motion-safe:scale-95"
          enter-to-class="opacity-100 translate-y-0 scale-100"
          leave-active-class="motion-safe:transition motion-safe:duration-150 motion-safe:ease-in"
          leave-from-class="opacity-100 translate-y-0 scale-100"
          leave-to-class="opacity-0 motion-safe:translate-y-2 motion-safe:scale-95"
        >
          <div
            v-if="toast"
            class="pointer-events-auto inline-flex items-center gap-2 pl-3.5 pr-2.5 py-2 rounded-full text-xs font-medium shadow-xl border backdrop-blur-md max-w-[min(92vw,460px)]"
            :class="
              toast.type === 'error'
                ? 'bg-red-500/95 text-white border-red-400/30'
                : 'bg-slate-900/92 dark:bg-[#1E1E26]/95 text-white border-white/10'
            "
            @mouseenter="pauseToastTimer"
            @mouseleave="resumeToastTimer"
            @focusin="pauseToastTimer"
            @focusout="resumeToastTimer"
          >
            <AlertCircle v-if="toast.type === 'error'" class="w-3.5 h-3.5 text-white shrink-0" aria-hidden="true" />
            <CheckCircle2 v-else-if="toast.type === 'success'" class="w-3.5 h-3.5 text-emerald-400 shrink-0" aria-hidden="true" />
            <Info v-else class="w-3.5 h-3.5 text-blue-400 shrink-0" aria-hidden="true" />
            <span class="truncate">{{ toast.text }}</span>
            <button
              type="button"
              class="ml-0.5 w-5 h-5 rounded-full flex items-center justify-center text-white/70 hover:text-white hover:bg-white/15 transition-colors shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/80"
              aria-label="关闭提示"
              @click="dismissToast"
            >
              <X class="w-3 h-3" aria-hidden="true" />
            </button>
          </div>
        </Transition>
      </div>
    </Teleport>
  </div>
</template>
