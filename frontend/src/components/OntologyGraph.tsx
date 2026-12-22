/** 本体图谱结构可视化：基础本体 L0（12 数据组 / R01~R37）与领域本体 L1（多维筛选）。
 *  数据完全来自后端真实本体图谱投影，节点可点击查看属性与来源，边按关系码可筛选。 */
// 模块依赖：副作用钩子、组件状态、记忆化计算，供本文件使用
import { useEffect, useMemo, useState } from 'react'
// 模块依赖：import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react'，供本文件使用
import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react'
// 模块依赖：空态占位，供本文件使用
import { Empty } from '@/components/ui'

// 模块依赖：导出，供本文件使用
export interface OntoNode {
  // 处理id: number
  id: number
  // 处理编码
  code?: string | null
  // 处理中文标签
  labelZh?: string | null
  // 处理英文标签
  labelEn?: string | null
  // 处理DM2 数据组
  dataGroup?: string | null
  // 处理groupZh?: string | null
  groupZh?: string | null
  // 处理本体层级
  layer?: string | null
  // 处理本体要素类型
  elementType?: string | null
  // 处理elementTypeZh?: string | null
  elementTypeZh?: string | null
  // 处理领域来源
  domain?: string | null
  // 处理domainZh?: string | null
  domainZh?: string | null
  // 处理semanticRole?: string | null
  semanticRole?: string | null
  // 处理standardTermCode?: string | null
  standardTermCode?: string | null
  // 处理dm2RelationCode?: string | null
  dm2RelationCode?: string | null
  // 处理来源引用
  sourceRef?: string | null
  // 处理冻结不可编辑
  frozen?: boolean
}

// 模块依赖：导出，供本文件使用
export interface OntoEdge {
  // 处理id?: number
  id?: number
  // 处理source: number
  source: number
  // 处理target: number
  target: number
  // 处理关系码
  relationCode?: string | null
  // 处理relationZh?: string | null
  relationZh?: string | null
  // 处理domainRange?: string | null
  domainRange?: string | null
  // 处理implStatus?: string | null
  implStatus?: string | null
  // 处理来源引用
  sourceRef?: string | null
}

// 定义数据结构 Pos：约束前后端字段契约
type Pos = { x: number; y: number; r: number }

// 声明 BASE_W：保存当前计算或界面状态
const BASE_W = 960
// 声明 BASE_H：保存当前计算或界面状态
const BASE_H = 600
// 处理const TYPE_COLORS: Record<string, string> = {
const TYPE_COLORS: Record<string, string> = {
  // 处理实体要素
  entity: 'var(--color-accent)',
  // 处理关系
  relation: 'var(--color-signal)',
  // 处理规则通道
  rule: 'var(--color-success)',
  // 处理公理要素
  axiom: 'var(--color-warn)',
  // 处理函数要素
  function: 'var(--color-info)',
  // 处理动作要素
  action: 'var(--color-accent-hover)',
  // 处理任务要素
  task: 'var(--color-signal)',
}

