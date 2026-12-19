import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Network, Filter, Maximize2, RotateCcw } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
import { graphApi } from '@/lib/api'
import { label } from '@/lib/labels'
import { layout, KIND_COLOR, KIND_LABEL, SKELETON_EDGES, TASK_EDGES,
  RELATION_OPTIONS, STYLE_OPTIONS, type GNode, type GraphData } from './graph/graphLayout'

export default function Graph() {
  const toast = useToast()
  const [domain, setDomain] = useState('')
  const [layer, setLayer] = useState('')
  const [taskCode, setTaskCode] = useState('')
  const [keyword, setKeyword] = useState('')
  const [selected, setSelected] = useState<GNode | null>(null)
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
  const drag = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  const [dragging, setDragging] = useState(false)
  const [applied, setApplied] = useState({ domain: '', layer: '', taskCode: '', keyword: '' })
  const [showWeak, setShowWeak] = useState(false)

  const data = useAsync(
    () => graphApi.data({
      maxNodes: 400,
      showWeak,
      ...(applied.domain ? { domain: applied.domain } : {}),
      ...(applied.layer ? { layer: applied.layer } : {}),
      ...(applied.taskCode ? { taskCode: applied.taskCode } : {}),
      ...(applied.keyword ? { keyword: applied.keyword } : {}),
    }) as Promise<GraphData>,
    [applied.domain, applied.layer, applied.taskCode, applied.keyword, showWeak]
  )

  const W = 900, H = 620
  const active = subgraph || data.data
  const nodes = active?.nodes || []
  const edges = active?.edges || []
  const positions = useMemo(
    () => layout(nodes, edges, W, H, style, subgraph?.root as string || selected?.id),
    [nodes, edges, style, subgraph, selected]
  )
  const nodeById = useMemo(() => {
    const m: Record<string, GNode> = {}
    nodes.forEach(n => (m[n.id] = n))
    return m
  }, [nodes])
  // 任务边/实例边默认抽样，放大展开，选中时只看一跳；避免数百条线糊成粗弧。
  const visibleEdgeIndexes = useMemo(() => {
    const ids = new Set<number>()
    const zoomed = view.w <= W * 0.55
    const taskBudget = zoomed ? 90 : 14
    const instBudget = zoomed ? 40 : 8
    let taskCount = 0, instCount = 0
    edges.forEach((e, i) => {
      if (SKELETON_EDGES.has(e.type)) return
      const touching = !!selected && (e.source === selected.id || e.target === selected.id)
      const isTask = TASK_EDGES.has(e.type)
      if (selected) {
        // 选中本体/任务时只显示一跳骨架，实例挂接数量用详情面板表达
        if (touching && (isTask || selected.kind === 'instance' || selected.kind === 'term') && ids.size < 16) ids.add(i)
        return
      }
      if (isTask) {
        if (taskCount < taskBudget) { ids.add(i); taskCount++ }
      } else if (instCount < instBudget) {
        ids.add(i); instCount++
      }
    })
    return ids
  }, [edges, selected, view.w, W])

  async function onPick(n: GNode) {
    setSelected(n); setDetail(null); setDetailLoading(true)
    try {
      const d = await graphApi.node(n.kind, n.refId) as Record<string, unknown>
      setDetail(d)
    } catch (e) {
      toast((e as Error).message || '节点详情加载失败', 'error')
    } finally {
      setDetailLoading(false)
    }
  }

  function apply() { setApplied({ domain, layer, taskCode, keyword }); setSubgraph(null); resetView() }
  function reset() {
    setDomain(''); setLayer(''); setTaskCode(''); setKeyword('')
    setApplied({ domain: '', layer: '', taskCode: '', keyword: '' })
    setSelected(null); setDetail(null); setSubgraph(null); resetView()
  }
  async function applySubgraph() {
    if (!selected) { toast('请先点击一个节点作为起点', 'error'); return }
    setSubLoading(true)
    try {
      const res = await graphApi.subgraph(selected.id, hops, relations) as GraphData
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
  // React 的 onWheel 默认被动监听，preventDefault 会报错；这里用原生非被动监听。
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
  function onPointerDown(e: PointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return
    drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, vw: view.w, vh: view.h, moved: false }
  }
  function onPointerMove(e: PointerEvent<SVGSVGElement>) {
    const d = drag.current
    if (!d) return
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4) return
    if (!d.moved) {
      d.moved = true
      setDragging(true)
      e.currentTarget.setPointerCapture(e.pointerId)
    }
    const rect = e.currentTarget.getBoundingClientRect()
    const dx = (e.clientX - d.x) / rect.width * d.vw
    const dy = (e.clientY - d.y) / rect.height * d.vh
    setView({ x: d.vx - dx, y: d.vy - dy, w: d.vw, h: d.vh })
  }
  function onPointerUp(e: PointerEvent<SVGSVGElement>) {
    const d = drag.current
    if (d?.moved && e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    drag.current = null
    setDragging(false)
  }

  return (
    <div className="stack">
      <PageHead
        title="全要素语义网"
        desc="本体节点 + 知识实例 + 术语构成一张语义网，按业务领域边界裁剪与浏览"
        actions={<button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 重置</button>}
      />

      <div className="card">
        <div className="card-title"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 业务领域边界裁剪</div>
        <div className="form-row">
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
              <option value="L0">L0 基础本体</option>
              <option value="L1">L1 任务域</option>
              <option value="L2">L2 任务</option>
              <option value="L3">L3 任务</option>
              <option value="L4">L4 任务</option>
              <option value="L5">L5 任务</option>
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
          先在图中点击一个起点节点，再选择展示样式、跳数和链路类型；当前起点：{selected ? selected.label : '未选择'}。
        </p>
      </div>

      <div className="grid" style={{ gridTemplateColumns: selected ? '1.6fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title">
            <Network size={14} style={{ verticalAlign: 'middle' }} /> 语义网（{nodes.length} 节点 / {edges.length} 边）
          </div>
          {data.loading || subLoading ? <Loading /> : data.error ? <ErrorBox message={data.error} onRetry={data.reload} /> :
            nodes.length === 0 ? <Empty text="当前裁剪条件下无节点" /> : (
              <div className="graph-wrap">
                <div className="graph-toolbar">
                  <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
                  <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
                  <button className="btn btn-sm" onClick={resetView} title="重置视图">适应</button>
                  <label className="text-xs text-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                    <input type="checkbox" checked={showWeak} onChange={e => setShowWeak(e.target.checked)} />
                    弱关系（同本体族）
                  </label>
                  <span className="text-xs text-muted">滚轮缩放 · 拖拽平移 · 点击节点看详情</span>
                </div>
                <svg ref={svgRef} viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
                  onPointerDown={onPointerDown} onPointerMove={onPointerMove}
                  onPointerUp={onPointerUp} onPointerCancel={onPointerUp}
                  style={{ width: '100%', height: 560, background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: dragging ? 'grabbing' : 'grab' }}>
                  <defs>
                    {(Object.keys(KIND_COLOR)).map(k => (
                      <marker key={k} id={`arrow-${k}`} viewBox="0 0 10 10" refX="9" refY="5"
                        markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                        <path d="M 0 0 L 10 5 L 0 10 z" fill={KIND_COLOR[k]} opacity="0.5" />
                      </marker>
                    ))}
                  </defs>
                  {edges.map((e, i) => {
                    const s = positions[e.source], t = positions[e.target]
                    if (!s || !t) return null
                    const touching = selected && (e.source === selected.id || e.target === selected.id)
                    // 基础本体骨架边始终绘制；任务边/实例边按 visibleEdgeIndexes 抽样绘制
                    const isSkeleton = SKELETON_EDGES.has(e.type)
                    if (!isSkeleton && !visibleEdgeIndexes.has(i)) return null
                    const dim = selected && !touching
                    const instanceEdge = !isSkeleton
                    return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y} pointerEvents="none"
                      stroke={KIND_COLOR[nodeById[e.source]?.kind] || 'var(--color-border)'}
                      strokeWidth={touching && !instanceEdge ? 2 : e.type === 'ontology' ? 1.4 : 0.8}
                      opacity={dim ? 0.06 : touching && !instanceEdge ? 0.85 : instanceEdge ? 0.32 : e.type === 'ontology' ? 0.5 : 0.22}
                      strokeDasharray={e.type === 'term_ontology' ? '3 3' : undefined} />
                  })}
                  {nodes.map(n => {
                    const p = positions[n.id]
                    if (!p) return null
                    const r = n.kind === 'ontology' ? 8 : n.kind === 'task' ? 6 : n.kind === 'term' ? 5 : 3
                    const isSel = selected?.id === n.id
                    const showLabel = n.kind === 'ontology' || n.kind === 'task' || isSel || view.w < W * 0.5
                    return (
                      <g key={n.id} onClick={() => onPick(n)} style={{ cursor: 'pointer' }}>
                        <title>{n.label}</title>
                        {isSel && <circle cx={p.x} cy={p.y} r={r + 6} fill="none"
                          stroke="var(--color-signal)" strokeWidth="2" opacity="0.9" />}
                        <circle cx={p.x} cy={p.y} r={r} fill={KIND_COLOR[n.kind]}
                          opacity={selected && !isSel ? 0.3 : (n.kind === 'ontology' || n.kind === 'task') ? 0.95 : 0.75} />
                        {showLabel && (
                          <text x={p.x} y={p.y - r - 4} textAnchor="middle" pointerEvents="none"
                            fontSize={n.kind === 'ontology' ? 11 : n.kind === 'task' ? 10 : 9} fill="var(--color-fg-2)">
                            {n.label.length > 12 ? n.label.slice(0, 12) + '…' : n.label}
                          </text>
                        )}
                      </g>
                    )
                  })}
                </svg>
                <div className="row mt-4" style={{ gap: 18 }}>
                  {Object.keys(KIND_LABEL).map(k => (
                    <span key={k} className="row" style={{ gap: 6 }}>
                      <span style={{ width: 10, height: 10, borderRadius: '50%', background: KIND_COLOR[k], display: 'inline-block' }} />
                      <span className="text-sm text-muted">{KIND_LABEL[k]}</span>
                    </span>
                  ))}
                </div>
              </div>
            )}
        </div>

        {selected && (
          <div className="card">
            <div className="card-title">{KIND_LABEL[selected.kind]} · {selected.label}</div>
            {detailLoading && <Loading text="加载节点详情…" />}
            <div className="stack text-sm">
              <div className="spread"><span className="text-muted">ID</span><span className="mono">{selected.id}</span></div>
              {selected.taskCode && <div className="spread"><span className="text-muted">任务码</span><span className="mono">ART {selected.taskCode}</span></div>}
              {selected.parentCode && <div className="spread"><span className="text-muted">上级任务</span><span className="mono">ART {selected.parentCode}</span></div>}
              {selected.semanticRoles && selected.semanticRoles.length > 0 && (
                <div className="spread"><span className="text-muted">期望七要素</span>
                  <span>{selected.semanticRoles.map(r => label('semanticRole', r)).join('、')}</span></div>
              )}
              {selected.layer && <div className="spread"><span className="text-muted">层级</span><span>{label('layer', selected.layer)}</span></div>}
              {selected.dataGroup && <div className="spread"><span className="text-muted">数据组</span><span>{selected.dataGroup}</span></div>}
              {selected.domain && <div className="spread"><span className="text-muted">领域</span><span>{selected.domain}</span></div>}
              {selected.lifecycleState && <div className="spread"><span className="text-muted">生命周期</span><span className="badge">{label('lifecycleState', selected.lifecycleState)}</span></div>}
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
              {detail && Array.isArray(detail.neighborIds) && (
                <div className="spread"><span className="text-muted">一跳邻居</span><span className="mono">{(detail.neighborIds as unknown[]).length}</span></div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
