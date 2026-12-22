/** 知识大脑图谱展示形式：5 种布局（地形 / 力导向 / 分簇社区 / 同心圆 / 环形弦图）。
 *  纯函数，无 React 依赖；仅计算坐标，编辑/校核/回写由 useGraphEdits 统一处理。 */
// 模块依赖：import type { GEdge } from './graphLayout'，供本文件使用
import type { GEdge } from './graphLayout'

// 模块依赖：导出，供本文件使用
export type ModeKey = 'terrain' | 'force' | 'community' | 'radial' | 'chord'
// 模块依赖：导出，供本文件使用
export type ModePos = { x: number; y: number; r: number; gx?: number; gy?: number }

// 模块依赖：导出，供本文件使用
export const MODE_OPTIONS: [ModeKey, string, string][] = [
  // 处理['terrain', '星图地形', '等距网格 · 高度起伏'],
  ['terrain', '星图地形', '等距网格 · 高度起伏'],
  // 处理['force', '力导向网络', '中心辐射 · 斥力散开'],
  ['force', '力导向网络', '中心辐射 · 斥力散开'],
  // 处理['community', '分簇社区', '同类聚集 · 簇间关联'],
  ['community', '分簇社区', '同类聚集 · 簇间关联'],
  // 处理['radial', '同心圆地图', '中心主题 · 逐层放射'],
  ['radial', '同心圆地图', '中心主题 · 逐层放射'],
  // 处理['chord', '环形弦图', '环周节点 · 内部弦连'],
  ['chord', '环形弦图', '环周节点 · 内部弦连'],
]

// 声明 GOLDEN：数学计算
const GOLDEN = Math.PI * (3 - Math.sqrt(5))

// 定义处理逻辑：函数要素，封装可复用行为
function degrees(nodes: { id: string }[], edges: { source: string; target: string }[]) {
  // 处理const deg: Record<string, number> = {}
  const deg: Record<string, number> = {}
  // 定义处理逻辑：nodes.forEach(n => { deg[n.id] = 0 })，封装可复用行为
  nodes.forEach(n => { deg[n.id] = 0 })
  // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
  edges.forEach(e => {
    // 条件分支：if (deg[e.source] != null) deg[e.source]++，按判定结果选择执行路径
    if (deg[e.source] != null) deg[e.source]++
    // 条件分支：if (deg[e.target] != null) deg[e.target]++，按判定结果选择执行路径
    if (deg[e.target] != null) deg[e.target]++
  })
  // 返回return deg，交付给调用方或渲染层
  return deg
}

/** 布局所需的最小节点结构（GNode / BaseNode 均满足）。 */
type LayoutNode = { id: string; kind?: string; label?: string; layer?: string }

