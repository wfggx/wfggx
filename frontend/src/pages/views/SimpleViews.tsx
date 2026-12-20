/** DoDAF 标准展示形式的渲染器：统计 / 表格 / 矩阵 / 序列 / 时序 / 状态机 / 实体关系。
 *  图形类视图（矩阵/序列/时序/状态机/ER）的图形元素接入 useViewShapes，可拖动/编辑/增删。 */
import { useEffect, useMemo, useState } from 'react'
import { Grid3x3, Link2, BarChart3, Network, Play, Pause, Database } from 'lucide-react'
import { Empty } from '@/components/ui'
import { useViewShapes } from '@/components/graphNode/useViewShapes'
import { ViewEditToolbar, ViewEditPanel } from '@/components/graphNode/ViewEditControls'
import NodeDataBinding from '@/components/graphNode/NodeDataBinding'
import type { BaseNode, BaseEdge } from '@/components/graphNode/useGraphEdits'
import type {
  StatsData, TableData, MatrixData, SequenceData, TimelineData, StateData, ERData,
} from './shared'

type ShapeProps = { code?: string; editable?: boolean; reload?: () => void }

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

export function MatrixView({ data, code = '', editable, reload }: { data: MatrixData } & ShapeProps) {
  const cellBg = ['var(--color-signal)', 'var(--color-data-primary)', 'var(--color-surface-muted)', 'var(--color-border)']
  const cellFg = ['var(--color-accent-on)', 'var(--color-accent-on)', 'var(--color-fg)', 'var(--color-fg-2)']
  const rows = data?.rows || [], cols = data?.cols || [], cells = data?.cells || []
  // 矩阵单元格 + 行/列表头都作为可编辑节点：
  // - 单元格 label=值, size=级别(0-3)，点击切换级别、双击改值
  // - 行头 row:<r> / 列头 col:<c> 双击改名（仅显示层覆盖，单元格数据关联仍用原始 r/c）
  const elements = useMemo<BaseNode[]>(() => [
    ...rows.map(r => ({ id: `row:${r}`, label: r, kind: 'rowhead', x: 0, y: 0 })),
    ...cols.map(c => ({ id: `col:${c}`, label: c, kind: 'colhead', x: 0, y: 0 })),
    ...cells.map(c => ({
      id: `cell:${c.row}::${c.col}`, label: c.value, kind: 'cell', x: 0, y: 0,
    })),
  ], [rows, cols, cells])
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W: 100, H: 100, title: '矩阵单元格与表头' })
  useEffect(() => {
    const onLocate = (e: Event) => {
      const id = (e as CustomEvent<string>).detail
      if (id && elements.some(n => n.id === id)) S.setSelected(id)
    }
    window.addEventListener('dkg:validation-locate', onLocate)
    return () => window.removeEventListener('dkg:validation-locate', onLocate)
  }, [elements])
  if (!data?.rows || !data.cols) return <Empty text="暂无矩阵数据" />

  const cellId = (r: string, c: string) => `cell:${r}::${c}`
  const editedCount = elements.filter(n => S.isEdited(n.id)).length
  // 表头/单元格选中：打开内联编辑面板（含数据本体绑定），不再用 prompt
  const selectElement = (id: string) => { if (editable) S.setSelected(id) }
  const selNode = S.selected ? elements.find(n => n.id === S.selected) : null
  const selIsHeader = !!selNode && (selNode.kind === 'rowhead' || selNode.kind === 'colhead')
  const boundCount = elements.filter(n => (n.kind === 'rowhead' || n.kind === 'colhead')).length

  return (
    <div className="card">
      <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 矩阵视图（{rows.length}×{cols.length}）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        <span className="text-xs text-muted">{editable ? '点击行/列表头编辑并绑定实例 · 点击单元格切换级别 · 双击编辑值' : '矩阵展示'}</span>
        {editedCount > 0 && <span className="badge badge-warn">{editedCount} 处已修订</span>}
        {editable && (
          <>
            <button className="btn btn-sm" onClick={S.save}><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/></svg> 保存</button>
            <button className="btn btn-sm" onClick={S.reset}>恢复原始</button>
          </>
        )}
      </div>
      <div style={{ overflow: 'auto', maxHeight: 560 }}>
        <table className="data-table" style={{ borderCollapse: 'collapse' }}>
          <thead><tr>
            <th style={{ position: 'sticky', left: 0, background: 'var(--color-surface)', zIndex: 1 }}>{data.rowLabel}＼{data.colLabel}</th>
            {cols.map(c => <th key={c}
              className={`${editable ? 'matrix-header-editable' : ''} ${S.selected === `col:${c}` ? 'matrix-header-selected' : ''}`}
              title={editable ? '点击编辑列头并可绑定实例' : undefined}
              onClick={() => selectElement(`col:${c}`)}
              style={{ textAlign: 'center', cursor: editable ? 'pointer' : 'default' }}>
              {S.lab(`col:${c}`, c)}
            </th>)}
          </tr></thead>
          <tbody>{rows.map(r => (
            <tr key={r}>
              <td style={{ position: 'sticky', left: 0, background: 'var(--color-surface)', zIndex: 1, fontWeight: 600,
                cursor: editable ? 'pointer' : 'default' }}
                className={`${editable ? 'matrix-header-editable' : ''} ${S.selected === `row:${r}` ? 'matrix-header-selected' : ''}`}
                title={editable ? '点击编辑行头并可绑定实例' : undefined}
                onClick={() => selectElement(`row:${r}`)}>
                {S.lab(`row:${r}`, r)}
              </td>
              {cols.map(c => {
                const cell = cells.find(x => x.row === r && x.col === c)
                if (!cell) return <td key={c} style={{ textAlign: 'center', minWidth: 72 }}>—</td>
                const id = cellId(r, c)
                const lv = S.sz(id, cell.level ?? 3)
                const value = S.lab(id, cell.value)
                return (
                  <td key={c}
                    className={editable ? 'matrix-cell-editable' : ''}
                    title={editable ? '点击切换级别，双击编辑值' : undefined}
                    onClick={() => {
                      if (!editable) return
                      S.setSelected(id)
                      S.g.resize(id, (lv + 1) % 4)
                    }}
                    onDoubleClick={() => {
                      if (!editable) return
                      const next = window.prompt('编辑单元格值', value)
                      if (next != null) S.g.rename(id, next.trim() || '—')
                    }}
                    style={{ textAlign: 'center', background: cellBg[lv], color: cellFg[lv],
                      minWidth: 72, fontSize: 12, cursor: editable ? 'pointer' : 'default' }}>
                    {value}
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

      {editable && selNode && (
        <div className="card mt-4" style={{ borderColor: 'var(--color-accent)' }}>
          <div className="card-title spread">
            <span><Database size={14} style={{ verticalAlign: 'middle' }} /> 编辑{selIsHeader ? (selNode.kind === 'rowhead' ? '行表头' : '列表头') : '单元格'}：{S.lab(selNode.id, selNode.label)}</span>
            <button className="btn btn-sm" onClick={() => S.setSelected(null)}>关闭</button>
          </div>
          <div className="field" style={{ maxWidth: 420 }}>
            <label className="field-label">显示名称（保存后生效）</label>
            <div className="row">
              <input className="input" value={S.lab(selNode.id, selNode.label)}
                onChange={e => S.g.rename(selNode.id, e.target.value)} />
            </div>
          </div>
          {selIsHeader && (
            <NodeDataBinding
              viewCode={code}
              nodeId={selNode.id}
              labelEn={S.g.labelEns[selNode.id]}
              definition={S.g.definitions[selNode.id]}
              onSetLabelEn={v => S.g.setLabelEn(selNode.id, v)}
              onSetDefinition={v => S.g.setDefinition(selNode.id, v)}
            />
          )}
          <div className="text-xs text-muted" style={{ marginTop: 8 }}>
            {selIsHeader
              ? '绑定到实例后，改名称/英文名/定义将同步回写知识库；未绑定则仅改显示层。共 ' + boundCount + ' 个表头可绑定。'
              : '单元格点击切换支撑级别，双击可改值。'}
          </div>
        </div>
      )}
    </div>
  )
}

export function SequenceView({ data, code = '', editable, reload }: { data: SequenceData } & ShapeProps) {
  const [playing, setPlaying] = useState(false)
  const [started, setStarted] = useState(false)
  const [step, setStep] = useState(0)
  const lanes = data?.lifelines || []
  const messages = data?.messages || []
  const W = 640, headH = 46, rowH = 42, laneW = W / Math.max(1, lanes.length)
  const H = headH + messages.length * rowH + 24
  // 生命线作为可拖动节点（x 可调），消息标签作为可编辑节点（label 可改）
  const elements = useMemo<BaseNode[]>(() => [
    ...lanes.map((l, i) => ({ id: `lane:${l}`, label: l, kind: 'lifeline', x: i * laneW + laneW / 2, y: 21 })),
    ...messages.map(m => ({ id: `msg:${m.id}`, label: m.label, kind: 'message', x: 0, y: 0 })),
  ], [lanes, messages, laneW])
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W, H, title: '序列元素' })
  const maxStep = messages.length
  const shown = started ? (step % (maxStep + 1)) : maxStep
  useEffect(() => {
    if (!playing) return
    const t = window.setInterval(() => setStep(s => (s + 1) % (maxStep + 1)), 1100)
    return () => window.clearInterval(t)
  }, [playing, maxStep])
  if (!data?.lifelines || !data.messages) return <Empty text="暂无序列图数据" />

  const xOf = (name: string) => {
    const p = S.g.positions[`lane:${name}`]
    return p ? p.x : lanes.indexOf(name) * laneW + laneW / 2
  }
  return (
    <div className="card">
      <div className="card-title"><Link2 size={14} style={{ verticalAlign: 'middle' }} /> 序列图 / 事件追踪（{messages.length} 条消息）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        <button className="btn btn-sm" onClick={() => { setStarted(true); setPlaying(v => !v) }}>
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停' : '播放流转'}
        </button>
        {!playing && <button className="btn btn-sm" onClick={() => { setStarted(true); setStep(s => (s + 1) % (maxStep + 1)) }}>下一步</button>}
        {started && <button className="btn btn-sm" onClick={() => { setStarted(false); setPlaying(false); setStep(0) }}>显示全部</button>}
        <span className="badge badge-ok">步骤 {shown}/{maxStep}</span>
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
        <ViewEditToolbar S={S} label="序列元素" />
      </div>
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {lanes.map((l) => {
            const p = S.g.positions[`lane:${l}`] || { x: lanes.indexOf(l) * laneW + laneW / 2, y: 21 }
            return (
              <g key={l}>
                <rect x={p.x - laneW / 2 + 4} y={6} width={laneW - 8} height={30} rx={4}
                  fill={S.col(`lane:${l}`, 'var(--color-data-primary)')} {...S.nodeId(`lane:${l}`)}
                  onDoubleClick={() => {
                    if (!S.editMode) return
                    S.setSelected(`lane:${l}`)
                    const next = window.prompt('重命名生命线', S.lab(`lane:${l}`, l))
                    if (next != null && next.trim()) S.g.rename(`lane:${l}`, next.trim())
                  }} />
                <text x={p.x} y={25} textAnchor="middle" fontSize="10" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(`lane:${l}`, l).slice(0, 8)}</text>
                <line x1={p.x} y1={36} x2={p.x} y2={H - 8}
                  stroke="var(--color-border-strong)" strokeDasharray="4 4" opacity={0.7} />
              </g>
            )
          })}
          {messages.slice(0, shown).map((m, i) => {
            const y = headH + i * rowH
            const x1 = xOf(m.from), x2 = xOf(m.to)
            const left = Math.min(x1, x2)
            const dir = x2 >= x1 ? 1 : -1
            const midId = `msg:${m.id}`
            return (
              <g key={m.id}>
                <line x1={x1} y1={y} x2={x2} y2={y} stroke="var(--color-signal)" strokeWidth={1.8}
                  strokeDasharray={m.kind === 'dashed' ? '5 3' : undefined} />
                <polygon points={`${x2},${y} ${x2 - dir * 8},${y - 4} ${x2 - dir * 8},${y + 4}`}
                  fill="var(--color-signal)" />
                <text x={(x1 + x2) / 2} y={y - 7} textAnchor="middle" fontSize="9" fill="var(--color-fg)"
                  {...S.nodeId(midId)} onDoubleClick={() => {
                    if (!S.editMode) return
                    S.setSelected(midId)
                    const next = window.prompt('编辑消息', S.lab(midId, m.label))
                    if (next != null) S.g.rename(midId, next.trim())
                  }}>{S.lab(midId, m.label)}</text>
                <text x={left + 2} y={y + 12} fontSize="8" fill="var(--color-fg-2)" pointerEvents="none">{m.time}</text>
              </g>
            )
          })}
        </svg>
      </div>
      {S.editMode && <ViewEditPanel S={S} title="序列元素编辑" />}
    </div>
  )
}

export function TimelineView({ data, code = '', editable, reload }: { data: TimelineData } & ShapeProps) {
  const W = 680, labelW = 96, rowH = 40, headH = 30, top = 44
  const scaleW = W - labelW - 16
  const lanes = data?.lanes || [], items = data?.items || [], milestones = data?.milestones || []
  const scaleMax = data?.scaleMax || 10
  const H = top + lanes.length * rowH + 40
  const xOf = (t: number) => labelW + (t / scaleMax) * scaleW
  const colors = ['var(--color-data-primary)', 'var(--color-signal)', 'var(--color-accent)', 'var(--color-data-secondary)']
  // 阶段条目作为可拖动节点：x=条中心，双击改标签；里程碑也可拖动
  const elements = useMemo<BaseNode[]>(() => [
    ...items.map((it, i) => {
      const li = Math.max(0, lanes.indexOf(it.lane))
      return { id: `item:${i}:${it.lane}:${it.start}`, label: it.label, kind: 'item',
        x: xOf((it.start + it.end) / 2), y: top + li * rowH + rowH / 2 - 4 }
    }),
    ...milestones.map((m, i) => ({ id: `mile:${i}:${m.at}`, label: m.label, kind: 'milestone', x: xOf(m.at), y: H - 12 })),
  ], [items, milestones, lanes, scaleMax])
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W, H, title: '时序元素' })
  if (!data?.lanes || !data.items) return <Empty text="暂无时序图数据" />

  // 用拖动后的中心 x 反算条目起点（保持时长）
  const itemX = (it: typeof items[number], i: number) => {
    const id = `item:${i}:${it.lane}:${it.start}`
    const p = S.g.positions[id]
    const center = p ? p.x : xOf((it.start + it.end) / 2)
    return center - Math.max(10, xOf(it.end) - xOf(it.start)) / 2
  }
  const mileX = (m: typeof milestones[number], i: number) => {
    const id = `mile:${i}:${m.at}`
    return S.g.positions[id]?.x ?? xOf(m.at)
  }

  return (
    <div className="card">
      <div className="card-title"><BarChart3 size={14} style={{ verticalAlign: 'middle' }} /> 时序图 / 阶段进度（{lanes.length} 条泳道）</div>
      {data.note && <div className="text-xs text-muted mb-4">{data.note}</div>}
      <div className="row" style={{ gap: 8, marginBottom: 8 }}><ViewEditToolbar S={S} label="时序元素" /></div>
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {Array.from({ length: scaleMax + 1 }, (_, t) => (
            <g key={t}>
              <line x1={xOf(t)} y1={headH} x2={xOf(t)} y2={H - 30} stroke="var(--color-border)" opacity={0.5} />
              <text x={xOf(t)} y={headH - 6} textAnchor="middle" fontSize="9" fill="var(--color-fg-2)">T+{t}</text>
            </g>
          ))}
          {lanes.map((lane, li) => {
            const y = top + li * rowH
            return (
              <g key={lane}>
                <rect x={2} y={y} width={labelW - 8} height={rowH - 8} rx={3} fill="var(--color-surface)" />
                <text x={8} y={y + 18} fontSize="10" fill="var(--color-fg)">{lane}</text>
                <line x1={labelW} y1={y + rowH / 2 - 4} x2={W - 12} y2={y + rowH / 2 - 4}
                  stroke="var(--color-border)" opacity={0.4} />
                {items.filter(it => it.lane === lane).map((it, k) => {
                  const rawIndex = items.indexOf(it)
                  const id = `item:${rawIndex}:${it.lane}:${it.start}`
                  const x0 = itemX(it, rawIndex)
                  const w = Math.max(10, xOf(it.end) - xOf(it.start))
                  return (
                    <g key={k} {...S.nodeId(id)} onDoubleClick={() => {
                      if (!S.editMode) return
                      S.setSelected(id)
                      const next = window.prompt('编辑阶段名称', S.lab(id, it.label))
                      if (next != null) S.g.rename(id, next.trim())
                    }}>
                      <rect x={x0} y={y + 2} width={w} height={rowH - 12} rx={4}
                        fill={S.col(id, colors[li % colors.length])}
                        opacity={0.88} stroke={S.selected === id ? 'var(--color-signal)' : 'none'} strokeWidth={2} />
                      <text x={x0 + 4} y={y + 16} fontSize="8" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(id, it.label).slice(0, 12)}</text>
                    </g>
                  )
                })}
              </g>
            )
          })}
          {milestones.map((m, i) => {
            const mx = mileX(m, i)
            const id = `mile:${i}:${m.at}`
            return (
              <g key={i} {...S.nodeId(id)}>
                <line x1={mx} y1={headH} x2={mx} y2={H - 26}
                  stroke="var(--color-signal)" strokeWidth={1.6} strokeDasharray="3 3" />
                <polygon points={`${mx},${headH} ${mx - 5},${headH - 8} ${mx + 5},${headH - 8}`}
                  fill="var(--color-signal)" />
                <text x={mx + 6} y={H - 10} fontSize="9" fill="var(--color-signal)" pointerEvents="none">{S.lab(id, m.label)}</text>
              </g>
            )
          })}
        </svg>
      </div>
      {S.editMode && <ViewEditPanel S={S} title="时序元素编辑" />}
    </div>
  )
}

