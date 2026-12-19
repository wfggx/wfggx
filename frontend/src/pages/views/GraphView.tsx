/** 可编辑图视图：拖动节点、编辑标签、增删关系、流程动态流转。 */
import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import { Play, Pause, Save, RotateCcw, Link2, Trash2, Pencil } from 'lucide-react'
import { Empty, useToast } from '@/components/ui'
import { viewsApi, type ViewEdits } from '@/lib/api'
import { MODE_LABEL, FLOW_MODES, type GraphData } from './shared'

export function GraphView({ data, code, mode, editable, edits, reload }: {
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
    const fixed = data.nodes.filter(n => n.x != null && n.y != null)
    fixed.forEach(n => { pos[n.id] = { x: n.x as number, y: n.y as number } })
    const rest = data.nodes.filter(n => n.x == null || n.y == null)
    if (mode === 'org' || mode === 'tree') {
      const layers: Record<string, typeof rest> = {}
      rest.forEach(n => {
        const k = n.layer || (n as unknown as { level?: string }).level || 'L0'
        ;(layers[k] || (layers[k] = [])).push(n)
      })
      const keys = Object.keys(layers).sort()
      keys.forEach((k, li) => {
        const arr = layers[k]
        const y = 50 + li * ((H - 90) / Math.max(1, keys.length - 1))
        arr.forEach((n, i) => {
          const x = W / 2 + (i - (arr.length - 1) / 2) * Math.min(90, (W - 80) / Math.max(1, arr.length))
          pos[n.id] = { x, y }
        })
      })
    } else if (mode === 'flow') {
      const perRow = Math.max(3, Math.floor((W - 60) / 96))
      rest.forEach((n, i) => {
        const row = Math.floor(i / perRow), col = i % perRow
        const inRow = Math.min(perRow, rest.length - row * perRow)
        pos[n.id] = { x: W / 2 + (col - (inRow - 1) / 2) * 92, y: 60 + row * 96 }
      })
    } else {
      const total = rest.length || 1
      rest.forEach((n, i) => {
        const a = (i / total) * Math.PI * 2
        const r = Math.min(W, H) * 0.38
        pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
      })
    }
    setPositions(pos)
    setExtraNodes([]); setExtraLinks([]); setRemovedNodes([])
    setLabels({}); setSelected(null); setStep(0); setPlaying(false)
  }, [data, mode])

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
        <span className="badge badge-info">布局：{MODE_LABEL[mode] || data.layout}</span>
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
