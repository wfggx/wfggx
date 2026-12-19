/** 语义网布局算法与类型常量（纯函数，无 React 依赖）。 */
export type GNode = {
  id: string; kind: 'ontology' | 'task' | 'instance' | 'term'; refId: number;
  label: string; labelEn?: string; layer?: string; dataGroup?: string; classification?: number;
  lifecycleState?: string; domain?: string;
  taskCode?: string; parentCode?: string; semanticRoles?: string[];
}
export type GEdge = { source: string; target: string; relation: string; type: string; implStatus?: string }
export type GraphData = {
  nodes: GNode[]; edges: GEdge[]; domains: string[];
  stats?: { ontologyNodes: number; domainTasks: number; instances: number; terms: number; edges: number };
  root?: string;
  clipping?: Record<string, unknown>;
}

export const KIND_COLOR: Record<string, string> = {
  ontology: 'var(--color-data-primary)',
  task: 'var(--color-signal)',
  instance: 'var(--color-accent)',
  term: 'var(--color-warn)',
}
export const KIND_LABEL: Record<string, string> = {
  ontology: '基础本体', task: '领域任务', instance: '知识实例', term: '术语',
}
export const SKELETON_EDGES = new Set(['ontology', 'term_ontology'])
export const TASK_EDGES = new Set(['task_hierarchy', 'task_foundation'])
export const RELATION_OPTIONS = [
  ['ontology', '本体关系'], ['task_hierarchy', '任务层级'], ['task_foundation', '任务映射'],
  ['instance_ontology', '实例挂接'], ['instance_task', '实例→任务'], ['term_ontology', '术语实现'],
]
export const STYLE_OPTIONS = [
  ['cluster', '分簇'], ['ring', '同心环'], ['layer', '分层'], ['radial', '辐射'], ['force', '力导向'],
]

