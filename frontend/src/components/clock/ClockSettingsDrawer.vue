<script setup>
import { ref } from 'vue'
import {
  Check,
  Image as ImageIcon,
  Link2,
  Loader2,
  Monitor,
  Palette,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-vue-next'
import {
  CLOCK_ACCENTS,
  CLOCK_SCALES,
  CLOCK_STYLES,
  WALLPAPER_PRESETS,
} from '../../utils/clockConfig'

defineProps({
  open: { type: Boolean, default: false },
  config: { type: Object, required: true },
  savingIndicator: { type: Boolean, default: false },
  uploadedWallpapers: { type: Array, default: () => [] },
  loadingWallpapers: { type: Boolean, default: false },
  uploadingWallpaper: { type: Boolean, default: false },
  customUrlInput: { type: String, default: '' },
  imageLoadError: { type: Boolean, default: false },
})

const emit = defineEmits([
  'close',
  'select-style',
  'select-preset',
  'update-config',
  'update:customUrlInput',
  'apply-custom-url',
  'select-uploaded-wallpaper',
  'upload-wallpaper-file',
  'delete-wallpaper',
])

const fileInputRef = ref(null)

function handleFileChange(e) {
  const file = e.target.files?.[0]
  if (fileInputRef.value) fileInputRef.value.value = ''
  if (!file) return
  emit('upload-wallpaper-file', file)
}
</script>

<template>
  <Transition name="drawer-slide">
    <aside
      v-if="open"
      aria-label="时钟屏保设置"
      class="fixed top-4 right-4 bottom-4 z-40 w-[min(390px,calc(100vw-2rem))] rounded-3xl bg-[#12131A]/88 text-slate-100 backdrop-blur-2xl border border-white/12 shadow-[0_24px_80px_-16px_rgba(0,0,0,0.8)] flex flex-col overflow-hidden"
    >
      <!-- Drawer Header -->
      <div class="shrink-0 flex items-center justify-between px-5 py-4 border-b border-white/10">
        <div>
          <div class="flex items-center gap-2">
            <Sparkles class="w-4 h-4 text-blue-400" aria-hidden="true" />
            <h2 class="text-sm font-semibold">屏保与壁纸设置</h2>
          </div>
          <p class="text-[11px] text-slate-400 mt-0.5">
            {{ savingIndicator ? '正在自动保存...' : '所有修改实时预览并自动保存' }}
          </p>
        </div>
        <button
          type="button"
          class="w-8 h-8 rounded-xl flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
          aria-label="关闭屏保设置"
          @click="emit('close')"
        >
          <X class="w-4 h-4" aria-hidden="true" />
        </button>
      </div>

      <!-- Scrollable Controls -->
      <div class="flex-1 min-h-0 overflow-y-auto px-5 py-4 space-y-6">
        <!-- Section A: Clock Style Picker -->
        <section class="space-y-2.5">
          <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <Monitor class="w-3.5 h-3.5" aria-hidden="true" />
            <span>时钟样式</span>
          </h3>
          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="item in CLOCK_STYLES"
              :key="item.id"
              type="button"
              :aria-pressed="config.style === item.id"
              class="p-2.5 rounded-2xl border text-left transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
              :class="
                config.style === item.id
                  ? 'bg-blue-500/20 border-blue-400/70 text-white shadow-[0_0_0_1px_rgba(96,165,250,0.3)]'
                  : 'bg-white/[0.04] border-white/[0.08] text-slate-200 hover:bg-white/[0.08]'
              "
              @click="emit('select-style', item.id)"
            >
              <div class="flex items-center justify-between">
                <span class="text-xs font-semibold">{{ item.name }}</span>
                <Check v-if="config.style === item.id" class="w-3.5 h-3.5 text-blue-400" aria-hidden="true" />
              </div>
              <p class="text-[10.5px] text-slate-400 mt-0.5 truncate">{{ item.desc }}</p>
            </button>
          </div>
        </section>

        <!-- Section B: Wallpaper Source & Library -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
              <ImageIcon class="w-3.5 h-3.5" aria-hidden="true" />
              <span>屏保壁纸</span>
            </h3>
            <div class="inline-flex p-0.5 rounded-xl bg-white/[0.06] border border-white/10">
              <button
                type="button"
                :aria-pressed="config.wallpaperType === 'preset'"
                class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
                :class="
                  config.wallpaperType === 'preset'
                    ? 'bg-white text-slate-950'
                    : 'text-slate-300 hover:text-white'
                "
                @click="emit('update-config', { wallpaperType: 'preset' })"
              >
                内置氛围
              </button>
              <button
                type="button"
                :aria-pressed="config.wallpaperType === 'image'"
                class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
                :class="
                  config.wallpaperType === 'image'
                    ? 'bg-white text-slate-950'
                    : 'text-slate-300 hover:text-white'
                "
                @click="emit('update-config', { wallpaperType: 'image' })"
              >
                自定义图片
              </button>
            </div>
          </div>

          <!-- Built-in Ambient Presets -->
          <div v-if="config.wallpaperType === 'preset'" class="grid grid-cols-4 gap-2">
            <button
              v-for="preset in WALLPAPER_PRESETS"
              :key="preset.id"
              type="button"
              :aria-pressed="config.wallpaperPreset === preset.id"
              class="group flex flex-col items-center gap-1.5 cursor-pointer rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
              @click="emit('select-preset', preset.id)"
            >
              <span
                class="w-full aspect-[4/3] rounded-xl border-2 transition-all relative overflow-hidden flex items-center justify-center"
                :class="
                  config.wallpaperPreset === preset.id
                    ? 'border-blue-400 motion-safe:scale-[1.02] shadow-lg'
                    : 'border-white/15 group-hover:border-white/40'
                "
                :style="preset.previewStyle"
              >
                <Check
                  v-if="config.wallpaperPreset === preset.id"
                  class="w-4 h-4 drop-shadow"
                  :class="preset.isLight ? 'text-slate-900' : 'text-white'"
                  aria-hidden="true"
                />
              </span>
              <span class="text-[10.5px] text-slate-300 truncate max-w-full">
                {{ preset.name }}
              </span>
            </button>
          </div>

          <!-- Custom Image Upload & URL -->
          <div v-else class="space-y-3">
            <input
              ref="fileInputRef"
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif,image/avif"
              class="hidden"
              @change="handleFileChange"
            />

            <button
              type="button"
              :disabled="uploadingWallpaper"
              class="w-full h-10 rounded-2xl bg-blue-500 hover:bg-blue-600 disabled:opacity-60 text-white text-xs font-medium flex items-center justify-center gap-2 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80 focus-visible:ring-offset-2 focus-visible:ring-offset-[#12131A]"
              @click="fileInputRef?.click()"
            >
              <Loader2 v-if="uploadingWallpaper" class="w-4 h-4 animate-spin" aria-hidden="true" />
              <Upload v-else class="w-4 h-4" aria-hidden="true" />
              <span>{{ uploadingWallpaper ? '正在上传壁纸...' : '上传本地壁纸（最大 15MB）' }}</span>
            </button>

            <!-- External URL Input -->
            <form class="flex items-center gap-1.5" @submit.prevent="emit('apply-custom-url')">
              <div class="relative flex-1 min-w-0">
                <Link2 class="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                <input
                  :value="customUrlInput"
                  type="text"
                  inputmode="url"
                  placeholder="或输入网络图片 URL..."
                  aria-label="自定义壁纸图片链接"
                  class="w-full h-9 pl-8 pr-2.5 rounded-xl text-xs bg-white/[0.06] border border-white/10 focus:border-blue-400/70 focus:ring-2 focus:ring-blue-400/25 outline-none text-white placeholder:text-slate-400"
                  @input="emit('update:customUrlInput', $event.target.value)"
                />
              </div>
              <button
                type="submit"
                class="h-9 px-3 rounded-xl text-xs font-medium bg-white/10 hover:bg-white/20 text-white transition-colors cursor-pointer shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
              >
                应用
              </button>
            </form>

            <p v-if="imageLoadError" role="alert" class="text-[11px] text-amber-400">
              当前图片链接无法加载，已自动回退显示预设背景，请检查图片地址。
            </p>

            <!-- Uploaded Wallpaper Gallery -->
            <div class="space-y-2">
              <div class="flex items-center justify-between text-[11px] text-slate-400">
                <span>已上传的壁纸</span>
                <span v-if="loadingWallpapers">加载中...</span>
                <span v-else>{{ uploadedWallpapers.length }} 张</span>
              </div>

              <div v-if="uploadedWallpapers.length > 0" class="grid grid-cols-3 gap-2">
                <div
                  v-for="(item, idx) in uploadedWallpapers"
                  :key="item.filename"
                  class="group relative aspect-[16/10] rounded-xl overflow-hidden border-2 transition-all"
                  :class="
                    config.wallpaperUrl === item.url
                      ? 'border-blue-400 shadow-lg'
                      : 'border-white/10 hover:border-white/35'
                  "
                >
                  <button
                    type="button"
                    :aria-pressed="config.wallpaperUrl === item.url"
                    :aria-label="`应用已上传壁纸 ${idx + 1}`"
                    class="block w-full h-full cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-400"
                    @click="emit('select-uploaded-wallpaper', item.url)"
                  >
                    <img
                      :src="item.url"
                      alt="已上传屏保壁纸"
                      class="w-full h-full object-cover pointer-events-none"
                      loading="lazy"
                    />
                  </button>
                  <button
                    type="button"
                    class="absolute top-1 right-1 w-6 h-6 rounded-lg bg-black/70 text-slate-200 hover:bg-red-500 hover:text-white flex items-center justify-center opacity-90 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100 transition-opacity cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
                    title="删除壁纸"
                    :aria-label="`删除已上传壁纸 ${idx + 1}`"
                    @click="emit('delete-wallpaper', item)"
                  >
                    <Trash2 class="w-3 h-3" aria-hidden="true" />
                  </button>
                </div>
              </div>

              <p
                v-else-if="!loadingWallpapers"
                class="text-[11px] text-slate-500 text-center py-3 rounded-xl border border-dashed border-white/10"
              >
                暂未上传本地壁纸，点击上方按钮上传即可永久保存
              </p>
            </div>
          </div>

          <!-- Overlay Dim & Blur Sliders -->
          <div class="p-3.5 rounded-2xl bg-white/[0.04] border border-white/[0.07] space-y-3">
            <div class="space-y-1.5">
              <div class="flex items-center justify-between text-xs">
                <label for="clock-overlay-slider" class="text-slate-300">背景暗度遮罩</label>
                <span class="tabular-nums text-slate-400">{{ config.overlayOpacity }}%</span>
              </div>
              <input
                id="clock-overlay-slider"
                type="range"
                min="0"
                max="85"
                step="1"
                :value="config.overlayOpacity"
                :aria-valuetext="`${config.overlayOpacity}%`"
                class="w-full accent-blue-500 cursor-pointer"
                @input="emit('update-config', { overlayOpacity: Number($event.target.value) })"
              />
            </div>

            <div v-if="config.wallpaperType === 'image'" class="space-y-1.5">
              <div class="flex items-center justify-between text-xs">
                <label for="clock-blur-slider" class="text-slate-300">背景柔化模糊</label>
                <span class="tabular-nums text-slate-400">{{ config.backgroundBlur }}px</span>
              </div>
              <input
                id="clock-blur-slider"
                type="range"
                min="0"
                max="24"
                step="1"
                :value="config.backgroundBlur"
                :aria-valuetext="`${config.backgroundBlur} 像素`"
                class="w-full accent-blue-500 cursor-pointer"
                @input="emit('update-config', { backgroundBlur: Number($event.target.value) })"
              />
            </div>
          </div>
        </section>

        <!-- Section C: Accent Color & Scale -->
        <section class="space-y-3">
          <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <Palette class="w-3.5 h-3.5" aria-hidden="true" />
            <span>尺寸与配色</span>
          </h3>

          <div class="p-3.5 rounded-2xl bg-white/[0.04] border border-white/[0.07] space-y-3.5">
            <div class="space-y-2">
              <span class="text-xs text-slate-300 block">时钟缩放</span>
              <div class="grid grid-cols-4 gap-1.5 p-1 rounded-xl bg-black/30">
                <button
                  v-for="item in CLOCK_SCALES"
                  :key="item.id"
                  type="button"
                  :aria-pressed="config.clockScale === item.id"
                  class="h-7 rounded-lg text-xs font-medium transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80"
                  :class="
                    config.clockScale === item.id
                      ? 'bg-white text-slate-950 shadow-sm'
                      : 'text-slate-400 hover:text-white'
                  "
                  @click="emit('update-config', { clockScale: item.id })"
                >
                  {{ item.label }}
                </button>
              </div>
            </div>

            <div class="space-y-2">
              <span class="text-xs text-slate-300 block">时钟强调色</span>
              <div class="flex items-center gap-2.5 flex-wrap">
                <button
                  v-for="color in CLOCK_ACCENTS"
                  :key="color.id"
                  type="button"
                  :aria-pressed="config.accentColor.toUpperCase() === color.id"
                  class="w-7 h-7 rounded-full flex items-center justify-center transition-transform cursor-pointer border-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/80 focus-visible:ring-offset-2 focus-visible:ring-offset-[#12131A]"
                  :class="
                    config.accentColor.toUpperCase() === color.id
                      ? 'border-blue-400 motion-safe:scale-110'
                      : 'border-white/25 motion-safe:hover:scale-105'
                  "
                  :style="{ backgroundColor: color.swatch }"
                  :title="color.label"
                  :aria-label="color.label"
                  @click="emit('update-config', { accentColor: color.id })"
                >
                  <Check
                    v-if="config.accentColor.toUpperCase() === color.id"
                    class="w-3.5 h-3.5 text-slate-950"
                    aria-hidden="true"
                  />
                </button>
              </div>
            </div>
          </div>
        </section>

        <!-- Section D: Display Toggles -->
        <section class="space-y-2 pb-2">
          <h3 class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            显示与护屏选项
          </h3>
          <div class="rounded-2xl bg-white/[0.04] border border-white/[0.07] divide-y divide-white/[0.06]">
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <span class="text-xs text-slate-200">24 小时制</span>
              <input
                type="checkbox"
                :checked="config.use24Hour"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                @change="emit('update-config', { use24Hour: $event.target.checked })"
              />
            </label>
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <span class="text-xs text-slate-200">显示秒数 / 秒针</span>
              <input
                type="checkbox"
                :checked="config.showSeconds"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                @change="emit('update-config', { showSeconds: $event.target.checked })"
              />
            </label>
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <span class="text-xs text-slate-200">显示日期与星期</span>
              <input
                type="checkbox"
                :checked="config.showDate"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                @change="emit('update-config', { showDate: $event.target.checked })"
              />
            </label>
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <span class="text-xs text-slate-200">左上角站点徽标</span>
              <input
                type="checkbox"
                :checked="config.showSiteBadge"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer"
                @change="emit('update-config', { showSiteBadge: $event.target.checked })"
              />
            </label>
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <div>
                <span class="text-xs text-slate-200 block">防烧屏微移</span>
                <span class="text-[10.5px] text-slate-500">定时轻微移动时钟位置保护 OLED 屏幕</span>
              </div>
              <input
                type="checkbox"
                :checked="config.burnInProtection"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer shrink-0"
                @change="emit('update-config', { burnInProtection: $event.target.checked })"
              />
            </label>
            <label class="flex items-center justify-between px-3.5 py-2.5 cursor-pointer">
              <div>
                <span class="text-xs text-slate-200 block">保持屏幕常亮</span>
                <span class="text-[10.5px] text-slate-500">通过 Wake Lock 阻止自动息屏</span>
              </div>
              <input
                type="checkbox"
                :checked="config.keepAwake"
                class="w-4 h-4 rounded accent-blue-500 cursor-pointer shrink-0"
                @change="emit('update-config', { keepAwake: $event.target.checked })"
              />
            </label>
          </div>

          <p class="text-[10.5px] text-slate-500 pt-1 leading-relaxed">
            快捷键：<kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">← / →</kbd> 切样式 ·
            <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">F</kbd> 或双击切真全屏 ·
            <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">S</kbd> 开设置 ·
            <kbd class="px-1 py-0.5 rounded bg-white/10 text-slate-300">Esc</kbd> 退出
          </p>
        </section>
      </div>
    </aside>
  </Transition>
</template>

<style scoped>
.drawer-slide-enter-active,
.drawer-slide-leave-active {
  transition: opacity 0.24s ease, transform 0.28s cubic-bezier(0.16, 1, 0.3, 1);
}
.drawer-slide-enter-from,
.drawer-slide-leave-to {
  opacity: 0;
  transform: translateX(28px);
}

@media (prefers-reduced-motion: reduce) {
  .drawer-slide-enter-active,
  .drawer-slide-leave-active {
    transition: opacity 0.1s ease;
  }
  .drawer-slide-enter-from,
  .drawer-slide-leave-to {
    transform: translateX(0);
  }
}
</style>
