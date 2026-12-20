/** 通用视图形状编辑层：让矩阵/序列/时序/状态机/ER 等静态视图的图形元素
 *  变成可拖动、可改名、可调色、可增删的灵活节点，持久化复用 view_edit。
 *  在 useGraphEdits 之上封装编辑模式、拖拽、保存/重置与工具条状态。 */
import { useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import { useToast } from '@/components/ui'
import { viewsApi } from '@/lib/api'
import { useNodeDrag, type XY } from './useNodeDrag'
import { useGraphEdits, type BaseNode, type BaseEdge } from './useGraphEdits'

export function useViewShapes(opts: {
  code: string
  enabled?: boolean
  reload?: () => void
  elements: BaseNode[]
  relations?: BaseEdge[]
  W: number
  H: number
  title?: string
}) {
  const { code, enabled = true, reload, elements, relations, W, H, title = '图形元素' } = opts
  const toast = useToast()
  const svgRef = useRef<SVGSVGElement | null>(null)
  const [editMode, setEditMode] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)

  // 稳定化 relations 引用：调用方常传字面量 []， unstable 会让 useGraphEdits 的 effect 反复重置编辑
  const relKey = JSON.stringify(relations || [])
  const stableRelations = useMemo<BaseEdge[]>(() => relations || [], [relKey])

  const layout = useMemo(() => {
    const m: Record<string, XY> = {}
    elements.forEach(n => { if (n.x != null && n.y != null) m[n.id] = { x: n.x, y: n.y } })
    return m
  }, [elements])

  const persist = useMemo(() => ({
    load: () => viewsApi.edits(code),
    save: (body: Parameters<typeof viewsApi.saveEdits>[1]) => viewsApi.saveEdits(code, body),
    reset: () => viewsApi.resetEdits(code),
  }), [code])

  const g = useGraphEdits(elements, stableRelations, persist, layout)

  const nodeDrag = useNodeDrag({
    svgRef, viewBox: { x: 0, y: 0, w: W, h: H },
    positions: g.positions, setPositions: g.setPositions,
    enabled: editMode && enabled,
    bounds: { w: W, h: H, pad: 10 },
    onNodePointerDown: id => setSelected(id),
  })

  function svgProps() {
    return {
      ref: svgRef,
      onPointerDown: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerDown(e),
      onPointerMove: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerMove(e),
      onPointerUp: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerUp(e),
      onPointerCancel: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerUp(e),
      style: { touchAction: 'none' as const, cursor: editMode ? (nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' },
    }
  }

  // 便捷取值：优先人工修订层
  const pos = (id: string, fallback: XY): XY => g.positions[id] || fallback
  const lab = (id: string, fallback: string): string => g.labels[id] ?? fallback
  const col = (id: string, fallback: string): string => g.colors[id] || fallback
  const sz = (id: string, fallback: number): number => g.sizes[id] ?? fallback
  const isEdited = (id: string) => !!(g.labels[id] || g.colors[id] || g.sizes[id]
    || (g.positions[id] && elements.some(n => n.id === id && (n.x !== g.positions[id]?.x || n.y !== g.positions[id]?.y))))
  const nodeId = (id: string) => ({ 'data-node-id': id })

  async function save() {
    try { await g.save(); toast(`${title}修订已保存`, 'success'); reload?.() }
    catch (e) { toast((e as Error).message, 'error') }
  }
  async function reset() {
    try { await g.reset(); toast('已恢复原始投影', 'success'); reload?.() }
    catch (e) { toast((e as Error).message, 'error') }
  }

  const visibleNodes = g.nodes

  return {
    editMode, setEditMode, selected, setSelected, code,
    g, nodeDrag, svgProps, pos, lab, col, sz, isEdited, nodeId, save, reset, toast,
    canEdit: enabled,
    visibleNodes,
    // 新增/删除的元素（供渲染层画手工节点）
    extraNodes: visibleNodes.filter(n => (n as { manual?: boolean }).manual),
  }
}