// 模块依赖：本体图谱结构画布、函数要素、导出，供本文件使用
export default function OntologyGraph({ nodes, edges, mode, relationFilter }: {
  // 处理领域来源
  nodes: OntoNode[]; edges: OntoEdge[]; mode: 'foundation' | 'domain';
  // 处理relationFilter?: string | null
  relationFilter?: string | null
}) {
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [hover, setHover] = useState<number | null>(null)
  // 组件状态：视图，状态变化触发界面重绘
  const [view, setView] = useState({ x: 0, y: 0, w: BASE_W, h: BASE_H })
  // 组件状态：状态变化触发界面重绘
  const [showL0Edges, setShowL0Edges] = useState(true)

  // 声明 layout：记忆化计算
  const layout = useMemo(() => {
    // 处理const pos: Record<number, Pos> = {}
    const pos: Record<number, Pos> = {}
    // 条件分支：if (mode === 'foundation') {，按判定结果选择执行路径
    if (mode === 'foundation') {
      // 声明 cx：保存当前计算或界面状态
      const cx = BASE_W / 2, cy = BASE_H / 2, r = 205
      // 定义处理逻辑：nodes.forEach((n, i) => {，封装可复用行为
      nodes.forEach((n, i) => {
        // 声明 a：数学计算
        const a = (i / Math.max(1, nodes.length)) * Math.PI * 2 - Math.PI / 2
        // 处理数学计算
        pos[n.id] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, r: 26 }
      })
      // 返回return pos，交付给调用方或渲染层
      return pos
    }
    // 领域本体：按 DM2 12 数据组分簇，簇内环形排布
    const groups: Record<string, OntoNode[]> = {}
    // 定义处理逻辑：nodes.forEach(n => {，封装可复用行为
    nodes.forEach(n => {
      // 声明 g：DM2 数据组
      const g = n.dataGroup || '未分类'
      // 处理;(groups[g] || (groups[g] = [])).push(n)
      ;(groups[g] || (groups[g] = [])).push(n)
    })
    // 声明 keys：对象工具、排序
    const keys = Object.keys(groups).sort()
    // 声明 clusterR：保存当前计算或界面状态
    const clusterR = 205
    // 定义处理逻辑：keys.forEach((key, gi) => {，封装可复用行为
    keys.forEach((key, gi) => {
      // 声明 a：数学计算
      const a = (gi / Math.max(1, keys.length)) * Math.PI * 2 - Math.PI / 2
      // 声明 cx：数学计算
      const cx = keys.length === 1 ? BASE_W / 2 : BASE_W / 2 + Math.cos(a) * clusterR * 1.35
      // 声明 cy：数学计算
      const cy = keys.length === 1 ? BASE_H / 2 : BASE_H / 2 + Math.sin(a) * clusterR * 0.9
      // 声明 arr：保存当前计算或界面状态
      const arr = groups[key]
      // 声明 innerR：保存当前计算或界面状态
      const innerR = keys.length === 1
        // 处理数学计算
        ? Math.min(175, 52 + Math.sqrt(arr.length) * 20)
        // 处理数学计算
        : Math.min(95, 20 + Math.sqrt(arr.length) * 14)
      // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
      arr.forEach((n, i) => {
        // 声明 ang：数学计算
        const ang = (i / Math.max(1, arr.length)) * Math.PI * 2
        // 声明 rr：保存当前计算或界面状态
        const rr = arr.length === 1 ? 0 : innerR * (0.45 + 0.55 * ((i % 3) / 2))
        // 处理pos[n.id] = {
        pos[n.id] = {
          // 处理数学计算
          x: cx + Math.cos(ang) * rr,
          // 处理数学计算
          y: cy + Math.sin(ang) * rr,
          // 处理r: arr.length > 60 ? 4 : arr.length > 20 ? 5.5 : 7,
          r: arr.length > 60 ? 4 : arr.length > 20 ? 5.5 : 7,
        }
      })
    })
    // 返回return pos，交付给调用方或渲染层
    return pos
  // 处理}, [nodes, mode])
  }, [nodes, mode])

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => { setView({ x: 0, y: 0, w: BASE_W, h: BASE_H }) }, [mode, nodes.length])
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => { setSelected(null) }, [mode])

  // 声明 visibleEdges：记忆化计算
  const visibleEdges = useMemo(() => {
    // 声明 kept：保存当前计算或界面状态
    const kept = edges.filter(e => posOf(e.source) && posOf(e.target))
    // 条件分支：if (mode === 'foundation' && !relationFilter) {，按判定结果选择执行路径
    if (mode === 'foundation' && !relationFilter) {
      // 未筛选关系码：按 (source,target) 聚合真实骨架边，防止 322 条边糊成一团
      const agg = new Map<string, { source: number; target: number; codes: Set<string>; n: number }>()
      // 定义处理逻辑：kept.forEach(e => {，封装可复用行为
      kept.forEach(e => {
        // 声明 k：保存当前计算或界面状态
        const k = `${e.source}-${e.target}`
        // 声明 cur：保存当前计算或界面状态
        const cur = agg.get(k) || { source: e.source, target: e.target, codes: new Set(), n: 0 }
        // 条件分支：关系码，按判定结果选择执行路径
        if (e.relationCode) cur.codes.add(e.relationCode)
        // 处理cur.n += 1
        cur.n += 1
        // 处理agg.set(k, cur)
        agg.set(k, cur)
      })
      // 遍历处理：return [...agg.values()].map((a, i) => ({，逐项生成或校验结果
      return [...agg.values()].map((a, i) => ({
        // 处理id: -i - 1, source: a.source, target: a.target,
        id: -i - 1, source: a.source, target: a.target,
        // 处理中文字段标签映射
        label: `${[...a.codes].slice(0, 3).join('/')}${a.codes.size > 3 ? `+${a.codes.size - 3}` : ''}`,
        // 处理关系码
        count: a.n, implStatus: 'aggregated', relationCode: [...a.codes].join(','), relationZh: '',
      }))
    }
    // 遍历处理：return kept.slice(0, 400).map(e => ({，逐项生成或校验结果
    return kept.slice(0, 400).map(e => ({
      // 处理关系码、中文字段标签映射
      ...e, label: e.relationCode || '', count: 1,
    }))
    // 定义处理逻辑：函数要素，封装可复用行为
    function posOf(id: number) { return layout[id] }
  // 处理}, [edges, layout, mode, relationFilter])
  }, [edges, layout, mode, relationFilter])

  // 声明 displayEdges：记忆化计算、领域来源
  const displayEdges = useMemo(() => mode === 'domain' && !showL0Edges
    // 处理? visibleEdges.filter(e => layout[e.source] && layout[e.target] 
    ? visibleEdges.filter(e => layout[e.source] && layout[e.target] &&
        // 处理本体层级
        nodes.find(n => n.id === e.source)?.layer !== 'L0' &&
        // 处理本体层级
        nodes.find(n => n.id === e.target)?.layer !== 'L0')
    // 处理: visibleEdges, [visibleEdges, mode, showL0Edges, layout, nodes]
    : visibleEdges, [visibleEdges, mode, showL0Edges, layout, nodes])

  // 声明 sel：保存当前计算或界面状态
  const sel = nodes.find(n => n.id === selected) || null
  // 声明 focus：保存当前计算或界面状态
  const focus = selected ?? hover
  // 处理const degree: Record<number, number> = {}
  const degree: Record<number, number> = {}
  // 定义处理逻辑：edges.forEach(e => { degree[e.source] = (degree[e.source] ||，封装可复用行为
  edges.forEach(e => { degree[e.source] = (degree[e.source] || 0) + 1; degree[e.target] = (degree[e.target] || 0) + 1 })

  // 定义处理逻辑：函数要素，封装可复用行为
  function zoom(factor: number) {
    // 定义处理逻辑：setView(v => {，封装可复用行为
    setView(v => {
      // 声明 w：数学计算
      const w = Math.max(240, Math.min(BASE_W * 2, v.w * factor))
      // 返回return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - w * (v.h / ，交付给调用方或渲染层
      return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - w * (v.h / v.w)) / 2, w, h: w * (v.h / v.w) }
    })
  }

  // 条件分支：空态占位，按判定结果选择执行路径
  if (nodes.length === 0) return <Empty text="当前筛选条件下没有本体节点" />

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="ontograph">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="ontograph-bar">
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="ontograph-stat">节点 <b>{nodes.length}</b> · 关系边 <b>{displayEdges.length}</b></span>
        {/* 表达式/配置：领域来源，绑定数据与事件 */}
        {mode === 'domain' && (
          // 界面元素 label：中文字段标签映射
          <label className="ontograph-check">
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input type="checkbox" checked={showL0Edges} onChange={e => setShowL0Edges(e.target.checked)} />
            显示 L0 底座边
          {/* 界面元素 label：中文字段标签映射 */}
          </label>
        )}
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="ontograph-legend">
          {/* 遍历处理：对象工具，逐项生成或校验结果 */}
          {Object.entries(TYPE_COLORS).slice(0, 7).map(([k, color]) => (
            // 界面元素 span：承载页面结构与交互控件
            <span key={k}><i style={{ background: color }} />{k}</span>
          ))}
        {/* 界面元素 span：承载页面结构与交互控件 */}
        </span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="ontograph-tools">
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" title="放大" onClick={() => zoom(0.8)}><ZoomIn size={13} /></button>
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" title="缩小" onClick={() => zoom(1.25)}><ZoomOut size={13} /></button>
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" title="适应画布" onClick={() => setView({ x: 0, y: 0, w: BASE_W, h: BASE_H })}>
            {/* 界面元素 Maximize2：承载页面结构与交互控件 */}
            <Maximize2 size={13} />
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        </span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="ontograph-stage">
        {/* 界面元素 svg：视图、角色 */}
        <svg viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`} className="ontograph-svg" role="img">
          {/* 界面元素 defs：承载页面结构与交互控件 */}
          <defs>
            {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
            <radialGradient id="og-halo" cx="50%" cy="50%" r="50%">
              {/* 界面元素 stop：偏移量 */}
              <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.10" />
              {/* 界面元素 stop：偏移量 */}
              <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
            {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
            </radialGradient>
          {/* 界面元素 defs：承载页面结构与交互控件 */}
          </defs>
          {/* 界面元素 rect：承载页面结构与交互控件 */}
          <rect x="0" y="0" width={BASE_W} height={BASE_H} fill="var(--color-surface-muted)" />
          {/* 界面元素 circle：承载页面结构与交互控件 */}
          <circle cx={BASE_W / 2} cy={BASE_H / 2} r={BASE_H * 0.47} fill="url(#og-halo)" />
          {/* 表达式/配置：｛mode === 'foundation' && (，绑定数据与事件 */}
          {mode === 'foundation' && (
            // 界面元素 circle：承载页面结构与交互控件
            <circle cx={BASE_W / 2} cy={BASE_H / 2} r={205} fill="none"
              stroke="var(--color-border)" strokeDasharray="4 6" strokeWidth="1" />
          )}
          {/* 定义处理逻辑：｛displayEdges.map(e => ｛，封装可复用行为 */}
          {displayEdges.map(e => {
            // 声明 a：保存当前计算或界面状态
            const a = layout[e.source], b = layout[e.target]
            // 条件分支：if (!a || !b) return null，按判定结果选择执行路径
            if (!a || !b) return null
            // 声明 active：保存当前计算或界面状态
            const active = focus == null || focus === e.source || focus === e.target
            // 声明 mx：保存当前计算或界面状态
            const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2
            // 声明 dx：保存当前计算或界面状态
            const dx = b.x - a.x, dy = b.y - a.y
            // 声明 len：数学计算
            const len = Math.max(1, Math.hypot(dx, dy))
            // 声明 cx：数学计算
            const cx = mx - (dy / len) * Math.min(40, len * 0.16)
            // 声明 cy：数学计算
            const cy = my + (dx / len) * Math.min(40, len * 0.16)
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={e.id} opacity={active ? (mode === 'foundation' ? 0.5 : 0.32) : 0.06}>
                {/* 界面元素 title：关系码、标题 */}
                <title>{`${e.relationCode || ''} ${e.relationZh || ''} · ${e.count || 1} 条真实边`}</title>
                {/* 界面元素 path：承载页面结构与交互控件 */}
                <path d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${b.x} ${b.y}`} fill="none"
                  stroke="var(--color-accent)" strokeWidth={mode === 'foundation' ? Math.min(2.6, 0.8 + (e.count || 1) * 0.12) : 0.85} />
                {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
                {mode === 'foundation' && e.label && focus != null && active && (
                  // 界面元素 text：承载页面结构与交互控件
                  <text x={cx} y={cy} textAnchor="middle" fontSize="9"
                    fontFamily="var(--font-mono)" fill="var(--color-meta)">{e.label}</text>
                )}
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
          {/* 定义处理逻辑：｛nodes.map(n => ｛，封装可复用行为 */}
          {nodes.map(n => {
            // 声明 p：保存当前计算或界面状态
            const p = layout[n.id]
            // 条件分支：if (!p) return null，按判定结果选择执行路径
            if (!p) return null
            // 声明 color：本体要素类型、实体要素
            const color = TYPE_COLORS[n.elementType || 'entity'] || 'var(--color-accent)'
            // 声明 isSel：保存当前计算或界面状态
            const isSel = selected === n.id
            // 声明 isHover：保存当前计算或界面状态
            const isHover = hover === n.id
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：翻译
              <g key={n.id} transform={`translate(${p.x},${p.y})`}
                style={{ cursor: 'pointer' }}
                onClick={() => setSelected(isSel ? null : n.id)}
                onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)}>
                {/* 表达式/配置：｛(isSel || isHover) && (，绑定数据与事件 */}
                {(isSel || isHover) && (
                  // 界面元素 circle：承载页面结构与交互控件
                  <circle r={p.r + 7} fill="none" stroke={color} strokeWidth="1.2" opacity="0.6" />
                )}
                {/* 界面元素 circle：承载页面结构与交互控件 */}
                <circle r={p.r} fill="var(--color-surface-raised)" stroke={color}
                  strokeWidth={isSel ? 2.6 : mode === 'foundation' ? 1.8 : 1.1} />
                {/* 界面元素 circle：数学计算 */}
                <circle r={Math.max(2, p.r * 0.32)} fill={color} opacity="0.85" />
                {/* 表达式/配置：｛mode === 'foundation' && (，绑定数据与事件 */}
                {mode === 'foundation' && (
                  // 处理<>
                  <>
                    {/* 界面元素 text：承载页面结构与交互控件 */}
                    <text y={p.r + 16} textAnchor="middle" fontSize="12" fontWeight="600"
                      fill="var(--color-fg)">{n.groupZh || n.labelZh}</text>
                    {/* 界面元素 text：承载页面结构与交互控件 */}
                    <text y={p.r + 30} textAnchor="middle" fontSize="9"
                      fontFamily="var(--font-mono)" fill="var(--color-meta)">{n.code}</text>
                  {/* 处理</> */}
                  </>
                )}
                {/* 表达式/配置：领域来源，绑定数据与事件 */}
                {(isSel || isHover || (mode === 'domain' && nodes.length <= 40)) && mode === 'domain' && (
                  // 界面元素 text：承载页面结构与交互控件
                  <text y={-p.r - 8} textAnchor="middle" fontSize="11" fontWeight="600"
                    fill="var(--color-fg)">{String(n.labelZh || '').slice(0, 22)}</text>
                )}
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        </svg>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛sel && (，绑定数据与事件 */}
      {sel && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="ontograph-detail">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="spread">
            {/* 界面元素 b：中文标签、编码 */}
            <b>{sel.labelZh || sel.code}</b>
            {/* 界面元素 span：本体要素类型、本体层级 */}
            <span className="badge badge-info">{sel.layer === 'L0' ? 'L0 冻结基础本体' : `${sel.layer} ${sel.elementTypeZh || sel.elementType}`}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="ontograph-detail-grid">
            {/* 界面元素 div：编码 */}
            <div><span>编码</span><span className="mono">{sel.code || sel.standardTermCode || '—'}</span></div>
            {/* 界面元素 div：英文标签 */}
            <div><span>英文名</span><span>{sel.labelEn || '—'}</span></div>
            {/* 界面元素 div：DM2 数据组 */}
            <div><span>DM2 数据组</span><span>{sel.groupZh || sel.dataGroup || '—'}</span></div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div><span>领域来源</span><span>{sel.domainZh || '—'}</span></div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div><span>语义角色</span><span className="mono">{sel.semanticRole || '—'}</span></div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div><span>关联边数</span><span className="mono">{degree[sel.id] || 0}</span></div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div><span>DM2 关系码</span><span className="mono">{sel.dm2RelationCode || '—'}</span></div>
            {/* 界面元素 div：来源引用 */}
            <div><span>来源依据</span><span>{sel.sourceRef || '—'}</span></div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
