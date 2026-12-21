<script setup>
defineProps({
  page: {
    type: Number,
    required: true,
  },
  pageSize: {
    type: Number,
    required: true,
  },
  total: {
    type: Number,
    required: true,
  },
})

defineEmits(['update:page', 'update:pageSize'])
</script>

<template>
  <div v-if="total > 0" class="pagination-footer">
    <el-pagination
      :current-page="page"
      :page-size="pageSize"
      :total="total"
      background
      layout="total, prev, pager, next"
      @current-change="$emit('update:page', $event)"
    />
  </div>
</template>

<style scoped>
.pagination-footer {
  display: flex;
  justify-content: flex-end;
  padding-top: 18px;
}

@media (max-width: 560px) {
  .pagination-footer {
    justify-content: center;
    overflow-x: auto;
  }
}
</style>

