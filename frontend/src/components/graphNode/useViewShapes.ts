/** 通用视图形状编辑层：让矩阵/序列/时序/状态机/ER 等静态视图的图形元素
 *  变成可拖动、可改名、可调色、可增删的灵活节点，持久化复用 view_edit。
 *  在 useGraphEdits 之上封装编辑模式、拖拽、保存/重置与工具条状态。 */
// 模块依赖：组件状态、记忆化计算、可变引用，供本文件使用
import { useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
// 模块依赖：消息提示，供本文件使用
import { useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { viewsApi } from '@/lib/api'
// 模块依赖：import { useNodeDrag, type XY } from './useNodeDrag'，供本文件使用
import { useNodeDrag, type XY } from './useNodeDrag'
// 模块依赖：import { useGraphEdits, type BaseNode, type BaseEdge } from ，供本文件使用
import { useGraphEdits, type BaseNode, type BaseEdge } from './useGraphEdits'

// 模块依赖：函数要素、导出，供本文件使用
export function useViewShapes(opts: {
  // 处理编码
  code: string
  // 处理enabled?: boolean
  enabled?: boolean
  // 处理reload?: () => void
  reload?: () => void
  // 处理elements: BaseNode[]
  elements: BaseNode[]
  // 处理relations?: BaseEdge[]
  relations?: BaseEdge[]
  // 处理W: number
  W: number
  // 处理H: number
  H: number
  // 处理标题
  title?: string
}) {
  // 处理标题、编码
  const { code, enabled = true, reload, elements, relations, W, H, title = '图形元素' } = opts
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 声明 svgRef：可变引用
  const svgRef = useRef<SVGSVGElement | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [editMode, setEditMode] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<string | null>(null)

  // 稳定化 relations 引用：调用方常传字面量 []， unstable 会让 useGraphEdits 的 effect 反复重置编辑
  const relKey = JSON.stringify(relations || [])
  // 声明 stableRelations：记忆化计算
  const stableRelations = useMemo<BaseEdge[]>(() => relations || [], [relKey])

  // 声明 layout：记忆化计算
  const layout = useMemo(() => {
    // 处理const m: Record<string, XY> = {}
    const m: Record<string, XY> = {}
    // 定义处理逻辑：elements.forEach(n => { if (n.x != null && n.y != null) m[n.，封装可复用行为
    elements.forEach(n => { if (n.x != null && n.y != null) m[n.id] = { x: n.x, y: n.y } })
    // 返回return m，交付给调用方或渲染层
    return m
  // 处理}, [elements])
  }, [elements])

  // 声明 persist：记忆化计算
  const persist = useMemo(() => ({
    // 处理编码
    load: () => viewsApi.edits(code),
    // 处理编码、请求体
    save: (body: Parameters<typeof viewsApi.saveEdits>[1]) => viewsApi.saveEdits(code, body),
    // 处理编码
    reset: () => viewsApi.resetEdits(code),
  // 处理编码
  }), [code])

  // 声明 g：保存当前计算或界面状态
  const g = useGraphEdits(elements, stableRelations, persist, layout)

  // 声明 nodeDrag：保存当前计算或界面状态
  const nodeDrag = useNodeDrag({
    // 处理svgRef, viewBox: { x: 0, y: 0, w: W, h: H },
    svgRef, viewBox: { x: 0, y: 0, w: W, h: H },
    // 处理positions: g.positions, setPositions: g.setPositions,
    positions: g.positions, setPositions: g.setPositions,
    // 处理enabled: editMode && enabled,
    enabled: editMode && enabled,
    // 处理bounds: { w: W, h: H, pad: 10 },
    bounds: { w: W, h: H, pad: 10 },
    // 处理onNodePointerDown: id => setSelected(id),
    onNodePointerDown: id => setSelected(id),
  })

  // 定义处理逻辑：函数要素，封装可复用行为
  function svgProps() {
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理ref: svgRef,
      ref: svgRef,
      // 处理onPointerDown: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag
      onPointerDown: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerDown(e),
      // 处理onPointerMove: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag
      onPointerMove: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerMove(e),
      // 处理onPointerUp: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.h
      onPointerUp: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerUp(e),
      // 处理onPointerCancel: (e: ReactPointerEvent<SVGSVGElement>) => nodeDr
      onPointerCancel: (e: ReactPointerEvent<SVGSVGElement>) => nodeDrag.handlers.onPointerUp(e),
      // 处理style: { touchAction: 'none' as const, cursor: editMode ? (nodeD
      style: { touchAction: 'none' as const, cursor: editMode ? (nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' },
    }
  }

  // 便捷取值：优先人工修订层
  const pos = (id: string, fallback: XY): XY => g.positions[id] || fallback
  // 声明 lab：兜底通道
  const lab = (id: string, fallback: string): string => g.labels[id] ?? fallback
  // 声明 col：兜底通道
  const col = (id: string, fallback: string): string => g.colors[id] || fallback
  // 声明 sz：兜底通道
  const sz = (id: string, fallback: number): number => g.sizes[id] ?? fallback
  // 声明 isEdited：保存当前计算或界面状态
  const isEdited = (id: string) => !!(g.labels[id] || g.colors[id] || g.sizes[id]
    // 处理|| (g.positions[id] && elements.some(n => n.id === id && (n.x !=
    || (g.positions[id] && elements.some(n => n.id === id && (n.x !== g.positions[id]?.x || n.y !== g.positions[id]?.y))))
  // 声明 nodeId：节点
  const nodeId = (id: string) => ({ 'data-node-id': id })

  // 定义处理逻辑：函数要素，封装可复用行为
  async function save() {
    // 异常保护：标题、轻提示，避免界面崩溃
    try { await g.save(); toast(`${title}修订已保存`, 'success'); reload?.() }
    // 异常保护：轻提示，避免界面崩溃
    catch (e) { toast((e as Error).message, 'error') }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function reset() {
    // 异常保护：轻提示，避免界面崩溃
    try { await g.reset(); toast('已恢复原始投影', 'success'); reload?.() }
    // 异常保护：轻提示，避免界面崩溃
    catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 visibleNodes：保存当前计算或界面状态
  const visibleNodes = g.nodes

  // 返回return {，交付给调用方或渲染层
  return {
    // 处理编码
    editMode, setEditMode, selected, setSelected, code,
    // 处理轻提示
    g, nodeDrag, svgProps, pos, lab, col, sz, isEdited, nodeId, save, reset, toast,
    // 处理canEdit: enabled,
    canEdit: enabled,
    // 处理visibleNodes,
    visibleNodes,
    // 新增/删除的元素（供渲染层画手工节点）
    extraNodes: visibleNodes.filter(n => (n as { manual?: boolean }).manual),
  }
}
