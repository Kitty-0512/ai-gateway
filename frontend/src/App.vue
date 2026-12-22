<template>
  <router-view v-if="$route.path === '/login'" />
  <AppLayout v-else />
</template>

<script setup>
import AppLayout from '@/components/AppLayout.vue'
</script>
