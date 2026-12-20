import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Network, Filter, Maximize2, RotateCcw, Pencil } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
import { documentsApi, graphApi } from '@/lib/api'
import { label } from '@/lib/labels'
import { layout, bubbleRadius, KIND_COLOR, KIND_LABEL, SKELETON_EDGES, TASK_EDGES,
  RELATION_OPTIONS, STYLE_OPTIONS, type GNode, type GEdge, type GraphData } from './graph/graphLayout'
import { useNodeDrag } from '@/components/graphNode/useNodeDrag'
import { useGraphEdits } from '@/components/graphNode/useGraphEdits'
import GraphNode from '@/components/graphNode/GraphNode'
import GraphFx from '@/components/graphNode/GraphFx'
import NodeEditPanel from '@/components/graphNode/NodeEditPanel'

export default function Graph({ embedded = false }: { embedded?: boolean }) {
  const toast = useToast()
  const [domain, setDomain] = useState('')
  const [layer, setLayer] = useState('')
  const [taskCode, setTaskCode] = useState('')
  const [keyword, setKeyword] = useState('')
  const [documentId, setDocumentId] = useState<number | ''>('')
  const [selected, setSelected] = useState<string | null>(null)
  const [style, setStyle] = useState('cluster')
  const [hops, setHops] = useState(2)
  const [relations, setRelations] = useState<string[]>([])
  const [subgraph, setSubgraph] = useState<GraphData | null>(null)
  const [subLoading, setSubLoading] = useState(false)
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  // 视图缩放/平移：viewBox = [x, y, w, h]
  const [view, setView] = useState({ x: 0, y: 0, w: 900, h: 620 })
  const svgRef = useRef<SVGSVGElement | null>(null)
  const viewRef = useRef(view)
  const zoomRef = useRef<(factor: number, cx?: number, cy?: number) => void>(() => {})
  const pan = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  const [panning, setPanning] = useState(false)
  const [applied, setApplied] = useState({ domain: '', layer: '', taskCode: '', keyword: '', documentId: '' as number | '' })
  const [showWeak, setShowWeak] = useState(false)
  const [editMode, setEditMode] = useState(false)
  // 大数据量降噪：节点类型开关 + 度数阈值（仅渲染层过滤，不改编辑数据/布局）
  const [visibleKinds, setVisibleKinds] = useState<Record<string, boolean>>({
    ontology: true, task: true, instance: true, term: true,
  })
  const [minDegree, setMinDegree] = useState(0)
  const [bundleMode, setBundleMode] = useState(true)
  const [expandedPairs, setExpandedPairs] = useState<Set<string>>(new Set())
  const [presentation, setPresentation] = useState(false)
  const [autoGuard, setAutoGuard] = useState(false)

  const docs = useAsync(() => documentsApi.list({ page: 1, limit: 100 }), [])
  const data = useAsync(
    () => graphApi.data({
      maxNodes: 400,
      showWeak,
      ...(applied.domain ? { domain: applied.domain } : {}),
      ...(applied.layer ? { layer: applied.layer } : {}),
      ...(applied.taskCode ? { taskCode: applied.taskCode } : {}),
      ...(applied.keyword ? { keyword: applied.keyword } : {}),
      ...(applied.documentId ? { documentId: applied.documentId } : {}),
    }) as Promise<GraphData>,
    [applied.domain, applied.layer, applied.taskCode, applied.keyword, applied.documentId, showWeak]
  )

  const W = 900, H = 620
  const active = subgraph || data.data
  const baseNodes = useMemo(() => (active?.nodes || []).map(n => ({
    id: n.id, label: n.label, kind: n.kind, layer: n.layer,
    dataGroup: n.dataGroup, domain: n.domain, refId: n.refId,
    lifecycleState: n.lifecycleState, classification: n.classification,
  })), [active])
  const baseEdges = useMemo<GEdge[]>(() => active?.edges || [], [active])
  // 布局只依赖样式/数据，不依赖 selected——避免选中节点时重算布局并清空人工编辑
  const layoutPositions = useMemo(
    () => layout(baseNodes as GNode[], baseEdges, W, H, style, subgraph?.root as string || undefined),
    [baseNodes, baseEdges, style, subgraph]
  )

  const edits = useGraphEdits(baseNodes, baseEdges, {
    load: () => graphApi.edits(),
    save: body => graphApi.saveEdits(body),
    reset: () => graphApi.resetEdits(),
  }, layoutPositions)

  const nodes = edits.nodes as GNode[]
  const edges = edits.edges
  const positions = edits.positions
  const nodeById = useMemo(() => {
    const m: Record<string, GNode> = {}
    nodes.forEach(n => (m[n.id] = n as GNode))
    return m
  }, [nodes])
  const selectedNode = selected ? nodeById[selected] : null

  useEffect(() => {
    const onLocate = (e: Event) => {
      const id = (e as CustomEvent<string>).detail
      if (id && nodeById[id]) setSelected(id)
    }
    window.addEventListener('dkg:validation-locate', onLocate)
    return () => window.removeEventListener('dkg:validation-locate', onLocate)
  }, [nodeById])

  // 降噪：按类型开关 + 度数阈值（编辑模式不过滤，保证可编辑全部节点）
  const degreeMap = useMemo(() => {
    const d: Record<string, number> = {}
    nodes.forEach(n => { d[n.id] = 0 })
    edges.forEach(e => {
      if (d[e.source] != null) d[e.source]++
      if (d[e.target] != null) d[e.target]++
    })
    return d
  }, [nodes, edges])
  const isVisible = (n: GNode) => {
    if (editMode) return true
    if (!visibleKinds[n.kind || '']) return false
    if (minDegree > 0 && (degreeMap[n.id] ?? 0) < minDegree) return false
    return true
  }
  const toggleKind = (k: string) => setVisibleKinds(prev => ({ ...prev, [k]: !prev[k] }))

  // 大数据量守卫：超过 600 节点自动开启度数过滤与关系束，避免主线程与视觉双重过载
  useEffect(() => {
    if (nodes.length > 600 && !autoGuard) {
      setAutoGuard(true); setBundleMode(true); setMinDegree(1)
    }
  }, [nodes.length, autoGuard])

  function togglePair(key: string) {
    setExpandedPairs(prev => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key); else next.add(key)
      return next
    })
  }

  // 拖动节点：编辑模式下启用；画布平移与节点拖动共存
  const nodeDrag = useNodeDrag({
    svgRef, viewBox: view, positions,
    setPositions: edits.setPositions,
    enabled: editMode,
    bounds: { w: W, h: H, pad: 14 },
    onNodePointerDown: id => { setSelected(id) },
    onNodeClick: id => { if (!editMode && nodeById[id]) void onPick(nodeById[id]) },
  })

  async function onPick(n: GNode) {
    setSelected(n.id); setDetail(null); setDetailLoading(true)
    try {
      const d = await graphApi.node(n.kind, n.refId) as Record<string, unknown>
      setDetail(d)
    } catch (e) {
      toast((e as Error).message || '节点详情加载失败', 'error')
    } finally {
      setDetailLoading(false)
    }
  }

  async function focusNode(id: string) {
    setSelected(id); setSubLoading(true)
    try {
      const res = await graphApi.subgraph(id, 1, relations) as GraphData
      setSubgraph(res); resetView()
      toast(`已聚焦 1 跳邻域：${res.nodes.length} 节点 / ${res.edges.length} 边`, 'success')
    } catch (e) { toast((e as Error).message || '邻域加载失败', 'error') }
    finally { setSubLoading(false) }
  }

  function apply() { setApplied({ domain, layer, taskCode, keyword, documentId }); setSubgraph(null); resetView() }
  function reset() {
    setDomain(''); setLayer(''); setTaskCode(''); setKeyword(''); setDocumentId('')
    setApplied({ domain: '', layer: '', taskCode: '', keyword: '', documentId: '' })
    setSelected(null); setDetail(null); setSubgraph(null); resetView()
  }
  async function applySubgraph() {
    if (!selectedNode) { toast('请先点击一个节点作为起点', 'error'); return }
    setSubLoading(true)
    try {
      const res = await graphApi.subgraph(selectedNode.id, hops, relations) as GraphData
      setSubgraph(res); resetView()
      toast(`已按 ${hops} 跳裁剪：${res.nodes.length} 节点 / ${res.edges.length} 边`, 'success')
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setSubLoading(false) }
  }
  function toggleRelation(r: string) {
    setRelations(prev => prev.includes(r) ? prev.filter(x => x !== r) : [...prev, r])
  }

  // ---- 缩放 / 平移 ----
  function resetView() { setView({ x: 0, y: 0, w: W, h: H }) }
  function zoom(factor: number, cx?: number, cy?: number) {
    setView(v => {
      const nw = Math.max(160, Math.min(W * 2.5, v.w * factor))
      const nh = nw * (H / W)
      const ax = cx ?? v.x + v.w / 2, ay = cy ?? v.y + v.h / 2
      return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y) * (nh / v.h), w: nw, h: nh }
    })
  }
  viewRef.current = view
  zoomRef.current = zoom
  useEffect(() => {
    const el = svgRef.current
    if (!el) return
    const handler = (e: WheelEvent) => {
      e.preventDefault()
      const rect = el.getBoundingClientRect()
      const v = viewRef.current
      const px = (e.clientX - rect.left) / rect.width * v.w + v.x
      const py = (e.clientY - rect.top) / rect.height * v.h + v.y
      zoomRef.current(e.deltaY > 0 ? 1.15 : 0.87, px, py)
    }
    el.addEventListener('wheel', handler, { passive: false })
    return () => el.removeEventListener('wheel', handler)
  }, [data.loading, nodes.length])

  // 节点拖动优先，否则画布平移
  function onPointerDown(e: PointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return
    const id = nodeDrag.nodeIdFrom(e)
    if (id) {
      nodeDrag.handlers.onPointerDown(e) // 记录 tap（编辑模式还会进入拖动）
      if (editMode) return
    }
    pan.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, vw: view.w, vh: view.h, moved: false }
  }
  function onPointerMove(e: PointerEvent<SVGSVGElement>) {
    if (nodeDrag.isDragging()) { nodeDrag.handlers.onPointerMove(e); return }
    const d = pan.current
    if (!d) return
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4) return
    if (!d.moved) { d.moved = true; setPanning(true); e.currentTarget.setPointerCapture(e.pointerId) }
    const rect = e.currentTarget.getBoundingClientRect()
    const dx = (e.clientX - d.x) / rect.width * d.vw
    const dy = (e.clientY - d.y) / rect.height * d.vh
    setView({ x: d.vx - dx, y: d.vy - dy, w: d.vw, h: d.vh })
  }
  function onPointerUp(e: PointerEvent<SVGSVGElement>) {
    if (nodeDrag.isDragging() || nodeDrag.hasTap()) {
      nodeDrag.handlers.onPointerUp(e) // 内部触发 onNodeClick（未拖动时）
    }
    const d = pan.current
    if (d?.moved && e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    pan.current = null
    setPanning(false)
  }

  // 任务边/实例边默认抽样，放大展开，选中时只看一跳
  const visibleEdgeIndexes = useMemo(() => {
    const ids = new Set<number>()
    const zoomed = view.w <= W * 0.55
    const taskBudget = zoomed ? 90 : 14
    const instBudget = zoomed ? 40 : 8
    let taskCount = 0, instCount = 0
    edges.forEach((e, i) => {
      if (SKELETON_EDGES.has(e.type || '')) return
      const touching = !!selected && (e.source === selected || e.target === selected)
      const isTask = TASK_EDGES.has(e.type || '')
      if (selected) {
        if (touching && (isTask || nodeById[e.source]?.kind === 'instance' || nodeById[e.source]?.kind === 'term' || nodeById[e.target]?.kind === 'instance') && ids.size < 16) ids.add(i)
        return
      }
      if (isTask) { if (taskCount < taskBudget) { ids.add(i); taskCount++ } }
      else if (instCount < instBudget) { ids.add(i); instCount++ }
    })
    return ids
  }, [edges, selected, view.w, W, nodeById])

  async function saveEdits() {
    try {
      await edits.save()
      toast('语义网修订已保存', 'success')
    } catch (e) { toast((e as Error).message, 'error') }
  }
  async function resetEdits() {
    try {
      await edits.reset()
      toast('已恢复默认布局与内容', 'success')
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const bubbleR = useMemo(
    () => style === 'bubble' ? bubbleRadius(baseNodes as GNode[], baseEdges, W, H) : {},
    [style, baseNodes, baseEdges]
  )
  const baseRadius = (n: GNode) => bubbleR[n.id] ?? (n.kind === 'ontology' ? 8 : n.kind === 'task' ? 6 : n.kind === 'term' ? 5 : 3)

  // 关系束：同一对节点的多条关系合并为一条可展开的束，显著降低大图边数
  type RenderEdge = {
    source: string; target: string; relation: string; type?: string; implStatus?: string;
    manual?: boolean; count: number; relations: string[]; bundleKey: string; index: number
  }
  const displayEdges: RenderEdge[] = (() => {
    const filtered = edges.map((e, index) => ({ ...e, index })).filter(e => {
      const s = positions[e.source], t = positions[e.target]
      if (!s || !t) return false
      if (!editMode && (!isVisible(nodeById[e.source]) || !isVisible(nodeById[e.target]))) return false
      const isSkeleton = SKELETON_EDGES.has(e.type || '')
      const isManual = !!e.manual
      if (!isSkeleton && !isManual && !visibleEdgeIndexes.has(e.index)) return false
      return true
    })
    if (!bundleMode) return filtered.map(e => ({ ...e, count: 1,
      relations: [e.relation], bundleKey: `${e.source}->${e.target}` }))
    const map = new Map<string, RenderEdge>()
    filtered.forEach(e => {
      const key = `${e.source}->${e.target}`
      if (expandedPairs.has(key)) {
        map.set(`${key}#${e.index}`, { ...e, count: 1, relations: [e.relation], bundleKey: key })
        return
      }
      const cur = map.get(key)
      if (cur) {
        cur.count++; cur.relations.push(e.relation)
        if (SKELETON_EDGES.has(e.type || '')) cur.type = 'ontology'
      } else {
        map.set(key, { ...e, count: 1, relations: [e.relation], bundleKey: key })
      }
    })
    return [...map.values()]
  })()

  return (
    <div className="stack">
      {!embedded && <PageHead
        title="全要素语义网"
        desc="本体节点 + 知识实例 + 术语构成一张语义网，按业务领域边界裁剪与浏览；可进入编辑模式拖动/改名/增删节点与关系"
        actions={
          <div className="row" style={{ gap: 8 }}>
            <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`}
              onClick={() => setEditMode(v => !v)}>
              <Pencil size={13} /> {editMode ? '退出编辑' : '编辑节点'}
            </button>
            <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 重置</button>
          </div>
        }
      />}
      {embedded && (
        <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
          <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`} onClick={() => setEditMode(v => !v)}>
            <Pencil size={13} /> {editMode ? '退出编辑' : '编辑节点'}
          </button>
          <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 重置</button>
        </div>
      )}

      <div className="card">
        <div className="card-title"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 业务领域边界裁剪</div>
        <div className="form-row">
          <div className="field" style={{ minWidth: 180, margin: 0 }}>
            <label className="field-label">文档范围</label>
            <select className="select" value={documentId} onChange={e => setDocumentId(e.target.value ? Number(e.target.value) : '')}>
              <option value="">全局（全部文档）</option>
              {(docs.data?.items || []).map((d: { id: number; title: string }) => (
                <option key={d.id} value={d.id}>{d.title}</option>
              ))}
            </select>
          </div>
          <div className="field" style={{ minWidth: 160, margin: 0 }}>
            <label className="field-label">领域</label>
            <select className="select" value={domain} onChange={e => setDomain(e.target.value)}>
              <option value="">全部领域</option>
              {(data.data?.domains || []).map(d => <option key={d} value={d}>{d}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            <label className="field-label">层级</label>
            <select className="select" value={layer} onChange={e => setLayer(e.target.value)}>
              <option value="">全部层级</option>
              {['L0', 'L1', 'L2', 'L3', 'L4', 'L5'].map(l => <option key={l} value={l}>{l} {l === 'L0' ? '基础本体' : '任务'}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 140, margin: 0 }}>
            <label className="field-label">任务码前缀</label>
            <input className="input" value={taskCode} onChange={e => setTaskCode(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && apply()} placeholder="如 1.1.1" />
          </div>
          <div className="field" style={{ minWidth: 160, flex: 1, margin: 0 }}>
            <label className="field-label">关键词</label>
            <input className="input" value={keyword} onChange={e => setKeyword(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && apply()} placeholder="按标签过滤实例" />
          </div>
          <button className="btn btn-primary" onClick={apply}><Maximize2 size={14} /> 应用裁剪</button>
        </div>
        {data.data?.stats && (
          <div className="row mt-4" style={{ gap: 20 }}>
            <span className="text-sm text-muted">基础本体 <b>{data.data.stats.ontologyNodes}</b></span>
            <span className="text-sm text-muted">领域任务 <b>{data.data.stats.domainTasks}</b></span>
            <span className="text-sm text-muted">实例 <b>{data.data.stats.instances}</b></span>
            <span className="text-sm text-muted">术语 <b>{data.data.stats.terms}</b></span>
            <span className="text-sm text-muted">关系边 <b>{data.data.stats.edges}</b></span>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 展示样式与链路裁剪</div>
        <div className="form-row">
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            <label className="field-label">展示样式</label>
            <select className="select" value={style} onChange={e => setStyle(e.target.value)}>
              {STYLE_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 110, margin: 0 }}>
            <label className="field-label">跳数</label>
            <select className="select" value={hops} onChange={e => setHops(Number(e.target.value))}>
              {[1, 2, 3, 4].map(n => <option key={n} value={n}>{n} 跳</option>)}
            </select>
          </div>
          <div className="field" style={{ flex: 1, margin: 0 }}>
            <label className="field-label">链路类型（不选=全部）</label>
            <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
              {RELATION_OPTIONS.map(([v, l]) => (
                <label key={v} className="text-sm" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  <input type="checkbox" checked={relations.includes(v)} onChange={() => toggleRelation(v)} />{l}
                </label>
              ))}
            </div>
          </div>
          <AsyncButton className="btn btn-primary" busyText="裁剪中…" onRun={applySubgraph}>按当前节点裁剪</AsyncButton>
          <button className="btn" onClick={() => { setSubgraph(null); setRelations([]); resetView() }}>恢复全图</button>
        </div>
        <p className="text-sm text-muted mt-4">
          先在图中点击一个节点作为起点，再选择展示样式、跳数和链路类型；当前起点：{selectedNode ? selectedNode.label : '未选择'}。
          {editMode && ' 编辑模式：拖动节点改位置，双击改名，右侧面板可增删节点与关系。'}
        </p>
      </div>

      <div className="grid" style={{ gridTemplateColumns: (selectedNode || editMode) ? '1.6fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title">
            <Network size={14} style={{ verticalAlign: 'middle' }} /> 语义网（{nodes.length} 节点 / {edges.length} 边）
            {nodes.length !== (baseNodes.length) && <span className="badge badge-warn" style={{ marginLeft: 8 }}>已人工修订</span>}
            {autoGuard && <span className="badge badge-warn" style={{ marginLeft: 8 }}>大数据量：已自动开启度数过滤与关系束</span>}
          </div>
          {data.loading || subLoading ? <Loading /> : data.error ? <ErrorBox message={data.error} onRetry={data.reload} /> :
            nodes.length === 0 ? <Empty text="当前裁剪条件下无节点" /> : (
              <div className={`graph-wrap ${presentation ? 'kg-present' : ''}`}>
                {presentation && <button className="btn btn-sm kg-present-exit" onClick={() => setPresentation(false)}>退出演示</button>}
                <div className="graph-toolbar">
                  <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
                  <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
                  <button className="btn btn-sm" onClick={resetView} title="重置视图">适应</button>
                  <button className={`btn btn-sm ${presentation ? 'btn-primary' : ''}`}
                    onClick={() => setPresentation(p => !p)} title="隐藏工具栏，专注演示">演示模式</button>
                  <label className="text-xs text-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                    <input type="checkbox" checked={bundleMode} onChange={e => setBundleMode(e.target.checked)} />
                    关系束
                  </label>
                  <label className="text-xs text-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                    <input type="checkbox" checked={showWeak} onChange={e => setShowWeak(e.target.checked)} />
                    弱关系（同本体族）
                  </label>
                  <span className="text-xs text-muted" title="隐藏度数低于阈值的孤立节点，让大图更清晰">
                    度数≥
                    <select className="select" style={{ width: 52, padding: '2px 4px', marginLeft: 4 }}
                      value={minDegree} onChange={e => setMinDegree(Number(e.target.value))}>
                      {[0, 1, 2, 3, 5].map(d => <option key={d} value={d}>{d}</option>)}
                    </select>
                  </span>
                  <span className="text-xs text-muted">滚轮缩放 · {editMode ? '拖动节点改位置 · 双击改名' : '拖拽平移 · 点击节点看详情'}</span>
                </div>
                <svg ref={svgRef} className="kg-canvas" viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
                  onPointerDown={onPointerDown} onPointerMove={onPointerMove}
                  onPointerUp={onPointerUp} onPointerCancel={onPointerUp}
                  style={{ width: '100%', height: 560, borderRadius: 'var(--radius-md)', touchAction: 'none',
                    cursor: editMode ? (nodeDrag.draggingId ? 'grabbing' : 'grab') : (panning ? 'grabbing' : 'grab') }}>
                  <GraphFx />
                  <defs>
                    {/* HUD 网格：细网格 + 粗网格双层 */}
                    <pattern id="kg-grid" width="40" height="40" patternUnits="userSpaceOnUse">
                      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--color-border)" strokeWidth="0.6" opacity="0.5" />
                    </pattern>
                    <pattern id="kg-grid-major" width="200" height="200" patternUnits="userSpaceOnUse">
                      <rect width="200" height="200" fill="url(#kg-grid)" />
                      <path d="M 200 0 L 0 0 0 200" fill="none" stroke="var(--color-border-strong)" strokeWidth="1" opacity="0.5" />
                    </pattern>
                    {/* 中心光晕 */}
                    <radialGradient id="kg-halo" cx="50%" cy="48%" r="62%">
                      <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.12" />
                      <stop offset="55%" stopColor="var(--color-accent)" stopOpacity="0.035" />
                      <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
                    </radialGradient>
                    {/* 雷达扫描带 */}
                    <linearGradient id="kg-scan" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0" />
                      <stop offset="70%" stopColor="var(--color-accent)" stopOpacity="0.05" />
                      <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0.22" />
                    </linearGradient>
                    {(Object.keys(KIND_COLOR)).map(k => (
                      <marker key={k} id={`arrow-${k}`} viewBox="0 0 10 10" refX="9" refY="5"
                        markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                        <path d="M 0 0 L 10 5 L 0 10 z" fill={KIND_COLOR[k]} opacity="0.65" />
                      </marker>
                    ))}
                  </defs>
                  {/* HUD 背景层：网格 + 中心光晕 + 扫描带（均为 rect/path，不产生 circle/line） */}
                  <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#kg-grid-major)" pointerEvents="none" />
                  <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#kg-halo)" pointerEvents="none" />
                  <rect className="kg-scanline" x={view.x} y={view.y} width={view.w} height={view.h * 0.16}
                    fill="url(#kg-scan)" pointerEvents="none"
                    style={{ ['--scan-dist' as string]: `${view.h}px` }} />
                  {displayEdges.map(e => {
                    const s = positions[e.source], t = positions[e.target]
                    if (!s || !t) return null
                    const touching = selected && (e.source === selected || e.target === selected)
                    const isSkeleton = SKELETON_EDGES.has(e.type || '')
                    const isManual = !!e.manual
                    const dim = selected && !touching
                    const instanceEdge = !isSkeleton && !isManual
                    const edgeColor = isManual ? 'var(--color-warn)'
                      : e.type === 'task_hierarchy' ? 'var(--color-signal)'
                      : KIND_COLOR[nodeById[e.source]?.kind || ''] || 'var(--color-border)'
                    // 仅选中边发光；骨架边密集，发光 filter 叠加会形成中心白斑，故只保留流光
                    const glow = !dim && touching && !instanceEdge
                    const bundle = e.count > 1
                    return (
                      <line key={`${e.bundleKey}-${e.index}`}
                        className={`${isSkeleton && !dim ? 'kg-edge-flow ' : ''}${glow ? 'kg-edge-glow' : ''}${touching && !dim ? ' kg-edge-focus' : ''}`}
                        x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                        pointerEvents={bundle ? 'stroke' : 'none'}
                        onClick={bundle ? () => togglePair(e.bundleKey) : undefined}
                        style={bundle ? { cursor: 'pointer' } : undefined}
                        stroke={edgeColor}
                        strokeWidth={(touching && !instanceEdge ? 2.2 : isManual ? 1.8 : e.type === 'ontology' ? 1.4 : 0.8)
                          + Math.min(1.2, (e.count - 1) * 0.25)}
                        opacity={dim ? 0.06 : touching && !instanceEdge ? 0.92 : instanceEdge ? 0.32 : e.type === 'ontology' ? 0.55 : 0.22}
                        strokeDasharray={isManual ? '5 3' : e.type === 'term_ontology' ? '3 3' : undefined}>
                        <title>{e.relations.slice(0, 8).join(' / ')}{bundle ? ` · 共 ${e.count} 条，点击展开` : ''}</title>
                      </line>
                    )
                  })}
                  {nodes.map(n => {
                    const p = positions[n.id]
                    if (!p || !isVisible(n as GNode)) return null
                    const r = edits.sizes[n.id] ?? baseRadius(n as GNode)
                    const showLabel = style === 'bubble' || style === 'org'
                      || (n as GNode).kind === 'ontology' || (n as GNode).kind === 'task'
                      || selected === n.id || view.w < W * 0.5
                    const svgColor = edits.colors[n.id]
                    // type=color 需转成具体色值；此处若保存的是 CSS 变量字符串直接用
                    const color = svgColor || KIND_COLOR[(n as GNode).kind || ''] || 'var(--color-data-primary)'
                    const lc = (n as GNode).lifecycleState
                    const status = lc === 'conflicted' ? 'conflicted'
                      : lc === 'approved' || lc === 'published' ? 'approved' : undefined
                    return (
                      <GraphNode key={n.id}
                        node={{
                          id: n.id, label: edits.labels[n.id] ?? n.label, x: p.x, y: p.y, r,
                          color, kind: (n as GNode).kind,
                          selected: selected === n.id,
                          dimmed: !!selected && selected !== n.id,
                          manual: !!(n as { manual?: boolean }).manual,
                          status,
                          showLabel,
                        }}
                        onDoubleClick={id => {
                          if (!editMode) { void focusNode(id); return }
                          setSelected(id)
                          const cur = edits.labels[id] ?? nodeById[id]?.label ?? ''
                          const next = window.prompt('重命名节点', cur)
                          if (next != null && next.trim()) edits.rename(id, next.trim())
                        }} />
                    )
                  })}
                </svg>
                <div className="kg-minimap" title="缩略图：外框为当前视口">
                  <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
                    <rect x={view.x} y={view.y} width={view.w} height={view.h} className="kg-minimap-view" />
                    {nodes.filter(n => isVisible(n as GNode)).map(n => {
                      const p = positions[n.id]
                      if (!p) return null
                      return <circle key={n.id} cx={p.x} cy={p.y}
                        r={(n as GNode).kind === 'ontology' ? 4 : 2}
                        fill={KIND_COLOR[(n as GNode).kind || ''] || 'var(--color-border)'} />
                    })}
                  </svg>
                </div>
                <div className="row mt-4" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  <span className="text-xs text-muted">点击图例筛选类型：</span>
                  {Object.keys(KIND_LABEL).map(k => (
                    <button key={k} className={`btn btn-sm kind-filter ${visibleKinds[k] ? '' : 'kind-filter-off'}`}
                      onClick={() => toggleKind(k)} title={`${visibleKinds[k] ? '隐藏' : '显示'}${KIND_LABEL[k]}`}>
                      <span style={{ width: 10, height: 10, borderRadius: '50%', background: KIND_COLOR[k], display: 'inline-block' }} />
                      <span className="text-sm">{KIND_LABEL[k]}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
        </div>

        {editMode ? (
          <NodeEditPanel
            nodes={nodes.map(n => ({ id: n.id, label: n.label, kind: (n as GNode).kind,
              manual: !!(n as { manual?: boolean }).manual }))}
            selected={selected}
            labels={edits.labels} sizes={edits.sizes} colors={edits.colors}
            viewCode="__semantic__" labelEns={edits.labelEns} definitions={edits.definitions}
            onSetLabelEn={edits.setLabelEn} onSetDefinition={edits.setDefinition}
            onRename={edits.rename} onResize={edits.resize} onRecolor={edits.recolor}
            onAddNode={label => { const id = edits.addNode(label); if (id) setSelected(id) }}
            onRemoveNode={id => { edits.removeNode(id); setSelected(null) }}
            onAddLink={(s, t) => {
              if (!edits.addEdge(s, t)) toast('关系已存在或端点无效', 'error')
            }}
            onRemoveLink={edits.removeEdge}
            links={edges}
            onSave={saveEdits} onReset={resetEdits} saving={edits.saving}
            title="语义网节点编辑"
          />
        ) : selectedNode ? (
          <div className="card">
            <div className="card-title">{KIND_LABEL[selectedNode.kind || ''] || '节点'} · {edits.labels[selectedNode.id] ?? selectedNode.label}</div>
            {detailLoading && <Loading text="加载节点详情…" />}
            <div className="stack text-sm">
              <div className="spread"><span className="text-muted">ID</span><span className="mono">{selectedNode.id}</span></div>
              {selectedNode.taskCode && <div className="spread"><span className="text-muted">任务码</span><span className="mono">ART {selectedNode.taskCode}</span></div>}
              {selectedNode.parentCode && <div className="spread"><span className="text-muted">上级任务</span><span className="mono">ART {selectedNode.parentCode}</span></div>}
              {selectedNode.semanticRoles && selectedNode.semanticRoles.length > 0 && (
                <div className="spread"><span className="text-muted">期望七要素</span>
                  <span>{selectedNode.semanticRoles.map(r => label('semanticRole', r)).join('、')}</span></div>
              )}
              {selectedNode.layer && <div className="spread"><span className="text-muted">层级</span><span>{label('layer', selectedNode.layer)}</span></div>}
              {selectedNode.dataGroup && <div className="spread"><span className="text-muted">数据组</span><span>{selectedNode.dataGroup}</span></div>}
              {selectedNode.domain && <div className="spread"><span className="text-muted">领域</span><span>{selectedNode.domain}</span></div>}
              {selectedNode.lifecycleState && <div className="spread"><span className="text-muted">生命周期</span><span className="badge">{label('lifecycleState', selectedNode.lifecycleState)}</span></div>}
              {detail && (detail.definition as string) && <div className="spread" style={{ display: 'block' }}>
                <div className="text-muted">定义</div><div style={{ marginTop: 4 }}>{detail.definition as string}</div>
              </div>}
              {detail && Array.isArray(detail.evidence) && (detail.evidence as unknown[]).length > 0 && (
                <>
                  <div className="card-title mt-4">证据链（{(detail.evidence as unknown[]).length}）</div>
                  {(detail.evidence as { quote?: string; page_no?: number }[]).slice(0, 8).map((e, i) => (
                    <div key={i} className="text-sm" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 6 }}>
                      <span className="code">P{e.page_no ?? '—'}</span> {e.quote?.slice(0, 90)}
                    </div>
                  ))}
                </>
              )}
              {(() => {
                const neighborCount = edges.filter(e => e.source === selectedNode!.id || e.target === selectedNode!.id).length
                const apiNeighbors = detail && Array.isArray(detail.neighborIds) ? (detail.neighborIds as unknown[]).length : 0
                return (
                  <div className="spread"><span className="text-muted">一跳邻居</span>
                    <span className="mono">{Math.max(neighborCount, apiNeighbors)}</span></div>
                )
              })()}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}
