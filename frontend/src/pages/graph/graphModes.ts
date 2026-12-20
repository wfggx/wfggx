/** 知识大脑图谱展示形式：5 种布局（地形 / 力导向 / 分簇社区 / 同心圆 / 环形弦图）。
 *  纯函数，无 React 依赖；仅计算坐标，编辑/校核/回写由 useGraphEdits 统一处理。 */
import type { GEdge } from './graphLayout'

export type ModeKey = 'terrain' | 'force' | 'community' | 'radial' | 'chord'
export type ModePos = { x: number; y: number; r: number; gx?: number; gy?: number }

export const MODE_OPTIONS: [ModeKey, string, string][] = [
  ['terrain', '星图地形', '等距网格 · 高度起伏'],
  ['force', '力导向网络', '中心辐射 · 斥力散开'],
  ['community', '分簇社区', '同类聚集 · 簇间关联'],
  ['radial', '同心圆地图', '中心主题 · 逐层放射'],
  ['chord', '环形弦图', '环周节点 · 内部弦连'],
]

const GOLDEN = Math.PI * (3 - Math.sqrt(5))

function degrees(nodes: { id: string }[], edges: { source: string; target: string }[]) {
  const deg: Record<string, number> = {}
  nodes.forEach(n => { deg[n.id] = 0 })
  edges.forEach(e => {
    if (deg[e.source] != null) deg[e.source]++
    if (deg[e.target] != null) deg[e.target]++
  })
  return deg
}

/** 布局所需的最小节点结构（GNode / BaseNode 均满足）。 */
type LayoutNode = { id: string; kind?: string; label?: string; layer?: string }

