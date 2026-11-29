<template>
  <!-- 主工作台：可管理全部令牌、指定归属用户、授予全部 scope -->
  <TokenManager :is-admin="true" />
</template>

<script setup lang="ts">
import TokenManager from '@/components/TokenManager.vue'
</script>
