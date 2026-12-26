/** 通用图编辑状态：把"布局/抽取的原始数据"与"人工修订层"合并，管理节点坐标、
 *  标签、大小、颜色、增删节点/关系，并提供保存/重置。视图与语义网共用。 */
// 模块依赖：副作用钩子、组件状态、记忆化计算、可变引用，供本文件使用
import { useEffect, useMemo, useRef, useState } from 'react'
// 模块依赖：后端接口客户端，供本文件使用
import type { ViewEdits } from '@/lib/api'
// 模块依赖：import { ApiError, type ApiViolation } from '@/lib/http'，供本文件使用
import { ApiError, type ApiViolation } from '@/lib/http'

// 模块依赖：导出，供本文件使用
export type BaseNode = {
  // 处理id: string
  id: string
  // 处理中文字段标签映射
  label: string
  // M43：中英双语展示字段
  displayLabel?: string; labelEn?: string; labelZh?: string; dataGroup?: string; dataGroupZh?: string
  // 处理kind?: string
  kind?: string
  // 处理group?: string
  group?: string
  // 处理x?: number
  x?: number
  // 处理y?: number
  y?: number
  // 处理manual?: boolean
  manual?: boolean
  // 知识库对象引用与来源（透传，不参与编辑 diff，用于节点画像来源面板）
  refId?: number
  // 处理文档标识
  documentId?: number | null
  // 处理documentTitle?: string
  documentTitle?: string
  // 处理versionNo?: number
  versionNo?: number
}
// 模块依赖：关系、导出，供本文件使用
export type BaseEdge = { source: string; target: string; relation: string; type?: string; manual?: boolean }

// 模块依赖：导出，供本文件使用
export type PersistApi = {
  // 处理异步承诺
  load: () => Promise<ViewEdits>
  // 处理异步承诺
  save: (edits: ViewEdits) => Promise<unknown>
  // 处理异步承诺
  reset: () => Promise<unknown>
}

