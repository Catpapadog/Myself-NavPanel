<script setup>
import { computed } from 'vue'
import FlipDigitCard from '../FlipDigitCard.vue'

const props = defineProps({
  now: { type: Date, required: true },
  config: { type: Object, required: true },
  isLightSurface: { type: Boolean, default: false },
  effectiveTextColor: { type: String, default: '#FFFFFF' },
  secondaryTextColor: { type: String, default: 'rgba(255, 255, 255, 0.68)' },
  mutedSurfaceBg: { type: String, default: 'rgba(255, 255, 255, 0.08)' },
  mutedSurfaceBorder: { type: String, default: 'rgba(255, 255, 255, 0.14)' },
  stageTransformStyle: { type: Object, required: true },
})

const emit = defineEmits(['toggle-fullscreen'])

// Time parts
const rawHours = computed(() => props.now.getHours())
const displayHours = computed(() => {
  const h = rawHours.value
  if (props.config.use24Hour) return String(h).padStart(2, '0')
  const h12 = h % 12 || 12
  return String(h12).padStart(2, '0')
})
const displayMinutes = computed(() => String(props.now.getMinutes()).padStart(2, '0'))
const displaySeconds = computed(() => String(props.now.getSeconds()).padStart(2, '0'))
const meridiem = computed(() => (props.config.use24Hour ? '' : rawHours.value >= 12 ? 'PM' : 'AM'))

const formattedDateFull = computed(() => {
  const d = props.now
  const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 · ${weekdays[d.getDay()]}`
})

const formattedDateShort = computed(() => {
  const d = props.now
  const weekdays = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${m}/${day} · ${weekdays[d.getDay()]}`
})

// Smooth angles for Analog & Ring clocks
const smoothSeconds = computed(() => props.now.getSeconds() + props.now.getMilliseconds() / 1000)
const smoothMinutes = computed(() => props.now.getMinutes() + smoothSeconds.value / 60)
const smoothHours = computed(() => (props.now.getHours() % 12) + smoothMinutes.value / 60)

const analogSecondDeg = computed(() => smoothSeconds.value * 6)
const analogMinuteDeg = computed(() => smoothMinutes.value * 6)
const analogHourDeg = computed(() => smoothHours.value * 30)

const ANALOG_TICKS = Array.from({ length: 60 }, (_, i) => ({
  index: i,
  major: i % 5 === 0,
  angle: i * 6,
}))

const RING_OUTER_R = 148
const RING_OUTER_C = 2 * Math.PI * RING_OUTER_R
const RING_INNER_R = 132
const RING_INNER_C = 2 * Math.PI * RING_INNER_R

const ringSecondOffset = computed(() => RING_OUTER_C * (1 - smoothSeconds.value / 60))
const ringMinuteOffset = computed(() => RING_INNER_C * (1 - smoothMinutes.value / 60))
const neonSecondProgress = computed(() => `${((smoothSeconds.value / 60) * 100).toFixed(2)}%`)

const neonGlowStyle = computed(() => {
  const color = props.effectiveTextColor
  if (props.isLightSurface) {
    return { color }
  }
  return {
    color,
    textShadow: `0 0 18px ${color}66, 0 0 42px ${color}33`,
  }
})
</script>

