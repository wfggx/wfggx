/** 通用节点拖拽 hook：屏幕坐标 → SVG 用户坐标转换、拖拽状态、边界约束。
 *  视图与语义网共用，让节点成为可移动的灵活组件。
 *  画布平移与节点拖动共存：只有命中 [data-node-id] 且 enabled 时才拖节点。 */
// 模块依赖：组件状态、可变引用，供本文件使用
import { useRef, useState, type PointerEvent as ReactPointerEvent, type RefObject } from 'react'

// 模块依赖：导出，供本文件使用
export type XY = { x: number; y: number }
// 模块依赖：导出，供本文件使用
export type ViewBox = { x: number; y: number; w: number; h: number }

// 定义数据结构 DragState：约束前后端字段契约
type DragState = { id: string; sx: number; sy: number; ox: number; oy: number }

// 模块依赖：函数要素、导出，供本文件使用
export function useNodeDrag(opts: {
  // 处理svgRef: RefObject<SVGSVGElement | null>
  svgRef: RefObject<SVGSVGElement | null>
  // 处理viewBox: ViewBox
  viewBox: ViewBox
  // 处理positions: Record<string, XY>
  positions: Record<string, XY>
  // 处理setPositions: (updater: (prev: Record<string, XY>) => Record<str
  setPositions: (updater: (prev: Record<string, XY>) => Record<string, XY>) => void
  // 处理enabled: boolean
  enabled: boolean
  // 处理bounds?: { x?: number; y?: number; w: number; h: number; pad?: n
  bounds?: { x?: number; y?: number; w: number; h: number; pad?: number }
  // 处理onNodePointerDown?: (id: string) => void
  onNodePointerDown?: (id: string) => void
  // 处理onNodeClick?: (id: string) => void
  onNodeClick?: (id: string) => void
  // 处理onNodeDownBeforeDrag?: (id: string) => void
  onNodeDownBeforeDrag?: (id: string) => void
}) {
  // 处理const { svgRef, viewBox, positions, setPositions, enabled, bound
  const { svgRef, viewBox, positions, setPositions, enabled, bounds } = opts
  // 声明 drag：可变引用
  const drag = useRef<DragState | null>(null)
  // 声明 tapId：可变引用
  const tapId = useRef<string | null>(null)
  // 声明 moved：可变引用
  const moved = useRef(false)
  // 组件状态：状态变化触发界面重绘
  const [draggingId, setDraggingId] = useState<string | null>(null)

  // 定义处理逻辑：函数要素，封装可复用行为
  function toUser(e: ReactPointerEvent<SVGSVGElement>): XY {
    // 声明 rect：保存当前计算或界面状态
    const rect = svgRef.current?.getBoundingClientRect()
    // 条件分支：if (!rect) return { x: 0, y: 0 }，按判定结果选择执行路径
    if (!rect) return { x: 0, y: 0 }
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理x: viewBox.x + (e.clientX - rect.left) / rect.width * viewBox.w,
      x: viewBox.x + (e.clientX - rect.left) / rect.width * viewBox.w,
      // 处理y: viewBox.y + (e.clientY - rect.top) / rect.height * viewBox.h,
      y: viewBox.y + (e.clientY - rect.top) / rect.height * viewBox.h,
    }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function nodeIdFrom(e: ReactPointerEvent<SVGSVGElement>): string | null {
    // 声明 t：保存当前计算或界面状态
    const t = e.target as Element
    // 返回节点，交付给调用方或渲染层
    return t.getAttribute?.('data-node-id')
      // 处理节点
      || t.closest?.('[data-node-id]')?.getAttribute('data-node-id')
      // 处理|| null
      || null
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerDown(e: ReactPointerEvent<SVGSVGElement>) {
    // 声明 id：保存当前计算或界面状态
    const id = nodeIdFrom(e)
    // 条件分支：if (!id) return，按判定结果选择执行路径
    if (!id) return
    // 处理tapId.current = id
    tapId.current = id
    // 处理moved.current = false
    moved.current = false
    // 处理opts.onNodePointerDown?.(id)
    opts.onNodePointerDown?.(id)
    // 条件分支：if (!enabled) return，按判定结果选择执行路径
    if (!enabled) return
    // 声明 p：保存当前计算或界面状态
    const p = toUser(e)
    // 声明 o：保存当前计算或界面状态
    const o = positions[id] || { x: viewBox.x + viewBox.w / 2, y: viewBox.y + viewBox.h / 2 }
    // 处理drag.current = { id, sx: p.x, sy: p.y, ox: o.x, oy: o.y }
    drag.current = { id, sx: p.x, sy: p.y, ox: o.x, oy: o.y }
    // 处理setDraggingId(id)
    setDraggingId(id)
    // 处理e.currentTarget.setPointerCapture(e.pointerId)
    e.currentTarget.setPointerCapture(e.pointerId)
    // 处理e.stopPropagation()
    e.stopPropagation()
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerMove(e: ReactPointerEvent<SVGSVGElement>) {
    // 声明 d：保存当前计算或界面状态
    const d = drag.current
    // 条件分支：if (!d) return，按判定结果选择执行路径
    if (!d) return
    // 声明 p：保存当前计算或界面状态
    const p = toUser(e)
    // 声明 dx：保存当前计算或界面状态
    const dx = p.x - d.sx, dy = p.y - d.sy
    // 条件分支：数学计算，按判定结果选择执行路径
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) moved.current = true
    // 声明 nx：保存当前计算或界面状态
    let nx = d.ox + dx, ny = d.oy + dy
    // 条件分支：if (bounds) {，按判定结果选择执行路径
    if (bounds) {
      // 声明 pad：保存当前计算或界面状态
      const pad = bounds.pad ?? 12
      // 处理数学计算
      nx = Math.max((bounds.x ?? 0) + pad, Math.min(bounds.w - pad, nx))
      // 处理数学计算
      ny = Math.max((bounds.y ?? 0) + pad, Math.min(bounds.h - pad, ny))
    }
    // 处理setPositions(prev => ({ ...prev, [d.id]: { x: nx, y: ny } }))
    setPositions(prev => ({ ...prev, [d.id]: { x: nx, y: ny } }))
    // 处理e.stopPropagation()
    e.stopPropagation()
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerUp(e: ReactPointerEvent<SVGSVGElement>) {
    // 声明 d：保存当前计算或界面状态
    const d = drag.current
    // 未拖动（含不可编辑模式）：视为点击节点
    if (!moved.current && tapId.current) opts.onNodeClick?.(tapId.current)
    // 条件分支：if (d && e.currentTarget.hasPointerCapture(e.pointerId)) {，按判定结果选择执行路径
    if (d && e.currentTarget.hasPointerCapture(e.pointerId)) {
      // 处理e.currentTarget.releasePointerCapture(e.pointerId)
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    // 处理drag.current = null
    drag.current = null
    // 处理tapId.current = null
    tapId.current = null
    // 处理setDraggingId(null)
    setDraggingId(null)
    // 条件分支：if (d) e.stopPropagation()，按判定结果选择执行路径
    if (d) e.stopPropagation()
  }

  // 返回return {，交付给调用方或渲染层
  return {
    // 处理draggingId,
    draggingId,
    // 处理isDragging: () => drag.current !== null,
    isDragging: () => drag.current !== null,
    // 处理hasTap: () => tapId.current !== null,
    hasTap: () => tapId.current !== null,
    // 处理nodeIdFrom,
    nodeIdFrom,
    // 处理wasDrag: () => moved.current,
    wasDrag: () => moved.current,
    // 处理handlers: { onPointerDown, onPointerMove, onPointerUp, onPointer
    handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel: onPointerUp },
  }
}