export function StateView({ data, code = '', editable, reload }: { data: StateData } & ShapeProps) {
  const [playing, setPlaying] = useState(false)
  const [step, setStep] = useState(0)
  const W = 640, H = 300
  const states = data?.states || []
  const trs = data?.transitions || []
  const elements = useMemo<BaseNode[]>(() => states.map((s, i) => {
    const a = (i / Math.max(1, states.length)) * Math.PI * 2 - Math.PI / 2
    return { id: `s:${s.id}`, label: s.label, kind: s.initial ? 'initial' : s.final ? 'final' : 'state',
      x: W / 2 + Math.cos(a) * 210, y: H / 2 + Math.sin(a) * 110 }
  }), [states])
  const relations = useMemo<BaseEdge[]>(() => trs.map(t => ({
    source: `s:${t.from}`, target: `s:${t.to}`, relation: t.event, type: 'transition',
  })), [trs])
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations, W, H, title: '状态节点' })
  const activeTo = playing || step > 0 ? trs[(step - 1 + trs.length) % trs.length]?.to : null
  useEffect(() => {
    if (!playing) return
    const t = window.setInterval(() => setStep(s => (s + 1) % (trs.length + 1)), 1100)
    return () => window.clearInterval(t)
  }, [playing, trs.length])
  if (!data?.states || !data.transitions) return <Empty text="暂无状态机数据" />

  return (
    <div className="card">
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 状态机图（{states.length} 状态 / {trs.length} 转换）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停流转' : '播放流转'}
        </button>
        {!playing && <button className="btn btn-sm" onClick={() => setStep(s => (s + 1) % (trs.length + 1))}>触发事件</button>}
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
        <ViewEditToolbar S={S} label="状态节点" />
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
        {S.g.edges.map((l, i) => {
          const s = S.g.positions[l.source], e = S.g.positions[l.target]
          if (!s || !e) return null
          const active = activeTo === l.target.replace(/^s:/, '')
          const mx = (s.x + e.x) / 2, my = (s.y + e.y) / 2
          return (
            <g key={i}>
              <line x1={s.x} y1={s.y} x2={e.x} y2={e.y}
                stroke={active ? 'var(--color-signal)' : l.manual ? 'var(--color-accent)' : 'var(--color-border-strong)'}
                strokeWidth={active ? 2.6 : 1.3} opacity={active ? 1 : 0.55}
                strokeDasharray={l.manual ? '4 3' : undefined} />
              <text x={mx} y={my - 4} textAnchor="middle" fontSize="8"
                fill={active ? 'var(--color-signal)' : 'var(--color-fg-2)'}>{l.relation}</text>
            </g>
          )
        })}
        {S.g.nodes.map(n => {
          const p = S.g.positions[n.id] || { x: W / 2, y: H / 2 }
          const sid = n.id.replace(/^s:/, '')
          const src = states.find(s => s.id === sid)
          const active = activeTo === sid
          const fill = active ? 'var(--color-signal)' : S.col(n.id, 'var(--color-data-primary)')
          return (
            <g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {
              if (!S.editMode) return
              S.setSelected(n.id)
              const next = window.prompt('重命名状态', S.lab(n.id, n.label))
              if (next != null && next.trim()) S.g.rename(n.id, next.trim())
            }}>
              <circle cx={p.x} cy={p.y} r={S.sz(n.id, 21)} fill={fill}
                stroke={src?.initial ? 'var(--color-accent)' : src?.final ? 'var(--color-fg)' : S.selected === n.id ? 'var(--color-signal)' : 'none'}
                strokeWidth={src?.initial || src?.final || S.selected === n.id ? 2.5 : 0}
                opacity={0.96} />
              <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="10" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(n.id, n.label).slice(0, 7)}</text>
            </g>
          )
        })}
      </svg>
      {S.editMode && <ViewEditPanel S={S} title="状态节点编辑" />}
    </div>
  )
}