<template>
  <div
    class="relative z-10 flex flex-col items-center justify-center px-6 max-w-full motion-safe:transition-transform motion-safe:duration-[2000ms] ease-in-out"
    :style="stageTransformStyle"
    @dblclick.stop="emit('toggle-fullscreen')"
  >
    <!-- Style 1: Mechanical Flip Clock -->
    <div v-if="config.style === 'flip'" class="flex flex-col items-center gap-7">
      <div class="flex items-center justify-center gap-2.5 sm:gap-5 md:gap-6">
        <FlipDigitCard
          :value="displayHours"
          :triple="config.showSeconds"
          :light-surface="isLightSurface"
          :accent-color="effectiveTextColor"
          :badge="meridiem"
        />
        <FlipDigitCard
          :value="displayMinutes"
          :triple="config.showSeconds"
          :light-surface="isLightSurface"
          :accent-color="effectiveTextColor"
        />
        <FlipDigitCard
          v-if="config.showSeconds"
          :value="displaySeconds"
          :triple="config.showSeconds"
          :light-surface="isLightSurface"
          :accent-color="effectiveTextColor"
        />
      </div>

      <div
        v-if="config.showDate"
        class="text-sm sm:text-base md:text-lg font-medium tracking-[0.14em] tabular-nums"
        :style="{ color: secondaryTextColor }"
      >
        {{ formattedDateFull }}
      </div>
    </div>

    <!-- Style 2: Ultra Minimal Digital (Apple StandBy inspired) -->
    <div v-else-if="config.style === 'minimal'" class="flex flex-col items-center gap-5">
      <div
        v-if="config.showDate"
        class="text-sm sm:text-lg md:text-xl font-medium tracking-[0.16em] uppercase"
        :style="{ color: secondaryTextColor }"
      >
        {{ formattedDateFull }}
      </div>

      <div
        class="relative flex items-center justify-center font-bold tracking-tight tabular-nums leading-none"
        :class="
          config.showSeconds
            ? 'text-[clamp(3.1rem,13.5vw,11.2rem)]'
            : 'text-[clamp(4.8rem,18vw,14rem)]'
        "
        :style="{ color: effectiveTextColor }"
      >
        <span>{{ displayHours }}</span>
        <span
          class="inline-flex items-center justify-center mx-1 sm:mx-2.5 leading-none -translate-y-[0.07em] clock-colon-pulse"
          aria-hidden="true"
        >
          :
        </span>
        <span>{{ displayMinutes }}</span>
        <template v-if="config.showSeconds">
          <span
            class="inline-flex items-center justify-center mx-1 sm:mx-2.5 leading-none -translate-y-[0.07em] clock-colon-pulse"
            aria-hidden="true"
          >
            :
          </span>
          <span>{{ displaySeconds }}</span>
        </template>
        <span
          v-if="meridiem"
          class="text-[0.22em] font-semibold ml-3 sm:ml-4 tracking-widest opacity-65 sm:absolute sm:left-full sm:bottom-[0.45em]"
        >
          {{ meridiem }}
        </span>
      </div>
    </div>

    <!-- Style 3: Editorial Stacked Poster -->
    <div
      v-else-if="config.style === 'stacked'"
      class="flex flex-col sm:flex-row items-center gap-6 sm:gap-10"
    >
      <div
        class="flex flex-col items-center leading-[0.86] font-black tracking-tighter tabular-nums"
        :class="
          config.showSeconds
            ? 'text-[clamp(4.4rem,16vh,9.6rem)]'
            : 'text-[clamp(6.2rem,22vmin,14.5rem)]'
        "
        :style="{ color: effectiveTextColor }"
      >
        <span>{{ displayHours }}</span>
        <span class="opacity-85">{{ displayMinutes }}</span>
        <span v-if="config.showSeconds" class="opacity-70">{{ displaySeconds }}</span>
      </div>

      <div
        v-if="meridiem || config.showDate"
        class="flex sm:flex-col items-center sm:items-start gap-4 sm:gap-5 sm:pl-8 sm:border-l"
        :style="{ borderColor: mutedSurfaceBorder }"
      >
        <div
          v-if="meridiem"
          class="text-sm sm:text-base font-bold tracking-[0.25em]"
          :style="{ color: secondaryTextColor }"
        >
          {{ meridiem }}
        </div>

        <div
          v-if="config.showDate"
          class="flex flex-col items-center sm:items-start gap-1"
          :style="{ color: secondaryTextColor }"
        >
          <span class="text-xs sm:text-sm font-semibold tracking-[0.2em]">
            {{ formattedDateShort }}
          </span>
          <span class="text-xs sm:text-sm opacity-80">
            {{ formattedDateFull }}
          </span>
        </div>
      </div>
    </div>

    <!-- Style 4: Swiss Minimalist Analog Dial -->
    <div v-else-if="config.style === 'analog'" class="flex flex-col items-center gap-6">
      <div
        class="relative w-[clamp(240px,42vmin,390px)] h-[clamp(240px,42vmin,390px)] rounded-full backdrop-blur-md shadow-2xl flex items-center justify-center"
        :style="{
          backgroundColor: isLightSurface ? 'rgba(255, 255, 255, 0.78)' : 'rgba(15, 17, 24, 0.55)',
          border: `1.5px solid ${mutedSurfaceBorder}`,
        }"
      >
        <svg viewBox="0 0 240 240" class="w-full h-full">
          <!-- 60 Dial Ticks -->
          <line
            v-for="tick in ANALOG_TICKS"
            :key="tick.index"
            x1="120"
            :y1="tick.major ? 14 : 18"
            x2="120"
            :y2="tick.major ? 29 : 24"
            :stroke="effectiveTextColor"
            :stroke-width="tick.major ? 2.6 : 1.1"
            :stroke-opacity="tick.major ? 0.9 : 0.35"
            stroke-linecap="round"
            :transform="`rotate(${tick.angle} 120 120)`"
          />

          <!-- Hour Hand -->
          <line
            x1="120"
            y1="134"
            x2="120"
            y2="64"
            :stroke="effectiveTextColor"
            stroke-width="5.5"
            stroke-linecap="round"
            :transform="`rotate(${analogHourDeg} 120 120)`"
          />

          <!-- Minute Hand -->
          <line
            x1="120"
            y1="138"
            x2="120"
            y2="38"
            :stroke="effectiveTextColor"
            stroke-width="3.6"
            stroke-linecap="round"
            :transform="`rotate(${analogMinuteDeg} 120 120)`"
          />

          <!-- Second Hand (Swiss Red Accent) -->
          <g v-if="config.showSeconds" :transform="`rotate(${analogSecondDeg} 120 120)`">
            <line
              x1="120"
              y1="146"
              x2="120"
              y2="28"
              stroke="#EF4444"
              stroke-width="1.8"
              stroke-linecap="round"
            />
            <circle cx="120" cy="40" r="3.4" fill="#EF4444" />
          </g>

          <!-- Center Pivot -->
          <circle cx="120" cy="120" r="5.5" :fill="effectiveTextColor" />
          <circle cx="120" cy="120" r="2.2" fill="#EF4444" />
        </svg>
      </div>

      <div class="flex flex-col items-center gap-1.5">
        <div
          class="inline-flex items-center text-xl sm:text-2xl font-semibold tracking-[0.14em] tabular-nums leading-none"
          :style="{ color: effectiveTextColor }"
        >
          <span>{{ displayHours }}</span>
          <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
          <span>{{ displayMinutes }}</span>
          <template v-if="config.showSeconds">
            <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
            <span>{{ displaySeconds }}</span>
          </template>
          <span v-if="meridiem" class="text-xs ml-2 opacity-65">{{ meridiem }}</span>
        </div>
        <div
          v-if="config.showDate"
          class="text-xs sm:text-sm tracking-[0.14em]"
          :style="{ color: secondaryTextColor }"
        >
          {{ formattedDateFull }}
        </div>
      </div>
    </div>

    <!-- Style 5: Cyber Neon Digital -->
    <div v-else-if="config.style === 'neon'" class="flex flex-col items-center gap-6">
      <div
        class="px-6 sm:px-12 py-6 sm:py-9 rounded-3xl backdrop-blur-md flex flex-col items-center gap-5"
        :style="{
          backgroundColor: isLightSurface ? 'rgba(255,255,255,0.68)' : 'rgba(8, 10, 18, 0.56)',
          border: `1px solid ${mutedSurfaceBorder}`,
          boxShadow: isLightSurface
            ? '0 24px 60px -24px rgba(15,23,42,0.18)'
            : `0 0 60px -20px ${effectiveTextColor}44, inset 0 1px 0 rgba(255,255,255,0.08)`,
        }"
      >
        <div
          class="font-mono font-bold tracking-wider tabular-nums leading-none flex items-center justify-center"
          :class="
            config.showSeconds
              ? 'text-[clamp(2.3rem,10.2vw,8rem)]'
              : 'text-[clamp(3.6rem,13vw,9.5rem)]'
          "
          :style="neonGlowStyle"
        >
          <span>{{ displayHours }}</span>
          <span
            class="inline-flex items-center justify-center mx-1 sm:mx-2 leading-none -translate-y-[0.07em] clock-colon-pulse"
            aria-hidden="true"
          >
            :
          </span>
          <span>{{ displayMinutes }}</span>
          <template v-if="config.showSeconds">
            <span
              class="inline-flex items-center justify-center mx-1 sm:mx-2 leading-none -translate-y-[0.07em] clock-colon-pulse"
              aria-hidden="true"
            >
              :
            </span>
            <span>{{ displaySeconds }}</span>
          </template>
          <span v-if="meridiem" class="text-[0.26em] ml-3 opacity-75 self-end mb-[0.45em]">{{ meridiem }}</span>
        </div>

        <!-- Real-time 60-Second Smooth Progress Bar & Date -->
        <div v-if="config.showSeconds || config.showDate" class="w-full space-y-2">
          <div
            v-if="config.showSeconds"
            class="w-full h-1.5 rounded-full overflow-hidden"
            :style="{ backgroundColor: mutedSurfaceBg }"
          >
            <div
              class="h-full rounded-full"
              :class="smoothSeconds < 0.25 ? '' : 'transition-[width] duration-100 ease-linear'"
              :style="{
                width: neonSecondProgress,
                backgroundColor: effectiveTextColor,
                boxShadow: isLightSurface ? 'none' : `0 0 14px ${effectiveTextColor}`,
              }"
            />
          </div>
          <div
            v-if="config.showDate"
            class="flex items-center text-xs sm:text-sm font-mono tracking-widest"
            :class="config.showSeconds ? 'justify-between' : 'justify-center'"
            :style="{ color: secondaryTextColor }"
          >
            <span>{{ formattedDateFull }}</span>
            <span v-if="config.showSeconds" class="opacity-70">{{ displaySeconds }} / 60s</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Style 6: Glass Orbital Ring -->
    <div v-else-if="config.style === 'ring'" class="flex flex-col items-center">
      <div
        class="relative w-[clamp(270px,48vmin,430px)] h-[clamp(270px,48vmin,430px)] rounded-full backdrop-blur-xl flex items-center justify-center shadow-2xl"
        :style="{
          backgroundColor: isLightSurface ? 'rgba(255, 255, 255, 0.72)' : 'rgba(12, 15, 24, 0.5)',
          border: `1px solid ${mutedSurfaceBorder}`,
        }"
      >
        <svg viewBox="0 0 340 340" class="absolute inset-0 w-full h-full -rotate-90">
          <!-- Outer Track (Seconds) -->
          <circle
            cx="170"
            cy="170"
            :r="RING_OUTER_R"
            fill="none"
            :stroke="effectiveTextColor"
            stroke-opacity="0.12"
            stroke-width="4"
          />
          <circle
            v-if="config.showSeconds"
            cx="170"
            cy="170"
            :r="RING_OUTER_R"
            fill="none"
            :stroke="effectiveTextColor"
            stroke-width="4.5"
            stroke-linecap="round"
            :stroke-dasharray="RING_OUTER_C"
            :stroke-dashoffset="ringSecondOffset"
          />

          <!-- Inner Track (Minutes) -->
          <circle
            cx="170"
            cy="170"
            :r="RING_INNER_R"
            fill="none"
            :stroke="effectiveTextColor"
            stroke-opacity="0.08"
            stroke-width="2.5"
          />
          <circle
            cx="170"
            cy="170"
            :r="RING_INNER_R"
            fill="none"
            :stroke="effectiveTextColor"
            stroke-opacity="0.52"
            stroke-width="2.5"
            stroke-linecap="round"
            :stroke-dasharray="RING_INNER_C"
            :stroke-dashoffset="ringMinuteOffset"
          />
        </svg>

        <div class="relative z-10 flex flex-col items-center text-center px-6">
          <span
            v-if="meridiem"
            class="text-xs font-semibold tracking-[0.24em] mb-1.5"
            :style="{ color: secondaryTextColor }"
          >
            {{ meridiem }}
          </span>
          <div
            class="inline-flex items-center justify-center font-bold tracking-tight tabular-nums leading-none"
            :class="
              config.showSeconds
                ? 'text-[clamp(2.1rem,6.8vmin,3.8rem)]'
                : 'text-[clamp(2.8rem,9vmin,5.4rem)]'
            "
            :style="{ color: effectiveTextColor }"
          >
            <span>{{ displayHours }}</span>
            <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
            <span>{{ displayMinutes }}</span>
            <template v-if="config.showSeconds">
              <span class="inline-flex items-center mx-0.5 -translate-y-[0.07em]" aria-hidden="true">:</span>
              <span>{{ displaySeconds }}</span>
            </template>
          </div>
          <div
            v-if="config.showDate"
            class="mt-3.5 text-xs sm:text-[13px] font-medium tracking-wider"
            :style="{ color: secondaryTextColor }"
          >
            {{ formattedDateShort }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