// 模块依赖：函数要素、导出，供本文件使用
export function useGraphEdits(baseNodes: BaseNode[], baseEdges: BaseEdge[], persist: PersistApi,
  // 处理layoutPositions?: Record<string, { x: number; y: number }>) {
  layoutPositions?: Record<string, { x: number; y: number }>) {
  // 组件状态：状态变化触发界面重绘
  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>({})
  // 组件状态：状态变化触发界面重绘
  const [labels, setLabels] = useState<Record<string, string>>({})
  // 组件状态：状态变化触发界面重绘
  const [labelEns, setLabelEns] = useState<Record<string, string>>({})
  // 组件状态：状态变化触发界面重绘
  const [definitions, setDefinitions] = useState<Record<string, string>>({})
  // 组件状态：状态变化触发界面重绘
  const [sizes, setSizes] = useState<Record<string, number>>({})
  // 组件状态：状态变化触发界面重绘
  const [colors, setColors] = useState<Record<string, string>>({})
  // 组件状态：状态变化触发界面重绘
  const [extraNodes, setExtraNodes] = useState<BaseNode[]>([])
  // 组件状态：状态变化触发界面重绘
  const [extraEdges, setExtraEdges] = useState<BaseEdge[]>([])
  // 组件状态：状态变化触发界面重绘
  const [removed, setRemoved] = useState<string[]>([])
  // 组件状态：状态变化触发界面重绘
  const [removedEdges, setRemovedEdges] = useState<string[]>([])
  // 组件状态：状态变化触发界面重绘
  const [saving, setSaving] = useState(false)
  // 组件状态：校核违规项、组件状态，状态变化触发界面重绘
  const [violations, setViolations] = useState<ApiViolation[]>([])

  // 声明 edgeKey：保存当前计算或界面状态
  const edgeKey = (s: string, t: string) => `${s}::${t}`
  // 布局位置随样式切换变化；调用方保证不因选中节点而重算布局。
  // ref 保存最新布局，effect 依赖 layoutPositions 以响应样式切换。
  const layoutRef = useRef(layoutPositions)
  // 处理layoutRef.current = layoutPositions
  layoutRef.current = layoutPositions
  // 基线快照：persist.load 完成后的状态。save 时只提交与基线的差异（diff），
  // 避免把数百个未变更节点卷入校核——真实库存在大量同名实例，
  // 全量提交会触发 V9「同名不同实例」误判，阻断一切编辑（P0）。
  type Baseline = {
    // 处理positions: Record<string, { x: number; y: number }>
    positions: Record<string, { x: number; y: number }>
    // 处理labels: Record<string, string>; labelEns: Record<string, string>
    labels: Record<string, string>; labelEns: Record<string, string>
    // 处理definitions: Record<string, string>; sizes: Record<string, numbe
    definitions: Record<string, string>; sizes: Record<string, number>
    // 处理colors: Record<string, string>; removed: string[]; removedEdges:
    colors: Record<string, string>; removed: string[]; removedEdges: string[]
    // 处理extraIds: Set<string>; extraEdgeKeys: Set<string>
    extraIds: Set<string>; extraEdgeKeys: Set<string>
  }
  // 声明 baselineRef：可变引用
  const baselineRef = useRef<Baseline | null>(null)

  // 基础数据或布局变化时，重置为干净状态并叠加已保存修订
  useEffect(() => {
    // 声明 alive：保存当前计算或界面状态
    let alive = true
    // 处理const init: Record<string, { x: number; y: number }> = { ...(lay
    const init: Record<string, { x: number; y: number }> = { ...(layoutRef.current || {}) }
    // 定义处理逻辑：baseNodes.forEach(n => { if (n.x != null && n.y != null) ini，封装可复用行为
    baseNodes.forEach(n => { if (n.x != null && n.y != null) init[n.id] = { x: n.x, y: n.y } })
    // 处理setPositions(init)
    setPositions(init)
    // 处理setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({})
    setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({}); setColors({})
    // 处理setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemoved
    setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemovedEdges([])
    // 定义处理逻辑：persist.load().then(edits => {，封装可复用行为
    persist.load().then(edits => {
      // 条件分支：if (!alive) return，按判定结果选择执行路径
      if (!alive) return
      // 声明 pos：保存当前计算或界面状态
      const pos = { ...init }
      // 处理const lab: Record<string, string> = {}
      const lab: Record<string, string> = {}
      // 处理const labEn: Record<string, string> = {}
      const labEn: Record<string, string> = {}
      // 处理const defs: Record<string, string> = {}
      const defs: Record<string, string> = {}
      // 处理const sz: Record<string, number> = {}
      const sz: Record<string, number> = {}
      // 处理const co: Record<string, string> = {}
      const co: Record<string, string> = {}
      // 处理const rm: string[] = []
      const rm: string[] = []
      // 处理const rmEdge: string[] = []
      const rmEdge: string[] = []
      // 处理const extras: BaseNode[] = []
      const extras: BaseNode[] = []
      // 处理const extraEs: BaseEdge[] = []
      const extraEs: BaseEdge[] = []
      // 声明 baseIds：保存当前计算或界面状态
      const baseIds = new Set(baseNodes.map(n => n.id))
      // 遍历处理：for (const n of edits.nodes || []) {，逐项生成或校验结果
      for (const n of edits.nodes || []) {
        // 条件分支：if (n.deleted) { rm.push(n.nodeId); continue }，按判定结果选择执行路径
        if (n.deleted) { rm.push(n.nodeId); continue }
        // 条件分支：if (!baseIds.has(n.nodeId)) {，按判定结果选择执行路径
        if (!baseIds.has(n.nodeId)) {
          // 处理中文字段标签映射
          extras.push({ id: n.nodeId, label: n.label || n.nodeId, kind: n.kind || 'manual',
            // 处理x: n.x, y: n.y, manual: true })
            x: n.x, y: n.y, manual: true })
        }
        // 处理pos[n.nodeId] = { x: n.x, y: n.y }
        pos[n.nodeId] = { x: n.x, y: n.y }
        // 条件分支：中文字段标签映射，按判定结果选择执行路径
        if (n.label) lab[n.nodeId] = n.label
        // 条件分支：英文标签，按判定结果选择执行路径
        if (n.labelEn) labEn[n.nodeId] = n.labelEn
        // 条件分支：权威定义，按判定结果选择执行路径
        if (n.definition) defs[n.nodeId] = n.definition
        // 条件分支：if ((n as { size?: number }).size != null) sz[n.nodeId] = (n，按判定结果选择执行路径
        if ((n as { size?: number }).size != null) sz[n.nodeId] = (n as { size?: number }).size as number
        // 条件分支：if ((n as { color?: string }).color) co[n.nodeId] = (n as { ，按判定结果选择执行路径
        if ((n as { color?: string }).color) co[n.nodeId] = (n as { color?: string }).color as string
      }
      // 遍历处理：for (const e of edits.edges || []) {，逐项生成或校验结果
      for (const e of edits.edges || []) {
        // 条件分支：if (e.deleted) { rmEdge.push(edgeKey(e.source, e.target)); c，按判定结果选择执行路径
        if (e.deleted) { rmEdge.push(edgeKey(e.source, e.target)); continue }
        // 处理关系
        extraEs.push({ source: e.source, target: e.target, relation: e.relation || 'manual', type: 'manual', manual: true })
      }
      // 处理setPositions(pos); setLabels(lab); setLabelEns(labEn); setDefini
      setPositions(pos); setLabels(lab); setLabelEns(labEn); setDefinitions(defs); setSizes(sz); setColors(co)
      // 处理setRemoved(rm); setRemovedEdges(rmEdge); setExtraNodes(extras); 
      setRemoved(rm); setRemovedEdges(rmEdge); setExtraNodes(extras); setExtraEdges(extraEs)
      // 记录基线（深拷贝位置，避免后续 setPositions 的引用共享）
      baselineRef.current = {
        // 遍历处理：对象工具，逐项生成或校验结果
        positions: Object.fromEntries(Object.entries(pos).map(([k, v]) => [k, { ...v }])),
        // 处理labels: { ...lab }, labelEns: { ...labEn }, definitions: { ...de
        labels: { ...lab }, labelEns: { ...labEn }, definitions: { ...defs },
        // 处理sizes: { ...sz }, colors: { ...co }, removed: [...rm], removedEd
        sizes: { ...sz }, colors: { ...co }, removed: [...rm], removedEdges: [...rmEdge],
        // 遍历处理：extraIds: new Set(extras.map(n => n.id)),，逐项生成或校验结果
        extraIds: new Set(extras.map(n => n.id)),
        // 遍历处理：extraEdgeKeys: new Set(extraEs.map(e => edgeKey(e.source, e.，逐项生成或校验结果
        extraEdgeKeys: new Set(extraEs.map(e => edgeKey(e.source, e.target))),
      }
    // 定义处理逻辑：}).catch(() => {})，封装可复用行为
    }).catch(() => {})
    // 定义处理逻辑：return () => { alive = false }，封装可复用行为
    return () => { alive = false }
  // 处理}, [baseNodes, baseEdges, layoutPositions])
  }, [baseNodes, baseEdges, layoutPositions])

  // 声明 nodes：记忆化计算
  const nodes = useMemo(() => {
    // 声明 seen：保存当前计算或界面状态
    const seen = new Set<string>()
    // 定义处理逻辑：return [...baseNodes, ...extraNodes].filter(n => {，封装可复用行为
    return [...baseNodes, ...extraNodes].filter(n => {
      // 条件分支：if (removed.includes(n.id) || seen.has(n.id)) return false，按判定结果选择执行路径
      if (removed.includes(n.id) || seen.has(n.id)) return false
      // 处理seen.add(n.id)
      seen.add(n.id)
      // 返回return true，交付给调用方或渲染层
      return true
    })
  // 处理}, [baseNodes, extraNodes, removed])
  }, [baseNodes, extraNodes, removed])
  // 声明 edges：记忆化计算
  const edges = useMemo(() => {
    // 声明 seen：保存当前计算或界面状态
    const seen = new Set<string>()
    // 定义处理逻辑：return [...baseEdges, ...extraEdges].filter(e => {，封装可复用行为
    return [...baseEdges, ...extraEdges].filter(e => {
      // 声明 k：保存当前计算或界面状态
      const k = edgeKey(e.source, e.target)
      // 条件分支：if (seen.has(k) || removedEdges.includes(k)，按判定结果选择执行路径
      if (seen.has(k) || removedEdges.includes(k)
        // 处理|| removed.includes(e.source) || removed.includes(e.target)) ret
        || removed.includes(e.source) || removed.includes(e.target)) return false
      // 处理seen.add(k)
      seen.add(k)
      // 返回return true，交付给调用方或渲染层
      return true
    })
  // 处理}, [baseEdges, extraEdges, removedEdges, removed])
  }, [baseEdges, extraEdges, removedEdges, removed])

  // 定义处理逻辑：函数要素、中文字段标签映射，封装可复用行为
  function addNode(label: string, at?: { x: number; y: number }) {
    // 声明 名称：中文字段标签映射、名称
    const name = label.trim()
    // 条件分支：名称，按判定结果选择执行路径
    if (!name) return
    // 声明 id：日期时间
    const id = `manual:${Date.now().toString(36)}`
    // 声明 p：保存当前计算或界面状态
    const p = at || { x: 320, y: 210 }
    // 处理中文字段标签映射、名称
    setExtraNodes(prev => [...prev, { id, label: name, kind: 'manual', x: p.x, y: p.y, manual: true }])
    // 处理setPositions(prev => ({ ...prev, [id]: p }))
    setPositions(prev => ({ ...prev, [id]: p }))
    // 返回return id，交付给调用方或渲染层
    return id
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function removeNode(id: string) {
    // 处理setRemoved(prev => prev.includes(id) ? prev : [...prev, id])
    setRemoved(prev => prev.includes(id) ? prev : [...prev, id])
    // 联动删除关联关系：避免"已删除节点仍被关系引用"（校核 V4 会拦截悬空边）
    // 手工边直接移除，基础边标记为 deleted 一并持久化
    const linked = [...baseEdges, ...extraEdges].filter(e => e.source === id || e.target === id)
    // 遍历处理：for (const e of linked) {，逐项生成或校验结果
    for (const e of linked) {
      // 声明 k：保存当前计算或界面状态
      const k = edgeKey(e.source, e.target)
      // 条件分支：if (extraEdges.some(x => x.source === e.source && x.target =，按判定结果选择执行路径
      if (extraEdges.some(x => x.source === e.source && x.target === e.target)) {
        // 处理setExtraEdges(prev => prev.filter(x => !(x.source === e.source &
        setExtraEdges(prev => prev.filter(x => !(x.source === e.source && x.target === e.target)))
      // 处理} else {
      } else {
        // 处理setRemovedEdges(prev => prev.includes(k) ? prev : [...prev, k])
        setRemovedEdges(prev => prev.includes(k) ? prev : [...prev, k])
      }
    }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function addEdge(source: string, target: string) {
    // 条件分支：if (!source || !target || source === target) return false，按判定结果选择执行路径
    if (!source || !target || source === target) return false
    // 条件分支：if (edges.some(e => e.source === source && e.target === targ，按判定结果选择执行路径
    if (edges.some(e => e.source === source && e.target === target)) return false
    // 处理关系
    setExtraEdges(prev => [...prev, { source, target, relation: 'manual', type: 'manual', manual: true }])
    // 处理setRemovedEdges(prev => prev.filter(k => k !== edgeKey(source, t
    setRemovedEdges(prev => prev.filter(k => k !== edgeKey(source, target)))
    // 返回return true，交付给调用方或渲染层
    return true
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function removeEdge(source: string, target: string) {
    // 条件分支：if (!extraEdges.some(e => e.source === source && e.target ==，按判定结果选择执行路径
    if (!extraEdges.some(e => e.source === source && e.target === target)) {
      // 处理setRemovedEdges(prev => prev.includes(edgeKey(source, target)) ?
      setRemovedEdges(prev => prev.includes(edgeKey(source, target)) ? prev : [...prev, edgeKey(source, target)])
    // 处理} else {
    } else {
      // 处理setExtraEdges(prev => prev.filter(e => !(e.source === source && 
      setExtraEdges(prev => prev.filter(e => !(e.source === source && e.target === target)))
    }
  }
  // 定义处理逻辑：函数要素、中文字段标签映射，封装可复用行为
  function rename(id: string, label: string) { setLabels(prev => ({ ...prev, [id]: label })) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function setLabelEn(id: string, value: string) { setLabelEns(prev => ({ ...prev, [id]: value })) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function setDefinition(id: string, value: string) { setDefinitions(prev => ({ ...prev, [id]: value })) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function resize(id: string, size: number) { setSizes(prev => ({ ...prev, [id]: size })) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function recolor(id: string, color: string) { setColors(prev => ({ ...prev, [id]: color })) }

  // 定义处理逻辑：函数要素，封装可复用行为
  function emitViolations(list: ApiViolation[]) {
    // 处理setViolations(list)
    setViolations(list)
    // 处理校核验证、浏览器窗口对象
    window.dispatchEvent(new CustomEvent('dkg:validation-report', { detail: list }))
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function posEq(a?: { x: number; y: number }, b?: { x: number; y: number }): boolean {
    // 条件分支：if (!a || !b) return a === b，按判定结果选择执行路径
    if (!a || !b) return a === b
    // 返回数学计算，交付给调用方或渲染层
    return Math.round(a.x) === Math.round(b.x) && Math.round(a.y) === Math.round(b.y)
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function save() {
    // 处理setSaving(true)
    setSaving(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 base：保存当前计算或界面状态
      const base = baselineRef.current
      // 声明 allBase：保存当前计算或界面状态
      const allBase = [...baseNodes, ...extraNodes]
      // 处理const nodeEdits: Record<string, unknown>[] = []
      const nodeEdits: Record<string, unknown>[] = []
      // 遍历处理：for (const n of allBase) {，逐项生成或校验结果
      for (const n of allBase) {
        // 声明 id：保存当前计算或界面状态
        const id = n.id
        // 声明 isNew：保存当前计算或界面状态
        const isNew = base ? !base.extraIds.has(id) && extraNodes.some(x => x.id === id) : extraNodes.some(x => x.id === id)
        // 声明 nowDel：保存当前计算或界面状态
        const nowDel = removed.includes(id)
        // 声明 wasDel：保存当前计算或界面状态
        const wasDel = base ? base.removed.includes(id) : false
        // 声明 中文字段标签映射：中文字段标签映射
        const label = labels[id] ?? n.label
        // 声明 baseLabel：中文字段标签映射
        const baseLabel = base ? (base.labels[id] ?? (baseNodes.find(x => x.id === id)?.label)) : n.label
        // 声明 英文标签：英文标签
        const labelEn = labelEns[id]
        // 声明 baseLabelEn：保存当前计算或界面状态
        const baseLabelEn = base ? base.labelEns[id] : undefined
        // 声明 def：保存当前计算或界面状态
        const def = definitions[id]
        // 声明 baseDef：保存当前计算或界面状态
        const baseDef = base ? base.definitions[id] : undefined
        // 声明 size：保存当前计算或界面状态
        const size = sizes[id]
        // 声明 baseSize：保存当前计算或界面状态
        const baseSize = base ? base.sizes[id] : undefined
        // 声明 color：保存当前计算或界面状态
        const color = colors[id]
        // 声明 baseColor：保存当前计算或界面状态
        const baseColor = base ? base.colors[id] : undefined
        // 声明 changed：保存当前计算或界面状态
        const changed = isNew || nowDel !== wasDel
          // 处理英文标签、中文字段标签映射
          || label !== baseLabel || (labelEn || '') !== (baseLabelEn || '')
          // 处理|| (def || '') !== (baseDef || '')
          || (def || '') !== (baseDef || '')
          // 处理|| size !== baseSize || color !== baseColor
          || size !== baseSize || color !== baseColor
          // 处理|| !posEq(positions[id], base?.positions[id])
          || !posEq(positions[id], base?.positions[id])
        // 条件分支：if (!changed) continue，按判定结果选择执行路径
        if (!changed) continue
        // 处理nodeEdits.push({
        nodeEdits.push({
          // 处理权威定义、英文标签、中文字段标签映射
          nodeId: id, label, labelEn, definition: def,
          // 处理kind: n.kind, group: n.group,
          kind: n.kind, group: n.group,
          // 处理数学计算
          x: Math.round(positions[id]?.x ?? n.x ?? 0),
          // 处理数学计算
          y: Math.round(positions[id]?.y ?? n.y ?? 0),
          // 处理size, color, deleted: nowDel,
          size, color, deleted: nowDel,
        })
      }
      // 边：新增边 + 本轮删除的边（只提交变更，避免无关边进入校核）
      const edgeEdits: NonNullable<ViewEdits['edges']> = []
      // 遍历处理：for (const e of baseEdges) {，逐项生成或校验结果
      for (const e of baseEdges) {
        // 声明 k：保存当前计算或界面状态
        const k = edgeKey(e.source, e.target)
        // 声明 nowDel：保存当前计算或界面状态
        const nowDel = removedEdges.includes(k)
        // 声明 wasDel：保存当前计算或界面状态
        const wasDel = base ? base.removedEdges.includes(k) : false
        // 条件分支：if (nowDel !== wasDel) {，按判定结果选择执行路径
        if (nowDel !== wasDel) {
          // 处理关系
          edgeEdits.push({ source: e.source, target: e.target, relation: e.relation, deleted: nowDel })
        }
      }
      // 遍历处理：for (const e of extraEdges) {，逐项生成或校验结果
      for (const e of extraEdges) {
        // 处理关系
        edgeEdits.push({ source: e.source, target: e.target, relation: e.relation, deleted: false })
      }
      // 无任何变更：直接返回，避免空提交触发校核
      if (nodeEdits.length === 0 && edgeEdits.length === 0) {
        // 处理emitViolations([])
        emitViolations([])
        // 返回return { saved: 0 }，交付给调用方或渲染层
        return { saved: 0 }
      }
      // 提交后更新基线为当前状态
      const result = await persist.save({ nodes: nodeEdits as ViewEdits['nodes'], edges: edgeEdits })
      // 声明 report：校核验证、校核违规项、结果
      const report = (result as { validation?: { violations?: ApiViolation[] } } | null)?.validation
      // 处理校核违规项
      emitViolations(report?.violations || [])
      // 保存成功：把当前状态设为新基线（节点/边 diff 已落库）
      if (base) {
        // 遍历处理：对象工具，逐项生成或校验结果
        base.positions = Object.fromEntries(Object.entries(positions).map(([k, v]) => [k, { ...v }]))
        // 处理base.labels = { ...labels }; base.labelEns = { ...labelEns }; ba
        base.labels = { ...labels }; base.labelEns = { ...labelEns }; base.definitions = { ...definitions }
        // 处理base.sizes = { ...sizes }; base.colors = { ...colors }
        base.sizes = { ...sizes }; base.colors = { ...colors }
        // 处理base.removed = [...removed]; base.removedEdges = [...removedEdge
        base.removed = [...removed]; base.removedEdges = [...removedEdges]
        // 遍历处理：base.extraIds = new Set(extraNodes.map(n => n.id))，逐项生成或校验结果
        base.extraIds = new Set(extraNodes.map(n => n.id))
        // 遍历处理：base.extraEdgeKeys = new Set(extraEdges.map(e => edgeKey(e.s，逐项生成或校验结果
        base.extraEdgeKeys = new Set(extraEdges.map(e => edgeKey(e.source, e.target)))
      }
      // 返回结果，交付给调用方或渲染层
      return result
    // 处理} catch (e) {
    } catch (e) {
      // 条件分支：校核违规项，按判定结果选择执行路径
      if (e instanceof ApiError && e.violations.length) emitViolations(e.violations)
      // 抛出异常：throw e，明确告知失败原因
      throw e
    // 处理} finally { setSaving(false) }
    } finally { setSaving(false) }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function reset() {
    // 调用后端接口：await persist.reset()，获取或写入真实数据
    await persist.reset()
    // 处理setPositions({ ...(layoutPositions || {}) })
    setPositions({ ...(layoutPositions || {}) })
    // 处理setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({})
    setLabels({}); setLabelEns({}); setDefinitions({}); setSizes({}); setColors({})
    // 处理setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemoved
    setExtraNodes([]); setExtraEdges([]); setRemoved([]); setRemovedEdges([])
  }

  // 返回return {，交付给调用方或渲染层
  return {
    // 处理positions, setPositions, labels, labelEns, definitions, sizes, c
    positions, setPositions, labels, labelEns, definitions, sizes, colors,
    // 处理校核违规项
    nodes, edges, saving, violations,
    // 遍历处理：记忆化计算、对象工具，逐项生成或校验结果
    nodeMap: useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes]),
    // 处理addNode, removeNode, addEdge, removeEdge, rename, setLabelEn, se
    addNode, removeNode, addEdge, removeEdge, rename, setLabelEn, setDefinition,
    // 处理resize, recolor, save, reset,
    resize, recolor, save, reset,
  }
}
