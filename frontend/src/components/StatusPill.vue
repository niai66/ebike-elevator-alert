<script setup>
import { computed } from 'vue'

import { statusLabel, statusTone } from '../utils/status'

const props = defineProps({
  value: {
    type: String,
    default: '',
  },
})

const label = computed(() => statusLabel(props.value))
const tone = computed(() => statusTone(props.value))
</script>

<template>
  <el-tag :type="tone" effect="light" size="small">{{ label }}</el-tag>
</template>

