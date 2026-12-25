<script setup>
import { computed } from 'vue'

import { statusLabel, statusTone } from '../utils/status'

const props = defineProps({
  value: {
    type: String,
    default: '',
  },
  label: {
    type: String,
    default: '',
  },
  tone: {
    type: String,
    default: '',
  },
})

const resolvedLabel = computed(
  () => props.label || statusLabel(props.value),
)
const resolvedTone = computed(
  () => props.tone || statusTone(props.value),
)
</script>

<template>
  <el-tag :type="resolvedTone" effect="light" size="small">
    {{ resolvedLabel }}
  </el-tag>
</template>

