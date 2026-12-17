<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({
  value: { type: String, required: true },
  triple: { type: Boolean, default: false },
  lightSurface: { type: Boolean, default: false },
  accentColor: { type: String, default: '#FFFFFF' },
  badge: { type: String, default: '' },
})

const currentVal = ref(props.value)
const previousVal = ref(props.value)
const flipping = ref(false)
let flipTimer = null
let rafId = null

function clearPendingFlip() {
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
    rafId = null
  }
  if (flipTimer) {
    window.clearTimeout(flipTimer)
    flipTimer = null
  }
}

watch(
  () => props.value,
  (nextVal, oldVal) => {
    if (nextVal === oldVal) return
    clearPendingFlip()

    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

    if (prefersReduced) {
      previousVal.value = nextVal
      currentVal.value = nextVal
      flipping.value = false
      return
    }

    previousVal.value = currentVal.value
    currentVal.value = nextVal
    flipping.value = false

    // Trigger reflow on next animation frame so rapid changes always re-animate cleanly
    rafId = window.requestAnimationFrame(() => {
      rafId = null
      flipping.value = true
    })

    flipTimer = window.setTimeout(() => {
      previousVal.value = currentVal.value
      flipping.value = false
      flipTimer = null
    }, 560)
  }
)

onBeforeUnmount(() => {
  clearPendingFlip()
})
</script>

<template>
  <div
    class="flip-card select-none relative shrink-0"
    :class="[
      triple ? 'flip-card--triple' : 'flip-card--main',
      lightSurface ? 'flip-card--light' : 'flip-card--dark',
    ]"
    :style="{ '--flip-text-color': accentColor }"
  >
    <!-- Static Top Half (shows NEXT/current value underneath) -->
    <div class="flip-half flip-half--top">
      <div class="flip-digit"><span class="flip-digit-text">{{ currentVal }}</span></div>
    </div>

    <!-- Static Bottom Half (shows PREVIOUS value until lower flap lands) -->
    <div class="flip-half flip-half--bottom">
      <div class="flip-digit"><span class="flip-digit-text">{{ flipping ? previousVal : currentVal }}</span></div>
    </div>

    <!-- Animated Upper Flap (folds down showing PREVIOUS value) -->
    <div v-if="flipping" class="flip-flap flip-flap--top">
      <div class="flip-digit"><span class="flip-digit-text">{{ previousVal }}</span></div>
    </div>

    <!-- Animated Lower Flap (unfolds down showing NEXT/current value) -->
    <div v-if="flipping" class="flip-flap flip-flap--bottom">
      <div class="flip-digit"><span class="flip-digit-text">{{ currentVal }}</span></div>
    </div>

    <!-- Center Mechanical Split Line & Side Hinges -->
    <div class="flip-split" aria-hidden="true" />
    <span class="flip-hinge flip-hinge--left" aria-hidden="true" />
    <span class="flip-hinge flip-hinge--right" aria-hidden="true" />

    <!-- Optional AM/PM Badge inside the Hour Card -->
    <span v-if="badge" class="flip-badge">{{ badge }}</span>
  </div>
</template>

<style scoped>
.flip-card {
  --card-w: clamp(112px, 21vw, 232px);
  --card-h: clamp(128px, 24vw, 260px);
  --card-font: clamp(4.2rem, 13.5vw, 10.6rem);
  --card-radius: clamp(16px, 2.2vw, 28px);
  width: var(--card-w);
  height: var(--card-h);
  border-radius: var(--card-radius);
  perspective: 1100px;
  box-shadow:
    0 24px 60px -16px rgba(0, 0, 0, 0.55),
    0 2px 10px rgba(0, 0, 0, 0.25);
}

.flip-card--triple {
  --card-w: clamp(88px, 25vw, 224px);
  --card-h: clamp(104px, 28vw, 252px);
  --card-font: clamp(3.3rem, 13vw, 10.2rem);
  --card-radius: clamp(14px, 2vw, 26px);
}

