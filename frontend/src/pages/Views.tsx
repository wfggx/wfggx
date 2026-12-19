import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import {
  Table2, Grid3x3, AlertCircle, Network, BarChart3, Filter, Play, Pause,
  Save, RotateCcw, Link2, Trash2, Pencil,
} from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { viewsApi, type ViewEdits } from '@/lib/api'
import { label } from '@/lib/labels'
import type { Viewpoint, DoDAFView } from '@/types/api'

type Projection = {
  viewCode: string; mode: string; kind: string; nameZh: string; definition: string;
  questionZh: string; coverage: string; coverageLabel: string;
  display: { entityTypes: string[]; relCodes: string[]; mode: string };
  instanceCount?: number;
  editable?: boolean;
  edits?: ViewEdits;
  taskDimension?: {
    taskCodes: string[]; coveredInstances: number; taskCoverage: number;
    expectedRoles: string[];
    tasks: { code: string; label: string; level: number; expectedRoles: string[] }[];
  };
  data: unknown;
  gapNotice?: { whyGap: string; needSource: string; related: string };
}

const MODE_LABEL: Record<string, string> = {
  stats: '统计', table: '表格', radial: '辐射', chain: '关系链', network: '网络',
  layer: '分层', step: '步骤', org: '组织树', semantic: '语义网', lineage: '谱系', gap: '缺口',
}
const FLOW_MODES = new Set(['chain', 'step', 'layer'])

