<template>
  <router-view v-if="['/login', '/shop'].includes($route.path)" />
  <AppLayout v-else />
</template>

<script setup>
import AppLayout from '@/components/AppLayout.vue'
</script>