/** 计算某种模式下的节点坐标。rootId 仅用于同心圆的聚焦中心。 */
export function layoutMode(mode: ModeKey, nodes: LayoutNode[], edges: GEdge[], w: number, h: number,
                           // 处理rootId?: string): Record<string, ModePos> {
                           rootId?: string): Record<string, ModePos> {
  // 声明 deg：保存当前计算或界面状态
  const deg = degrees(nodes, edges)
  // 声明 maxDeg：对象工具、数学计算
  const maxDeg = Math.max(1, ...Object.values(deg))
  // 处理const out: Record<string, ModePos> = {}
  const out: Record<string, ModePos> = {}
  // 声明 cx：保存当前计算或界面状态
  const cx = w / 2, cy = h / 2
  // 声明 radiusOf：数学计算
  const radiusOf = (id: string) => 4 + Math.sqrt(deg[id] || 0) * 2.1

  // 条件分支：if (mode === 'terrain') {，按判定结果选择执行路径
  if (mode === 'terrain') {
    // 等距投影：平方根螺旋铺开，按度数抬升高度形成"山峰"
    const COS = Math.cos(Math.PI / 6), SIN = Math.sin(Math.PI / 6)
    // 声明 sorted：排序
    const sorted = [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))
    // 声明 spread：数学计算
    const spread = Math.min(w, h) * 0.46
    // 声明 maxR：数学计算
    const maxR = Math.sqrt(Math.max(1, sorted.length))
    // 定义处理逻辑：sorted.forEach((n, i) => {，封装可复用行为
    sorted.forEach((n, i) => {
      // 声明 radius：数学计算
      const radius = Math.sqrt(i + 0.6) / maxR * spread
      // 声明 a：保存当前计算或界面状态
      const a = i * GOLDEN + 0.4
      // 声明 px：数学计算
      const px = Math.cos(a) * radius, py = Math.sin(a) * radius
      // 声明 gx：保存当前计算或界面状态
      const gx = w / 2 + (px - py) * COS
      // 声明 gy：保存当前计算或界面状态
      const gy = h * 0.66 + (px + py) * SIN
      // 声明 z：数学计算
      const z = Math.pow((deg[n.id] || 0) / maxDeg, 0.7) * (h * 0.26)
      // 处理out[n.id] = { x: gx, y: gy - z, gx, gy, r: radiusOf(n.id) }
      out[n.id] = { x: gx, y: gy - z, gx, gy, r: radiusOf(n.id) }
    })
    // 返回return out，交付给调用方或渲染层
    return out
  }

  // 条件分支：if (mode === 'force') {，按判定结果选择执行路径
  if (mode === 'force') {
    // 简化力导向：节点斥力 + 边引力 + 中心引力，迭代收敛后归一化到画布
    const n = nodes.length
    // 条件分支：if (!n) return out，按判定结果选择执行路径
    if (!n) return out
    // 声明 p：保存当前计算或界面状态
    const p = nodes.map((_, i) => ({
      // 处理数学计算
      x: cx + Math.cos(i * GOLDEN) * Math.sqrt((i + 0.5) / n) * w * 0.4,
      // 处理数学计算
      y: cy + Math.sin(i * GOLDEN) * Math.sqrt((i + 0.5) / n) * h * 0.4, vx: 0, vy: 0,
    }))
    // 处理const idx: Record<string, number> = {}
    const idx: Record<string, number> = {}
    // 定义处理逻辑：nodes.forEach((nd, i) => { idx[nd.id] = i })，封装可复用行为
    nodes.forEach((nd, i) => { idx[nd.id] = i })
    // 声明 step：数学计算
    const step = Math.max(1, Math.ceil(n / 160))
    // 声明 it：保存当前计算或界面状态
    for (let it = 0; it < 64; it++) {
      // 声明 i：保存当前计算或界面状态
      for (let i = 0; i < n; i++) {
        // 声明 j：保存当前计算或界面状态
        for (let j = i + step; j < n; j += step) {
          // 声明 dx：保存当前计算或界面状态
          const dx = p[i].x - p[j].x, dy = p[i].y - p[j].y
          // 声明 d2：数学计算
          const d2 = dx * dx + dy * dy + 1, d = Math.sqrt(d2)
          // 条件分支：if (d > 170) continue，按判定结果选择执行路径
          if (d > 170) continue
          // 声明 f：保存当前计算或界面状态
          const f = 480 / d2
          // 处理p[i].vx += dx / d * f; p[i].vy += dy / d * f
          p[i].vx += dx / d * f; p[i].vy += dy / d * f
          // 处理p[j].vx -= dx / d * f; p[j].vy -= dy / d * f
          p[j].vx -= dx / d * f; p[j].vy -= dy / d * f
        }
      }
      // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
      edges.forEach(e => {
        // 声明 a：保存当前计算或界面状态
        const a = idx[e.source], b = idx[e.target]
        // 条件分支：if (a == null || b == null) return，按判定结果选择执行路径
        if (a == null || b == null) return
        // 声明 dx：保存当前计算或界面状态
        const dx = p[b].x - p[a].x, dy = p[b].y - p[a].y
        // 声明 d：数学计算
        const d = Math.sqrt(dx * dx + dy * dy) + 1
        // 声明 f：保存当前计算或界面状态
        const f = (d - 46) * 0.006
        // 处理p[a].vx += dx / d * f; p[a].vy += dy / d * f
        p[a].vx += dx / d * f; p[a].vy += dy / d * f
        // 处理p[b].vx -= dx / d * f; p[b].vy -= dy / d * f
        p[b].vx -= dx / d * f; p[b].vy -= dy / d * f
      })
      // 声明 i：保存当前计算或界面状态
      for (let i = 0; i < n; i++) {
        // 处理p[i].vx += (cx - p[i].x) * 0.0007
        p[i].vx += (cx - p[i].x) * 0.0007
        // 处理p[i].vy += (cy - p[i].y) * 0.0007
        p[i].vy += (cy - p[i].y) * 0.0007
        // 处理数学计算
        p[i].x += Math.max(-7, Math.min(7, p[i].vx))
        // 处理数学计算
        p[i].y += Math.max(-7, Math.min(7, p[i].vy))
        // 处理p[i].vx *= 0.82; p[i].vy *= 0.82
        p[i].vx *= 0.82; p[i].vy *= 0.82
      }
    }
    // 声明 xs：保存当前计算或界面状态
    const xs = p.map(q => q.x), ys = p.map(q => q.y)
    // 声明 minX：数学计算
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys)
    // 声明 sx：数学计算
    const sx = (w * 0.86) / Math.max(1, maxX - minX), sy = (h * 0.84) / Math.max(1, maxY - minY)
    // 定义处理逻辑：nodes.forEach((nd, i) => {，封装可复用行为
    nodes.forEach((nd, i) => {
      // 处理out[nd.id] = { x: w * 0.07 + (p[i].x - minX) * sx, y: h * 0.08 +
      out[nd.id] = { x: w * 0.07 + (p[i].x - minX) * sx, y: h * 0.08 + (p[i].y - minY) * sy, r: radiusOf(nd.id) }
    })
    // 返回return out，交付给调用方或渲染层
    return out
  }

  // 条件分支：if (mode === 'community') {，按判定结果选择执行路径
  if (mode === 'community') {
    // 按 kind 分簇，每簇一个中心，簇内黄金角散布
    const groups: Record<string, LayoutNode[]> = {}
    // 声明 k：保存当前计算或界面状态
    nodes.forEach(n => { const k = n.kind || 'other'; (groups[k] || (groups[k] = [])).push(n) })
    // 声明 keys：对象工具
    const keys = Object.keys(groups)
    // 声明 排序：知识实例、排序、运行术语库、任务要素
    const order = ['ontology', 'task', 'instance', 'term'].filter(k => keys.includes(k))
    // 声明 rest：排序
    const rest = keys.filter(k => !order.includes(k))
    // 声明 ordered：排序
    const ordered = [...order, ...rest]
    // 定义处理逻辑：ordered.forEach((k, ki) => {，封装可复用行为
    ordered.forEach((k, ki) => {
      // 声明 arr：保存当前计算或界面状态
      const arr = groups[k]
      // 声明 a：数学计算
      const a = (ki / ordered.length) * Math.PI * 2 - 0.5
      // 声明 cr：数学计算
      const cr = Math.min(w, h) * 0.30
      // 声明 ccx：数学计算
      const ccx = cx + Math.cos(a) * cr, ccy = cy + Math.sin(a) * cr
      // 声明 localR：数学计算
      const localR = Math.min(w, h) * Math.min(0.16, 0.045 + arr.length * 0.0014)
      // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
      arr.forEach((n, i) => {
        // 声明 aa：数学计算
        const aa = i * GOLDEN, rr = Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * localR
        // 处理数学计算
        out[n.id] = { x: ccx + Math.cos(aa) * rr, y: ccy + Math.sin(aa) * rr, r: radiusOf(n.id) }
      })
    })
    // 返回return out，交付给调用方或渲染层
    return out
  }

  // 条件分支：if (mode === 'radial') {，按判定结果选择执行路径
  if (mode === 'radial') {
    // BFS 分层的同心圆：中心主题 → 大类 → 子类，逐层放射
    const adj: Record<string, string[]> = {}
    // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
    edges.forEach(e => {
      // 处理(adj[e.source] || (adj[e.source] = [])).push(e.target)
      (adj[e.source] || (adj[e.source] = [])).push(e.target)
      // 处理;(adj[e.target] || (adj[e.target] = [])).push(e.source)
      ;(adj[e.target] || (adj[e.target] = [])).push(e.source)
    })
    // 声明 root：保存当前计算或界面状态
    const root = (rootId && nodes.some(n => n.id === rootId)) ? rootId
      // 处理排序
      : [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))[0]?.id
    // 处理const dist: Record<string, number> = root ? { [root]: 0 } : {}
    const dist: Record<string, number> = root ? { [root]: 0 } : {}
    // 声明 queue：保存当前计算或界面状态
    const queue = root ? [root] : []
    // 遍历处理：while (queue.length) {，逐项生成或校验结果
    while (queue.length) {
      // 声明 cur：保存当前计算或界面状态
      const cur = queue.shift() as string
      // 遍历处理：for (const nx of adj[cur] || []) {，逐项生成或校验结果
      for (const nx of adj[cur] || []) {
        // 条件分支：if (dist[nx] == null) { dist[nx] = dist[cur] + 1; queue.push，按判定结果选择执行路径
        if (dist[nx] == null) { dist[nx] = dist[cur] + 1; queue.push(nx) }
      }
    }
    // 声明 maxD：对象工具、数学计算
    const maxD = Math.max(1, ...Object.values(dist))
    // 处理const rings: Record<number, LayoutNode[]> = {}
    const rings: Record<number, LayoutNode[]> = {}
    // 声明 d：保存当前计算或界面状态
    nodes.forEach(n => { const d = dist[n.id] ?? maxD; (rings[d] || (rings[d] = [])).push(n) })
    // 定义处理逻辑：对象工具，封装可复用行为
    Object.entries(rings).forEach(([dk, arr]) => {
      // 声明 d：数值工具
      const d = Number(dk)
      // 声明 rr：数学计算
      const rr = Math.min(w, h) * (d / maxD) * 0.40
      // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
      arr.forEach((n, i) => {
        // 声明 a：数学计算
        const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + d * 0.4
        // 处理数学计算
        out[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr, r: radiusOf(n.id) }
      })
    })
    // 返回return out，交付给调用方或渲染层
    return out
  }

  // chord：环周节点，内部贝塞尔弦连（弦的绘制在页面层处理）
  const sorted = [...nodes].sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0))
  // 声明 R：数学计算
  const R = Math.min(w, h) * 0.40
  // 定义处理逻辑：sorted.forEach((n, i) => {，封装可复用行为
  sorted.forEach((n, i) => {
    // 声明 a：数学计算
    const a = (i / Math.max(1, sorted.length)) * Math.PI * 2 - Math.PI / 2
    // 处理数学计算
    out[n.id] = { x: cx + Math.cos(a) * R, y: cy + Math.sin(a) * R, r: 5 + Math.sqrt(deg[n.id] || 0) * 2.2 }
  })
  // 返回return out，交付给调用方或渲染层
  return out
}
