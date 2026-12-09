<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
const root = ref<HTMLElement | null>(null),
  phase = ref(0)
let observer: IntersectionObserver | undefined, timer: ReturnType<typeof setInterval> | undefined
const motion = matchMedia('(prefers-reduced-motion: reduce)')
let visible = false
function sync() {
  clearInterval(timer)
  timer = undefined
  const reduced = motion.matches || document.documentElement.hasAttribute('data-reduce-motion')
  if (visible && !reduced && !document.hidden)
    timer = setInterval(() => {
      phase.value = (phase.value + 1) % 3
    }, 4200)
}
onMounted(() => {
  observer = new IntersectionObserver(([entry]) => {
    visible = !!entry?.isIntersecting
    sync()
  })
  if (root.value) observer.observe(root.value)
  motion.addEventListener('change', sync)
  window.addEventListener('radar-accessibility-change', sync)
  document.addEventListener('visibilitychange', sync)
})
onUnmounted(() => {
  observer?.disconnect()
  clearInterval(timer)
  motion.removeEventListener('change', sync)
  window.removeEventListener('radar-accessibility-change', sync)
  document.removeEventListener('visibilitychange', sync)
})
</script>
<template>
  <div ref="root" class="cultural-morph" aria-hidden="true" :data-phase="phase">
    <svg viewBox="0 0 240 220" fill="none" focusable="false">
      <g class="morph-piece piece-one">
        <path d="M0 0h80v80A80 80 0 0 1 0 0Z" fill="var(--coral)" />
      </g>
      <g class="morph-piece piece-two">
        <path d="M0 0a80 80 0 0 1 80 80H0Z" fill="var(--amber)" />
      </g>
      <g class="morph-piece piece-three">
        <rect width="70" height="70" rx="12" fill="var(--wine)" />
        <circle cx="35" cy="35" r="13" fill="var(--light-text)" />
      </g>
      <g class="morph-piece piece-four">
        <path d="M0 0h70v70H0Z" fill="var(--light-text)" />
        <path d="M14 24h42M14 38h30M14 52h42" stroke="var(--wine)" stroke-width="4" />
      </g>
    </svg>
  </div>
</template>
<style scoped>
.cultural-morph {
  width: min(100%, 17rem);
  aspect-ratio: 1.1;
  pointer-events: none;
}
.cultural-morph svg {
  width: 100%;
  height: 100%;
  overflow: visible;
}
.morph-piece {
  transition: transform 1100ms var(--ease-out);
  transform-box: fill-box;
  transform-origin: center;
}
.piece-one {
  transform: translate(26px, 15px);
}
.piece-two {
  transform: translate(118px, 15px);
}
.piece-three {
  transform: translate(121px, 111px);
}
.piece-four {
  transform: translate(31px, 111px);
}
[data-phase='1'] .piece-one {
  transform: translate(45px, 40px) rotate(90deg);
}
[data-phase='1'] .piece-two {
  transform: translate(118px, 40px) rotate(-90deg);
}
[data-phase='1'] .piece-three {
  transform: translate(127px, 120px) scale(0.75);
}
[data-phase='1'] .piece-four {
  transform: translate(47px, 120px) scale(0.75);
}
[data-phase='2'] .piece-one {
  transform: translate(37px, 79px) rotate(180deg);
}
[data-phase='2'] .piece-two {
  transform: translate(117px, 79px) rotate(180deg);
}
[data-phase='2'] .piece-three {
  transform: translate(83px, 15px) scale(0.7);
}
[data-phase='2'] .piece-four {
  transform: translate(83px, 138px) scale(0.7);
}
@media (prefers-reduced-motion: reduce) {
  .morph-piece {
    transition: none;
  }
}
</style>
