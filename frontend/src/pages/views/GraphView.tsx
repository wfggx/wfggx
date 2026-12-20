/** 可编辑图视图：拖动节点、编辑标签、增删关系、调整大小/颜色、流程动态流转。
 *  节点交互复用 graphNode 共享组件，与全要素语义网一致。 */
import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import { Play, Pause, RotateCcw } from 'lucide-react'
import { Empty, useToast } from '@/components/ui'
import { viewsApi, type ViewEdits } from '@/lib/api'
import { useNodeDrag } from '@/components/graphNode/useNodeDrag'
import { useGraphEdits } from '@/components/graphNode/useGraphEdits'
import GraphNode from '@/components/graphNode/GraphNode'
import GraphFx from '@/components/graphNode/GraphFx'
import NodeEditPanel from '@/components/graphNode/NodeEditPanel'
import { MODE_LABEL, FLOW_MODES, type GraphData } from './shared'

export function GraphView({ data, code, mode, editable, edits, reload }: {
  data: GraphData; code: string; mode: string; editable?: boolean;
  edits?: ViewEdits; reload: () => void
}) {
  const toast = useToast()
  const W = 640, H = 420
  const svgRef = useRef<SVGSVGElement | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [editMode, setEditMode] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [step, setStep] = useState(0)
  const [speed, setSpeed] = useState(1200)

  const baseNodes = useMemo(() => data.nodes.map(n => ({
    id: n.id, label: n.label, kind: n.kind, group: n.group, x: n.x, y: n.y, manual: n.manual,
  })), [data.nodes])
  const baseEdges = useMemo(() => data.links, [data.links])

  // 布局：固定坐标优先；否则按 mode 计算初始位置
  const layoutPos = useMemo(() => {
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
        pos[n.id] = { x: W / 2 + Math.cos(a) * r, y: H / 2 + Math.sin(a) * r }
      })
    }
    return pos
  }, [data.nodes, mode])

  const initialEdits = useRef<ViewEdits>(edits || { nodes: [], edges: [] })
  const g = useGraphEdits(baseNodes, baseEdges, {
    load: async () => initialEdits.current,
    save: body => viewsApi.saveEdits(code, body),
    reset: () => viewsApi.resetEdits(code),
  }, layoutPos)

  const nodeDrag = useNodeDrag({
    svgRef, viewBox: { x: 0, y: 0, w: W, h: H }, positions: g.positions,
    setPositions: g.setPositions, enabled: editMode,
    bounds: { w: W, h: H, pad: 10 },
    onNodePointerDown: id => setSelected(id),
  })

  const flowOrder = useMemo(() => {
    const indeg: Record<string, number> = {}
    g.nodes.forEach(n => { indeg[n.id] = 0 })
    g.edges.forEach(l => { if (indeg[l.target] != null) indeg[l.target]++ })
    const queue = g.nodes.filter(n => indeg[n.id] === 0).map(n => n.id)
    const out: string[] = []
    while (queue.length) {
      const id = queue.shift() as string
      out.push(id)
      g.edges.filter(l => l.source === id).forEach(l => {
        if (indeg[l.target] != null && --indeg[l.target] === 0) queue.push(l.target)
      })
    }
    g.nodes.forEach(n => { if (!out.includes(n.id)) out.push(n.id) })
    return out
  }, [g.nodes, g.edges])
  const isFlow = FLOW_MODES.has(mode)
  const current = isFlow ? flowOrder[step % Math.max(1, flowOrder.length)] : null

  useEffect(() => {
    if (!playing || !isFlow) return
    const timer = window.setInterval(
      () => setStep(s => (s + 1) % Math.max(1, flowOrder.length)), speed
    )
    return () => window.clearInterval(timer)
  }, [playing, isFlow, speed, flowOrder.length])

  function onDragDown(e: ReactPointerEvent<SVGSVGElement>) { nodeDrag.handlers.onPointerDown(e) }
  function onDragMove(e: ReactPointerEvent<SVGSVGElement>) { nodeDrag.handlers.onPointerMove(e) }
  function onDragUp(e: ReactPointerEvent<SVGSVGElement>) { nodeDrag.handlers.onPointerUp(e) }

  async function save() {
    try { await g.save(); toast('视图修订已保存', 'success'); reload() }
    catch (e) { toast((e as Error).message, 'error') }
  }
  async function reset() {
    try { await g.reset(); toast('已恢复原始投影', 'success'); reload() }
    catch (e) { toast((e as Error).message, 'error') }
  }

  if (g.nodes.length === 0) return <Empty text="该视图暂无可展示的图数据" />

  const done = new Set(flowOrder.slice(0, step % Math.max(1, flowOrder.length)))
  return (
    <div className="stack">
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <span className="badge badge-info">布局：{MODE_LABEL[mode] || data.layout}</span>
        <span className="text-sm text-muted">{g.nodes.length} 节点 / {g.edges.length} 关系</span>
        {data.edited && <span className="badge badge-warn">已人工修订</span>}
        {isFlow && (
          <>
            <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
              {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停' : '播放流转'}
            </button>
            <select className="select" style={{ width: 92 }} value={speed}
              onChange={e => setSpeed(Number(e.target.value))} aria-label="流转速度">
              <option value={2000}>慢速</option><option value={1200}>中速</option><option value={600}>快速</option>
            </select>
            <span className="badge badge-ok">
              步骤 {(step % Math.max(1, flowOrder.length)) + 1}/{flowOrder.length}
              {current && ` · ${g.labels[current] || g.nodeMap[current]?.label || current}`}
            </span>
          </>
        )}
        {editable && (
          <>
            <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`}
              onClick={() => setEditMode(v => !v)}>
              {editMode ? '退出编辑' : '编辑节点关系'}
            </button>
            <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 恢复原始投影</button>
          </>
        )}
      </div>

      <svg ref={svgRef} className="kg-canvas" viewBox={`0 0 ${W} ${H}`}
        onPointerDown={onDragDown} onPointerMove={onDragMove} onPointerUp={onDragUp} onPointerCancel={onDragUp}
        style={{ width: '100%',
          borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: editMode ? 'grab' : 'default' }}>
        <GraphFx />
        <defs>
          <pattern id="kg-grid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--color-border)" strokeWidth="0.6" opacity="0.5" />
          </pattern>
          <pattern id="kg-grid-major" width="200" height="200" patternUnits="userSpaceOnUse">
            <rect width="200" height="200" fill="url(#kg-grid)" />
            <path d="M 200 0 L 0 0 0 200" fill="none" stroke="var(--color-border-strong)" strokeWidth="1" opacity="0.5" />
          </pattern>
          <radialGradient id="kg-halo" cx="50%" cy="48%" r="62%">
            <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.12" />
            <stop offset="55%" stopColor="var(--color-accent)" stopOpacity="0.035" />
            <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="kg-scan" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0" />
            <stop offset="70%" stopColor="var(--color-accent)" stopOpacity="0.05" />
            <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0.22" />
          </linearGradient>
        </defs>
        <rect x={0} y={0} width={W} height={H} fill="url(#kg-grid-major)" pointerEvents="none" />
        <rect x={0} y={0} width={W} height={H} fill="url(#kg-halo)" pointerEvents="none" />
        <rect className="kg-scanline" x={0} y={0} width={W} height={H * 0.16}
          fill="url(#kg-scan)" pointerEvents="none" style={{ ['--scan-dist' as string]: `${H}px` }} />
        {g.edges.map((l, i) => {
          const s = g.positions[l.source], t = g.positions[l.target]
          if (!s || !t || !g.nodeMap[l.source] || !g.nodeMap[l.target]) return null
          const active = current && (l.target === current || l.source === current)
          const taskLink = l.relation === 'subtask_of' || l.relation === 'instance_of_task' || !!l.manual
          return <line key={i} className={`${taskLink ? 'kg-edge-flow' : ''}${active ? ' kg-edge-glow' : ''}`}
            x1={s.x} y1={s.y} x2={t.x} y2={t.y}
            stroke={active || l.manual ? 'var(--color-signal)' : taskLink ? 'var(--color-signal)' : 'var(--color-border-strong)'}
            strokeWidth={active ? 3 : taskLink ? 1.8 : 1.2}
            opacity={active ? 1 : taskLink ? 0.75 : 0.5}
            strokeDasharray={l.manual ? '4 3' : undefined} />
        })}
        {g.nodes.map(n => {
          const p = g.positions[n.id] || { x: W / 2, y: H / 2 }
          const isCurrent = current === n.id
          const c = g.colors[n.id] || (n.kind === 'task' ? 'var(--color-signal)'
            : n.manual ? 'var(--color-accent)' : 'var(--color-data-primary)')
          return (
            <GraphNode key={n.id}
              node={{
                id: n.id, label: g.labels[n.id] ?? n.label, x: p.x, y: p.y,
                r: g.sizes[n.id] ?? (n.manual ? 11 : 12), color: c,
                kind: n.kind, selected: selected === n.id, active: isCurrent,
                dimmed: !!isFlow && done.has(n.id) && !isCurrent,
                manual: !!n.manual, labelPos: 'center',
                showLabel: true, labelColor: 'var(--color-accent-on)',
              }}
              onDoubleClick={id => {
                if (!editMode) return
                setSelected(id)
                const cur = g.labels[id] ?? g.nodeMap[id]?.label ?? ''
                const next = window.prompt('重命名节点', cur)
                if (next != null && next.trim()) g.rename(id, next.trim())
              }} />
          )
        })}
      </svg>

      {data.groups && (
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          {data.groups.map(gp => <span key={gp.name} className="badge">{gp.name} · {gp.count}</span>)}
        </div>
      )}

      {editMode && editable && (
        <NodeEditPanel
          nodes={g.nodes.map(n => ({ id: n.id, label: n.label, kind: n.kind, manual: !!n.manual }))}
          selected={selected}
          labels={g.labels} sizes={g.sizes} colors={g.colors}
          onRename={g.rename} onResize={g.resize} onRecolor={g.recolor}
          onAddNode={label => { const id = g.addNode(label); if (id) setSelected(id) }}
          onRemoveNode={id => { g.removeNode(id); setSelected(null) }}
          onAddLink={(s, t) => { if (!g.addEdge(s, t)) toast('关系已存在或端点无效', 'error') }}
          onRemoveLink={g.removeEdge}
          links={g.edges}
          onSave={save} onReset={reset} saving={g.saving}
          title="节点关系编辑"
        />
      )}
    </div>
  )
}
