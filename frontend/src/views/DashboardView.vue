<script setup>
import {
  CircleCheck,
  Monitor,
  Refresh,
  VideoPlay,
  Warning,
} from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'

import {
  getAlarmStatusDistribution,
  getAlarmTrend,
  getDeviceRanking,
  getOverview,
} from '../api/statistics'
import { listAlarms } from '../api/alarms'
import ChartPanel from '../components/ChartPanel.vue'
import PageHeader from '../components/PageHeader.vue'
import StatusPill from '../components/StatusPill.vue'
import { getErrorMessage } from '../utils/errors'
import { formatClassName, formatDateTime } from '../utils/format'
import { statusLabel } from '../utils/status'

const loading = ref(false)
const errorMessage = ref('')
const overview = ref(null)
const trend = ref([])
const ranking = ref([])
const statusDistribution = ref([])
const recentAlarms = ref([])

const metrics = computed(() => [
  {
    label: '今日告警',
    value: overview.value?.today_alarm_count,
    note: '按北京时间自然日统计',
    icon: Warning,
    tone: 'orange',
  },
  {
    label: '在线设备',
    value: overview.value?.online_device_count,
    note: '设备状态由管理端维护',
    icon: Monitor,
    tone: 'teal',
  },
  {
    label: '运行任务',
    value: overview.value?.running_task_count,
    note: '当前后台检测任务',
    icon: VideoPlay,
    tone: 'blue',
  },
  {
    label: '累计告警',
    value: overview.value?.total_alarm_count,
    note: '历史已确认违规事件',
    icon: CircleCheck,
    tone: 'ink',
  },
])

const trendOption = computed(() => ({
  animationDuration: 500,
  color: ['#124f7f'],
  tooltip: {
    trigger: 'axis',
    backgroundColor: '#172126',
    borderWidth: 0,
    textStyle: { color: '#fff', fontSize: 12 },
  },
  grid: { left: 18, right: 18, top: 28, bottom: 12, containLabel: true },
  xAxis: {
    type: 'category',
    data: trend.value.map((item) => item.date.slice(5)),
    boundaryGap: false,
    axisLine: { lineStyle: { color: '#c9d7e2' } },
    axisTick: { show: false },
    axisLabel: { color: '#687c8d', fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    minInterval: 1,
    splitLine: { lineStyle: { color: '#e9f0f5' } },
    axisLabel: { color: '#687c8d', fontSize: 11 },
  },
  series: [
    {
      name: '告警数',
      type: 'line',
      smooth: 0.25,
      symbolSize: 6,
      lineStyle: { width: 2 },
      areaStyle: { color: 'rgba(18, 79, 127, 0.12)' },
      data: trend.value.map((item) => item.count),
    },
  ],
}))

const rankingOption = computed(() => {
  const rows = [...ranking.value].reverse()
  return {
    animationDuration: 500,
    color: ['#d6532f'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#172126',
      borderWidth: 0,
      textStyle: { color: '#fff', fontSize: 12 },
    },
    grid: { left: 12, right: 18, top: 12, bottom: 8, containLabel: true },
    xAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: '#edf1f4' } },
      axisLabel: { color: '#6d7b83', fontSize: 11 },
    },
    yAxis: {
      type: 'category',
      data: rows.map((item) => item.device_name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#526169', fontSize: 11, width: 110, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 10,
        data: rows.map((item) => item.alarm_count),
        itemStyle: { borderRadius: [0, 3, 3, 0] },
      },
    ],
  }
})

const statusOption = computed(() => ({
  animationDuration: 500,
  color: ['#d6532f', '#146b5a', '#7a888f'],
  tooltip: {
    trigger: 'item',
    backgroundColor: '#172126',
    borderWidth: 0,
    textStyle: { color: '#fff', fontSize: 12 },
  },
  legend: {
    orient: 'vertical',
    right: 0,
    top: 'center',
    textStyle: { color: '#526169', fontSize: 11 },
  },
  series: [
    {
      type: 'pie',
      center: ['40%', '50%'],
      radius: ['50%', '72%'],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      data: statusDistribution.value.map((item) => ({
        name: statusLabel(item.status),
        value: item.count,
      })),
    },
  ],
}))

async function loadDashboard() {
  loading.value = true
  errorMessage.value = ''
  const results = await Promise.allSettled([
    getOverview(),
    getAlarmTrend(14),
    getDeviceRanking(8),
    getAlarmStatusDistribution(),
    listAlarms({ page: 1, page_size: 6 }),
  ])

  const errors = []
  if (results[0].status === 'fulfilled') overview.value = results[0].value
  else errors.push(getErrorMessage(results[0].reason))

  if (results[1].status === 'fulfilled') trend.value = results[1].value.items
  else errors.push(getErrorMessage(results[1].reason))

  if (results[2].status === 'fulfilled') ranking.value = results[2].value.items
  else errors.push(getErrorMessage(results[2].reason))

  if (results[3].status === 'fulfilled') {
    statusDistribution.value = results[3].value.items
  } else {
    errors.push(getErrorMessage(results[3].reason))
  }

  if (results[4].status === 'fulfilled') {
    recentAlarms.value = results[4].value.items
  } else {
    errors.push(getErrorMessage(results[4].reason))
  }

  if (errors.length) errorMessage.value = [...new Set(errors)].join('；')
  loading.value = false
}

onMounted(loadDashboard)
</script>

