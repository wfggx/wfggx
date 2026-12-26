/** 语义网布局算法与类型常量（纯函数，无 React 依赖）。 */
import { LABELS } from '@/lib/labels'
export type GNode = {
  // 处理知识实例、运行术语库、任务要素
  id: string; kind: 'ontology' | 'task' | 'instance' | 'term' | 'statement' | 'document'; refId: number;
  // 处理密级、DM2 数据组、英文标签、本体层级、中文字段标签映射
  label: string; labelEn?: string; labelZh?: string; displayLabel?: string;
  layer?: string; dataGroup?: string; dataGroupZh?: string; dataGroupEn?: string; classification?: number;
  // 处理领域来源
  lifecycleState?: string; domain?: string;
  // 处理taskCode?: string; parentCode?: string; semanticRoles?: string[]
  taskCode?: string; parentCode?: string; semanticRoles?: string[];
  // 处理文档标识
  documentId?: number | null; documentTitle?: string; versionNo?: number;
}
// 模块依赖：关系、导出，供本文件使用
export type GEdge = { source: string; target: string; relation: string; type: string; implStatus?: string;
  relationZh?: string; relationEn?: string; relationDisplay?: string }
// 模块依赖：导出，供本文件使用
export type GraphData = {
  // 处理领域来源集合
  nodes: GNode[]; edges: GEdge[]; domains: string[];
  // 处理stats?: { ontologyNodes: number; domainTasks: number; instances:
  stats?: { ontologyNodes: number; domainTasks: number; instances: number; terms: number; edges: number; statements?: number; documents?: number };
  // 观察口径与裁剪前全量规模
  focus?: string;
  fullStats?: { ontologyNodes: number; domainTasks: number; instances: number; terms: number; edges: number; statements?: number; documents?: number };
  // 处理root?: string;
  root?: string;
  // 处理clipping?: Record<string, unknown>;
  clipping?: Record<string, unknown>;
  dictionary?: Record<string, Record<string, { zh: string; en: string }>>;
}

// 模块依赖：导出，供本文件使用
export const KIND_COLOR: Record<string, string> = {
  // 处理ontology: 'var(--color-data-primary)',
  ontology: 'var(--color-data-primary)',
  // 处理任务要素
  task: 'var(--color-signal)',
  // 处理知识实例
  instance: 'var(--color-accent)',
  // 处理运行术语库
  term: 'var(--color-warn)',
  // M42：规定级条令知识与来源条令文档
  statement: 'var(--color-success)',
  document: 'var(--color-meta)',
}
// 模块依赖：导出，供本文件使用
export const KIND_LABEL: Record<string, string> = {
  // M43：图例全部中英并列，用户从入口即可对照英文术语
  ontology: '基础本体（Ontology）', task: '领域任务（Task）',
  instance: '知识实例（Instance）', term: '术语（Term）',
  statement: '条令规定（Statement）', document: '条令来源（Document）',
}
// 模块依赖：导出，供本文件使用
export const SKELETON_EDGES = new Set(['ontology', 'term_ontology'])
// 模块依赖：导出，供本文件使用
export const TASK_EDGES = new Set(['task_hierarchy', 'task_foundation'])
// 模块依赖：导出，供本文件使用
export const RELATION_OPTIONS = [
  // 处理['ontology', '本体关系'], ['task_hierarchy', '任务层级'], ['task_foundat
  ['ontology', '本体关系'], ['task_hierarchy', '任务层级'], ['task_foundation', '任务映射'],
  // 处理['instance_ontology', '实例挂接'], ['instance_task', '实例→任务'], ['ter
  ['instance_ontology', '实例挂接'], ['instance_task', '实例→任务'], ['term_ontology', '术语实现'],
  // M43：规定级链路同步纳入裁剪选项
  ['statement_document', '规定出自条令'], ['statement_instance', '规定锚定实例'], ['statement_relation', '规定间关联'],
]
// 模块依赖：导出，供本文件使用
export const STYLE_OPTIONS = [
  // 处理本体层级
  ['cluster', '分簇'], ['ring', '同心环'], ['layer', '分层'], ['radial', '辐射'], ['force', '力导向'],
  // 处理['bubble', '泡泡图'], ['org', '组织架构'],
  ['bubble', '泡泡图'], ['org', '组织架构'],
]

