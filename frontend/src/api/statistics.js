import client from './client'

export async function getOverview() {
  const response = await client.get('/statistics/overview')
  return response.data
}

export async function getAlarmTrend(days = 14) {
  const response = await client.get('/statistics/alarm-trend', {
    params: { days },
  })
  return response.data
}

export async function getDeviceRanking(limit = 8) {
  const response = await client.get('/statistics/device-ranking', {
    params: { limit },
  })
  return response.data
}

export async function getAlarmStatusDistribution() {
  const response = await client.get('/statistics/alarm-status')
  return response.data
}

