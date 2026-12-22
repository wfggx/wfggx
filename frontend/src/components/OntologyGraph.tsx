/** 本体图谱结构可视化：基础本体 L0（12 数据组 / R01~R37）与领域本体 L1（多维筛选）。
 *  数据完全来自后端真实本体图谱投影，节点可点击查看属性与来源，边按关系码可筛选。 */
import { useEffect, useMemo, useState } from 'react'
import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react'
import { Empty } from '@/components/ui'

export interface OntoNode {
  id: number
  code?: string | null
  labelZh?: string | null
  labelEn?: string | null
  dataGroup?: string | null
  groupZh?: string | null
  layer?: string | null
  elementType?: string | null
  elementTypeZh?: string | null
  domain?: string | null
  domainZh?: string | null
  semanticRole?: string | null
  standardTermCode?: string | null
  dm2RelationCode?: string | null
  sourceRef?: string | null
  frozen?: boolean
}

export interface OntoEdge {
  id?: number
  source: number
  target: number
  relationCode?: string | null
  relationZh?: string | null
  domainRange?: string | null
  implStatus?: string | null
  sourceRef?: string | null
}

type Pos = { x: number; y: number; r: number }

const BASE_W = 960
const BASE_H = 600
const TYPE_COLORS: Record<string, string> = {
  entity: 'var(--color-accent)',
  relation: 'var(--color-signal)',
  rule: 'var(--color-success)',
  axiom: 'var(--color-warn)',
  function: 'var(--color-info)',
  action: 'var(--color-accent-hover)',
  task: 'var(--color-signal)',
}