/** 泡泡图节点半径：按度数缩放，用于渲染层还原气泡大小。 */
export function bubbleRadius(nodes: GNode[], edges: GEdge[], w: number, h: number): Record<string, number> {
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
  // 声明 maxDeg：对象工具、数学计算
  const maxDeg = Math.max(1, ...Object.values(deg))
  // 声明 base：数学计算
  const base = Math.min(w, h) * 0.028
  // 处理const map: Record<string, number> = {}
  const map: Record<string, number> = {}
  // 定义处理逻辑：nodes.forEach(n => {，封装可复用行为
  nodes.forEach(n => {
    // 声明 boost：保存当前计算或界面状态
    const boost = n.kind === 'ontology' ? 1.35 : 1
    // 处理map[n.id] = (base + (deg[n.id] / maxDeg) * base * 2.4) * boost
    map[n.id] = (base + (deg[n.id] / maxDeg) * base * 2.4) * boost
  })
  // 返回return map，交付给调用方或渲染层
  return map
}

/** 大规模分区区块：按类型/DM2 数据组划分带留白的岛，返回节点坐标与分区边框。 */
export type LayoutRegion = { name: string; x: number; y: number; w: number; h: number; count: number }
export function largeClusterLayout(nodes: GNode[], w: number, h: number): { pos: Record<string, { x: number; y: number }>; regions: LayoutRegion[] } {
  // 按节点类型、DM2 数据组与所属条令归入可见分区，保证同类同文档实例相邻
  const shortDoc = (title?: string) => {
    if (!title) return '未标注来源'
    const clean = title.replace(/\.pdf$/i, '').split(/[（(]/)[0].trim()
    return clean.length > 20 ? clean.slice(0, 20) + '…' : clean
  }
  const groupOf = (n: GNode) => {
    // M43：分区标题中英双语，禁止只给英文数据组名
    if (n.kind === 'ontology') return '基础本体（Ontology）'
    if (n.kind === 'task') return '领域任务（Task）'
    if (n.kind === 'term') return '术语锚点（Term）'
    if (n.kind === 'statement') return '条令规定（Statement）'
    if (n.kind === 'document') return '条令来源（Document）'
    const zh = n.dataGroupZh || LABELS.dataGroup[n.dataGroup || ''] || n.dataGroup || '实例'
    const en = n.dataGroupEn || n.dataGroup || ''
    const dg = en && en !== zh ? `${zh}（${en}）` : zh
    return `${dg} · ${shortDoc(n.documentTitle)}`
  }
  const buckets: Record<string, GNode[]> = {}
  nodes.forEach(n => { (buckets[groupOf(n)] || (buckets[groupOf(n)] = [])).push(n) })
  // 按规模降序取前 12 个主分区，其余并入“其他实例”，避免区块过碎
  const keys = Object.keys(buckets).sort((a, b) => buckets[b].length - buckets[a].length)
  const groups: [string, GNode[]][] = keys.slice(0, 11).map(k => [k, buckets[k]])
  const tail = keys.slice(11).flatMap(k => buckets[k])
  if (tail.length) groups.push(['其他实例', tail])
  // 按画布宽高比确定分区网格，留足边框与区块间隙
  const margin = 24, gap = 16
  const cols = Math.max(2, Math.ceil(Math.sqrt(groups.length * (w / h))))
  const rows = Math.max(1, Math.ceil(groups.length / cols))
  const cellW = (w - margin * 2 - gap * (cols - 1)) / cols
  const cellH = (h - margin * 2 - gap * (rows - 1)) / rows
  const pos: Record<string, { x: number; y: number }> = {}
  const regions: LayoutRegion[] = []
  groups.forEach(([name, arr], gi) => {
    const gx = margin + (gi % cols) * (cellW + gap)
    const gy = margin + Math.floor(gi / cols) * (cellH + gap)
    regions.push({ name, x: gx, y: gy, w: cellW, h: cellH, count: arr.length })
    // 区块内部再按网格均匀铺开，留出标题行与内边距
    const padX = 14, padTop = 28, padBottom = 12
    const innerW = Math.max(20, cellW - padX * 2)
    const innerH = Math.max(20, cellH - padTop - padBottom)
    const nc = Math.max(1, Math.ceil(Math.sqrt(arr.length * (innerW / innerH))))
    const nr = Math.max(1, Math.ceil(arr.length / nc))
    const dx = innerW / nc, dy = innerH / nr
    const sorted = [...arr].sort((a, b) => a.id.localeCompare(b.id))
    sorted.forEach((n, i) => {
      pos[n.id] = {
        x: gx + padX + (i % nc + 0.5) * dx,
        y: gy + padTop + (Math.floor(i / nc) + 0.5) * dy,
      }
    })
  })
  return { pos, regions }
}

/** 按样式计算节点坐标。cluster 分簇 / ring 同心环 / layer 分层 / radial 辐射 / force 力导向 / bubble 泡泡图 / org 组织架构。 */
export function layoutWithRegions(nodes: GNode[], edges: GEdge[], w: number, h: number,
                                  style = 'cluster', rootId?: string): { pos: Record<string, { x: number; y: number }>; regions: LayoutRegion[] } {
  // 大规模分簇直接采用分区区块布局，避免同心圆团无法辨认结构
  if (style === 'cluster' && nodes.length > 300) {
    return largeClusterLayout(nodes, w, h)
  }
  return { pos: layout(nodes, edges, w, h, style, rootId), regions: [] }
}

/** 按样式计算节点坐标。cluster 分簇 / ring 同心环 / layer 分层 / radial 辐射 / force 力导向 / bubble 泡泡图 / org 组织架构。 */
export function layout(nodes: GNode[], edges: GEdge[], w: number, h: number,
                       // 处理style = 'cluster', rootId?: string) {
                       style = 'cluster', rootId?: string) {
  // 声明 cx：保存当前计算或界面状态
  const cx = w / 2, cy = h / 2
  // 处理const pos: Record<string, { x: number; y: number }> = {}
  const pos: Record<string, { x: number; y: number }> = {}
  // 声明 ring：偏移量
  const ring = (arr: GNode[], r: number, offset: number) => arr.forEach((n, i) => {
    // 声明 a：偏移量、数学计算
    const a = (i / Math.max(1, arr.length)) * Math.PI * 2 + offset
    // 处理数学计算
    pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
  })
  // 条件分支：if (style === 'ring') {，按判定结果选择执行路径
  if (style === 'ring') {
    // 处理const groups: Record<string, GNode[]> = {}
    const groups: Record<string, GNode[]> = {}
    // 遍历处理：nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = []))，逐项生成或校验结果
    nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = [])).push(n))
    // 声明 排序：知识实例、排序、运行术语库、任务要素
    const order = ['ontology', 'task', 'instance', 'term']
    // 遍历处理：排序、数学计算，逐项生成或校验结果
    order.forEach((k, i) => ring(groups[k] || [], Math.min(w, h) * (0.12 + i * 0.11), i * 0.2))
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 条件分支：本体层级，按判定结果选择执行路径
  if (style === 'layer') {
    // 处理const groups: Record<string, GNode[]> = {}
    const groups: Record<string, GNode[]> = {}
    // 遍历处理：nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = []))，逐项生成或校验结果
    nodes.forEach(n => (groups[n.kind] || (groups[n.kind] = [])).push(n))
    // 声明 排序：知识实例、排序、运行术语库、任务要素
    const order = ['ontology', 'task', 'instance', 'term']
    // 定义处理逻辑：排序，封装可复用行为
    order.forEach((k, li) => {
      // 声明 arr：保存当前计算或界面状态
      const arr = groups[k] || []
      // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
      arr.forEach((n, i) => {
        // 处理排序
        pos[n.id] = { x: w * (i + 1) / (arr.length + 1), y: h * (li + 1) / (order.length + 1) }
      })
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 泡泡图：按度数定半径，用带碰撞检测的螺旋排布，气泡不相交
  if (style === 'bubble') {
    // 声明 radiusMap：保存当前计算或界面状态
    const radiusMap = bubbleRadius(nodes, edges, w, h)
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
    // 声明 radiusOf：数学计算
    const radiusOf = (n: GNode) => radiusMap[n.id] ?? Math.min(w, h) * 0.028
    // 声明 sorted：排序
    const sorted = [...nodes].sort((a, b) => deg[b.id] - deg[a.id])
    // 处理const placed: { x: number; y: number; r: number }[] = []
    const placed: { x: number; y: number; r: number }[] = []
    // 声明 golden：数学计算
    const golden = Math.PI * (3 - Math.sqrt(5))
    // 定义处理逻辑：sorted.forEach((n, i) => {，封装可复用行为
    sorted.forEach((n, i) => {
      // 声明 r：保存当前计算或界面状态
      const r = radiusOf(n)
      // 声明 spot：保存当前计算或界面状态
      let spot = { x: cx, y: cy }
      // 条件分支：if (i > 0) {，按判定结果选择执行路径
      if (i > 0) {
        // 声明 found：保存当前计算或界面状态
        let found = false
        // 声明 k：保存当前计算或界面状态
        for (let k = 0; k < 600 && !found; k++) {
          // 声明 a：保存当前计算或界面状态
          const a = k * golden
          // 声明 ring：数学计算
          const ring = Math.sqrt(k) * Math.min(w, h) * 0.022
          // 声明 cand：数学计算
          const cand = { x: cx + Math.cos(a) * ring, y: cy + Math.sin(a) * ring }
          // 声明 ok：数学计算
          const ok = placed.every(p => Math.hypot(cand.x - p.x, cand.y - p.y) >= (p.r + r + 3))
          // 条件分支：if (ok && cand.x - r >= 6 && cand.x + r <= w - 6 && cand.y -，按判定结果选择执行路径
          if (ok && cand.x - r >= 6 && cand.x + r <= w - 6 && cand.y - r >= 6 && cand.y + r <= h - 6) {
            // 处理spot = cand; found = true
            spot = cand; found = true
          }
        }
        // 条件分支：if (!found) {，按判定结果选择执行路径
        if (!found) {
          // 声明 a：保存当前计算或界面状态
          const a = i * golden
          // 声明 ring：数学计算
          const ring = Math.min(w, h) * 0.47
          // 处理数学计算
          spot = { x: cx + Math.cos(a) * ring, y: cy + Math.sin(a) * ring }
        }
      }
      // 处理placed.push({ ...spot, r })
      placed.push({ ...spot, r })
      // 处理pos[n.id] = spot
      pos[n.id] = spot
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 组织架构图：按层级自顶向下排列，连线即汇报关系
  if (style === 'org') {
    // 声明 childIds：保存当前计算或界面状态
    const childIds = new Set(edges.map(e => e.target))
    // 声明 roots：保存当前计算或界面状态
    const roots = nodes.filter(n => !childIds.has(n.id))
    // 声明 rootsToUse：保存当前计算或界面状态
    const rootsToUse = roots.length ? roots : nodes.slice(0, 1)
    // 处理const depth: Record<string, number> = {}
    const depth: Record<string, number> = {}
    // 遍历处理：const queue: { id: string; d: number }[] = rootsToUse.map(n ，逐项生成或校验结果
    const queue: { id: string; d: number }[] = rootsToUse.map(n => ({ id: n.id, d: 0 }))
    // 定义处理逻辑：queue.forEach(q => { depth[q.id] = q.d })，封装可复用行为
    queue.forEach(q => { depth[q.id] = q.d })
    // 处理const out: Record<string, string[]> = {}
    const out: Record<string, string[]> = {}
    // 定义处理逻辑：edges.forEach(e => { (out[e.source] || (out[e.source] = []))，封装可复用行为
    edges.forEach(e => { (out[e.source] || (out[e.source] = [])).push(e.target) })
    // 遍历处理：while (queue.length) {，逐项生成或校验结果
    while (queue.length) {
      // 声明 cur：保存当前计算或界面状态
      const cur = queue.shift() as { id: string; d: number }
      // 遍历处理：for (const nxt of out[cur.id] || []) {，逐项生成或校验结果
      for (const nxt of out[cur.id] || []) {
        // 条件分支：if (depth[nxt] != null) continue，按判定结果选择执行路径
        if (depth[nxt] != null) continue
        // 处理depth[nxt] = cur.d + 1
        depth[nxt] = cur.d + 1
        // 处理queue.push({ id: nxt, d: cur.d + 1 })
        queue.push({ id: nxt, d: cur.d + 1 })
      }
    }
    // 声明 maxDepth：对象工具、数学计算
    const maxDepth = Math.max(1, ...Object.values(depth))
    // 处理const byDepth: Record<number, GNode[]> = {}
    const byDepth: Record<number, GNode[]> = {}
    // 定义处理逻辑：nodes.forEach(n => {，封装可复用行为
    nodes.forEach(n => {
      // 声明 d：保存当前计算或界面状态
      const d = depth[n.id] ?? maxDepth
      // 处理;(byDepth[d] || (byDepth[d] = [])).push(n)
      ;(byDepth[d] || (byDepth[d] = [])).push(n)
    })
    // 定义处理逻辑：对象工具，封装可复用行为
    Object.keys(byDepth).forEach(key => {
      // 声明 d：数值工具
      const d = Number(key), arr = byDepth[d]
      // 声明 y：保存当前计算或界面状态
      const y = 40 + (d / maxDepth) * (h - 96)
      // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
      arr.forEach((n, i) => {
        // 声明 x：数学计算
        const x = w / 2 + (i - (arr.length - 1) / 2) * Math.min(112, (w - 80) / Math.max(1, arr.length))
        // 处理pos[n.id] = { x, y }
        pos[n.id] = { x, y }
      })
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 条件分支：if (style === 'force') {，按判定结果选择执行路径
  if (style === 'force') {
    // 声明 golden：数学计算
    const golden = Math.PI * (3 - Math.sqrt(5))
    // 声明 step：数学计算
    const step = Math.max(1, Math.ceil(nodes.length / 420))
    // 声明 core：保存当前计算或界面状态
    const core = nodes.filter((_, i) => i % step === 0)
    // 声明 coreIds：保存当前计算或界面状态
    const coreIds = new Set(core.map(n => n.id))
    // 声明 rest：保存当前计算或界面状态
    const rest = nodes.filter(n => !coreIds.has(n.id))
    // 声明 n：保存当前计算或界面状态
    const n = core.length
    // 声明 p：保存当前计算或界面状态
    const p = core.map((_, i) => {
      // 声明 a：保存当前计算或界面状态
      const a = i * golden
      // 声明 r：数学计算
      const r = Math.sqrt((i + 0.5) / Math.max(1, n)) * Math.min(w, h) * 0.40
      // 返回数学计算，交付给调用方或渲染层
      return { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, vx: 0, vy: 0 }
    })
    // 处理const index: Record<string, number> = {}
    const index: Record<string, number> = {}
    // 定义处理逻辑：节点，封装可复用行为
    core.forEach((node, i) => { index[node.id] = i })
    // 声明 pairs：保存当前计算或界面状态
    const pairs = edges.map(e => [index[e.source], index[e.target]] as const)
      // 处理.filter(([a, b]) => a !== undefined && b !== undefined && a !== 
      .filter(([a, b]) => a !== undefined && b !== undefined && a !== b)
    // 声明 iterations：保存当前计算或界面状态
    const iterations = 72
    // 声明 k：保存当前计算或界面状态
    for (let k = 0; k < iterations; k++) {
      // 声明 temp：保存当前计算或界面状态
      const temp = 1 - k / iterations
      // 声明 i：保存当前计算或界面状态
      for (let i = 0; i < n; i++) {
        // 声明 j：保存当前计算或界面状态
        for (let j = i + 1; j < n; j++) {
          // 声明 dx：保存当前计算或界面状态
          let dx = p[i].x - p[j].x, dy = p[i].y - p[j].y
          // 声明 d2：保存当前计算或界面状态
          let d2 = dx * dx + dy * dy
          // 条件分支：if (d2 < 1) { dx = (i % 2 ? 1 : -1) * 0.7; dy = (j % 2 ? 1 :，按判定结果选择执行路径
          if (d2 < 1) { dx = (i % 2 ? 1 : -1) * 0.7; dy = (j % 2 ? 1 : -1) * 0.7; d2 = dx * dx + dy * dy }
          // 声明 d：数学计算
          const d = Math.sqrt(d2)
          // 声明 f：数学计算
          const f = Math.min(70, 1600 / d2) * temp
          // 声明 fx：保存当前计算或界面状态
          const fx = dx / d * f, fy = dy / d * f
          // 处理p[i].vx += fx; p[i].vy += fy; p[j].vx -= fx; p[j].vy -= fy
          p[i].vx += fx; p[i].vy += fy; p[j].vx -= fx; p[j].vy -= fy
        }
      }
      // 组件状态：for (const [a, b] of pairs) {，状态变化触发界面重绘
      for (const [a, b] of pairs) {
        // 声明 dx：保存当前计算或界面状态
        const dx = p[b].x - p[a].x, dy = p[b].y - p[a].y
        // 声明 d：数学计算
        const d = Math.max(1, Math.sqrt(dx * dx + dy * dy))
        // 声明 f：数学计算
        const f = Math.min(12, (d - 46) / d * 0.7) * temp
        // 声明 fx：保存当前计算或界面状态
        const fx = dx / d * f, fy = dy / d * f
        // 处理p[a].vx += fx; p[a].vy += fy; p[b].vx -= fx; p[b].vy -= fy
        p[a].vx += fx; p[a].vy += fy; p[b].vx -= fx; p[b].vy -= fy
      }
      // 声明 i：保存当前计算或界面状态
      for (let i = 0; i < n; i++) {
        // 处理p[i].vx += (cx - p[i].x) * 0.0025 * temp
        p[i].vx += (cx - p[i].x) * 0.0025 * temp
        // 处理p[i].vy += (cy - p[i].y) * 0.0025 * temp
        p[i].vy += (cy - p[i].y) * 0.0025 * temp
        // 处理数学计算
        p[i].x = Math.max(26, Math.min(w - 26, p[i].x + p[i].vx))
        // 处理数学计算
        p[i].y = Math.max(26, Math.min(h - 26, p[i].y + p[i].vy))
        // 处理p[i].vx *= 0.82; p[i].vy *= 0.82
        p[i].vx *= 0.82; p[i].vy *= 0.82
      }
    }
    // 定义处理逻辑：节点，封装可复用行为
    core.forEach((node, i) => { pos[node.id] = { x: p[i].x, y: p[i].y } })
    // 超出 core 的节点：分散到多个同心环，避免全部堆在一个圆上形成白环
    const perRing = Math.max(24, Math.ceil(Math.sqrt(rest.length) * 3))
    // 定义处理逻辑：节点，封装可复用行为
    rest.forEach((node, i) => {
      // 声明 ringIdx：数学计算
      const ringIdx = Math.floor(i / perRing)
      // 声明 inRing：保存当前计算或界面状态
      const inRing = i % perRing
      // 声明 ringCount：数学计算
      const ringCount = Math.min(perRing, rest.length - ringIdx * perRing)
      // 声明 a：数学计算
      const a = (inRing / Math.max(1, ringCount)) * Math.PI * 2 + ringIdx * 0.4
      // 声明 r：数学计算
      const r = Math.min(w, h) * (0.42 + ringIdx * 0.06)
      // 处理节点、数学计算
      pos[node.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 条件分支：if (style === 'radial') {，按判定结果选择执行路径
  if (style === 'radial') {
    // 处理const adj: Record<string, string[]> = {}
    const adj: Record<string, string[]> = {}
    // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
    edges.forEach(e => {
      // 条件分支：if (!adj[e.source]) adj[e.source] = []，按判定结果选择执行路径
      if (!adj[e.source]) adj[e.source] = []
      // 条件分支：if (!adj[e.target]) adj[e.target] = []，按判定结果选择执行路径
      if (!adj[e.target]) adj[e.target] = []
      // 处理adj[e.source].push(e.target)
      adj[e.source].push(e.target)
      // 处理adj[e.target].push(e.source)
      adj[e.target].push(e.source)
    })
    // 声明 root：保存当前计算或界面状态
    const root = (rootId && nodes.some(n => n.id === rootId)) ? rootId : nodes[0]?.id
    // 处理const dist: Record<string, number> = root ? { [root]: 0 } : {}
    const dist: Record<string, number> = root ? { [root]: 0 } : {}
    // 声明 queue：保存当前计算或界面状态
    const queue = root ? [root] : []
    // 遍历处理：while (queue.length) {，逐项生成或校验结果
    while (queue.length) {
      // 声明 cur：保存当前计算或界面状态
      const cur = queue.shift() as string
      // 遍历处理：for (const nxt of adj[cur] || []) {，逐项生成或校验结果
      for (const nxt of adj[cur] || []) {
        // 条件分支：if (dist[nxt] != null) continue，按判定结果选择执行路径
        if (dist[nxt] != null) continue
        // 处理dist[nxt] = dist[cur] + 1; queue.push(nxt)
        dist[nxt] = dist[cur] + 1; queue.push(nxt)
      }
    }
    // 声明 maxD：对象工具、数学计算
    const maxD = Math.max(1, ...Object.values(dist))
    // 定义处理逻辑：nodes.forEach(n => {，封装可复用行为
    nodes.forEach(n => {
      // 声明 d：保存当前计算或界面状态
      const d = dist[n.id] ?? maxD
      // 声明 arr：保存当前计算或界面状态
      const arr = nodes.filter(x => (dist[x.id] ?? maxD) === d)
      // 声明 idx：保存当前计算或界面状态
      const idx = arr.findIndex(x => x.id === n.id)
      // 声明 a：数学计算
      const a = (idx / Math.max(1, arr.length)) * Math.PI * 2 + d * 0.3
      // 声明 rr：数学计算
      const rr = Math.min(w, h) * (0.08 + (d / maxD) * 0.38)
      // 处理数学计算
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  }
  // 声明 ontology：保存当前计算或界面状态
  const ontology = nodes.filter(n => n.kind === 'ontology')
  // 声明 tasks：任务要素
  const tasks = nodes.filter(n => n.kind === 'task')
  // 声明 instances：知识实例
  const instances = nodes.filter(n => n.kind === 'instance')
  // 声明 terms：运行术语库
  const terms = nodes.filter(n => n.kind === 'term')
  // 声明 l0：本体层级
  const l0 = ontology.filter(n => n.layer === 'L0')
  // 声明 l1：本体层级
  const l1 = ontology.filter(n => ontology.filter(x => x.layer === 'L0').length && n.layer !== 'L0')
  // 处理数学计算
  ring(l0, Math.min(w, h) * 0.10, 0)
  // 处理数学计算
  ring(l1, Math.min(w, h) * 0.20, 0.2)
  // 声明 levels：本体层级、排序
  const levels = [...new Set(tasks.map(n => n.layer || 'L1'))].sort()
  // 定义处理逻辑：levels.forEach((lv, li) => {，封装可复用行为
  levels.forEach((lv, li) => {
    // 处理本体层级
    ring(tasks.filter(n => (n.layer || 'L1') === lv),
      // 处理数学计算
      Math.min(w, h) * (0.235 + li * 0.022), 0.15 + li * 0.1)
  })
  // 处理const buckets: Record<string, GNode[]> = {}
  const buckets: Record<string, GNode[]> = {}
  // 定义处理逻辑：instances.forEach(n => {，封装可复用行为
  instances.forEach(n => {
    // 声明 taskLink：任务要素
    const taskLink = edges.find(e => e.source === n.id && e.target.startsWith('task:'))
    // 声明 link：保存当前计算或界面状态
    const link = taskLink || edges.find(e => e.source === n.id && e.target.startsWith('o:'))
    // 声明 key：保存当前计算或界面状态
    const key = link?.target || 'orphan'
    // 处理;(buckets[key] || (buckets[key] = [])).push(n)
    ;(buckets[key] || (buckets[key] = [])).push(n)
  })
  // 声明 bucketKeys：对象工具
  const bucketKeys = Object.keys(buckets)
  // 声明 orphanKey：保存当前计算或界面状态
  const orphanKey = 'orphan'
  // 声明 realKeys：保存当前计算或界面状态
  const realKeys = bucketKeys.filter(k => k !== orphanKey)
  // 声明 golden：数学计算
  const golden = Math.PI * (3 - Math.sqrt(5))
  // M40：大规模实例时不再按单簇压成实心圆团，改用黄金角螺旋均匀铺开，
  // 保证 1500+ 节点可点选、可拖拽、可看清直接链路
  if (nodes.length > 300) {
    // 按节点类型稳定排序，使同类相邻、分布可复现
    const rank = (n: GNode) => n.kind === 'ontology' ? 0 : n.kind === 'task' ? 1 : n.kind === 'instance' ? 2 : 3
    const sorted = [...nodes].sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id))
    // 画布内均匀铺开，半径随节点数自适应
    const spread = Math.min(w, h) * 0.47
    // 逐节点计算螺旋坐标
    sorted.forEach((n, i) => {
      // 等面积密度半径
      const rr = Math.sqrt((i + 0.5) / sorted.length) * spread
      // 黄金角避免径向对齐
      const a = i * golden
      // 写入布局坐标
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
    // 返回大规模均匀布局
    return pos
  }
  // 分簇中心环半径随分簇数自适应：簇越多环越大，避免簇间重叠
  const clusterRing = Math.min(w, h) * (0.30 + Math.min(0.12, realKeys.length * 0.006))
  // 定义处理逻辑：realKeys.forEach((key, ki) => {，封装可复用行为
  realKeys.forEach((key, ki) => {
    // 声明 arr：保存当前计算或界面状态
    const arr = buckets[key]
    // 声明 baseA：数学计算
    const baseA = (ki / Math.max(1, realKeys.length)) * Math.PI * 2
    // 声明 bcx：数学计算
    const bcx = cx + Math.cos(baseA) * clusterRing
    // 声明 bcy：数学计算
    const bcy = cy + Math.sin(baseA) * clusterRing
    // 单簇半径随规模增长，但受簇间距约束，避免互相覆盖
    const clusterR = Math.min(w, h) * Math.min(0.11, 0.05 + arr.length * 0.0008)
    // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
    arr.forEach((n, i) => {
      // 声明 rr：数学计算
      const rr = Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * clusterR
      // 声明 a：保存当前计算或界面状态
      const a = i * golden
      // 处理数学计算
      pos[n.id] = { x: bcx + Math.cos(a) * rr, y: bcy + Math.sin(a) * rr }
    })
  })
  // 条件分支：if (buckets[orphanKey]) {，按判定结果选择执行路径
  if (buckets[orphanKey]) {
    // 声明 arr：保存当前计算或界面状态
    const arr = buckets[orphanKey]
    // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
    arr.forEach((n, i) => {
      // 声明 rr：数学计算
      const rr = Math.min(w, h) * (0.26 + Math.sqrt((i + 0.5) / Math.max(1, arr.length)) * 0.12)
      // 声明 a：保存当前计算或界面状态
      const a = i * golden
      // 处理数学计算
      pos[n.id] = { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr }
    })
  }
  // 处理数学计算
  ring(terms, Math.min(w, h) * 0.46, 0.35)
  // 返回return pos，交付给调用方或渲染层
  return pos
}