export function ERView({ data, code = '', editable, reload }: { data: ERData } & ShapeProps) {
  const W = 680, H = 380
  const entities = data?.entities || []
  const rels = data?.relations || []
  const elements = useMemo<BaseNode[]>(() => entities.map((e, i) => ({
    id: `e:${e.id}`, label: e.label, kind: 'entity',
    x: 150 + (i % 3) * 220, y: 90 + Math.floor(i / 3) * 190,
  })), [entities])
  const relations = useMemo<BaseEdge[]>(() => rels.map(r => ({
    source: `e:${r.from}`, target: `e:${r.to}`, relation: `${r.label} ${r.cardinality}`, type: 'relation',
  })), [rels])
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations, W, H, title: '实体节点' })
  if (!data?.entities || !data.relations) return <Empty text="暂无实体关系图数据" />

  return (
    <div className="card">
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 实体关系图（{entities.length} 实体 / {rels.length} 关系）</div>
      <div className="row" style={{ gap: 8, marginBottom: 8 }}><ViewEditToolbar S={S} label="实体节点" /></div>
      <div style={{ overflow: 'auto' }}>
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {S.g.edges.map((l, i) => {
            const s = S.g.positions[l.source], e = S.g.positions[l.target]
            if (!s || !e) return null
            return (
              <g key={i}>
                <line x1={s.x} y1={s.y} x2={e.x} y2={e.y}
                  stroke={l.manual ? 'var(--color-accent)' : 'var(--color-signal)'} strokeWidth={1.6} opacity={0.8}
                  strokeDasharray={l.manual ? '4 3' : undefined} />
                <text x={(s.x + e.x) / 2} y={(s.y + e.y) / 2 - 4} textAnchor="middle" fontSize="8"
                  fill="var(--color-signal)">{l.relation}</text>
              </g>
            )
          })}
          {S.g.nodes.map(n => {
            const p = S.g.positions[n.id] || { x: W / 2, y: H / 2 }
            const eid = n.id.replace(/^e:/, '')
            const src = entities.find(e => e.id === eid)
            const h = 26 + (src?.attrs.length || 0) * 16
            const x0 = p.x - 60, y0 = p.y - h / 2
            return (
              <g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {
                if (!S.editMode) return
                S.setSelected(n.id)
                const next = window.prompt('重命名实体', S.lab(n.id, n.label))
                if (next != null && next.trim()) S.g.rename(n.id, next.trim())
              }}>
                <rect x={x0} y={y0} width={120} height={h} rx={4}
                  fill={S.col(n.id, 'var(--color-surface)')} stroke={S.selected === n.id ? 'var(--color-signal)' : 'var(--color-data-primary)'} strokeWidth={S.selected === n.id ? 2.5 : 1.5} />
                <rect x={x0} y={y0} width={120} height={24} rx={4} fill="var(--color-data-primary)" />
                <text x={p.x} y={y0 + 16} textAnchor="middle" fontSize="10" fontWeight={600}
                  fill="var(--color-accent-on)" pointerEvents="none">{S.lab(n.id, n.label).slice(0, 9)}</text>
                {(src?.attrs || []).map((a, k) => (
                  <text key={k} x={x0 + 8} y={y0 + 40 + k * 16} fontSize="9" pointerEvents="none"
                    fill={a.pk ? 'var(--color-signal)' : 'var(--color-fg)'}>
                    {a.pk ? '◆ ' : '· '}{a.name} : {a.type}
                  </text>
                ))}
              </g>
            )
          })}
        </svg>
      </div>
      {S.editMode && <ViewEditPanel S={S} title="实体关系编辑" />}
    </div>
  )
}