.flip-card--dark {
  --surface-top: linear-gradient(180deg, #1f2027 0%, #16171d 100%);
  --surface-bottom: linear-gradient(180deg, #13141a 0%, #1b1c23 100%);
  --card-border: rgba(255, 255, 255, 0.085);
  --split-color: rgba(0, 0, 0, 0.72);
  --hinge-bg: #2a2c36;
  --badge-color: rgba(255, 255, 255, 0.65);
}

.flip-card--light {
  --surface-top: linear-gradient(180deg, #ffffff 0%, #f4f2ec 100%);
  --surface-bottom: linear-gradient(180deg, #ece8df 0%, #f9f8f4 100%);
  --card-border: rgba(15, 23, 42, 0.09);
  --split-color: rgba(15, 23, 42, 0.16);
  --hinge-bg: #d6d1c4;
  --badge-color: rgba(15, 23, 42, 0.58);
  box-shadow:
    0 24px 54px -18px rgba(15, 23, 42, 0.22),
    0 2px 8px rgba(15, 23, 42, 0.08);
}

.flip-half,
.flip-flap {
  position: absolute;
  left: 0;
  right: 0;
  height: 50%;
  overflow: hidden;
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}

.flip-half--top,
.flip-flap--top {
  top: 0;
  background: var(--surface-top);
  border-top-left-radius: var(--card-radius);
  border-top-right-radius: var(--card-radius);
  box-shadow: inset 0 1px 0 0 var(--card-border), inset 1px 0 0 0 var(--card-border), inset -1px 0 0 0 var(--card-border);
}

.flip-half--bottom,
.flip-flap--bottom {
  bottom: 0;
  background: var(--surface-bottom);
  border-bottom-left-radius: var(--card-radius);
  border-bottom-right-radius: var(--card-radius);
  box-shadow: inset 0 -1px 0 0 var(--card-border), inset 1px 0 0 0 var(--card-border), inset -1px 0 0 0 var(--card-border);
}

.flip-digit {
  position: absolute;
  left: 0;
  right: 0;
  height: var(--card-h);
  display: flex;
  align-items: center;
  justify-content: center;
  font-variant-numeric: proportional-nums;
  font-size: var(--card-font);
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.02em;
  color: var(--flip-text-color);
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.18);
}

.flip-digit-text {
  display: inline-block;
  padding-right: 0.02em;
  text-box: trim-both cap alphabetic;
}

@supports not (text-box: trim-both cap alphabetic) {
  .flip-digit-text {
    transform: translateY(-0.065em);
  }
}

.flip-half--top .flip-digit,
.flip-flap--top .flip-digit {
  top: 0;
}

.flip-half--bottom .flip-digit,
.flip-flap--bottom .flip-digit {
  bottom: 0;
}

.flip-flap--top {
  z-index: 4;
  transform-origin: 50% 100%;
  animation: flipTopDown 0.27s cubic-bezier(0.55, 0.05, 0.68, 0.53) forwards;
}

.flip-flap--bottom {
  z-index: 5;
  transform-origin: 50% 0%;
  transform: rotateX(90deg);
  animation: flipBottomDown 0.27s cubic-bezier(0.22, 0.61, 0.36, 1) 0.26s forwards;
}

@keyframes flipTopDown {
  0% {
    transform: rotateX(0deg);
    filter: brightness(1);
  }
  100% {
    transform: rotateX(-90deg);
    filter: brightness(0.7);
  }
}

@keyframes flipBottomDown {
  0% {
    transform: rotateX(90deg);
    filter: brightness(0.75);
  }
  100% {
    transform: rotateX(0deg);
    filter: brightness(1);
  }
}

.flip-split {
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  height: 2.5px;
  transform: translateY(-50%);
  background: var(--split-color);
  z-index: 6;
  pointer-events: none;
}

.flip-hinge {
  position: absolute;
  top: 50%;
  width: 5px;
  height: 18px;
  transform: translateY(-50%);
  border-radius: 3px;
  background: var(--hinge-bg);
  z-index: 7;
  pointer-events: none;
}

.flip-hinge--left {
  left: -2px;
}

.flip-hinge--right {
  right: -2px;
}

.flip-badge {
  position: absolute;
  top: clamp(10px, 1.4vw, 16px);
  left: clamp(12px, 1.6vw, 20px);
  font-size: clamp(11px, 1.1vw, 15px);
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--badge-color);
  z-index: 8;
  pointer-events: none;
}
</style>