/** 计算某种模式下的节点坐标。rootId 仅用于同心圆的聚焦中心。 */
export function layoutMode(mode: ModeKey, nodes: LayoutNode[], edges: GEdge[], w: number, h: number,
                           rootId?: string): Record<string, ModePos> {
  const deg = degrees(nodes, edges)
  const maxDeg = Math.max(1, ...Object.values(deg))
  const out: Record<string, ModePos> = {}
  const cx = w / 2, cy = h / 2
  const radiusOf = (id: string) => 4 + Math.sqrt(deg[id] || 0) * 2.1

  if (mode === 'terrain') {
    // 等距投影：平方根螺旋铺开，按度数抬升高度形成"山峰"
    const COS = Math.cos(Math.PI / 6), SIN = Math.sin(Math.PI / 6)
    const sorted = [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))
    const spread = Math.min(w, h) * 0.46
    const maxR = Math.sqrt(Math.max(1, sorted.length))
    sorted.forEach((n, i) => {
      const radius = Math.sqrt(i + 0.6) / maxR * spread
      const a = i * GOLDEN + 0.4
      const px = Math.cos(a) * radius, py = Math.sin(a) * radius
      const gx = w / 2 + (px - py) * COS
      const gy = h * 0.66 + (px + py) * SIN
      const z = Math.pow((deg[n.id] || 0) / maxDeg, 0.7) * (h * 0.26)
      out[n.id] = { x: gx, y: gy - z, gx, gy, r: radiusOf(n.id) }
    })
    return out
  }

  if (mode === 'force') {
    // 简化力导向：节点斥力 + 边引力 + 中心引力，迭代收敛后归一化到画布
    const n = nodes.length
    if (!n) return out
    const p = nodes.map((_, i) => ({
      x: cx + Math.cos(i * GOLDEN) * Math.sqrt((i + 0.5) / n) * w * 0.4,
      y: cy + Math.sin(i * GOLDEN) * Math.sqrt((i + 0.5) / n) * h * 0.4, vx: 0, vy: 0,
    }))
    const idx: Record<string, number> = {}
    nodes.forEach((nd, i) => { idx[nd.id] = i })
    const step = Math.max(1, Math.ceil(n / 160))
    for (let it = 0; it < 64; it++) {
      for (let i = 0; i < n; i++) {
        for (let j = i + step; j < n; j += step) {
          const dx = p[i].x - p[j].x, dy = p[i].y - p[j].y
          const d2 = dx * dx + dy * dy + 1, d = Math.sqrt(d2)
          if (d > 170) continue
          const f = 480 / d2
          p[i].vx += dx / d * f; p[i].vy += dy / d * f
          p[j].vx -= dx / d * f; p[j].vy -= dy / d * f
        }
      }
      edges.forEach(e => {
        const a = idx[e.source], b = idx[e.target]
        if (a == null || b == null) return
        const dx = p[b].x - p[a].x, dy = p[b].y - p[a].y
        const d = Math.sqrt(dx * dx + dy * dy) + 1
        const f = (d - 46) * 0.006
        p[a].vx += dx / d * f; p[a].vy += dy / d * f
        p[b].vx -= dx / d * f; p[b].vy -= dy / d * f
      })
      for (let i = 0; i < n; i++) {
        p[i].vx += (cx - p[i].x) * 0.0007
        p[i].vy += (cy - p[i].y) * 0.0007
        p[i].x += Math.max(-7, Math.min(7, p[i].vx))
        p[i].y += Math.max(-7, Math.min(7, p[i].vy))
        p[i].vx *= 0.82; p[i].vy *= 0.82
      }
    }
    const xs = p.map(q => q.x), ys = p.map(q => q.y)
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys)
    const sx = (w * 0.86) / Math.max(1, maxX - minX), sy = (h * 0.84) / Math.max(1, maxY - minY)
    nodes.forEach((nd, i) => {
      out[nd.id] = { x: w * 0.07 + (p[i].x - minX) * sx, y: h * 0.08 + (p[i].y - minY) * sy, r: radiusOf(nd.id) }
    })
    return out
  }

  if (mode === 'community') {
    // 按 kind 分簇，每簇一个中心，簇内黄金角散布
    const groups: Record<string, LayoutNode[]> = {}
    nodes.forEach(n => { const k = n.kind || 'other'; (groups[k] || (groups[k] = [])).push(n) })
    const keys = Object.keys(groups)
    const order = ['ontology', 'task', 'instance', 'term'].filter(k => keys.includes(k))
    const rest = keys.filter(k => !order.includes(k))
    const ordered = [...order, ...rest]
    ordered.forEach((k, ki) => {
      const arr = groups[k]
      const a = (ki / ordered.length) * Math.PI * 2 - 0.5
      const cr = Math.min(w, h) * 0.30
      const ccx = cx + Math.cos(a) * cr, ccy = cy + Math.sin(a) * cr
      const localR = Math.min(w, h) * Math.min(0.16, 0.045 + arr.length * 0.0014)
      arr.forEach((n, i) => {
        const aa = i * GOLDEN, rr = Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * localR
        out[n.id] = { x: ccx + Math.cos(aa) * rr, y: ccy + Math.sin(aa) * rr, r: radiusOf(n.id) }
      })
    })
    return out
  }

  if (mode === 'radial') {
    // BFS 分层的同心圆：中心主题 → 大类 → 子类，逐层放射
    const adj: Record<string, string[]> = {}
    edges.forEach(e => {
      (adj[e.source] || (adj[e.source] = [])).push(e.target)
      ;(adj[e.target] || (adj[e.target] = [])).push(e.source)
    })
    const root = (rootId && nodes.some(n => n.id === rootId)) ? rootId
      : [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))[0]?.id
    const dist: Record<string, number> = root ? { [root]: 0 } : {}
    const queue = root ? [root] : []
    while (queue.length) {
      const cur = queue.shift() as string
      for (const nx of adj[cur] || []) {
        if (dist[nx] == null) { dist[nx] = dist[cur] + 1; queue.push(nx) }
      }
    }
    const maxD = Math.max(1, ...Object.values(dist))
    const rings: Record<number, LayoutNode[]> = {}
    nodes.forEach(n => { const d = dist[n.id] ?? maxD; (rings[d] || (rings[d] = [])).push(n) })
    Object.entries(rings).forEach(([dk, arr]) => {
      const d = Number(dk)
      const rr = Math.min(w, h) * (d / maxD) * 0.40
      arr.forEach((n, i) => {
        const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + d * 0.4
        out[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr, r: radiusOf(n.id) }
      })
    })
    return out
  }

  // chord：环周节点，内部贝塞尔弦连（弦的绘制在页面层处理）
  const sorted = [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))
  const R = Math.min(w, h) * 0.40
  sorted.forEach((n, i) => {
    const a = (i / Math.max(1, sorted.length)) * Math.PI * 2 - Math.PI / 2
    out[n.id] = { x: cx + Math.cos(a) * R, y: cy + Math.sin(a) * R, r: 5 + Math.sqrt(deg[n.id] || 0) * 2.2 }
  })
  return out
}
