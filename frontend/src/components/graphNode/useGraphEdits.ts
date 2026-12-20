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

  async function save() {
    setSaving(true)
    try {
      const allBase = [...baseNodes, ...extraNodes]
      const nodeEdits = allBase.map(n => ({
        nodeId: n.id, label: labels[n.id] ?? n.label,
        labelEn: labelEns[n.id], definition: definitions[n.id],
        kind: n.kind, group: n.group,
        x: Math.round(positions[n.id]?.x ?? n.x ?? 0),
        y: Math.round(positions[n.id]?.y ?? n.y ?? 0),
        size: sizes[n.id], color: colors[n.id],
        deleted: removed.includes(n.id),
      }))
      const edgeEdits = [
        ...baseEdges.map(e => ({ source: e.source, target: e.target, relation: e.relation,
          deleted: removedEdges.includes(edgeKey(e.source, e.target)) })),
        ...extraEdges.map(e => ({ source: e.source, target: e.target, relation: e.relation, deleted: false })),
      ]
      // 边的 type 仅用于运行时抽样，不持久化（重载后由 graph_data 恢复原始类型）
      const result = await persist.save({ nodes: nodeEdits as ViewEdits['nodes'], edges: edgeEdits })
      const report = (result as { validation?: { violations?: ApiViolation[] } } | null)?.validation
      emitViolations(report?.violations || [])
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
