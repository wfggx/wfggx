import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Network, Filter, Maximize2, RotateCcw } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { graphApi } from '@/lib/api'
import { label } from '@/lib/labels'

type GNode = {
  id: string; kind: 'ontology' | 'instance' | 'term'; refId: number;
  label: string; layer?: string; dataGroup?: string; classification?: number;
  lifecycleState?: string; domain?: string;
}
type GEdge = { source: string; target: string; relation: string; type: string; implStatus?: string }
type GraphData = {
  nodes: GNode[]; edges: GEdge[]; domains: string[];
  stats: { ontologyNodes: number; instances: number; terms: number; edges: number };
  clipping: Record<string, unknown>;
}

const KIND_COLOR: Record<string, string> = {
  ontology: 'var(--color-data-primary)',
  instance: 'var(--color-accent)',
  term: 'var(--color-warn)',
}
const KIND_LABEL: Record<string, string> = {
  ontology: '本体节点', instance: '知识实例', term: '术语',
}

/**
 * 分层布局：本体节点中心圈（带标签），实例按本体归属分簇环绕，术语外圈。
 * 相对旧的"实例全挤一个圈"，分簇后密集标签显著减少，配合缩放拖拽可读。
 */
function layout(nodes: GNode[], edges: GEdge[], w: number, h: number) {
  const cx = w / 2, cy = h / 2
  const ontology = nodes.filter(n => n.kind === 'ontology')
  const instances = nodes.filter(n => n.kind === 'instance')
  const terms = nodes.filter(n => n.kind === 'term')
  const pos: Record<string, { x: number; y: number }> = {}

  // 本体节点：中心圈，按层级分层（L0 内圈，L1 外圈）
  const l0 = ontology.filter(n => n.layer === 'L0')
  const l1 = ontology.filter(n => ontology.filter(x => x.layer === 'L0').length && n.layer !== 'L0')
  const ring = (arr: GNode[], r: number, offset: number) => arr.forEach((n, i) => {
    const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + offset
    pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
  })
  ring(l0, Math.min(w, h) * 0.10, 0)
  ring(l1, Math.min(w, h) * 0.20, 0.2)

  // 实例：按挂载的本体节点分簇，绕对应本体节点分布（而非全挤一个圈）
  const buckets: Record<string, GNode[]> = {}
  instances.forEach(n => {
    // 从边里找该实例挂载的本体节点
    const link = edges.find(e => e.source === n.id && e.target.startsWith('o:'))
    const key = link?.target || 'orphan'
    ;(buckets[key] || (buckets[key] = [])).push(n)
  })
  const bucketKeys = Object.keys(buckets)
  // orphan（无本体挂载）单独处理；有归属的实例围绕目标本体的"簇中心"做二维散点。
  const orphanKey = 'orphan'
  const realKeys = bucketKeys.filter(k => k !== orphanKey)
  const golden = Math.PI * (3 - Math.sqrt(5))
  realKeys.forEach((key, ki) => {
    const arr = buckets[key]
    const baseA = (ki / Math.max(1, realKeys.length)) * Math.PI * 2
    const bcx = cx + Math.cos(baseA) * Math.min(w, h) * 0.31
    const bcy = cy + Math.sin(baseA) * Math.min(w, h) * 0.31
    const clusterR = Math.min(w, h) * (0.075 + Math.min(0.065, arr.length * 0.0005))
    arr.forEach((n, i) => {
      // 黄金角 + sqrt 半径：在圆形簇内均匀铺开，避免沿窄弧叠成粗线。
      const rr = Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * clusterR
      const a = i * golden
      pos[n.id] = { x: bcx + Math.cos(a) * rr, y: bcy + Math.sin(a) * rr }
    })
  })
  if (buckets[orphanKey]) {
    const arr = buckets[orphanKey]
    arr.forEach((n, i) => {
      const rr = Math.min(w, h) * (0.26 + Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * 0.12)
      const a = i * golden
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
  }

  // 术语：外圈
  ring(terms, Math.min(w, h) * 0.46, 0.35)
  return pos
}

export default function Graph() {
  const toast = useToast()
  const [domain, setDomain] = useState('')
  const [layer, setLayer] = useState('')
  const [keyword, setKeyword] = useState('')
  const [selected, setSelected] = useState<GNode | null>(null)
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  // 视图缩放/平移：viewBox = [x, y, w, h]
  const [view, setView] = useState({ x: 0, y: 0, w: 900, h: 620 })
  const svgRef = useRef<SVGSVGElement | null>(null)
  const viewRef = useRef(view)
  const zoomRef = useRef<(factor: number, cx?: number, cy?: number) => void>(() => {})
  const drag = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  const [dragging, setDragging] = useState(false)
  const [applied, setApplied] = useState({ domain: '', layer: '', keyword: '' })

  const data = useAsync(
    () => graphApi.data({
      maxNodes: 400,
      ...(applied.domain ? { domain: applied.domain } : {}),
      ...(applied.layer ? { layer: applied.layer } : {}),
      ...(applied.keyword ? { keyword: applied.keyword } : {}),
    }) as Promise<GraphData>,
    [applied.domain, applied.layer, applied.keyword]
  )

  const W = 900, H = 620
  const nodes = data.data?.nodes || []
  const edges = data.data?.edges || []
  const positions = useMemo(() => layout(nodes, edges, W, H), [nodes, edges])
  const nodeById = useMemo(() => {
    const m: Record<string, GNode> = {}
    nodes.forEach(n => (m[n.id] = n))
    return m
  }, [nodes])
  // 实例边数量大（如中心本体会挂接数百实例），默认不画；仅选中或深度放大时抽样展示，避免糊成粗弧。
  const visibleInstanceEdges = useMemo(() => {
    const ids = new Set<number>()
    edges.forEach((e, i) => {
      if (e.type === 'ontology' || e.type === 'term_ontology') return
      const touching = selected && (e.source === selected.id || e.target === selected.id)
      // 本体节点可能挂接数百实例，画线只会糊成弧；这类节点用详情里的邻居数表达。
      if (touching && selected?.kind === 'instance' && ids.size < 12) ids.add(i)
      else if (!selected && view.w <= W * 0.45 && ids.size < 40) ids.add(i)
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

  function apply() { setApplied({ domain, layer, keyword }); resetView() }
  function reset() {
    setDomain(''); setLayer(''); setKeyword('')
    setApplied({ domain: '', layer: '', keyword: '' })
    setSelected(null); setDetail(null); resetView()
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
              <option value="L0">L0 基线</option>
              <option value="L1">L1 领域</option>
            </select>
          </div>
          <div className="field" style={{ minWidth: 180, flex: 1, margin: 0 }}>
            <label className="field-label">关键词</label>
            <input className="input" value={keyword} onChange={e => setKeyword(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && apply()} placeholder="按标签过滤实例" />
          </div>
          <button className="btn btn-primary" onClick={apply}><Maximize2 size={14} /> 应用裁剪</button>
        </div>
        {data.data?.stats && (
          <div className="row mt-4" style={{ gap: 20 }}>
            <span className="text-sm text-muted">本体 <b>{data.data.stats.ontologyNodes}</b></span>
            <span className="text-sm text-muted">实例 <b>{data.data.stats.instances}</b></span>
            <span className="text-sm text-muted">术语 <b>{data.data.stats.terms}</b></span>
            <span className="text-sm text-muted">关系边 <b>{data.data.stats.edges}</b></span>
          </div>
        )}
      </div>

      <div className="grid" style={{ gridTemplateColumns: selected ? '1.6fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title">
            <Network size={14} style={{ verticalAlign: 'middle' }} /> 语义网（{nodes.length} 节点 / {edges.length} 边）
          </div>
          {data.loading ? <Loading /> : data.error ? <ErrorBox message={data.error} onRetry={data.reload} /> :
            nodes.length === 0 ? <Empty text="当前裁剪条件下无节点" /> : (
              <div className="graph-wrap">
                <div className="graph-toolbar">
                  <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
                  <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
                  <button className="btn btn-sm" onClick={resetView} title="重置视图">适应</button>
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
                    // 本体骨架边始终绘制；实例边仅按 visibleInstanceEdges 抽样绘制，避免糊成粗弧
                    const isSkeleton = e.type === 'ontology' || e.type === 'term_ontology'
                    if (!isSkeleton && !visibleInstanceEdges.has(i)) return null
                    const dim = selected && !touching
                    const instanceEdge = !isSkeleton
                    return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                      stroke={KIND_COLOR[nodeById[e.source]?.kind] || 'var(--color-border)'}
                      strokeWidth={touching && !instanceEdge ? 2 : e.type === 'ontology' ? 1.4 : 0.8}
                      opacity={dim ? 0.06 : touching && !instanceEdge ? 0.85 : instanceEdge ? 0.32 : e.type === 'ontology' ? 0.5 : 0.22}
                      strokeDasharray={e.type === 'term_ontology' ? '3 3' : undefined} />
                  })}
                  {nodes.map(n => {
                    const p = positions[n.id]
                    if (!p) return null
                    const r = n.kind === 'ontology' ? 8 : n.kind === 'term' ? 5 : 3
                    const isSel = selected?.id === n.id
                    const showLabel = n.kind === 'ontology' || isSel || view.w < W * 0.5
                    return (
                      <g key={n.id} onClick={() => onPick(n)} style={{ cursor: 'pointer' }}>
                        <title>{n.label}</title>
                        {isSel && <circle cx={p.x} cy={p.y} r={r + 6} fill="none"
                          stroke="var(--color-signal)" strokeWidth="2" opacity="0.9" />}
                        <circle cx={p.x} cy={p.y} r={r} fill={KIND_COLOR[n.kind]}
                          opacity={selected && !isSel ? 0.3 : n.kind === 'ontology' ? 0.95 : 0.75} />
                        {showLabel && (
                          <text x={p.x} y={p.y - r - 4} textAnchor="middle"
                            fontSize={n.kind === 'ontology' ? 11 : 9} fill="var(--color-fg-2)">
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
