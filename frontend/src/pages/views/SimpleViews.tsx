/** DoDAF 标准展示形式的纯渲染器：统计 / 表格 / 矩阵 / 序列 / 时序 / 状态机 / 实体关系。 */
import { useEffect, useState } from 'react'
import { Grid3x3, Link2, BarChart3, Network, Play, Pause } from 'lucide-react'
import { Empty } from '@/components/ui'
import type {
  StatsData, TableData, MatrixData, SequenceData, TimelineData, StateData, ERData,
} from './shared'

export function StatsView({ data }: { data: StatsData }) {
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

export function TableView({ data }: { data: TableData }) {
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

export function MatrixView({ data }: { data: MatrixData }) {
  if (!data?.rows || !data.cols) return <Empty text="暂无矩阵数据" />
  const cellBg = ['var(--color-signal)', 'var(--color-data-primary)', 'var(--color-surface-muted)', 'var(--color-border)']
  const cellFg = ['var(--color-accent-on)', 'var(--color-accent-on)', 'var(--color-fg)', 'var(--color-fg-2)']
  return (
    <div className="card">
      <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 矩阵视图（{data.rows.length}×{data.cols.length}）</div>
      <div style={{ overflow: 'auto', maxHeight: 560 }}>
        <table className="data-table" style={{ borderCollapse: 'collapse' }}>
          <thead><tr>
            <th style={{ position: 'sticky', left: 0, background: 'var(--color-surface)' }}>{data.rowLabel}＼{data.colLabel}</th>
            {data.cols.map(c => <th key={c} style={{ textAlign: 'center' }}>{c}</th>)}
          </tr></thead>
          <tbody>{data.rows.map(r => (
            <tr key={r}>
              <td style={{ position: 'sticky', left: 0, background: 'var(--color-surface)', fontWeight: 600 }}>{r}</td>
              {data.cols.map(c => {
                const cell = data.cells.find(x => x.row === r && x.col === c)
                const lv = cell?.level ?? 3
                return (
                  <td key={c} style={{ textAlign: 'center', background: cellBg[lv], color: cellFg[lv],
                    minWidth: 72, fontSize: 12 }}>
                    {cell?.value ?? '—'}
                  </td>
                )
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
      <div className="row mt-4" style={{ gap: 10, flexWrap: 'wrap' }}>
        {['强支撑', '支撑', '一般', '弱'].map((v, i) => (
          <span key={v} className="row" style={{ gap: 4 }}>
            <span style={{ width: 12, height: 12, display: 'inline-block', borderRadius: 2, background: cellBg[i] }} />
            <span className="text-xs text-muted">{v}</span>
          </span>
        ))}
      </div>
    </div>
  )
}

export function SequenceView({ data }: { data: SequenceData }) {
  const [playing, setPlaying] = useState(false)
  const [started, setStarted] = useState(false)
  const [step, setStep] = useState(0)
  if (!data?.lifelines || !data.messages) return <Empty text="暂无序列图数据" />
  const lanes = data.lifelines
  const W = 640, headH = 46, rowH = 42, laneW = W / lanes.length
  const H = headH + data.messages.length * rowH + 24
  const xOf = (name: string) => lanes.indexOf(name) * laneW + laneW / 2
  const maxStep = data.messages.length
  const shown = started ? (step % (maxStep + 1)) : maxStep
  useEffect(() => {
    if (!playing) return
    const t = window.setInterval(() => setStep(s => (s + 1) % (maxStep + 1)), 1100)
    return () => window.clearInterval(t)
  }, [playing, maxStep])
  return (
    <div className="card">
      <div className="card-title"><Link2 size={14} style={{ verticalAlign: 'middle' }} /> 序列图 / 事件追踪（{data.messages.length} 条消息）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8 }}>
        <button className="btn btn-sm" onClick={() => { setStarted(true); setPlaying(v => !v) }}>
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停' : '播放流转'}
        </button>
        {!playing && <button className="btn btn-sm" onClick={() => { setStarted(true); setStep(s => (s + 1) % (maxStep + 1)) }}>下一步</button>}
        {started && <button className="btn btn-sm" onClick={() => { setStarted(false); setPlaying(false); setStep(0) }}>显示全部</button>}
        <span className="badge badge-ok">步骤 {shown}/{maxStep}</span>
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
      </div>
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
          {lanes.map((l, i) => (
            <g key={l}>
              <rect x={i * laneW + 4} y={6} width={laneW - 8} height={30} rx={4}
                fill="var(--color-data-primary)" />
              <text x={i * laneW + laneW / 2} y={25} textAnchor="middle" fontSize="10"
                fill="var(--color-accent-on)">{l}</text>
              <line x1={i * laneW + laneW / 2} y1={36} x2={i * laneW + laneW / 2} y2={H - 8}
                stroke="var(--color-border-strong)" strokeDasharray="4 4" opacity={0.7} />
            </g>
          ))}
          {data.messages.slice(0, shown).map((m, i) => {
            const y = headH + i * rowH
            const x1 = xOf(m.from), x2 = xOf(m.to)
            const left = Math.min(x1, x2)
            const dir = x2 >= x1 ? 1 : -1
            return (
              <g key={m.id}>
                <line x1={x1} y1={y} x2={x2} y2={y} stroke="var(--color-signal)" strokeWidth={1.8}
                  strokeDasharray={m.kind === 'dashed' ? '5 3' : undefined} />
                <polygon points={`${x2},${y} ${x2 - dir * 8},${y - 4} ${x2 - dir * 8},${y + 4}`}
                  fill="var(--color-signal)" />
                <text x={(x1 + x2) / 2} y={y - 7} textAnchor="middle" fontSize="9" fill="var(--color-fg)">{m.label}</text>
                <text x={left + 2} y={y + 12} fontSize="8" fill="var(--color-fg-2)">{m.time}</text>
              </g>
            )
          })}
        </svg>
      </div>
    </div>
  )
}

export function TimelineView({ data }: { data: TimelineData }) {
  if (!data?.lanes || !data.items) return <Empty text="暂无时序图数据" />
  const W = 680, labelW = 96, rowH = 40, headH = 30, top = 44
  const scaleW = W - labelW - 16
  const H = top + data.lanes.length * rowH + 40
  const xOf = (t: number) => labelW + (t / data.scaleMax) * scaleW
  const colors = ['var(--color-data-primary)', 'var(--color-signal)', 'var(--color-accent)', 'var(--color-data-secondary)']
  return (
    <div className="card">
      <div className="card-title"><BarChart3 size={14} style={{ verticalAlign: 'middle' }} /> 时序图 / 阶段进度（{data.lanes.length} 条泳道）</div>
      {data.note && <div className="text-xs text-muted mb-4">{data.note}</div>}
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
          {Array.from({ length: data.scaleMax + 1 }, (_, t) => (
            <g key={t}>
              <line x1={xOf(t)} y1={headH} x2={xOf(t)} y2={H - 30} stroke="var(--color-border)" opacity={0.5} />
              <text x={xOf(t)} y={headH - 6} textAnchor="middle" fontSize="9" fill="var(--color-fg-2)">T+{t}</text>
            </g>
          ))}
          {data.lanes.map((lane, li) => {
            const y = top + li * rowH
            return (
              <g key={lane}>
                <rect x={2} y={y} width={labelW - 8} height={rowH - 8} rx={3} fill="var(--color-surface)" />
                <text x={8} y={y + 18} fontSize="10" fill="var(--color-fg)">{lane}</text>
                <line x1={labelW} y1={y + rowH / 2 - 4} x2={W - 12} y2={y + rowH / 2 - 4}
                  stroke="var(--color-border)" opacity={0.4} />
                {data.items.filter(it => it.lane === lane).map((it, k) => (
                  <g key={k}>
                    <rect x={xOf(it.start)} y={y + 2} width={Math.max(10, xOf(it.end) - xOf(it.start))}
                      height={rowH - 12} rx={4} fill={colors[li % colors.length]} opacity={0.88} />
                    <text x={xOf(it.start) + 4} y={y + 16} fontSize="8" fill="var(--color-accent-on)">{it.label.slice(0, 12)}</text>
                  </g>
                ))}
              </g>
            )
          })}
          {data.milestones.map((m, i) => (
            <g key={i}>
              <line x1={xOf(m.at)} y1={headH} x2={xOf(m.at)} y2={H - 26}
                stroke="var(--color-signal)" strokeWidth={1.6} strokeDasharray="3 3" />
              <polygon points={`${xOf(m.at)},${headH} ${xOf(m.at) - 5},${headH - 8} ${xOf(m.at) + 5},${headH - 8}`}
                fill="var(--color-signal)" />
              <text x={xOf(m.at) + 6} y={H - 10} fontSize="9" fill="var(--color-signal)">{m.label}</text>
            </g>
          ))}
        </svg>
      </div>
    </div>
  )
}

export function StateView({ data }: { data: StateData }) {
  const [playing, setPlaying] = useState(false)
  const [step, setStep] = useState(0)
  if (!data?.states || !data.transitions) return <Empty text="暂无状态机数据" />
  const W = 640, H = 300
  const pos: Record<string, { x: number; y: number }> = {}
  data.states.forEach((s, i) => {
    const a = (i / data.states.length) * Math.PI * 2 - Math.PI / 2
    pos[s.id] = { x: W / 2 + Math.cos(a) * 210, y: H / 2 + Math.sin(a) * 110 }
  })
  const trs = data.transitions
  const activeTo = playing || step > 0 ? trs[(step - 1 + trs.length) % trs.length]?.to : null
  useEffect(() => {
    if (!playing) return
    const t = window.setInterval(() => setStep(s => (s + 1) % (trs.length + 1)), 1100)
    return () => window.clearInterval(t)
  }, [playing, trs.length])
  return (
    <div className="card">
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 状态机图（{data.states.length} 状态 / {trs.length} 转换）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8 }}>
        <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停流转' : '播放流转'}
        </button>
        {!playing && <button className="btn btn-sm" onClick={() => setStep(s => (s + 1) % (trs.length + 1))}>触发事件</button>}
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
        {trs.map((t, i) => {
          const s = pos[t.from], e = pos[t.to]
          if (!s || !e) return null
          const active = activeTo === t.to
          const mx = (s.x + e.x) / 2, my = (s.y + e.y) / 2
          return (
            <g key={i}>
              <line x1={s.x} y1={s.y} x2={e.x} y2={e.y}
                stroke={active ? 'var(--color-signal)' : 'var(--color-border-strong)'}
                strokeWidth={active ? 2.6 : 1.3} opacity={active ? 1 : 0.55} />
              <text x={mx} y={my - 4} textAnchor="middle" fontSize="8"
                fill={active ? 'var(--color-signal)' : 'var(--color-fg-2)'}>{t.event}</text>
            </g>
          )
        })}
        {data.states.map(s => {
          const p = pos[s.id]
          const active = activeTo === s.id
          return (
            <g key={s.id}>
              <rect x={p.x - 40} y={p.y - 17} width={80} height={34} rx={16}
                fill={active ? 'var(--color-signal)' : 'var(--color-data-primary)'}
                stroke={s.initial ? 'var(--color-accent)' : s.final ? 'var(--color-fg)' : 'none'}
                strokeWidth={s.initial || s.final ? 2.5 : 0} />
              <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="10" fill="var(--color-accent-on)">{s.label}</text>
              {s.initial && <text x={p.x - 44} y={p.y - 20} fontSize="8" fill="var(--color-accent)">初始</text>}
              {s.final && <text x={p.x - 40} y={p.y + 30} fontSize="8" fill="var(--color-fg)">终态</text>}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export function ERView({ data }: { data: ERData }) {
  if (!data?.entities || !data.relations) return <Empty text="暂无实体关系图数据" />
  const W = 680, H = 380
  const pos: Record<string, { x: number; y: number }> = {}
  data.entities.forEach((e, i) => {
    pos[e.id] = { x: 90 + (i % 3) * 220, y: 80 + Math.floor(i / 3) * 190 }
  })
  return (
    <div className="card">
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 实体关系图（{data.entities.length} 实体 / {data.relations.length} 关系）</div>
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)' }}>
          {data.relations.map((r, i) => {
            const s = pos[r.from], e = pos[r.to]
            if (!s || !e) return null
            return (
              <g key={i}>
                <line x1={s.x + 60} y1={s.y + 30} x2={e.x + 60} y2={e.y + 30}
                  stroke="var(--color-signal)" strokeWidth={1.6} opacity={0.8} />
                <text x={(s.x + e.x) / 2 + 60} y={(s.y + e.y) / 2 + 26} textAnchor="middle" fontSize="8"
                  fill="var(--color-signal)">{r.label} {r.cardinality}</text>
              </g>
            )
          })}
          {data.entities.map(e => {
            const p = pos[e.id]
            const h = 26 + e.attrs.length * 16
            return (
              <g key={e.id}>
                <rect x={p.x} y={p.y} width={120} height={h} rx={4}
                  fill="var(--color-surface)" stroke="var(--color-data-primary)" strokeWidth={1.5} />
                <rect x={p.x} y={p.y} width={120} height={24} rx={4} fill="var(--color-data-primary)" />
                <text x={p.x + 60} y={p.y + 16} textAnchor="middle" fontSize="10" fontWeight={600}
                  fill="var(--color-accent-on)">{e.label}</text>
                {e.attrs.map((a, k) => (
                  <text key={k} x={p.x + 8} y={p.y + 40 + k * 16} fontSize="9"
                    fill={a.pk ? 'var(--color-signal)' : 'var(--color-fg)'}>
                    {a.pk ? '◆ ' : '· '}{a.name} : {a.type}
                  </text>
                ))}
              </g>
            )
          })}
        </svg>
      </div>
    </div>
  )
}
