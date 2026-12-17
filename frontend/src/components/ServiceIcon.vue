<script setup>
import { computed, inject, ref, watch } from 'vue'
import { getLucideIcon } from '../utils/icons'

const props = defineProps({
  iconType: { type: String, default: 'lucide' },
  iconValue: { type: String, default: 'Globe' },
  title: { type: String, default: '' },
  iconDockStyle: { type: Object, required: true },
  boxClass: { type: String, default: 'w-9 h-9 rounded-xl' },
  glyphClass: { type: String, default: 'w-[18px] h-[18px]' },
})

const assetVersion = inject('assetVersion', null)
const loadError = ref(false)

const showLocal = computed(
  () => props.iconType === 'local' && Boolean(props.iconValue) && !loadError.value
)
const LucideIcon = computed(() => getLucideIcon(props.iconValue))

watch(
  () => [props.iconType, props.iconValue, assetVersion?.value ?? 0],
  () => {
    loadError.value = false
  }
)
</script>

<template>
  <div
    v-if="showLocal"
    class="flex items-center justify-center shrink-0 bg-slate-100/90 dark:bg-white/[0.08] border border-black/[0.06] dark:border-white/[0.09] shadow-sm overflow-hidden"
    :class="boxClass"
  >
    <img
      :src="iconValue"
      :alt="title || '服务图标'"
      class="w-full h-full p-1.5 object-contain pointer-events-none select-none"
      loading="lazy"
      @error="loadError = true"
    />
  </div>
  <div
    v-else
    class="flex items-center justify-center shrink-0 border"
    :class="boxClass"
    :style="iconDockStyle"
  >
    <component :is="LucideIcon" :class="glyphClass" :stroke-width="2" />
  </div>
</template>