/** 按样式计算节点坐标。cluster 分簇 / ring 同心环 / layer 分层 / radial 辐射 / force 力导向。 */
export function layout(nodes: GNode[], edges: GEdge[], w: number, h: number,
                       style = 'cluster', rootId?: string) {
  const cx = w / 2, cy = h / 2
  const pos: Record<string, { x: number; y: number }> = {}
  const ring = (arr: GNode[], r: number, offset: number) => arr.forEach((n, i) => {
    const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + offset
    pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
  })
  if (style === 'ring') {
    const groups: Record<string, GNode[]> = {}
    nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = [])).push(n))
    const order = ['ontology', 'task', 'instance', 'term']
    order.forEach((k, i) => ring(groups[k] || [], Math.min(w, h) * (0.12 + i * 0.11), i * 0.2))
    return pos
  }
  if (style === 'layer') {
    const groups: Record<string, GNode[]> = {}
    nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = [])).push(n))
    const order = ['ontology', 'task', 'instance', 'term']
    order.forEach((k, li) => {
      const arr = groups[k] || []
      arr.forEach((n, i) => {
        pos[n.id] = { x: w * (i + 1) / (arr.length + 1), y: h * (li + 1) / (order.length + 1) }
      })
    })
    return pos
  }
  if (style === 'force') {
    const golden = Math.PI * (3 - Math.sqrt(5))
    const step = Math.max(1, Math.ceil(nodes.length / 420))
    const core = nodes.filter((_, i) => i % step === 0)
    const coreIds = new Set(core.map(n => n.id))
    const rest = nodes.filter(n => !coreIds.has(n.id))
    const n = core.length
    const p = core.map((_, i) => {
      const a = i * golden
      const r = Math.sqrt((i + 0.5) / Math.max(1, n)) * Math.min(w, h) * 0.40
      return { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, vx: 0, vy: 0 }
    })
    const index: Record<string, number> = {}
    core.forEach((node, i) => { index[node.id] = i })
    const pairs = edges.map(e => [index[e.source], index[e.target]] as const)
      .filter(([a, b]) => a !== undefined && b !== undefined && a !== b)
    const iterations = 72
    for (let k = 0; k < iterations; k++) {
      const temp = 1 - k / iterations
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          let dx = p[i].x - p[j].x, dy = p[i].y - p[j].y
          let d2 = dx * dx + dy * dy
          if (d2 < 1) { dx = (i % 2 ? 1 : -1) * 0.7; dy = (j % 2 ? 1 : -1) * 0.7; d2 = dx * dx + dy * dy }
          const d = Math.sqrt(d2)
          const f = Math.min(70, 1600 / d2) * temp
          const fx = dx / d * f, fy = dy / d * f
          p[i].vx += fx; p[i].vy += fy; p[j].vx -= fx; p[j].vy -= fy
        }
      }
      for (const [a, b] of pairs) {
        const dx = p[b].x - p[a].x, dy = p[b].y - p[a].y
        const d = Math.max(1, Math.sqrt(dx * dx + dy * dy))
        const f = Math.min(12, (d - 46) / d * 0.7) * temp
        const fx = dx / d * f, fy = dy / d * f
        p[a].vx += fx; p[a].vy += fy; p[b].vx -= fx; p[b].vy -= fy
      }
      for (let i = 0; i < n; i++) {
        p[i].vx += (cx - p[i].x) * 0.0025 * temp
        p[i].vy += (cy - p[i].y) * 0.0025 * temp
        p[i].x = Math.max(26, Math.min(w - 26, p[i].x + p[i].vx))
        p[i].y = Math.max(26, Math.min(h - 26, p[i].y + p[i].vy))
        p[i].vx *= 0.82; p[i].vy *= 0.82
      }
    }
    core.forEach((node, i) => { pos[node.id] = { x: p[i].x, y: p[i].y } })
    rest.forEach((node, i) => {
      const a = i * golden
      const r = Math.min(w, h) * 0.47
      pos[node.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
    })
    return pos
  }
  if (style === 'radial') {
    const adj: Record<string, string[]> = {}
    edges.forEach(e => {
      if (!adj[e.source]) adj[e.source] = []
      if (!adj[e.target]) adj[e.target] = []
      adj[e.source].push(e.target)
      adj[e.target].push(e.source)
    })
    const root = (rootId && nodes.some(n => n.id === rootId)) ? rootId : nodes[0]?.id
    const dist: Record<string, number> = root ? { [root]: 0 } : {}
    const queue = root ? [root] : []
    while (queue.length) {
      const cur = queue.shift() as string
      for (const nxt of adj[cur] || []) {
        if (dist[nxt] != null) continue
        dist[nxt] = dist[cur] + 1; queue.push(nxt)
      }
    }
    const maxD = Math.max(1, ...Object.values(dist))
    nodes.forEach(n => {
      const d = dist[n.id] ?? maxD
      const arr = nodes.filter(x => (dist[x.id] ?? maxD) === d)
      const idx = arr.findIndex(x => x.id === n.id)
      const a = (idx / Math.max(1, arr.length)) * Math.PI * 2 + d * 0.3
      const rr = Math.min(w, h) * (0.08 + (d / maxD) * 0.38)
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
    return pos
  }
  const ontology = nodes.filter(n => n.kind === 'ontology')
  const tasks = nodes.filter(n => n.kind === 'task')
  const instances = nodes.filter(n => n.kind === 'instance')
  const terms = nodes.filter(n => n.kind === 'term')
  const l0 = ontology.filter(n => n.layer === 'L0')
  const l1 = ontology.filter(n => ontology.filter(x => x.layer === 'L0').length && n.layer !== 'L0')
  ring(l0, Math.min(w, h) * 0.10, 0)
  ring(l1, Math.min(w, h) * 0.20, 0.2)
  const levels = [...new Set(tasks.map(n => n.layer || 'L1'))].sort()
  levels.forEach((lv, li) => {
    ring(tasks.filter(n => (n.layer || 'L1') === lv),
      Math.min(w, h) * (0.235 + li * 0.022), 0.15 + li * 0.1)
  })
  const buckets: Record<string, GNode[]> = {}
  instances.forEach(n => {
    const taskLink = edges.find(e => e.source === n.id && e.target.startsWith('task:'))
    const link = taskLink || edges.find(e => e.source === n.id && e.target.startsWith('o:'))
    const key = link?.target || 'orphan'
    ;(buckets[key] || (buckets[key] = [])).push(n)
  })
  const bucketKeys = Object.keys(buckets)
  const orphanKey = 'orphan'
  const realKeys = bucketKeys.filter(k => k !== orphanKey)
  const golden = Math.PI * (3 - Math.sqrt(5))
  realKeys.forEach((key, ki) => {
    const arr = buckets[key]
    const baseA = (ki / Math.max(1, realKeys.length)) * Math.PI * 2
    const bcx = cx + Math.cos(baseA) * Math.min(w, h) * 0.31
    const bcy = cy + Math.sin(baseA) * Math.min(w, h) * 0.31
    const clusterR = Math.min(w, h) * (0.075 + Math.min(0.065, arr.length * 0.0005))
    arr.forEach((n, i) => {
      const rr = Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * clusterR
      const a = i * golden
      pos[n.id] = { x: bcx + Math.cos(a) * rr, y: bcy + Math.sin(a) * rr }
    })
  })
  if (buckets[orphanKey]) {
    const arr = buckets[orphanKey]
    arr.forEach((n, i) => {
      const rr = Math.min(w, h) * (0.26 + Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * 0.12)
      const a = i * golden
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
  }
  ring(terms, Math.min(w, h) * 0.46, 0.35)
  return pos
}
