/** 通用节点拖拽 hook：屏幕坐标 → SVG 用户坐标转换、拖拽状态、边界约束。
 *  视图与语义网共用，让节点成为可移动的灵活组件。
 *  画布平移与节点拖动共存：只有命中 [data-node-id] 且 enabled 时才拖节点。 */
import { useRef, useState, type PointerEvent as ReactPointerEvent, type RefObject } from 'react'

export type XY = { x: number; y: number }
export type ViewBox = { x: number; y: number; w: number; h: number }

type DragState = { id: string; sx: number; sy: number; ox: number; oy: number }

export function useNodeDrag(opts: {
  svgRef: RefObject<SVGSVGElement | null>
  viewBox: ViewBox
  positions: Record<string, XY>
  setPositions: (updater: (prev: Record<string, XY>) => Record<string, XY>) => void
  enabled: boolean
  bounds?: { x?: number; y?: number; w: number; h: number; pad?: number }
  onNodePointerDown?: (id: string) => void
  onNodeClick?: (id: string) => void
  onNodeDownBeforeDrag?: (id: string) => void
}) {
  const { svgRef, viewBox, positions, setPositions, enabled, bounds } = opts
  const drag = useRef<DragState | null>(null)
  const tapId = useRef<string | null>(null)
  const moved = useRef(false)
  const [draggingId, setDraggingId] = useState<string | null>(null)

  function toUser(e: ReactPointerEvent<SVGSVGElement>): XY {
    const rect = svgRef.current?.getBoundingClientRect()
    if (!rect) return { x: 0, y: 0 }
    return {
      x: viewBox.x + (e.clientX - rect.left) / rect.width * viewBox.w,
      y: viewBox.y + (e.clientY - rect.top) / rect.height * viewBox.h,
    }
  }

  function nodeIdFrom(e: ReactPointerEvent<SVGSVGElement>): string | null {
    const t = e.target as Element
    return t.getAttribute?.('data-node-id')
      || t.closest?.('[data-node-id]')?.getAttribute('data-node-id')
      || null
  }

  function onPointerDown(e: ReactPointerEvent<SVGSVGElement>) {
    const id = nodeIdFrom(e)
    if (!id) return
    tapId.current = id
    moved.current = false
    opts.onNodePointerDown?.(id)
    if (!enabled) return
    const p = toUser(e)
    const o = positions[id] || { x: viewBox.x + viewBox.w / 2, y: viewBox.y + viewBox.h / 2 }
    drag.current = { id, sx: p.x, sy: p.y, ox: o.x, oy: o.y }
    setDraggingId(id)
    e.currentTarget.setPointerCapture(e.pointerId)
    e.stopPropagation()
  }

  function onPointerMove(e: ReactPointerEvent<SVGSVGElement>) {
    const d = drag.current
    if (!d) return
    const p = toUser(e)
    const dx = p.x - d.sx, dy = p.y - d.sy
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) moved.current = true
    let nx = d.ox + dx, ny = d.oy + dy
    if (bounds) {
      const pad = bounds.pad ?? 12
      nx = Math.max((bounds.x ?? 0) + pad, Math.min(bounds.w - pad, nx))
      ny = Math.max((bounds.y ?? 0) + pad, Math.min(bounds.h - pad, ny))
    }
    setPositions(prev => ({ ...prev, [d.id]: { x: nx, y: ny } }))
    e.stopPropagation()
  }

  function onPointerUp(e: ReactPointerEvent<SVGSVGElement>) {
    const d = drag.current
    // 未拖动（含不可编辑模式）：视为点击节点
    if (!moved.current && tapId.current) opts.onNodeClick?.(tapId.current)
    if (d && e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    drag.current = null
    tapId.current = null
    setDraggingId(null)
    if (d) e.stopPropagation()
  }

  return {
    draggingId,
    isDragging: () => drag.current !== null,
    hasTap: () => tapId.current !== null,
    nodeIdFrom,
    wasDrag: () => moved.current,
    handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel: onPointerUp },
  }
}
