<script setup lang="ts">
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY,
  type SimulationLinkDatum, type SimulationNodeDatum } from 'd3'
import { computed } from 'vue'
import { usePlotSize } from '../../utils/plotSize'
import { gradeColors, gradeLabels, grades, type GraphNode, type WindowGraph } from '../../utils/zigzagWorkbench'

export interface NetworkCamera { x: number; y: number; scale: number }
const props = defineProps<{
  graph: WindowGraph
  highlighted: Set<string>
  dim: boolean
  camera: NetworkCamera
}>()
const emit = defineEmits<{ select: [node: GraphNode]; camera: [camera: NetworkCamera] }>()
type Point = GraphNode & SimulationNodeDatum
interface Link extends SimulationLinkDatum<Point> { source: Point; target: Point }
const { element, size } = usePlotSize<SVGSVGElement>(340, 160)
const laidOut = computed(() => {
  const nodes: Point[] = props.graph.nodes.map(node => ({ ...node })).sort((a, b) => a.id.localeCompare(b.id))
  const byId = new Map(nodes.map(node => [node.id, node]))
  const links: Link[] = props.graph.edges.map(([a, b]) => ({ source: byId.get(a)!, target: byId.get(b)! }))
  if (!nodes.length) return { nodes, links }
  const groups = [...new Set(nodes.map(node => node.componentId))]
  const slots = new Map(groups.map((id, index) => [id, index]))
  const radius = Math.min(90, Math.sqrt(groups.length - 1) * 27)
  const phase = (node: Point) => slots.get(node.componentId)! * Math.PI * 2 / groups.length
  forceSimulation(nodes)
    .force('edges', forceLink<Point, Link>(links).distance(16))
    .force('charge', forceManyBody().strength(-19))
    .force('collide', forceCollide(4.1))
    .force('center', forceCenter())
    .force('x', forceX<Point>(node => radius * Math.cos(phase(node))).strength(0.14))
    .force('y', forceY<Point>(node => radius * Math.sin(phase(node))).strength(0.14))
    .stop().tick(100)
  const xs = nodes.map(node => node.x!)
  const ys = nodes.map(node => node.y!)
  const left = Math.min(...xs), right = Math.max(...xs)
  const top = Math.min(...ys), bottom = Math.max(...ys)
  return { nodes, links, left, right, top, bottom }
})
const fitted = computed(() => {
  const layout = laidOut.value
  if (layout.left === undefined) return layout
  const { left, right, top, bottom } = layout
  const { width, height } = size.value
  const sx = Math.max(1, width - 24) / Math.max(1, right - left)
  const sy = Math.max(1, height - 20) / Math.max(1, bottom - top)
  const scaleX = Math.min(sx, sy * 1.7, 5)
  const scaleY = Math.min(sy, sx * 1.7, 5)
  const nodes = layout.nodes.map(node => ({
    ...node,
    x: (node.x! - (left + right) / 2) * scaleX + width / 2,
    y: (node.y! - (top + bottom) / 2) * scaleY + height / 2,
  }))
  const byId = new Map(nodes.map(node => [node.id, node]))
  return { nodes, links: layout.links.map(({ source, target }) => ({ source: byId.get(source.id)!, target: byId.get(target.id)! })) }
})
const viewBox = computed(() => {
  const { x, y, scale } = props.camera
  const { width, height } = size.value
  const w = width / scale
  const h = height / scale
  return `${x * width + (width - w) / 2} ${y * height + (height - h) / 2} ${w} ${h}`
})
const segment = ({ source, target }: Link) =>
  `M${source.x!.toFixed(2)} ${source.y!.toFixed(2)}L${target.x!.toFixed(2)} ${target.y!.toFixed(2)}`
const edgePaths = computed(() => {
  const regular: string[] = [], emphasized: string[] = []
  for (const link of fitted.value.links) {
    if (props.dim && props.highlighted.has(link.source.id) && props.highlighted.has(link.target.id)) emphasized.push(segment(link))
    else regular.push(segment(link))
  }
  return { regular: regular.join(' '), emphasized: emphasized.join(' ') }
})
const edgeIds = computed(() => props.graph.edges.map(edge => edge.join(':')).join(' '))
let gesture: { x: number; y: number; camera: NetworkCamera; moved: boolean } | undefined
function start(event: PointerEvent) {
  if (event.button !== 0) return
  gesture = { x: event.clientX, y: event.clientY, camera: props.camera, moved: false }
}
function move(event: PointerEvent) {
  if (!gesture) return
  const dx = event.clientX - gesture.x, dy = event.clientY - gesture.y
  if (Math.hypot(dx, dy) < 5 && !gesture.moved) return
  const svg = event.currentTarget as SVGElement
  if (!gesture.moved) svg.setPointerCapture(event.pointerId)
  gesture.moved = true
  const bounds = svg.getBoundingClientRect()
  const scale = gesture.camera.scale
  emit('camera', { scale, x: gesture.camera.x - dx / (bounds.width * scale), y: gesture.camera.y - dy / (bounds.height * scale) })
}
function zoom(event: WheelEvent) {
  emit('camera', { ...props.camera, scale: Math.max(1, Math.min(8, props.camera.scale * Math.exp(-event.deltaY * 0.0015))) })
}
</script>

<template>
  <div class="network-plot">
    <svg ref="element" :viewBox="viewBox" role="group" aria-label="节点连线图" data-testid="contact-network"
      :data-nodes="graph.nodes.length" :data-edges="graph.edges.length" :data-edge-ids="edgeIds" :data-highlighted="highlighted.size"
      @wheel.prevent="zoom" @pointerdown="start" @pointermove="move" @pointerleave="gesture = undefined"
      @pointercancel="gesture = undefined" @pointerup="gesture = undefined"
      @dblclick="emit('camera', { x: 0, y: 0, scale: 1 })">
      <g fill="none" stroke="#435e52" stroke-width="0.8" aria-hidden="true">
        <path :d="edgePaths.regular" :opacity="dim ? 0.07 : 0.36" vector-effect="non-scaling-stroke" />
        <path v-if="edgePaths.emphasized" :d="edgePaths.emphasized" opacity="0.65" vector-effect="non-scaling-stroke" />
      </g>
      <circle v-for="node in fitted.nodes" :key="node.id" :cx="node.x" :cy="node.y"
        :r="(highlighted.has(node.id) ? 5 : 3.6) / Math.sqrt(camera.scale)"
        :fill="gradeColors[grades.indexOf(node.grade)]" stroke="#314b40" stroke-width="0.65" vector-effect="non-scaling-stroke"
        :opacity="!dim || highlighted.has(node.id) ? 1 : 0.17"
        :data-node="node.id" :data-grade="node.grade" :data-bar="node.barId"
        :data-selected="highlighted.has(node.id)" tabindex="0" role="button" :aria-label="node.id"
        @click="emit('select', node)" @keydown.enter.prevent="emit('select', node)"
        @keydown.space.prevent="emit('select', node)">
        <title>{{ node.id }} · {{ gradeLabels[grades.indexOf(node.grade)] }} · {{ node.componentId }}</title>
      </circle>
    </svg>
    <p v-if="!graph.nodes.length" class="network-empty">当前窗口没有节点</p>
  </div>
</template>

<style scoped>
.network-plot { position: relative; width: 100%; height: 100%; min-height: 0; }
svg { display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }
circle { cursor: pointer; }
circle:focus-visible { outline: none; stroke: #183e32; stroke-width: 2; opacity: 1; }
.network-empty { position: absolute; inset: 0; display: grid; place-items: center; font-size: .85rem; pointer-events: none; }
</style>
