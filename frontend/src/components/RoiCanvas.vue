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
  disabled: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:points', 'image-error'])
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

  if (!props.points.length) return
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
    canvasContext.fillStyle = 'rgba(13, 118, 110, 0.22)'
    canvasContext.fill()
  }
  canvasContext.strokeStyle = '#36b2a6'
  canvasContext.lineWidth = 2
  canvasContext.stroke()

  pixels.forEach(([x, y], index) => {
    canvasContext.beginPath()
    canvasContext.arc(x, y, 5, 0, Math.PI * 2)
    canvasContext.fillStyle = '#f3f7f5'
    canvasContext.fill()
    canvasContext.strokeStyle = '#0d766e'
    canvasContext.lineWidth = 2
    canvasContext.stroke()
    canvasContext.fillStyle = '#0d766e'
    canvasContext.font = '10px Cascadia Code, monospace'
    canvasContext.fillText(String(index + 1), x + 8, y - 8)
  })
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
  emit('update:points', [...props.points, rounded])
}

watch(() => props.imageUrl, loadImage)
watch(() => props.points, draw, { deep: true })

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

