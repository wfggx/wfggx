import { useMemo, useState } from 'react'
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

/** 简单确定性分层布局：本体在中心，实例环绕，术语外圈。 */
function layout(nodes: GNode[], w: number, h: number) {
  const cx = w / 2, cy = h / 2
  const groups: Record<string, GNode[]> = { ontology: [], instance: [], term: [] }
  nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = [])).push(n))
  const pos: Record<string, { x: number; y: number }> = {}
  const ring = (arr: GNode[], r: number, offset: number) => {
    arr.forEach((n, i) => {
      const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + offset
      pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
    })
  }
  // 本体节点：中心小圈
  ring(groups.ontology, Math.min(w, h) * 0.13, 0)
  // 实例：中圈
  ring(groups.instance, Math.min(w, h) * 0.32, 0.3)
  // 术语：外圈
  ring(groups.term, Math.min(w, h) * 0.44, 0.6)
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
  const positions = useMemo(() => layout(nodes, W, H), [nodes])
  const nodeById = useMemo(() => {
    const m: Record<string, GNode> = {}
    nodes.forEach(n => (m[n.id] = n))
    return m
  }, [nodes])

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

  function apply() { setApplied({ domain, layer, keyword }) }
  function reset() {
    setDomain(''); setLayer(''); setKeyword('')
    setApplied({ domain: '', layer: '', keyword: '' })
    setSelected(null); setDetail(null)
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
              <div style={{ overflow: 'auto' }}>
                <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height: 'auto', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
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
                    const dim = selected && e.source !== selected.id && e.target !== selected.id
                    return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                      stroke={KIND_COLOR[nodeById[e.source]?.kind] || 'var(--color-border)'}
                      strokeWidth={e.type === 'ontology' ? 1.4 : 0.9}
                      opacity={dim ? 0.08 : e.type === 'ontology' ? 0.42 : 0.25}
                      strokeDasharray={e.type === 'term_ontology' ? '3 3' : undefined} />
                  })}
                  {nodes.map(n => {
                    const p = positions[n.id]
                    if (!p) return null
                    const r = n.kind === 'ontology' ? 11 : n.kind === 'term' ? 7 : 8
                    const isSel = selected?.id === n.id
                    return (
                      <g key={n.id} onClick={() => onPick(n)} style={{ cursor: 'pointer' }}>
                        {isSel && <circle cx={p.x} cy={p.y} r={r + 7} fill="none"
                          stroke="var(--color-signal)" strokeWidth="1.5" opacity="0.7" />}
                        <circle cx={p.x} cy={p.y} r={r} fill={KIND_COLOR[n.kind]}
                          opacity={selected && !isSel ? 0.35 : 0.9} />
                        {(n.kind === 'ontology' || isSel) && (
                          <text x={p.x} y={p.y - r - 4} textAnchor="middle"
                            fontSize="10" fill="var(--color-fg-2)">
                            {n.label.length > 14 ? n.label.slice(0, 14) + '…' : n.label}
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
