<script setup lang="ts">
import RequestLoader from './RequestLoader.vue'
</script>
<template>
  <div class="page-loading page-width"><RequestLoader text="Abriendo esta vista…" /></div>
</template>
<style scoped>
.page-loading {
  padding-block: 4rem;
  min-height: 50svh;
}
</style>
