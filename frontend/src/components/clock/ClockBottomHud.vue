<script setup>
import { computed } from 'vue'
import {
  ChevronLeft,
  ChevronRight,
  Maximize,
  Minimize,
  SlidersHorizontal,
  X,
} from 'lucide-vue-next'
import { CLOCK_STYLES } from '../../utils/clockConfig'

const props = defineProps({
  visible: { type: Boolean, default: true },
  currentStyle: { type: String, required: true },
  settingsOpen: { type: Boolean, default: false },
  isFullscreen: { type: Boolean, default: false },
})

const emit = defineEmits([
  'cycle-style',
  'select-style',
  'toggle-settings',
  'toggle-fullscreen',
  'exit',
])

const activeStyleName = computed(
  () => CLOCK_STYLES.find((s) => s.id === props.currentStyle)?.name || ''
)
</script>

<template>
  <Transition name="hud-fade">
    <div
      v-if="visible"
      class="fixed bottom-6 left-1/2 -translate-x-1/2 z-30 flex items-center gap-1.5 sm:gap-2 px-2.5 py-2 rounded-2xl bg-[#111218]/78 text-slate-100 backdrop-blur-xl border border-white/15 shadow-[0_20px_50px_-12px_rgba(0,0,0,0.65)] max-w-[calc(100vw-1.5rem)]"
    >
      <!-- Quick Style Switcher -->
      <button
        type="button"
        class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/10 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
        title="上一个时钟样式 (←)"
        aria-label="上一个时钟样式"
        @click="emit('cycle-style', -1)"
      >
        <ChevronLeft class="w-4 h-4" aria-hidden="true" />
      </button>

      <div class="hidden md:flex items-center gap-1">
        <button
          v-for="item in CLOCK_STYLES"
          :key="item.id"
          type="button"
          :aria-pressed="currentStyle === item.id"
          class="h-8 px-2.5 rounded-xl text-xs font-medium transition-all cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
          :class="
            currentStyle === item.id
              ? 'bg-white text-slate-950 shadow-sm'
              : 'text-slate-300 hover:text-white hover:bg-white/10'
          "
          @click="emit('select-style', item.id)"
        >
          {{ item.name }}
        </button>
      </div>

      <span class="md:hidden text-xs font-medium px-2 text-white whitespace-nowrap">
        {{ activeStyleName }}
      </span>

      <button
        type="button"
        class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/10 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
        title="下一个时钟样式 (→)"
        aria-label="下一个时钟样式"
        @click="emit('cycle-style', 1)"
      >
        <ChevronRight class="w-4 h-4" aria-hidden="true" />
      </button>

      <div class="w-px h-5 bg-white/15 mx-0.5" aria-hidden="true" />

      <!-- Customize Panel Toggle -->
      <button
        type="button"
        :aria-pressed="settingsOpen"
        class="h-8 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
        :class="
          settingsOpen
            ? 'bg-blue-500 text-white shadow-sm'
            : 'text-slate-200 hover:text-white hover:bg-white/10'
        "
        title="壁纸与时钟设置 (S)"
        aria-label="壁纸与时钟设置"
        @click="emit('toggle-settings')"
      >
        <SlidersHorizontal class="w-3.5 h-3.5" aria-hidden="true" />
        <span class="hidden sm:inline">自定义</span>
      </button>

      <!-- Native Fullscreen Toggle -->
      <button
        type="button"
        :aria-pressed="isFullscreen"
        class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-200 hover:text-white hover:bg-white/10 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
        :title="isFullscreen ? '退出浏览器全屏 (F)' : '进入浏览器全屏 (F)'"
        :aria-label="isFullscreen ? '退出浏览器全屏' : '进入浏览器全屏'"
        @click="emit('toggle-fullscreen')"
      >
        <Minimize v-if="isFullscreen" class="w-4 h-4" aria-hidden="true" />
        <Maximize v-else class="w-4 h-4" aria-hidden="true" />
      </button>

      <!-- Exit Screensaver -->
      <button
        type="button"
        class="h-8 px-3 rounded-xl flex items-center gap-1.5 text-xs font-medium bg-white/10 hover:bg-red-500/85 text-white transition-colors cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
        title="退出屏保返回面板 (Esc)"
        aria-label="退出屏保返回面板"
        @click="emit('exit')"
      >
        <X class="w-3.5 h-3.5" aria-hidden="true" />
        <span class="hidden sm:inline">退出</span>
      </button>
    </div>
  </Transition>
</template>

<style scoped>
.hud-fade-enter-active,
.hud-fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.hud-fade-enter-from,
.hud-fade-leave-to {
  opacity: 0;
  transform: translate(-50%, 10px);
}

@media (prefers-reduced-motion: reduce) {
  .hud-fade-enter-active,
  .hud-fade-leave-active {
    transition: opacity 0.1s ease;
  }
  .hud-fade-enter-from,
  .hud-fade-leave-to {
    transform: translate(-50%, 0);
  }
}
</style>
