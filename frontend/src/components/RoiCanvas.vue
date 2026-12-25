<script setup>
import { onMounted, ref, watch } from 'vue'

const props = defineProps({
  imageUrl: {
    type: String,
    default: '',
  },
  points: {
    type: Array,
    default: () => [],
  },
  doorLine: {
    type: Object,
    default: null,
  },
  mode: {
    type: String,
    default: 'roi',
    validator: (value) => ['roi', 'door'].includes(value),
  },
  disabled: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:points', 'update:doorLine', 'image-error'])
const canvasElement = ref(null)
let canvasContext
let image = null
let imageReady = false

function draw() {
  if (!canvasContext || !canvasElement.value) return
  const canvas = canvasElement.value
  canvasContext.clearRect(0, 0, canvas.width, canvas.height)
  canvasContext.fillStyle = '#101a21'
  canvasContext.fillRect(0, 0, canvas.width, canvas.height)

  if (imageReady && image) {
    canvasContext.drawImage(image, 0, 0, canvas.width, canvas.height)
  } else {
    canvasContext.strokeStyle = 'rgba(255, 255, 255, 0.08)'
    canvasContext.lineWidth = 1
    for (let x = 0; x < canvas.width; x += 80) {
      canvasContext.beginPath()
      canvasContext.moveTo(x, 0)
      canvasContext.lineTo(x, canvas.height)
      canvasContext.stroke()
    }
    for (let y = 0; y < canvas.height; y += 80) {
      canvasContext.beginPath()
      canvasContext.moveTo(0, y)
      canvasContext.lineTo(canvas.width, y)
      canvasContext.stroke()
    }
  }

  if (props.points.length) {
    const pixels = props.points.map(([x, y]) => [
      x * canvas.width,
      y * canvas.height,
    ])
    canvasContext.beginPath()
    pixels.forEach(([x, y], index) => {
      if (index === 0) canvasContext.moveTo(x, y)
      else canvasContext.lineTo(x, y)
    })
    if (pixels.length >= 3) {
      canvasContext.closePath()
      canvasContext.fillStyle = 'rgba(18, 79, 127, 0.26)'
      canvasContext.fill()
    }
    canvasContext.strokeStyle = '#5b9bc9'
    canvasContext.lineWidth = 2
    canvasContext.stroke()

    pixels.forEach(([x, y], index) => {
      canvasContext.beginPath()
      canvasContext.arc(x, y, 5, 0, Math.PI * 2)
      canvasContext.fillStyle = '#f3f7f5'
      canvasContext.fill()
      canvasContext.strokeStyle = '#124f7f'
      canvasContext.lineWidth = 2
      canvasContext.stroke()
      canvasContext.fillStyle = '#dce7ff'
      canvasContext.font = '10px Cascadia Code, monospace'
      canvasContext.fillText(String(index + 1), x + 8, y - 8)
    })
  }

  if (props.doorLine?.start) {
    const start = [
      props.doorLine.start[0] * canvas.width,
      props.doorLine.start[1] * canvas.height,
    ]
    const end = props.doorLine.end
      ? [
          props.doorLine.end[0] * canvas.width,
          props.doorLine.end[1] * canvas.height,
        ]
      : null
    canvasContext.save()
    canvasContext.strokeStyle = '#f2a33a'
    canvasContext.fillStyle = '#fff4de'
    canvasContext.lineWidth = 3
    canvasContext.setLineDash(end ? [] : [9, 6])
    canvasContext.beginPath()
    canvasContext.moveTo(start[0], start[1])
    if (end) canvasContext.lineTo(end[0], end[1])
    canvasContext.stroke()
    canvasContext.setLineDash([])
    ;[start, end].filter(Boolean).forEach(([x, y], index) => {
      canvasContext.beginPath()
      canvasContext.arc(x, y, 6, 0, Math.PI * 2)
      canvasContext.fill()
      canvasContext.stroke()
      canvasContext.fillStyle = '#8a4b00'
      canvasContext.font = '11px Cascadia Code, monospace'
      canvasContext.fillText(index === 0 ? 'A' : 'B', x + 9, y - 9)
      canvasContext.fillStyle = '#fff4de'
    })
    canvasContext.fillStyle = '#8a4b00'
    canvasContext.font = '12px sans-serif'
    canvasContext.fillText('电梯门线', start[0] + 10, start[1] + 20)
    canvasContext.restore()
  }
}

function loadImage() {
  imageReady = false
  image = null
  if (!props.imageUrl) {
    draw()
    return
  }
  const nextImage = new Image()
  nextImage.onload = () => {
    image = nextImage
    imageReady = true
    const canvas = canvasElement.value
    canvas.width = nextImage.naturalWidth
    canvas.height = nextImage.naturalHeight
    draw()
  }
  nextImage.onerror = () => {
    emit('image-error')
    draw()
  }
  nextImage.src = props.imageUrl
}

function addPoint(event) {
  if (props.disabled || !imageReady || !canvasElement.value) return
  const canvas = canvasElement.value
  const rectangle = canvas.getBoundingClientRect()
  const x = (event.clientX - rectangle.left) / rectangle.width
  const y = (event.clientY - rectangle.top) / rectangle.height
  const rounded = [Number(x.toFixed(6)), Number(y.toFixed(6))]
  if (props.mode === 'door') {
    const current = props.doorLine
    let next
    if (!current?.start || current.end) {
      next = {
        start: rounded,
        end: null,
        margin: current?.margin ?? 0.015,
      }
    } else {
      next = {
        ...current,
        end: rounded,
      }
    }
    emit('update:doorLine', next)
    return
  }
  emit('update:points', [...props.points, rounded])
}

watch(() => props.imageUrl, loadImage)
watch(() => props.points, draw, { deep: true })
watch(() => props.doorLine, draw, { deep: true })
watch(() => props.mode, draw)

onMounted(() => {
  canvasContext = canvasElement.value.getContext('2d')
  canvasElement.value.width = 960
  canvasElement.value.height = 540
  loadImage()
})
</script>

<template>
  <canvas
    ref="canvasElement"
    class="roi-canvas"
    :class="{ disabled }"
    tabindex="0"
    aria-label="电梯轿厢 ROI 绘制区域"
    @click="addPoint"
  />
</template>

<style scoped>
.roi-canvas {
  display: block;
  width: 100%;
  height: auto;
  border-radius: 5px;
  background: #101a21;
  cursor: crosshair;
}

.roi-canvas.disabled {
  cursor: not-allowed;
}
</style>