export default function OntologyGraph({ nodes, edges, mode, relationFilter }: {
  nodes: OntoNode[]; edges: OntoEdge[]; mode: 'foundation' | 'domain';
  relationFilter?: string | null
}) {
  const [selected, setSelected] = useState<number | null>(null)
  const [hover, setHover] = useState<number | null>(null)
  const [view, setView] = useState({ x: 0, y: 0, w: BASE_W, h: BASE_H })
  const [showL0Edges, setShowL0Edges] = useState(true)

  const layout = useMemo(() => {
    const pos: Record<number, Pos> = {}
    if (mode === 'foundation') {
      const cx = BASE_W / 2, cy = BASE_H / 2, r = 205
      nodes.forEach((n, i) => {
        const a = (i / Math.max(1, nodes.length)) * Math.PI * 2 - Math.PI / 2
        pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, r: 26 }
      })
      return pos
    }
    // 领域本体：按 DM2 12 数据组分簇，簇内环形排布
    const groups: Record<string, OntoNode[]> = {}
    nodes.forEach(n => {
      const g = n.dataGroup || '未分类'
      ;(groups[g] || (groups[g] = [])).push(n)
    })
    const keys = Object.keys(groups).sort()
    const clusterR = 205
    keys.forEach((key, gi) => {
      const a = (gi / Math.max(1, keys.length)) * Math.PI * 2 - Math.PI / 2
      const cx = keys.length === 1 ? BASE_W / 2 : BASE_W / 2 + Math.cos(a) * clusterR * 1.35
      const cy = keys.length === 1 ? BASE_H / 2 : BASE_H / 2 + Math.sin(a) * clusterR * 0.9
      const arr = groups[key]
      const innerR = keys.length === 1
        ? Math.min(175, 52 + Math.sqrt(arr.length) * 20)
        : Math.min(95, 20 + Math.sqrt(arr.length) * 14)
      arr.forEach((n, i) => {
        const ang = (i / Math.max(1, arr.length)) * Math.PI * 2
        const rr = arr.length === 1 ? 0 : innerR * (0.45 + 0.55 * ((i % 3) / 2))
        pos[n.id] = {
          x: cx + Math.cos(ang) * rr,
          y: cy + Math.sin(ang) * rr,
          r: arr.length > 60 ? 4 : arr.length > 20 ? 5.5 : 7,
        }
      })
    })
    return pos
  }, [nodes, mode])

  useEffect(() => { setView({ x: 0, y: 0, w: BASE_W, h: BASE_H }) }, [mode, nodes.length])
  useEffect(() => { setSelected(null) }, [mode])

  const visibleEdges = useMemo(() => {
    const kept = edges.filter(e => posOf(e.source) && posOf(e.target))
    if (mode === 'foundation' && !relationFilter) {
      // 未筛选关系码：按 (source,target) 聚合真实骨架边，防止 322 条边糊成一团
      const agg = new Map<string, { source: number; target: number; codes: Set<string>; n: number }>()
      kept.forEach(e => {
        const k = `${e.source}-${e.target}`
        const cur = agg.get(k) || { source: e.source, target: e.target, codes: new Set(), n: 0 }
        if (e.relationCode) cur.codes.add(e.relationCode)
        cur.n += 1
        agg.set(k, cur)
      })
      return [...agg.values()].map((a, i) => ({
        id: -i - 1, source: a.source, target: a.target,
        label: `${[...a.codes].slice(0, 3).join('/')}${a.codes.size > 3 ? `+${a.codes.size - 3}` : ''}`,
        count: a.n, implStatus: 'aggregated', relationCode: [...a.codes].join(','), relationZh: '',
      }))
    }
    return kept.slice(0, 400).map(e => ({
      ...e, label: e.relationCode || '', count: 1,
    }))
    function posOf(id: number) { return layout[id] }
  }, [edges, layout, mode, relationFilter])

  const displayEdges = useMemo(() => mode === 'domain' && !showL0Edges
    ? visibleEdges.filter(e => layout[e.source] && layout[e.target] &&
        nodes.find(n => n.id === e.source)?.layer !== 'L0' &&
        nodes.find(n => n.id === e.target)?.layer !== 'L0')
    : visibleEdges, [visibleEdges, mode, showL0Edges, layout, nodes])

  const sel = nodes.find(n => n.id === selected) || null
  const focus = selected ?? hover
  const degree: Record<number, number> = {}
  edges.forEach(e => { degree[e.source] = (degree[e.source] || 0) + 1; degree[e.target] = (degree[e.target] || 0) + 1 })

  function zoom(factor: number) {
    setView(v => {
      const w = Math.max(240, Math.min(BASE_W * 2, v.w * factor))
      return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - w * (v.h / v.w)) / 2, w, h: w * (v.h / v.w) }
    })
  }

  if (nodes.length === 0) return <Empty text="当前筛选条件下没有本体节点" />

  return (
    <div className="ontograph">
      <div className="ontograph-bar">
        <span className="ontograph-stat">节点 <b>{nodes.length}</b> · 关系边 <b>{displayEdges.length}</b></span>
        {mode === 'domain' && (
          <label className="ontograph-check">
            <input type="checkbox" checked={showL0Edges} onChange={e => setShowL0Edges(e.target.checked)} />
            显示 L0 底座边
          </label>
        )}
        <span className="ontograph-legend">
          {Object.entries(TYPE_COLORS).slice(0, 7).map(([k, color]) => (
            <span key={k}><i style={{ background: color }} />{k}</span>
          ))}
        </span>
        <span className="ontograph-tools">
          <button className="btn btn-sm" title="放大" onClick={() => zoom(0.8)}><ZoomIn size={13} /></button>
          <button className="btn btn-sm" title="缩小" onClick={() => zoom(1.25)}><ZoomOut size={13} /></button>
          <button className="btn btn-sm" title="适应画布" onClick={() => setView({ x: 0, y: 0, w: BASE_W, h: BASE_H })}>
            <Maximize2 size={13} />
          </button>
        </span>
      </div>
      <div className="ontograph-stage">
        <svg viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`} className="ontograph-svg" role="img">
          <defs>
            <radialGradient id="og-halo" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.10" />
              <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect x="0" y="0" width={BASE_W} height={BASE_H} fill="var(--color-surface-muted)" />
          <circle cx={BASE_W / 2} cy={BASE_H / 2} r={BASE_H * 0.47} fill="url(#og-halo)" />
          {mode === 'foundation' && (
            <circle cx={BASE_W / 2} cy={BASE_H / 2} r={205} fill="none"
              stroke="var(--color-border)" strokeDasharray="4 6" strokeWidth="1" />
          )}
          {displayEdges.map(e => {
            const a = layout[e.source], b = layout[e.target]
            if (!a || !b) return null
            const active = focus == null || focus === e.source || focus === e.target
            const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2
            const dx = b.x - a.x, dy = b.y - a.y
            const len = Math.max(1, Math.hypot(dx, dy))
            const cx = mx - (dy / len) * Math.min(40, len * 0.16)
            const cy = my + (dx / len) * Math.min(40, len * 0.16)
            return (
              <g key={e.id} opacity={active ? (mode === 'foundation' ? 0.5 : 0.32) : 0.06}>
                <title>{`${e.relationCode || ''} ${e.relationZh || ''} · ${e.count || 1} 条真实边`}</title>
                <path d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${b.x} ${b.y}`} fill="none"
                  stroke="var(--color-accent)" strokeWidth={mode === 'foundation' ? Math.min(2.6, 0.8 + (e.count || 1) * 0.12) : 0.85} />
                {mode === 'foundation' && e.label && focus != null && active && (
                  <text x={cx} y={cy} textAnchor="middle" fontSize="9"
                    fontFamily="var(--font-mono)" fill="var(--color-meta)">{e.label}</text>
                )}
              </g>
            )
          })}
          {nodes.map(n => {
            const p = layout[n.id]
            if (!p) return null
            const color = TYPE_COLORS[n.elementType || 'entity'] || 'var(--color-accent)'
            const isSel = selected === n.id
            const isHover = hover === n.id
            return (
              <g key={n.id} transform={`translate(${p.x},${p.y})`}
                style={{ cursor: 'pointer' }}
                onClick={() => setSelected(isSel ? null : n.id)}
                onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)}>
                {(isSel || isHover) && (
                  <circle r={p.r + 7} fill="none" stroke={color} strokeWidth="1.2" opacity="0.6" />
                )}
                <circle r={p.r} fill="var(--color-surface-raised)" stroke={color}
                  strokeWidth={isSel ? 2.6 : mode === 'foundation' ? 1.8 : 1.1} />
                <circle r={Math.max(2, p.r * 0.32)} fill={color} opacity="0.85" />
                {mode === 'foundation' && (
                  <>
                    <text y={p.r + 16} textAnchor="middle" fontSize="12" fontWeight="600"
                      fill="var(--color-fg)">{n.groupZh || n.labelZh}</text>
                    <text y={p.r + 30} textAnchor="middle" fontSize="9"
                      fontFamily="var(--font-mono)" fill="var(--color-meta)">{n.code}</text>
                  </>
                )}
                {(isSel || isHover || (mode === 'domain' && nodes.length <= 40)) && mode === 'domain' && (
                  <text y={-p.r - 8} textAnchor="middle" fontSize="11" fontWeight="600"
                    fill="var(--color-fg)">{String(n.labelZh || '').slice(0, 22)}</text>
                )}
              </g>
            )
          })}
        </svg>
      </div>
      {sel && (
        <div className="ontograph-detail">
          <div className="spread">
            <b>{sel.labelZh || sel.code}</b>
            <span className="badge badge-info">{sel.layer === 'L0' ? 'L0 冻结基础本体' : `${sel.layer} ${sel.elementTypeZh || sel.elementType}`}</span>
          </div>
          <div className="ontograph-detail-grid">
            <div><span>编码</span><span className="mono">{sel.code || sel.standardTermCode || '—'}</span></div>
            <div><span>英文名</span><span>{sel.labelEn || '—'}</span></div>
            <div><span>DM2 数据组</span><span>{sel.groupZh || sel.dataGroup || '—'}</span></div>
            <div><span>领域来源</span><span>{sel.domainZh || '—'}</span></div>
            <div><span>语义角色</span><span className="mono">{sel.semanticRole || '—'}</span></div>
            <div><span>关联边数</span><span className="mono">{degree[sel.id] || 0}</span></div>
            <div><span>DM2 关系码</span><span className="mono">{sel.dm2RelationCode || '—'}</span></div>
            <div><span>来源依据</span><span>{sel.sourceRef || '—'}</span></div>
          </div>
        </div>
      )}
    </div>
  )
}
