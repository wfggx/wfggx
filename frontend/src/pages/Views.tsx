import { useState } from 'react'
import { Table2, Grid3x3, AlertCircle, Network, BarChart3, Filter } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync } from '@/components/ui'
import { viewsApi } from '@/lib/api'
import { label } from '@/lib/labels'
import type { Viewpoint, DoDAFView } from '@/types/api'

type Projection = {
  viewCode: string; mode: string; kind: string; nameZh: string; definition: string;
  questionZh: string; coverage: string; coverageLabel: string;
  display: { entityTypes: string[]; relCodes: string[]; mode: string };
  instanceCount?: number;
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
                  // 列表 API 返回 kind（投影详情才返回 mode），二者语义一致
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
              !proj.data ? <Empty text="无投影数据" /> : <ProjectionView p={proj.data} />}
          </div>
        )}
      </div>
    </div>
  )
}

/** 按 mode 严格选择展现形式 */
function ProjectionView({ p }: { p: Projection }) {
  return (
    <div className="stack">
      <div className="text-sm text-muted">{p.definition}</div>
      <div className="row" style={{ gap: 8 }}>
        <span className="badge badge-info">展现形态：{MODE_LABEL[p.mode] || p.mode}</span>
        <span className="badge">{p.coverageLabel}</span>
        {p.instanceCount != null && <span className="badge badge-ok">投影实例 {p.instanceCount}</span>}
      </div>
      {p.taskDimension && <TaskDimensionCard dim={p.taskDimension} />}
      {p.coverage === 'gap' || p.data == null ? <GapCard gap={p.gapNotice} /> : (
        <>
          {p.mode === 'stats' && <StatsView data={p.data as StatsData} />}
          {p.mode === 'table' && <TableView data={p.data as TableData} />}
          {p.mode === 'semantic' && <GraphView data={p.data as GraphData} />}
          {p.mode === 'lineage' && <LineageView data={p.data as LineageData} />}
          {['network', 'radial', 'chain', 'layer', 'step', 'org'].includes(p.mode) && (
            <GraphView data={p.data as GraphData} />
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
  nodes: { id: string; label: string; group: string; kind?: string; layer?: string }[];
  links: { source: string; target: string; relation: string }[];
  layout: string; groups?: { name: string; count: number }[];
}
function GraphView({ data }: { data: GraphData }) {
  if (!data?.nodes || data.nodes.length === 0) return <Empty text="该视图暂无可展示的图数据" />
  const W = 640, H = 420, cx = W / 2, cy = H / 2
  const pos: Record<string, { x: number; y: number }> = {}
  data.nodes.forEach((n, i) => {
    const a = (i / data.nodes.length) * Math.PI * 2
    const r = Math.min(W, H) * 0.38
    pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
  })
  const colors = ['var(--color-data-primary)', 'var(--color-accent)', 'var(--color-warn)', 'var(--color-info)']
  return (
    <div className="stack">
      <div className="row" style={{ gap: 8 }}>
        <span className="badge badge-info">布局：{data.layout}</span>
        <span className="text-sm text-muted">{data.nodes.length} 节点 / {data.links?.length || 0} 关系</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
        {(data.links || []).map((l, i) => {
          const s = pos[l.source], t = pos[l.target]
          if (!s || !t) return null
          const taskLink = l.relation === 'subtask_of' || l.relation === 'instance_of_task'
          return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y}
            stroke={taskLink ? 'var(--color-signal)' : 'var(--color-border-strong)'}
            strokeWidth={taskLink ? 1.8 : 1.2} opacity={taskLink ? 0.75 : 0.5} />
        })}
        {data.nodes.map((n, i) => {
          const p = pos[n.id]
          const c = n.kind === 'task' ? 'var(--color-signal)' : colors[i % colors.length]
          return (
            <g key={n.id}>
              <circle cx={p.x} cy={p.y} r="12" fill={c} opacity="0.85" />
              <text x={p.x} y={p.y + 3} textAnchor="middle" fontSize="8" fill="var(--color-accent-on)">
                {n.label.length > 6 ? n.label.slice(0, 6) : n.label}
              </text>
              <text x={p.x} y={p.y - 16} textAnchor="middle" fontSize="9" fill="var(--color-fg-2)">{n.label}</text>
            </g>
          )
        })}
      </svg>
      {data.groups && (
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          {data.groups.map(g => <span key={g.name} className="badge">{g.name} · {g.count}</span>)}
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
