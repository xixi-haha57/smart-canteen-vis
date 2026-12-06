import { ref, shallowRef, watch } from 'vue'

// Use CSS pixels as SVG user units so resizing does not shrink text and marks.
export function usePlotSize<T extends Element>(width = 580, height = 176) {
  const element = ref<T>()
  const size = shallowRef({ width, height })
  watch(element, (target, _, cleanup) => {
    if (!target) return
    const observer = new ResizeObserver(([{ contentRect }]) => {
      if (contentRect.width > 0 && contentRect.height > 0) {
        size.value = { width: contentRect.width, height: contentRect.height }
      }
    })
    observer.observe(target)
    cleanup(() => observer.disconnect())
  }, { flush: 'post' })
  return { element, size }
}
