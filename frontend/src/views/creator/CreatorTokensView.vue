<template>
  <!-- Blog 工作台：仅能管理自己的令牌，scope 收敛到受限集 -->
  <TokenManager :is-admin="false" />
</template>

<script setup lang="ts">
import TokenManager from '@/components/TokenManager.vue'
</script>
