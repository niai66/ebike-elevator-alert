import { onBeforeUnmount, ref } from 'vue'

const STORAGE_KEY = 'electric-bike-detection:alarm-sound-enabled'
const DEFAULT_ANNOUNCEMENT = '电瓶车静止入内，谢谢配合！'
const REPEAT_DELAY_MS = 1000

function readEnabledPreference() {
  try {
    return window.localStorage.getItem(STORAGE_KEY) !== 'false'
  } catch {
    return true
  }
}

export function useAlarmSound() {
  const soundEnabled = ref(readEnabledPreference())
  let voices = []
  let announcementSession = 0
  let repeatTimer = null
  let alarmLoopActive = false

  function persistPreference() {
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        soundEnabled.value ? 'true' : 'false',
      )
    } catch {
      // Storage can be unavailable in restricted browser modes.
    }
  }

  function speechSupported() {
    return (
      'speechSynthesis' in window &&
      'SpeechSynthesisUtterance' in window
    )
  }

  function refreshVoices() {
    if (!speechSupported()) return
    voices = window.speechSynthesis.getVoices()
  }

  function findChineseVoice() {
    if (!voices.length) refreshVoices()
    return (
      voices.find((voice) => /^zh[-_]CN/i.test(voice.lang)) ||
      voices.find((voice) => /^zh/i.test(voice.lang)) ||
      null
    )
  }

  function unlockAlarmSound() {
    if (!soundEnabled.value || !speechSupported()) return false
    refreshVoices()
    return true
  }

  function clearRepeatTimer() {
    if (repeatTimer !== null) {
      window.clearTimeout(repeatTimer)
      repeatTimer = null
    }
  }

  function speakAnnouncement(announcement, session) {
    if (
      !soundEnabled.value ||
      session !== announcementSession ||
      !alarmLoopActive
    ) {
      return
    }
    const utterance = new SpeechSynthesisUtterance(announcement)
    const voice = findChineseVoice()
    utterance.lang = voice?.lang || 'zh-CN'
    utterance.rate = 0.92
    utterance.pitch = 1
    utterance.volume = 1
    if (voice) utterance.voice = voice
    utterance.onend = () => {
      if (
        soundEnabled.value &&
        session === announcementSession &&
        alarmLoopActive
      ) {
        clearRepeatTimer()
        repeatTimer = window.setTimeout(
          () => speakAnnouncement(announcement, session),
          REPEAT_DELAY_MS,
        )
      }
    }
    window.speechSynthesis.speak(utterance)
  }

  function startAlarmSpeech(announcement = DEFAULT_ANNOUNCEMENT) {
    if (!soundEnabled.value) return false
    if (!speechSupported()) return false

    alarmLoopActive = true
    announcementSession += 1
    const session = announcementSession
    clearRepeatTimer()
    window.speechSynthesis.cancel()
    speakAnnouncement(announcement, session)
    return true
  }

  function stopAlarmSpeech({ immediate = true } = {}) {
    alarmLoopActive = false
    clearRepeatTimer()
    if (!immediate) return

    announcementSession += 1
    if (speechSupported()) {
      window.speechSynthesis.cancel()
    }
  }

  async function toggleAlarmSound() {
    soundEnabled.value = !soundEnabled.value
    persistPreference()
    if (soundEnabled.value) {
      unlockAlarmSound()
    } else {
      stopAlarmSpeech()
    }
    return soundEnabled.value
  }

  function disposeAlarmSound() {
    stopAlarmSpeech()
    if (speechSupported()) {
      window.speechSynthesis.removeEventListener(
        'voiceschanged',
        refreshVoices,
      )
    }
    voices = []
  }

  if (speechSupported()) {
    refreshVoices()
    window.speechSynthesis.addEventListener(
      'voiceschanged',
      refreshVoices,
    )
  }
  onBeforeUnmount(disposeAlarmSound)

  return {
    soundEnabled,
    startAlarmSpeech,
    stopAlarmSpeech,
    toggleAlarmSound,
    unlockAlarmSound,
  }
}
