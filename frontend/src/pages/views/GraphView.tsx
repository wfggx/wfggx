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
  const BASE_W = 640, BASE_H = 420
  const VIEW_H = 520 // 画布显示高度（px），viewBox 在此区域内缩放/平移
  const svgRef = useRef<SVGSVGElement | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [editMode, setEditMode] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [step, setStep] = useState(0)
  const [speed, setSpeed] = useState(1200)
  // 缩放/平移：viewBox = [x, y, w, h]，默认 fit 到全部内容
  const [view, setView] = useState({ x: 0, y: 0, w: BASE_W, h: BASE_H })
  const viewRef = useRef(view); viewRef.current = view
  const zoomRef = useRef<(factor: number, cx?: number, cy?: number) => void>(() => {})
  const pan = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  const [panning, setPanning] = useState(false)

  const baseNodes = useMemo(() => data.nodes.map(n => ({
    id: n.id, label: n.label, kind: n.kind, group: n.group, x: n.x, y: n.y, manual: n.manual,
  })), [data.nodes])
  const baseEdges = useMemo(() => data.links, [data.links])

  // 布局：固定坐标优先；否则按 mode 计算初始位置。
  // 画布尺寸随节点数自适应（尤其 flow：132 节点不再挤在 420 高度内），返回内容与边界。
  const layout = useMemo(() => {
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
      const rowH = 96
      keys.forEach((k, li) => {
        const arr = layers[k]
        const y = 56 + li * rowH
        arr.forEach((n, i) => {
          const x = BASE_W / 2 + (i - (arr.length - 1) / 2) * Math.min(92, (BASE_W - 80) / Math.max(1, arr.length))
          pos[n.id] = { x, y }
        })
      })
    } else if (mode === 'flow') {
      const perRow = Math.max(3, Math.floor((BASE_W - 60) / 96))
      rest.forEach((n, i) => {
        const row = Math.floor(i / perRow), col = i % perRow
        const inRow = Math.min(perRow, rest.length - row * perRow)
        pos[n.id] = { x: BASE_W / 2 + (col - (inRow - 1) / 2) * 92, y: 60 + row * 96 }
      })
    } else {
      const total = rest.length || 1
      const r = Math.max(150, Math.min(BASE_W, BASE_H) * 0.42)
      rest.forEach((n, i) => {
        const a = (i / total) * Math.PI * 2
        pos[n.id] = { x: BASE_W / 2 + Math.cos(a) * r, y: BASE_H / 2 + Math.sin(a) * r }
      })
    }
    // 内容边界：覆盖所有节点 + 边距，作为 fit 与拖拽边界
    let contentW = BASE_W, contentH = BASE_H
    Object.values(pos).forEach(p => {
      contentW = Math.max(contentW, p.x + 90)
      contentH = Math.max(contentH, p.y + 90)
    })
    return { pos, contentW, contentH }
  }, [data.nodes, mode])
  const layoutPos = layout.pos
  const contentW = layout.contentW, contentH = layout.contentH

  const initialEdits = useRef<ViewEdits>(edits || { nodes: [], edges: [] })
  const g = useGraphEdits(baseNodes, baseEdges, {
    load: async () => initialEdits.current,
    save: body => viewsApi.saveEdits(code, body),
    reset: () => viewsApi.resetEdits(code),
  }, layoutPos)

  const nodeDrag = useNodeDrag({
    svgRef, viewBox: view, positions: g.positions,
    setPositions: g.setPositions, enabled: editMode,
    bounds: { w: contentW, h: contentH, pad: 10 },
    onNodePointerDown: id => setSelected(id),
  })

  // ---- 缩放 / 平移 / 适应画布 ----
  function fitView() { setView({ x: 0, y: 0, w: contentW, h: contentH }) }
  function zoom(factor: number, cx?: number, cy?: number) {
    setView(v => {
      const aspect = contentH / contentW
      const nw = Math.max(120, Math.min(contentW * 2, v.w * factor))
      const nh = nw * aspect
      const ax = cx ?? v.x + v.w / 2, ay = cy ?? v.y + v.h / 2
      return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y) * (nh / v.h), w: nw, h: nh }
    })
  }
  zoomRef.current = zoom
  // 布局尺寸变化时自动 fit，保证节点增减后仍完整可见
  useEffect(() => { fitView() }, [contentW, contentH])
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
  }, [contentW, contentH])

  // 节点拖动优先，否则画布平移
  function onPointerDown(e: ReactPointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return
    const id = nodeDrag.nodeIdFrom(e)
    if (id) {
      nodeDrag.handlers.onPointerDown(e)
      if (editMode) return
    }
    pan.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, vw: view.w, vh: view.h, moved: false }
  }
  function onPointerMove(e: ReactPointerEvent<SVGSVGElement>) {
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
  function onPointerUp(e: ReactPointerEvent<SVGSVGElement>) {
    if (nodeDrag.isDragging() || nodeDrag.hasTap()) nodeDrag.handlers.onPointerUp(e)
    const d = pan.current
    if (d?.moved && e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    pan.current = null
    setPanning(false)
  }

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
        <span className="row" style={{ gap: 4, marginLeft: 'auto' }} title="滚轮缩放 / 拖动空白处平移">
          <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
          <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
          <button className="btn btn-sm" onClick={fitView} title="适应画布">适应画布</button>
          <span className="badge" title="当前画布缩放比例（适应画布=100%）">{Math.round(contentW / view.w * 100)}%</span>
        </span>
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

      <svg ref={svgRef} className="kg-canvas" viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp}
        style={{ width: '100%', height: VIEW_H,
          borderRadius: 'var(--radius-md)', touchAction: 'none',
          cursor: panning ? 'grabbing' : editMode ? 'grab' : 'default' }}>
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
        <rect x={0} y={0} width={contentW} height={contentH} fill="url(#kg-grid-major)" pointerEvents="none" />
        <rect x={0} y={0} width={contentW} height={contentH} fill="url(#kg-halo)" pointerEvents="none" />
        <rect className="kg-scanline" x={0} y={0} width={contentW} height={contentH * 0.16}
          fill="url(#kg-scan)" pointerEvents="none" style={{ ['--scan-dist' as string]: `${contentH}px` }} />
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
          const p = g.positions[n.id] || { x: contentW / 2, y: contentH / 2 }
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
          viewCode={code} labelEns={g.labelEns} definitions={g.definitions}
          onSetLabelEn={g.setLabelEn} onSetDefinition={g.setDefinition}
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