export default function Views() {
  const viewpoints = useAsync(() => viewsApi.viewpoints(), [])
  const views = useAsync(() => viewsApi.views(), [])
  const [vp, setVp] = useState<number | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [cov, setCov] = useState<string | null>(null)
  const [domain, setDomain] = useState('')
  const [dataType, setDataType] = useState('')
  const [link, setLink] = useState('')
  const facets = useAsync(() => viewsApi.facets(), [])

  const proj = useAsync(
    () => selected ? viewsApi.projection(selected, {
      ...(domain ? { domain } : {}),
      ...(dataType ? { type: dataType } : {}),
      ...(link ? { link } : {}),
    }) as Promise<Projection> : Promise.resolve(null),
    [selected, domain, dataType, link]
  )

  if (viewpoints.error || views.error) return <><PageHead title="视图矩阵" /><ErrorBox message={viewpoints.error || views.error} /></>
  if (!viewpoints.data || !views.data) return <Loading />

  const vpList: Viewpoint[] = viewpoints.data
  const viewList: DoDAFView[] = views.data
  const filtered = viewList.filter(v =>
    (vp === null || v.viewpointId === vp) && (cov === null || v.coverage === cov)
  )

  return (
    <div className="stack">
      <PageHead title="视图矩阵" desc={`8 视角 / ${viewList.length} 个 DoDAF 视图 · 严格按 52 视图要素与展现形式投影`} />

      <div className="card">
        <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 视角与覆盖筛选</div>
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          <button className={`btn btn-sm ${vp === null ? 'btn-primary' : ''}`} onClick={() => setVp(null)}>全部视角</button>
          {vpList.map(v => (
            <button key={v.id} className={`btn btn-sm ${vp === v.id ? 'btn-primary' : ''}`} onClick={() => setVp(v.id)}>
              {v.code} · {v.nameZh}
            </button>
          ))}
        </div>
        <div className="row mt-4" style={{ gap: 8 }}>
          <span className="text-sm text-muted">覆盖：</span>
          {[['data', '严格对应'], ['approx', '近似'], ['derived', '推导'], ['gap', '缺口']].map(([c, l]) => (
            <button key={c} className={`btn btn-sm ${cov === c ? 'btn-primary' : ''}`}
              onClick={() => setCov(cov === c ? null : c)}>{l}</button>
          ))}
        </div>
        <div className="card-title mt-4"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 按领域 / 类型 / 链路选择展示数据</div>
        <div className="form-row">
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            <label className="field-label">领域</label>
            <select className="select" value={domain} onChange={e => setDomain(e.target.value)}>
              <option value="">全部领域</option>
              {(facets.data?.domains || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            <label className="field-label">类型</label>
            <select className="select" value={dataType} onChange={e => setDataType(e.target.value)}>
              <option value="">全部类型</option>
              {(facets.data?.types || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 180, flex: 1, margin: 0 }}>
            <label className="field-label">链路</label>
            <select className="select" value={link} onChange={e => setLink(e.target.value)}>
              <option value="">全部链路</option>
              {(facets.data?.links || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <button className="btn" onClick={() => { setDomain(''); setDataType(''); setLink('') }}>清除筛选</button>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: selected ? '0.85fr 1.4fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><Table2 size={14} style={{ verticalAlign: 'middle' }} /> 视图（{filtered.length}）</div>
          <div style={{ maxHeight: 720, overflow: 'auto' }}>
            <table className="data-table">
              <thead><tr><th>代号</th><th>名称</th><th>形态</th><th>覆盖</th></tr></thead>
              <tbody>
                {filtered.map(v => {
                  const mode = ((v as unknown as { kind?: string }).kind)
                    || ((v as unknown as { mode?: string }).mode) || ''
                  return (
                    <tr key={v.code} className={selected === v.code ? 'active' : ''}
                      onClick={() => setSelected(v.code)} style={{ cursor: 'pointer' }}>
                      <td className="code">{v.code}</td>
                      <td>{v.nameZh}</td>
                      <td><span className="badge">{MODE_LABEL[mode] || mode || '—'}</span></td>
                      <td><span className={`badge ${v.coverage === 'gap' ? 'badge-warn' : 'badge-info'}`}>{v.coverageLabel}</span></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>

        {selected && (
          <div className="card">
            <div className="card-title">{selected} · {proj.data?.nameZh || '加载中'}</div>
            {proj.loading ? <Loading /> : proj.error ? <ErrorBox message={proj.error} onRetry={proj.reload} /> :
              !proj.data ? <Empty text="无投影数据" /> :
                <ProjectionView key={selected} p={proj.data} code={selected} reload={proj.reload} />}
          </div>
        )}
      </div>
    </div>
  )
}

/** 按 mode 严格选择展现形式 */
function ProjectionView({ p, code, reload }: {
  p: Projection; code: string; reload: () => void
}) {
  return (
    <div className="stack">
      <div className="text-sm text-muted">{p.definition}</div>
      <div className="row" style={{ gap: 8 }}>
        <span className="badge badge-info">展现形态：{MODE_LABEL[p.mode] || p.mode}</span>
        <span className="badge">{p.coverageLabel}</span>
        {p.instanceCount != null && <span className="badge badge-ok">投影实例 {p.instanceCount}</span>}
        {(p.data as GraphData | null)?.edited && <span className="badge badge-warn">已人工修订</span>}
      </div>
      {p.taskDimension && <TaskDimensionCard dim={p.taskDimension} />}
      {p.coverage === 'gap' || p.data == null ? <GapCard gap={p.gapNotice} /> : (
        <>
          {p.mode === 'stats' && <StatsView data={p.data as StatsData} />}
          {p.mode === 'table' && <TableView data={p.data as TableData} />}
          {p.mode === 'semantic' && (
            <GraphView data={p.data as GraphData} code={code} mode={p.mode}
              editable={p.editable} edits={p.edits} reload={reload} />
          )}
          {p.mode === 'lineage' && <LineageView data={p.data as LineageData} />}
          {['network', 'radial', 'chain', 'layer', 'step', 'org'].includes(p.mode) && (
            <GraphView data={p.data as GraphData} code={code} mode={p.mode}
              editable={p.editable} edits={p.edits} reload={reload} />
          )}
        </>
      )}
    </div>
  )
}

/** 52 视图统一展示任务维度：ART 任务覆盖与期望七要素 */
function TaskDimensionCard({ dim }: {
  dim: NonNullable<Projection['taskDimension']>
}) {
  return (
    <div className="card">
      <div className="card-title"><Network size={13} style={{ verticalAlign: 'middle' }} /> 任务领域维度</div>
      <div className="row" style={{ gap: 12 }}>
        <span className="badge badge-info">任务覆盖 {(dim.taskCoverage * 100).toFixed(0)}%</span>
        <span className="text-sm text-muted">已挂接 {dim.coveredInstances} 个实例 · {dim.taskCodes.length} 个 ART 任务</span>
      </div>
      <div className="progress-track mt-4">
        <div className="progress-fill" style={{ width: `${dim.taskCoverage * 100}%` }} />
      </div>
      {dim.tasks.length > 0 && (
        <div className="row mt-4" style={{ flexWrap: 'wrap', gap: 6 }}>
          {dim.tasks.slice(0, 12).map(t => (
            <span key={t.code} className="badge" title={t.label}>ART {t.code} · L{t.level}</span>
          ))}
          {dim.tasks.length > 12 && <span className="text-xs text-muted">另 {dim.tasks.length - 12} 个</span>}
        </div>
      )}
      {dim.expectedRoles.length > 0 && (
        <div className="text-sm mt-4 text-muted">
          期望七要素：{dim.expectedRoles.map(r => label('semanticRole', r)).join('、')}
        </div>
      )}
    </div>
  )
}

function GapCard({ gap }: { gap?: { whyGap: string; needSource: string; related: string } }) {
  if (!gap) return <Empty text="该视图为数据缺口视图" />
  return (
    <div className="stack">
      <div className="error-box"><AlertCircle size={16} /> 数据缺口说明（gap 三件套）</div>
      <div className="card"><div className="card-title">无数据原因</div><div className="text-sm">{gap.whyGap || '—'}</div></div>
      <div className="card"><div className="card-title">需补数据源</div><div className="text-sm">{gap.needSource || '—'}</div></div>
      <div className="card"><div className="card-title">关联视图</div><div className="text-sm mono">{gap.related || '—'}</div></div>
    </div>
  )
}

type StatsData = {
  cards: { label: string; value: number }[];
  entityTypeDistribution: { name: string; value: number }[];
  layerDistribution: { name: string; value: number }[];
  relationFrequency: { code: string; count: number }[];
  semanticRoleCoverage: { role: string; count: number }[];
}
function StatsView({ data }: { data: StatsData }) {
  if (!data?.cards) return <Empty text="暂无统计数据" />
  const max = Math.max(1, ...data.entityTypeDistribution.map(x => x.value))
  return (
    <div className="stack">
      <div className="grid" style={{ gridTemplateColumns: `repeat(${data.cards.length}, 1fr)` }}>
        {data.cards.map((c, i) => <div key={i} className="card stat-card">
          <div className="stat-label">{c.label}</div><div className="stat-value">{c.value}</div>
        </div>)}
      </div>
      <div className="card">
        <div className="card-title"><BarChart3 size={14} style={{ verticalAlign: 'middle' }} /> 实体类型分布</div>
        {data.entityTypeDistribution.length === 0 ? <Empty text="无分布数据" /> :
          data.entityTypeDistribution.map(x => (
            <div key={x.name} className="spread text-sm" style={{ marginBottom: 6 }}>
              <span style={{ width: 110 }}>{x.name}</span>
              <div className="progress-track" style={{ flex: 1, margin: '0 10px' }}>
                <div className="progress-fill" style={{ width: `${(x.value / max) * 100}%` }} />
              </div>
              <span className="mono">{x.value}</span>
            </div>
          ))}
      </div>
      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">关系类型频次</div>
          {data.relationFrequency?.slice(0, 8).map(r => (
            <div key={r.code} className="spread text-sm" style={{ padding: '3px 0' }}>
              <span className="mono">{r.code}</span><span>{r.count}</span>
            </div>
          ))}
        </div>
        <div className="card">
          <div className="card-title">七要素覆盖</div>
          {data.semanticRoleCoverage?.map(r => (
            <div key={r.role} className="spread text-sm" style={{ padding: '3px 0' }}>
              <span className="mono">{r.role}</span><span>{r.count}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

type TableData = { columns: string[]; rows: Record<string, unknown>[] }
function TableView({ data }: { data: TableData }) {
  if (!data?.rows) return <Empty text="暂无表格数据" />
  if (data.rows.length === 0) return <Empty text="该视图暂无投影实例" />
  return (
    <div style={{ overflow: 'auto', maxHeight: 560 }}>
      <table className="data-table">
        <thead><tr>{data.columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{data.rows.map((r, i) => (
          <tr key={i}>{data.columns.map(c => <td key={c} className={c === 'id' ? 'mono' : ''}>
            {r[c] === null || r[c] === undefined ? '—' : String(r[c])}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  )
}

type GraphData = {
  nodes: {
    id: string; label: string; group: string; kind?: string; layer?: string;
    x?: number; y?: number; manual?: boolean;
  }[];
  links: { source: string; target: string; relation: string; manual?: boolean }[];
  layout: string; groups?: { name: string; count: number }[]; edited?: boolean;
}

/** 可编辑图视图：拖动节点、编辑标签、增删关系、流程动态流转 */
function GraphView({ data, code, mode, editable, edits, reload }: {
  data: GraphData; code: string; mode: string; editable?: boolean;
  edits?: ViewEdits; reload: () => void
}) {
  const toast = useToast()
  const W = 640, H = 420, cx = W / 2, cy = H / 2
  const svgRef = useRef<SVGSVGElement | null>(null)
  const dragRef = useRef<{ id: string; sx: number; sy: number; ox: number; oy: number } | null>(null)
  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>({})
  const [labels, setLabels] = useState<Record<string, string>>({})
  const [extraNodes, setExtraNodes] = useState<GraphData['nodes']>([])
  const [extraLinks, setExtraLinks] = useState<GraphData['links']>([])
  const [removedNodes, setRemovedNodes] = useState<string[]>([])
  const [newLabel, setNewLabel] = useState('')
  const [linkFrom, setLinkFrom] = useState('')
  const [linkTo, setLinkTo] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [editMode, setEditMode] = useState(false)
  const [saving, setSaving] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [step, setStep] = useState(0)
  const [speed, setSpeed] = useState(1200)

  const allNodes = useMemo(() => [...data.nodes, ...extraNodes], [data.nodes, extraNodes])
  const allLinks = useMemo(() => [...data.links, ...extraLinks], [data.links, extraLinks])
  const visibleNodes = useMemo(
    () => allNodes.filter(n => !removedNodes.includes(n.id)), [allNodes, removedNodes]
  )
  const nodeMap = useMemo(
    () => Object.fromEntries(visibleNodes.map(n => [n.id, n])), [visibleNodes]
  )

  useEffect(() => {
    const pos: Record<string, { x: number; y: number }> = {}
    const total = data.nodes.length || 1
    data.nodes.forEach((n, i) => {
      const a = (i / total) * Math.PI * 2
      const r = Math.min(W, H) * 0.38
      pos[n.id] = n.x != null && n.y != null
        ? { x: n.x, y: n.y }
        : { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
    })
    setPositions(pos)
    setExtraNodes([]); setExtraLinks([]); setRemovedNodes([])
    setLabels({}); setSelected(null); setStep(0); setPlaying(false)
  }, [data])

  // 流程顺序：拓扑排序，环节点按原顺序补齐
  const flowOrder = useMemo(() => {
    const indeg: Record<string, number> = {}
    visibleNodes.forEach(n => { indeg[n.id] = 0 })
    allLinks.forEach(l => { if (indeg[l.target] != null) indeg[l.target]++ })
    const queue = visibleNodes.filter(n => indeg[n.id] === 0).map(n => n.id)
    const out: string[] = []
    while (queue.length) {
      const id = queue.shift() as string
      out.push(id)
      allLinks.filter(l => l.source === id).forEach(l => {
        if (indeg[l.target] != null && --indeg[l.target] === 0) queue.push(l.target)
      })
    }
    visibleNodes.forEach(n => { if (!out.includes(n.id)) out.push(n.id) })
    return out
  }, [visibleNodes, allLinks])
  const isFlow = FLOW_MODES.has(mode)
  const current = isFlow ? flowOrder[step % Math.max(1, flowOrder.length)] : null

  useEffect(() => {
    if (!playing || !isFlow) return
    const timer = window.setInterval(
      () => setStep(s => (s + 1) % Math.max(1, flowOrder.length)), speed
    )
    return () => window.clearInterval(timer)
  }, [playing, isFlow, speed, flowOrder.length])

  function toSvg(e: ReactPointerEvent<SVGSVGElement>) {
    const rect = svgRef.current?.getBoundingClientRect()
    if (!rect) return { x: 0, y: 0 }
    return { x: (e.clientX - rect.left) / rect.width * W,
             y: (e.clientY - rect.top) / rect.height * H }
  }
  function onDown(e: ReactPointerEvent<SVGSVGElement>) {
    const target = e.target as Element
    const id = target.getAttribute('data-node-id')
      || target.closest('[data-node-id]')?.getAttribute('data-node-id')
    if (!id) return
    setSelected(id)
    if (!editMode) return
    const p = toSvg(e)
    const o = positions[id] || { x: cx, y: cy }
    dragRef.current = { id, sx: p.x, sy: p.y, ox: o.x, oy: o.y }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  function onMove(e: ReactPointerEvent<SVGSVGElement>) {
    const d = dragRef.current
    if (!d) return
    const p = toSvg(e)
    setPositions(prev => ({ ...prev,
      [d.id]: { x: d.ox + p.x - d.sx, y: d.oy + p.y - d.sy } }))
  }
  function onUp(e: ReactPointerEvent<SVGSVGElement>) {
    dragRef.current = null
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
  }

  function addNode() {
    const name = newLabel.trim()
    if (!name) { toast('请输入节点名称', 'error'); return }
    const id = `manual:${Date.now().toString(36)}`
    const idx = visibleNodes.length
    const a = idx * 2.399
    const r = Math.min(W, H) * 0.32
    setExtraNodes(prev => [...prev, {
      id, label: name, group: '手工节点', kind: 'manual',
      x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, manual: true,
    }])
    setPositions(prev => ({ ...prev, [id]: {
      x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r,
    } }))
    setSelected(id); setNewLabel('')
    toast('已添加节点，保存后生效', 'success')
  }
  function addLink() {
    if (!linkFrom || !linkTo || linkFrom === linkTo) {
      toast('请选择两个不同的节点', 'error'); return
    }
    if (allLinks.some(l => l.source === linkFrom && l.target === linkTo)) {
      toast('该关系已存在', 'error'); return
    }
    setExtraLinks(prev => [...prev, {
      source: linkFrom, target: linkTo, relation: 'manual', manual: true,
    }])
    toast('已添加关系，保存后生效', 'success')
  }
  function removeNode(id: string) {
    setRemovedNodes(prev => prev.includes(id) ? prev : [...prev, id])
    setSelected(null)
  }

  async function save() {
    if (!editable) return
    setSaving(true)
    try {
      const nodes = [
        ...visibleNodes.map(n => ({
          nodeId: n.id, label: labels[n.id] ?? n.label, kind: n.kind,
          group: n.group, x: Math.round(positions[n.id]?.x ?? cx),
          y: Math.round(positions[n.id]?.y ?? cy),
        })),
        ...removedNodes.map(id => ({ nodeId: id, deleted: true, x: 0, y: 0 })),
      ]
      const edges = allLinks.map(l => ({
        source: l.source, target: l.target, relation: l.relation,
      }))
      await viewsApi.saveEdits(code, { nodes, edges })
      toast('视图修订已保存', 'success')
      reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setSaving(false) }
  }
  async function reset() {
    if (!editable) return
    try {
      await viewsApi.resetEdits(code)
      toast('已恢复原始投影', 'success')
      reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  if (visibleNodes.length === 0) return <Empty text="该视图暂无可展示的图数据" />

  const done = new Set(flowOrder.slice(0, step % Math.max(1, flowOrder.length)))
  return (
    <div className="stack">
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <span className="badge badge-info">布局：{data.layout}</span>
        <span className="text-sm text-muted">{visibleNodes.length} 节点 / {allLinks.length} 关系</span>
        {data.edited && <span className="badge badge-warn">已人工修订
          {edits?.nodes.length ? `（${edits.nodes.length} 节点）` : ''}</span>}
        {isFlow && (
          <>
            <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
              {playing ? <Pause size={13} /> : <Play size={13} />}
              {playing ? '暂停' : '播放流转'}
            </button>
            <select className="select" style={{ width: 92 }} value={speed}
              onChange={e => setSpeed(Number(e.target.value))} aria-label="流转速度">
              <option value={2000}>慢速</option>
              <option value={1200}>中速</option>
              <option value={600}>快速</option>
            </select>
            <span className="badge badge-ok">
              步骤 {(step % Math.max(1, flowOrder.length)) + 1}/{flowOrder.length}
              {current && ` · ${nodeMap[current]?.label || current}`}
            </span>
          </>
        )}
        {editable && (
          <>
            <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`}
              onClick={() => setEditMode(v => !v)}>
              <Pencil size={13} /> {editMode ? '退出编辑' : '编辑节点关系'}
            </button>
            <button className="btn btn-sm" onClick={reset}>
              <RotateCcw size={13} /> 恢复原始投影
            </button>
          </>
        )}
      </div>

      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`}
        onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp}
        onPointerCancel={onUp}
        style={{ width: '100%', background: 'var(--color-surface-muted)',
          borderRadius: 'var(--radius-md)', touchAction: 'none',
          cursor: editMode ? 'grab' : 'default' }}>
        {allLinks.map((l, i) => {
          const s = positions[l.source], t = positions[l.target]
          if (!s || !t || !nodeMap[l.source] || !nodeMap[l.target]) return null
          const active = current && (l.target === current || l.source === current)
          const taskLink = l.relation === 'subtask_of' || l.relation === 'instance_of_task'
          return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y}
            stroke={active ? 'var(--color-signal)'
              : taskLink ? 'var(--color-signal)' : 'var(--color-border-strong)'}
            strokeWidth={active ? 3 : taskLink ? 1.8 : 1.2}
            opacity={active ? 1 : taskLink ? 0.75 : 0.5}
            strokeDasharray={l.manual ? '4 3' : undefined} />
        })}
        {visibleNodes.map(n => {
          const p = positions[n.id] || { x: cx, y: cy }
          const isCurrent = current === n.id
          const c = n.kind === 'task' ? 'var(--color-signal)'
            : n.manual ? 'var(--color-accent)' : 'var(--color-data-primary)'
          return (
            <g key={n.id} data-node-id={n.id} style={{ cursor: editMode ? 'grab' : 'pointer' }}>
              {isCurrent && <circle cx={p.x} cy={p.y} r="17" fill="none"
                stroke="var(--color-signal)" strokeWidth="2.5" opacity="0.9" />}
              <circle cx={p.x} cy={p.y} r="12" fill={c}
                opacity={isFlow && done.has(n.id) && !isCurrent ? 0.45 : 0.85}
                stroke={selected === n.id ? 'var(--color-fg)' : 'none'} strokeWidth="1.5" />
              <text x={p.x} y={p.y + 3} textAnchor="middle" fontSize="8"
                fill="var(--color-accent-on)" pointerEvents="none">
                {(labels[n.id] ?? n.label).slice(0, 6)}
              </text>
              <text x={p.x} y={p.y - 16} textAnchor="middle" fontSize="9"
                fill="var(--color-fg-2)" pointerEvents="none">{labels[n.id] ?? n.label}</text>
            </g>
          )
        })}
      </svg>

      {data.groups && (
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          {data.groups.map(g => <span key={g.name} className="badge">{g.name} · {g.count}</span>)}
        </div>
      )}

      {editMode && editable && (
        <div className="card">
          <div className="card-title"><Pencil size={13} style={{ verticalAlign: 'middle' }} /> 节点关系编辑（拖动节点可改位置）</div>
          <div className="form-row">
            <div className="field" style={{ minWidth: 180, margin: 0 }}>
              <label className="field-label">新增节点</label>
              <input className="input" value={newLabel} placeholder="输入节点名称"
                onChange={e => setNewLabel(e.target.value)} />
            </div>
            <button className="btn" onClick={addNode}>添加</button>
            <div className="field" style={{ minWidth: 140, margin: 0 }}>
              <label className="field-label">关系起点</label>
              <select className="select" value={linkFrom} onChange={e => setLinkFrom(e.target.value)}>
                <option value="">选择节点</option>
                {visibleNodes.map(n => <option key={n.id} value={n.id}>{labels[n.id] ?? n.label}</option>)}
              </select>
            </div>
            <div className="field" style={{ minWidth: 140, margin: 0 }}>
              <label className="field-label">关系终点</label>
              <select className="select" value={linkTo} onChange={e => setLinkTo(e.target.value)}>
                <option value="">选择节点</option>
                {visibleNodes.map(n => <option key={n.id} value={n.id}>{labels[n.id] ?? n.label}</option>)}
              </select>
            </div>
            <button className="btn" onClick={addLink}><Link2 size={13} /> 添加关系</button>
          </div>
          {selected && nodeMap[selected] && (
            <div className="form-row mt-4">
              <div className="field" style={{ minWidth: 220, margin: 0 }}>
                <label className="field-label">重命名：{nodeMap[selected].label}</label>
                <input className="input" value={labels[selected] ?? nodeMap[selected].label}
                  onChange={e => setLabels({ ...labels, [selected]: e.target.value })} />
              </div>
              <button className="btn btn-danger" onClick={() => removeNode(selected)}>
                <Trash2 size={13} /> 删除节点
              </button>
            </div>
          )}
          <div className="row mt-4" style={{ gap: 8 }}>
            <button className="btn btn-primary" onClick={save} disabled={saving}>
              <Save size={13} /> {saving ? '保存中…' : '保存修订'}
            </button>
            <span className="text-xs text-muted">修订保存在投影之上，不改写抽取源数据</span>
          </div>
        </div>
      )}
    </div>
  )
}

type LineageData = {
  stages: { name: string; items: { id: string; label: string }[] }[];
  links: { source: string; target: string }[];
}
function LineageView({ data }: { data: LineageData }) {
  if (!data?.stages || data.stages.length === 0) return <Empty text="该视图暂无谱系数据" />
  return (
    <div className="row" style={{ gap: 12, alignItems: 'flex-start', flexWrap: 'wrap' }}>
      {data.stages.map((s, i) => (
        <div key={i} className="card" style={{ minWidth: 150 }}>
          <div className="card-title">{s.name}</div>
          {s.items.slice(0, 6).map(it => <div key={it.id} className="text-sm" style={{ padding: '3px 0' }}>
            <Network size={11} style={{ verticalAlign: 'middle' }} /> {it.label}
          </div>)}
        </div>
      ))}
    </div>
  )
}