<template>
  <div class="page-shell dashboard-page" v-loading="loading">
    <PageHeader
      eyebrow="Operational Overview"
      title="安全监控仪表盘"
      description="聚合电梯告警、设备在线状态和运行任务，快速定位需要处理的风险。"
    >
      <el-button :icon="Refresh" @click="loadDashboard">刷新数据</el-button>
    </PageHeader>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="warning"
      show-icon
      :closable="false"
      class="dashboard-alert"
    />

    <section class="metric-grid">
      <article
        v-for="metric in metrics"
        :key="metric.label"
        class="metric-card"
        :class="metric.tone"
      >
        <div class="metric-icon">
          <el-icon><component :is="metric.icon" /></el-icon>
        </div>
        <div class="metric-copy">
          <span>{{ metric.label }}</span>
          <strong>{{ metric.value ?? '—' }}</strong>
          <small>{{ metric.note }}</small>
        </div>
      </article>
    </section>

    <section class="dashboard-grid">
      <article class="panel trend-panel">
        <div class="panel-header">
          <div>
            <h2>近 14 日告警趋势</h2>
            <p class="panel-subtitle">按北京时间汇总已生成告警</p>
          </div>
        </div>
        <div class="panel-body chart-body">
          <ChartPanel
            :option="trendOption"
            :height="270"
            aria-label="近十四日告警趋势折线图"
          />
        </div>
      </article>

      <article class="panel ranking-panel">
        <div class="panel-header">
          <div>
            <h2>设备告警排行</h2>
            <p class="panel-subtitle">按关联设备统计告警数量</p>
          </div>
        </div>
        <div class="panel-body chart-body">
          <ChartPanel
            v-if="ranking.length"
            :option="rankingOption"
            :height="270"
            aria-label="设备告警数量柱状图"
          />
          <div v-else class="empty-hint">暂无设备告警数据</div>
        </div>
      </article>

      <article class="panel status-panel">
        <div class="panel-header">
          <div>
            <h2>处理状态</h2>
            <p class="panel-subtitle">当前全部告警的处理进度</p>
          </div>
        </div>
        <div class="panel-body">
          <ChartPanel
            v-if="statusDistribution.length"
            :option="statusOption"
            :height="238"
            aria-label="告警处理状态环形图"
          />
          <div v-else class="empty-hint">暂无告警状态数据</div>
        </div>
      </article>

      <article class="panel recent-panel">
        <div class="panel-header">
          <div>
            <h2>最近告警</h2>
            <p class="panel-subtitle">最新的电梯两轮车违规事件</p>
          </div>
          <RouterLink to="/alarms" class="panel-link">查看全部</RouterLink>
        </div>
        <div class="panel-body recent-body">
          <el-table :data="recentAlarms" size="small">
            <el-table-column prop="id" label="告警编号" width="88">
              <template #default="{ row }">
                <span class="mono">{{ row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column label="目标" width="104">
              <template #default="{ row }">
                {{ formatClassName(row.class_name) }}
              </template>
            </el-table-column>
            <el-table-column label="置信度" width="90">
              <template #default="{ row }">
                {{ (Number(row.confidence) * 100).toFixed(1) }}%
              </template>
            </el-table-column>
            <el-table-column label="时间" min-width="150">
              <template #default="{ row }">
                {{ formatDateTime(row.alarm_time) }}
              </template>
            </el-table-column>
            <el-table-column label="状态" width="92">
              <template #default="{ row }">
                <StatusPill :value="row.status" />
              </template>
            </el-table-column>
          </el-table>
          <div v-if="!recentAlarms.length && !loading" class="empty-hint">
            暂无告警记录
          </div>
        </div>
      </article>
    </section>
  </div>
</template>

<style scoped>
.dashboard-alert {
  margin-bottom: 16px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.metric-card {
  display: flex;
  min-height: 112px;
  align-items: flex-start;
  gap: 15px;
  padding: 18px;
  border: 1px solid var(--line-200);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: var(--shadow-panel);
}

.metric-icon {
  display: grid;
  width: 38px;
  height: 38px;
  flex: 0 0 38px;
  place-items: center;
  border-radius: 6px;
  background: var(--surface-100);
  color: var(--ink-700);
  font-size: 18px;
}

.metric-card.orange .metric-icon {
  background: var(--orange-100);
  color: var(--orange-700);
}

.metric-card.teal .metric-icon {
  background: var(--green-100);
  color: var(--green-700);
}

.metric-card.blue .metric-icon {
  background: var(--blue-100);
  color: var(--blue-700);
}

.metric-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.metric-copy span {
  color: var(--ink-500);
  font-size: 12px;
}

.metric-copy strong {
  margin-top: 4px;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
}

.metric-copy small {
  margin-top: 11px;
  color: var(--ink-500);
  font-size: 11px;
  line-height: 1.4;
}

.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(330px, 0.8fr);
  gap: 16px;
  margin-top: 16px;
}

.trend-panel {
  grid-column: 1;
}

.ranking-panel {
  grid-column: 2;
}

.status-panel {
  grid-column: 1 / 2;
}

.recent-panel {
  grid-column: 2;
}

.chart-body {
  padding-top: 5px;
}

.panel-link {
  color: var(--teal-700);
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
}

.recent-body {
  padding-top: 10px;
  padding-inline: 8px;
}

.recent-body :deep(.el-table) {
  font-size: 12px;
}

@media (max-width: 1180px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .dashboard-grid {
    grid-template-columns: 1fr;
  }

  .trend-panel,
  .ranking-panel,
  .status-panel,
  .recent-panel {
    grid-column: 1;
  }
}

@media (max-width: 620px) {
  .metric-grid {
    grid-template-columns: 1fr;
  }

  .metric-card {
    min-height: 112px;
  }
}
</style>

