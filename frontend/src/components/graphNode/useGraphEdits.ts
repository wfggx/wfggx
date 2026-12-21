/** 通用图编辑状态：把"布局/抽取的原始数据"与"人工修订层"合并，管理节点坐标、
 *  标签、大小、颜色、增删节点/关系，并提供保存/重置。视图与语义网共用。 */
import { useEffect, useMemo, useRef, useState } from 'react'
import type { ViewEdits } from '@/lib/api'
import { ApiError, type ApiViolation } from '@/lib/http'

export type BaseNode = {
  id: string
  label: string
  kind?: string
  group?: string
  x?: number
  y?: number
  manual?: boolean
  // 知识库对象引用与来源（透传，不参与编辑 diff，用于节点画像来源面板）
  refId?: number
  documentId?: number | null
  documentTitle?: string
  versionNo?: number
}
export type BaseEdge = { source: string; target: string; relation: string; type?: string; manual?: boolean }

export type PersistApi = {
  load: () => Promise<ViewEdits>
  save: (edits: ViewEdits) => Promise<unknown>
  reset: () => Promise<unknown>
}

export function useGraphEdits(baseNodes: BaseNode[], baseEdges: BaseEdge[], persist: PersistApi,
  layoutPositions?: Record<string, { x: number; y: number }>) {
  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>({})
  const [labels, setLabels] = useState<Record<string, string>>({})
  const [labelEns, setLabelEns] = useState<Record<string, string>>({})
  const [definitions, setDefinitions] = useState<Record<string, string>>({})
  const [sizes, setSizes] = useState<Record<string, number>>({})
  const [colors, setColors] = useState<Record<string, string>>({})
  const [extraNodes, setExtraNodes] = useState<BaseNode[]>([])
  const [extraEdges, setExtraEdges] = useState<BaseEdge[]>([])
  const [removed, setRemoved] = useState<string[]>([])
  const [removedEdges, setRemovedEdges] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [violations, setViolations] = useState<ApiViolation[]>([])

  const edgeKey = (s: string, t: string) => `${s}::${t}`
  // 布局位置随样式切换变化；调用方保证不因选中节点而重算布局。
  // ref 保存最新布局，effect 依赖 layoutPositions 以响应样式切换。
  const layoutRef = useRef(layoutPositions)
  layoutRef.current = layoutPositions
  // 基线快照：persist.load 完成后的状态。save 时只提交与基线的差异（diff），
  // 避免把数百个未变更节点卷入校核——真实库存在大量同名实例，
  // 全量提交会触发 V9「同名不同实例」误判，阻断一切编辑（P0）。
  type Baseline = {
    positions: Record<string, { x: number; y: number }>
    labels: Record<string, string>; labelEns: Record<string, string>
    definitions: Record<string, string>; sizes: Record<string, number>
    colors: Record<string, string>; removed: string[]; removedEdges: string[]
    extraIds: Set<string>; extraEdgeKeys: Set<string>
  }
  const baselineRef = useRef<Baseline | null>(null)

  // 基础数据或布局变化时，重置为干净状态并叠加已保存修订
  useEffect(() => {
    let alive = true
    const init: Record<string, { x: number; y: number }> = { ...(layoutRef.current || {}) }
    baseNodes.forEach(n => { if (n.x != null && n.y != null) init[n.id] = { x: n.x, y: n.y } })
    setPositions(init)
    setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({}); setColors({})
    setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemovedEdges([])
    persist.load().then(edits => {
      if (!alive) return
      const pos = { ...init }
      const lab: Record<string, string> = {}
      const labEn: Record<string, string> = {}
      const defs: Record<string, string> = {}
      const sz: Record<string, number> = {}
      const co: Record<string, string> = {}
      const rm: string[] = []
      const rmEdge: string[] = []
      const extras: BaseNode[] = []
      const extraEs: BaseEdge[] = []
      const baseIds = new Set(baseNodes.map(n => n.id))
      for (const n of edits.nodes || []) {
        if (n.deleted) { rm.push(n.nodeId); continue }
        if (!baseIds.has(n.nodeId)) {
          extras.push({ id: n.nodeId, label: n.label || n.nodeId, kind: n.kind || 'manual',
            x: n.x, y: n.y, manual: true })
        }
        pos[n.nodeId] = { x: n.x, y: n.y }
        if (n.label) lab[n.nodeId] = n.label
        if (n.labelEn) labEn[n.nodeId] = n.labelEn
        if (n.definition) defs[n.nodeId] = n.definition
        if ((n as { size?: number }).size != null) sz[n.nodeId] = (n as { size?: number }).size as number
        if ((n as { color?: string }).color) co[n.nodeId] = (n as { color?: string }).color as string
      }
      for (const e of edits.edges || []) {
        if (e.deleted) { rmEdge.push(edgeKey(e.source, e.target)); continue }
        extraEs.push({ source: e.source, target: e.target, relation: e.relation || 'manual', type: 'manual', manual: true })
      }
      setPositions(pos); setLabels(lab); setLabelEns(labEn); setDefinitions(defs); setSizes(sz); setColors(co)
      setRemoved(rm); setRemovedEdges(rmEdge); setExtraNodes(extras); setExtraEdges(extraEs)
      // 记录基线（深拷贝位置，避免后续 setPositions 的引用共享）
      baselineRef.current = {
        positions: Object.fromEntries(Object.entries(pos).map(([k, v]) => [k, { ...v }])),
        labels: { ...lab }, labelEns: { ...labEn }, definitions: { ...defs },
        sizes: { ...sz }, colors: { ...co }, removed: [...rm], removedEdges: [...rmEdge],
        extraIds: new Set(extras.map(n => n.id)),
        extraEdgeKeys: new Set(extraEs.map(e => edgeKey(e.source, e.target))),
      }
    }).catch(() => {})
    return () => { alive = false }
  }, [baseNodes, baseEdges, layoutPositions])

  const nodes = useMemo(() => {
    const seen = new Set<string>()
    return [...baseNodes, ...extraNodes].filter(n => {
      if (removed.includes(n.id) || seen.has(n.id)) return false
      seen.add(n.id)
      return true
    })
  }, [baseNodes, extraNodes, removed])
  const edges = useMemo(() => {
    const seen = new Set<string>()
    return [...baseEdges, ...extraEdges].filter(e => {
      const k = edgeKey(e.source, e.target)
      if (seen.has(k) || removedEdges.includes(k)
        || removed.includes(e.source) || removed.includes(e.target)) return false
      seen.add(k)
      return true
    })
  }, [baseEdges, extraEdges, removedEdges, removed])

  function addNode(label: string, at?: { x: number; y: number }) {
    const name = label.trim()
    if (!name) return
    const id = `manual:${Date.now().toString(36)}`
    const p = at || { x: 320, y: 210 }
    setExtraNodes(prev => [...prev, { id, label: name, kind: 'manual', x: p.x, y: p.y, manual: true }])
    setPositions(prev => ({ ...prev, [id]: p }))
    return id
  }
  function removeNode(id: string) {
    setRemoved(prev => prev.includes(id) ? prev : [...prev, id])
    // 联动删除关联关系：避免"已删除节点仍被关系引用"（校核 V4 会拦截悬空边）
    // 手工边直接移除，基础边标记为 deleted 一并持久化
    const linked = [...baseEdges, ...extraEdges].filter(e => e.source === id || e.target === id)
    for (const e of linked) {
      const k = edgeKey(e.source, e.target)
      if (extraEdges.some(x => x.source === e.source && x.target === e.target)) {
        setExtraEdges(prev => prev.filter(x => !(x.source === e.source && x.target === e.target)))
      } else {
        setRemovedEdges(prev => prev.includes(k) ? prev : [...prev, k])
      }
    }
  }
  function addEdge(source: string, target: string) {
    if (!source || !target || source === target) return false
    if (edges.some(e => e.source === source && e.target === target)) return false
    setExtraEdges(prev => [...prev, { source, target, relation: 'manual', type: 'manual', manual: true }])
    setRemovedEdges(prev => prev.filter(k => k !== edgeKey(source, target)))
    return true
  }
  function removeEdge(source: string, target: string) {
    if (!extraEdges.some(e => e.source === source && e.target === target)) {
      setRemovedEdges(prev => prev.includes(edgeKey(source, target)) ? prev : [...prev, edgeKey(source, target)])
    } else {
      setExtraEdges(prev => prev.filter(e => !(e.source === source && e.target === target)))
    }
  }
  function rename(id: string, label: string) { setLabels(prev => ({ ...prev, [id]: label })) }
  function setLabelEn(id: string, value: string) { setLabelEns(prev => ({ ...prev, [id]: value })) }
  function setDefinition(id: string, value: string) { setDefinitions(prev => ({ ...prev, [id]: value })) }
  function resize(id: string, size: number) { setSizes(prev => ({ ...prev, [id]: size })) }
  function recolor(id: string, color: string) { setColors(prev => ({ ...prev, [id]: color })) }

  function emitViolations(list: ApiViolation[]) {
    setViolations(list)
    window.dispatchEvent(new CustomEvent('dkg:validation-report', { detail: list }))
  }

  function posEq(a?: { x: number; y: number }, b?: { x: number; y: number }): boolean {
    if (!a || !b) return a === b
    return Math.round(a.x) === Math.round(b.x) && Math.round(a.y) === Math.round(b.y)
  }
  async function save() {
    setSaving(true)
    try {
      const base = baselineRef.current
      const allBase = [...baseNodes, ...extraNodes]
      const nodeEdits: Record<string, unknown>[] = []
      for (const n of allBase) {
        const id = n.id
        const isNew = base ? !base.extraIds.has(id) && extraNodes.some(x => x.id === id) : extraNodes.some(x => x.id === id)
        const nowDel = removed.includes(id)
        const wasDel = base ? base.removed.includes(id) : false
        const label = labels[id] ?? n.label
        const baseLabel = base ? (base.labels[id] ?? (baseNodes.find(x => x.id === id)?.label)) : n.label
        const labelEn = labelEns[id]
        const baseLabelEn = base ? base.labelEns[id] : undefined
        const def = definitions[id]
        const baseDef = base ? base.definitions[id] : undefined
        const size = sizes[id]
        const baseSize = base ? base.sizes[id] : undefined
        const color = colors[id]
        const baseColor = base ? base.colors[id] : undefined
        const changed = isNew || nowDel !== wasDel
          || label !== baseLabel || (labelEn || '') !== (baseLabelEn || '')
          || (def || '') !== (baseDef || '')
          || size !== baseSize || color !== baseColor
          || !posEq(positions[id], base?.positions[id])
        if (!changed) continue
        nodeEdits.push({
          nodeId: id, label, labelEn, definition: def,
          kind: n.kind, group: n.group,
          x: Math.round(positions[id]?.x ?? n.x ?? 0),
          y: Math.round(positions[id]?.y ?? n.y ?? 0),
          size, color, deleted: nowDel,
        })
      }
      // 边：新增边 + 本轮删除的边（只提交变更，避免无关边进入校核）
      const edgeEdits: NonNullable<ViewEdits['edges']> = []
      for (const e of baseEdges) {
        const k = edgeKey(e.source, e.target)
        const nowDel = removedEdges.includes(k)
        const wasDel = base ? base.removedEdges.includes(k) : false
        if (nowDel !== wasDel) {
          edgeEdits.push({ source: e.source, target: e.target, relation: e.relation, deleted: nowDel })
        }
      }
      for (const e of extraEdges) {
        edgeEdits.push({ source: e.source, target: e.target, relation: e.relation, deleted: false })
      }
      // 无任何变更：直接返回，避免空提交触发校核
      if (nodeEdits.length === 0 && edgeEdits.length === 0) {
        emitViolations([])
        return { saved: 0 }
      }
      // 提交后更新基线为当前状态
      const result = await persist.save({ nodes: nodeEdits as ViewEdits['nodes'], edges: edgeEdits })
      const report = (result as { validation?: { violations?: ApiViolation[] } } | null)?.validation
      emitViolations(report?.violations || [])
      // 保存成功：把当前状态设为新基线（节点/边 diff 已落库）
      if (base) {
        base.positions = Object.fromEntries(Object.entries(positions).map(([k, v]) => [k, { ...v }]))
        base.labels = { ...labels }; base.labelEns = { ...labelEns }; base.definitions = { ...definitions }
        base.sizes = { ...sizes }; base.colors = { ...colors }
        base.removed = [...removed]; base.removedEdges = [...removedEdges]
        base.extraIds = new Set(extraNodes.map(n => n.id))
        base.extraEdgeKeys = new Set(extraEdges.map(e => edgeKey(e.source, e.target)))
      }
      return result
    } catch (e) {
      if (e instanceof ApiError && e.violations.length) emitViolations(e.violations)
      throw e
    } finally { setSaving(false) }
  }
  async function reset() {
    await persist.reset()
    setPositions({ ...(layoutPositions || {}) })
    setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({}); setColors({})
    setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemovedEdges([])
  }

  return {
    positions, setPositions, labels, labelEns, definitions, sizes, colors,
    nodes, edges, saving, violations,
    nodeMap: useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes]),
    addNode, removeNode, addEdge, removeEdge, rename, setLabelEn, setDefinition,
    resize, recolor, save, reset,
  }
}
