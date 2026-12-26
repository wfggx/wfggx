// 模块依赖：记忆化回调、副作用钩子、组件状态、记忆化计算、可变引用，供本文件使用
import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
// 模块依赖：import { Radar, Activity, Layers3, Target, Search, Maximize2，供本文件使用
import { Radar, Activity, Layers3, Target, Search, Maximize2, Pause, Play, ChevronRight,
  // 处理CheckCircle2, XCircle, ArrowRight, Pencil, Save, RotateCcw } fro
  CheckCircle2, XCircle, ArrowRight, Pencil, Save, RotateCcw } from 'lucide-react'
// 模块依赖：路由，供本文件使用
import { Link } from 'react-router-dom'
// 模块依赖：异步数据加载、消息提示、页面标题栏、错误提示框、加载占位，供本文件使用
import { PageHead, Loading, ErrorBox, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { graphApi, opsApi, domainOntologyApi, acceptanceApi, reviewApi, standardTermApi } from '@/lib/api'
// 模块依赖：图谱，供本文件使用
import { KIND_LABEL, type GNode, type GEdge, type GraphData } from './graph/graphLayout'
// M43：入口关系图统一中英双语标签
import { relationDisplay, dataGroupDisplay } from '@/lib/labels'
// 模块依赖：图谱，供本文件使用
import { layoutMode, MODE_OPTIONS, type ModeKey, type ModePos } from './graph/graphModes'
// 模块依赖：import { useGraphEdits, type BaseNode } from '@/components/g，供本文件使用
import { useGraphEdits, type BaseNode } from '@/components/graphNode/useGraphEdits'
// 模块依赖：import NodeEditPanel from '@/components/graphNode/NodeEditPa，供本文件使用
import NodeEditPanel from '@/components/graphNode/NodeEditPanel'
// 模块依赖：九维来源面板，供本文件使用
import SourcePanel from '@/components/SourcePanel'

/** 大屏固定配色（青蓝 HUD，不随明暗主题切换） */
const HUD: Record<string, string> = {
  // 处理知识实例、运行术语库、任务要素
  ontology: '#38BDF8', task: '#F5B642', instance: '#22D3EE', term: '#A78BFA',
  // 处理manual: '#F472B6',
  manual: '#F472B6',
  // M43：规定级条目与来源文档节点配色
  statement: '#34D399', document: '#94A3B8',
}
// 声明 KINDS：知识实例、运行术语库、任务要素
const KINDS = ['ontology', 'task', 'instance', 'statement', 'document']
// 声明 W：保存当前计算或界面状态
const W = 1000, H = 660

/** 环形仪表：显示比例 */
function Gauge({ value, label, color = '#38BDF8' }: { value: number; label: string; color?: string }) {
  // 声明 r：数学计算
  const r = 30, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(1, value))
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="sit-gauge">
      {/* 界面元素 svg：承载页面结构与交互控件 */}
      <svg viewBox="0 0 80 80" width="80" height="80">
        {/* 界面元素 circle：承载页面结构与交互控件 */}
        <circle cx="40" cy="40" r={r} fill="none" stroke="#123246" strokeWidth="6" />
        {/* 界面元素 circle：承载页面结构与交互控件 */}
        <circle cx="40" cy="40" r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={`${c * pct} ${c}`} transform="rotate(-90 40 40)" className="sit-gauge-arc" />
        {/* 界面元素 text：数学计算 */}
        <text x="40" y="44" textAnchor="middle" fill="#E6F4FF" fontSize="16" fontFamily="var(--font-mono)">{Math.round(pct * 100)}%</text>
      {/* 界面元素 svg：承载页面结构与交互控件 */}
      </svg>
      {/* 界面元素 span：中文字段标签映射 */}
      <span className="sit-gauge-label">{label}</span>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 数字跳动显示（真实统计值，用等宽字体模拟计数器） */
function Counter({ value, pad = 0 }: { value: number; pad?: number }) {
  // 声明 s：字符串工具
  const s = String(value).padStart(pad, '0')
  // 遍历处理：return <span className="sit-counter">{s.split('').map((ch, i，逐项生成或校验结果
  return <span className="sit-counter">{s.split('').map((ch, i) => <b key={i}>{ch}</b>)}</span>
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Situation() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：知识实例、组件状态、运行术语库、任务要素，状态变化触发界面重绘
  const [kinds, setKinds] = useState<Record<string, boolean>>({ ontology: true, task: true, instance: true, statement: true, document: true })
  // 组件状态：领域来源，状态变化触发界面重绘
  const [domain, setDomain] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [docId, setDocId] = useState<number | ''>('')
  // 组件状态：状态变化触发界面重绘
  const [keyword, setKeyword] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [appliedKeyword, setAppliedKeyword] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<string | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [cruise, setCruise] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [fullscreen, setFullscreen] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [mode, setMode] = useState<ModeKey>('terrain')
  // 组件状态：状态变化触发界面重绘
  const [editMode, setEditMode] = useState(false)
  // 声明 svgRef：可变引用
  const svgRef = useRef<SVGSVGElement | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [svgEl, setSvgEl] = useState<SVGSVGElement | null>(null)
  // 声明 setSvgRef：记忆化回调
  const setSvgRef = useCallback((el: SVGSVGElement | null) => { svgRef.current = el; setSvgEl(el) }, [])
  // 声明 dragRef：可变引用
  const dragRef = useRef<{ id: string; sx: number; sy: number; ox: number; oy: number } | null>(null)
  // 声明 panRef：可变引用
  const panRef = useRef<{ sx: number; sy: number; ox: number; oy: number } | null>(null)
  // 组件状态：视图，状态变化触发界面重绘
  const [view, setView] = useState({ k: 1, x: 0, y: 0 })
  // 组件状态：状态变化触发界面重绘
  const [focusHops, setFocusHops] = useState<0 | 1 | 2>(0)
  // 组件状态：状态变化触发界面重绘
  const [labelDensity, setLabelDensity] = useState<'key' | 'more' | 'all'>('key')

  // 异步加载数据：异步数据加载、图谱，依赖变化时重新请求后端
  const graph = useAsync(
    // maxNodes 覆盖全量实例（约 530），确保按条令筛选后数量完整；画布仍只渲染 top 150 降噪
    () => graphApi.data({ maxNodes: 800, showWeak: false, ...(docId ? { documentId: docId } : {}) }) as Promise<GraphData>,
    // 处理[docId]
    [docId]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const graphDocs = useAsync(() => graphApi.documents(), [])
  // 异步加载数据：异步数据加载、运行指标，依赖变化时重新请求后端
  const metrics = useAsync(() => opsApi.metrics(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const dstats = useAsync(() => domainOntologyApi.stats(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const report = useAsync(() => acceptanceApi.report(), [])
  // 异步加载数据：异步数据加载、复核，依赖变化时重新请求后端
  const review = useAsync(() => reviewApi.queue('pending', 1, 1), [])
  // M44：标准术语真实统计，替换图谱中恒为 0 的术语节点口径
  const stdStats = useAsync(() => standardTermApi.stats(), [])

  // 声明 g：图谱
  const g = graph.data
  // 声明 scale：运行指标
  const scale = metrics.data?.scale || {}
  // 声明 quality：运行指标
  const quality = metrics.data?.quality || {}
  // 声明 dstat：保存当前计算或界面状态
  const dstat = dstats.data || {}

  // 筛选 + 取高连接度节点，避免视觉过载
  const filtered = useMemo(() => {
    // 条件分支：if (!g) return null，按判定结果选择执行路径
    if (!g) return null
    // 声明 nodes：保存当前计算或界面状态
    let nodes = g.nodes.filter(n => kinds[n.kind])
    // 条件分支：知识实例、领域来源，按判定结果选择执行路径
    if (domain) nodes = nodes.filter(n => n.domain === domain || n.kind === 'instance')
    // 条件分支：if (appliedKeyword) {，按判定结果选择执行路径
    if (appliedKeyword) {
      // 声明 q：保存当前计算或界面状态
      const q = appliedKeyword.toLowerCase()
      // 处理英文标签、中文字段标签映射
      nodes = nodes.filter(n => n.label.toLowerCase().includes(q) || (n.labelEn || '').toLowerCase().includes(q))
    }
    // 处理const deg: Record<string, number> = {}
    const deg: Record<string, number> = {}
    // 定义处理逻辑：nodes.forEach(n => { deg[n.id] = 0 })，封装可复用行为
    nodes.forEach(n => { deg[n.id] = 0 })
    // 定义处理逻辑：g.edges.forEach(e => { if (deg[e.source] != null) deg[e.sour，封装可复用行为
    g.edges.forEach(e => { if (deg[e.source] != null) deg[e.source]++; if (deg[e.target] != null) deg[e.target]++ })
    // 声明 top：排序
    const top = [...nodes].sort((a, b) => (deg[b.id] ?? 0) - (deg[a.id] ?? 0)).slice(0, 150)
    // 声明 ids：保存当前计算或界面状态
    const ids = new Set(top.map(n => n.id))
    // 声明 edges：保存当前计算或界面状态
    const edges = g.edges.filter(e => ids.has(e.source) && ids.has(e.target))
    // 返回return { nodes: top, edges, deg }，交付给调用方或渲染层
    return { nodes: top, edges, deg }
  // 处理领域来源
  }, [g, kinds, domain, appliedKeyword])

  // 声明 baseNodes：记忆化计算
  const baseNodes = useMemo<BaseNode[]>(() => (filtered?.nodes || []).map(n => ({
    // 处理领域来源、中文字段标签映射
    id: n.id, label: n.displayLabel || n.label, displayLabel: n.displayLabel || n.label,
    labelEn: n.labelEn, labelZh: n.labelZh,
    kind: n.kind, group: n.dataGroupZh || n.domain, dataGroup: n.dataGroup, dataGroupZh: n.dataGroupZh,
    // 处理文档标识
    refId: n.refId, documentId: n.documentId, documentTitle: n.documentTitle, versionNo: n.versionNo,
  // 处理})), [filtered])
  })), [filtered])
  // 声明 baseEdges：记忆化计算
  const baseEdges = useMemo<GEdge[]>(() => filtered?.edges || [], [filtered])

  // 布局只依赖数据 + 模式，不依赖 selected——避免点选节点时重置人工编辑
  const layoutPositions = useMemo<Record<string, ModePos>>(
    // 处理() => layoutMode(mode, baseNodes, baseEdges, W, H), [mode, baseN
    () => layoutMode(mode, baseNodes, baseEdges, W, H), [mode, baseNodes, baseEdges])

  // 声明 edits：保存当前计算或界面状态
  const edits = useGraphEdits(baseNodes, baseEdges, {
    // 处理load: () => graphApi.edits(),
    load: () => graphApi.edits(),
    // 处理请求体
    save: body => graphApi.saveEdits(body),
    // 处理reset: () => graphApi.resetEdits(),
    reset: () => graphApi.resetEdits(),
  // 处理}, layoutPositions)
  }, layoutPositions)

  // 声明 nodes：保存当前计算或界面状态
  const nodes = edits.nodes as (BaseNode & { kind?: string })[]
  // 声明 edges：保存当前计算或界面状态
  const edges = edits.edges
  // 声明 positions：保存当前计算或界面状态
  const positions = edits.positions
  // 声明 nodeById：记忆化计算、对象工具
  const nodeById = useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes])

  // 供右侧/词云使用的度数表（合并人工节点）
  const degMap = useMemo(() => {
    // 处理const d: Record<string, number> = {}
    const d: Record<string, number> = {}
    // 定义处理逻辑：nodes.forEach(n => { d[n.id] = 0 })，封装可复用行为
    nodes.forEach(n => { d[n.id] = 0 })
    // 定义处理逻辑：edges.forEach(e => { if (d[e.source] != null) d[e.source]++;，封装可复用行为
    edges.forEach(e => { if (d[e.source] != null) d[e.source]++; if (d[e.target] != null) d[e.target]++ })
    // 返回return d，交付给调用方或渲染层
    return d
  // 处理}, [nodes, edges])
  }, [nodes, edges])

  // 自动巡航：轮播高连接度节点（编辑模式关闭，避免干扰拖动）
  useEffect(() => {
    // 条件分支：if (!cruise || editMode || nodes.length < 3) return，按判定结果选择执行路径
    if (!cruise || editMode || nodes.length < 3) return
    // 声明 timer：保存当前计算或界面状态
    const timer = setInterval(() => {
      // 声明 pool：排序
      const pool = [...nodes].sort((a, b) => (degMap[b.id] ?? 0) - (degMap[a.id] ?? 0)).slice(0, 12)
      // 定义处理逻辑：setSelected(prev => {，封装可复用行为
      setSelected(prev => {
        // 声明 i：保存当前计算或界面状态
        const i = pool.findIndex(n => n.id === prev)
        // 返回return pool[(i + 1) % pool.length]?.id || prev，交付给调用方或渲染层
        return pool[(i + 1) % pool.length]?.id || prev
      })
    // 处理}, 2600)
    }, 2600)
    // 返回return () => clearInterval(timer)，交付给调用方或渲染层
    return () => clearInterval(timer)
  // 处理}, [cruise, editMode, nodes, degMap])
  }, [cruise, editMode, nodes, degMap])

  // 选中节点详情（读取人工修订后的名称）
  useEffect(() => {
    // 条件分支：if (!selected) { setDetail(null); return }，按判定结果选择执行路径
    if (!selected) { setDetail(null); return }
    // 声明 n：保存当前计算或界面状态
    const n = nodeById[selected]
    // 条件分支：if (!n) return，按判定结果选择执行路径
    if (!n) return
    // 声明 alive：保存当前计算或界面状态
    let alive = true
    // 声明 kind：知识实例
    const kind = n.kind || 'instance'
    // 声明 refId：数值工具
    const refId = Number((filtered?.nodes.find(x => x.id === selected) as GNode | undefined)?.refId || 0)
    // 条件分支：中文字段标签映射，按判定结果选择执行路径
    if (!refId) { setDetail({ label: n.displayLabel || n.label, kind, manual: true }); return }
    // 定义处理逻辑：节点，封装可复用行为
    graphApi.node(kind, refId).then(d => { if (alive) setDetail(d as Record<string, unknown>) })
      // 定义处理逻辑：中文字段标签映射，封装可复用行为
      .catch(() => { if (alive) setDetail({ label: n.displayLabel || n.label, kind }) })
    // 定义处理逻辑：return () => { alive = false }，封装可复用行为
    return () => { alive = false }
  // 处理}, [selected, nodeById, filtered])
  }, [selected, nodeById, filtered])

  // 右侧：该节点关系类型分布 + 关联节点（用人工修订后的边）
  const focus = useMemo(() => {
    // 条件分支：if (!selected) return null，按判定结果选择执行路径
    if (!selected) return null
    // 处理const byType: Record<string, number> = {}
    const byType: Record<string, number> = {}
    // 处理中文字段标签映射
    const neighbors: { id: string; label: string; kind: string; rel: string }[] = []
    // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
    edges.forEach(e => {
      // 条件分支：if (e.source !== selected && e.target !== selected) return，按判定结果选择执行路径
      if (e.source !== selected && e.target !== selected) return
      // 声明 t：关系
      // M43：关系统计与邻居链路显示中英并列关系名
      const t = relationDisplay((e as GEdge).relation || (e as GEdge).type, g?.dictionary?.relations)
      // 处理byType[t] = (byType[t] || 0) + 1
      byType[t] = (byType[t] || 0) + 1
      // 声明 otherId：保存当前计算或界面状态
      const otherId = e.source === selected ? e.target : e.source
      // 声明 other：保存当前计算或界面状态
      const other = nodeById[otherId]
      // 条件分支：中文字段标签映射，按判定结果选择执行路径
      if (other) neighbors.push({ id: other.id, label: edits.labels[other.id] ?? other.label, kind: other.kind || 'manual', rel: t })
    })
    // 返回总条数，交付给调用方或渲染层
    return { byType, neighbors: neighbors.slice(0, 8), total: neighbors.length }
  // 处理}, [selected, edges, nodeById, edits.labels])
  }, [selected, edges, nodeById, edits.labels])

  // 聚焦邻域：选中节点后按 hops 计算可见节点集合（0 = 不聚焦，全部可见）
  const focusIds = useMemo(() => {
    // 条件分支：if (!selected || focusHops === 0) return null，按判定结果选择执行路径
    if (!selected || focusHops === 0) return null
    // 处理const adj: Record<string, Set<string>> = {}
    const adj: Record<string, Set<string>> = {}
    // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
    edges.forEach(e => {
      // 条件分支：if (!adj[e.source]) adj[e.source] = new Set()，按判定结果选择执行路径
      if (!adj[e.source]) adj[e.source] = new Set()
      // 条件分支：if (!adj[e.target]) adj[e.target] = new Set()，按判定结果选择执行路径
      if (!adj[e.target]) adj[e.target] = new Set()
      // 处理adj[e.source].add(e.target)
      adj[e.source].add(e.target)
      // 处理adj[e.target].add(e.source)
      adj[e.target].add(e.source)
    })
    // 声明 seen：保存当前计算或界面状态
    const seen = new Set([selected])
    // 声明 frontier：保存当前计算或界面状态
    let frontier = [selected]
    // 声明 h：保存当前计算或界面状态
    for (let h = 0; h < focusHops; h++) {
      // 处理const next: string[] = []
      const next: string[] = []
      // 定义处理逻辑：frontier.forEach(id => (adj[id] || []).forEach(nb => { if (!，封装可复用行为
      frontier.forEach(id => (adj[id] || []).forEach(nb => { if (!seen.has(nb)) { seen.add(nb); next.push(nb) } }))
      // 处理frontier = next
      frontier = next
    }
    // 返回return seen，交付给调用方或渲染层
    return seen
  // 处理}, [selected, focusHops, edges])
  }, [selected, focusHops, edges])

  // 声明 wordCloud：记忆化计算
  const wordCloud = useMemo(() => {
    // 条件分支：if (!filtered) return []，按判定结果选择执行路径
    if (!filtered) return []
    // 返回return [...filtered.nodes]，交付给调用方或渲染层
    const seen = new Set<string>()  // 按节点 id 去重，避免同词在词云重复出现
    return [...filtered.nodes]
      // 处理知识实例、中文字段标签映射
      .filter(n => n.label.length <= 12 && n.kind === 'instance' && !seen.has(n.id) && seen.add(n.id))
      // 处理排序
      .sort((a, b) => (degMap[b.id] ?? 0) - (degMap[a.id] ?? 0))
      // 处理.slice(0, 16)
      .slice(0, 16)
      // 遍历处理：中文字段标签映射，逐项生成或校验结果
      .map(n => ({ ...n, label: edits.labels[n.id] ?? n.displayLabel ?? n.label }))
  // 处理}, [filtered, degMap, edits.labels])
  }, [filtered, degMap, edits.labels])

  // 声明 selectedNode：保存当前计算或界面状态
  const selectedNode = nodeById[selected || '']
  // 声明 loading：运行指标、图谱
  const loading = graph.loading || metrics.loading || dstats.loading
  // 声明 modeInfo：保存当前计算或界面状态
  const modeInfo = MODE_OPTIONS.find(([k]) => k === mode) || MODE_OPTIONS[0]
  // 来源面板：任务节点暂无独立来源接口，其余映射为实例/本体/术语
  const srcKind = selectedNode && (selectedNode.kind === 'instance' || selectedNode.kind === 'ontology' || selectedNode.kind === 'term')
    // 处理? selectedNode.kind : null
    ? selectedNode.kind : null
  // 声明 srcId：保存当前计算或界面状态
  const srcId = (selectedNode as GNode | undefined)?.refId || null

  // ---- 节点点选/拖动（编辑模式）+ 画布平移 ----
  function ptrDown(e: PointerEvent<SVGGElement>, id: string) {
    // 处理setSelected(id)
    setSelected(id)
    // 条件分支：if (!editMode) return，按判定结果选择执行路径
    if (!editMode) return
    // 处理e.stopPropagation()
    e.stopPropagation()
    // 声明 p：保存当前计算或界面状态
    const p = positions[id]
    // 条件分支：if (!p) return，按判定结果选择执行路径
    if (!p) return
    // 处理dragRef.current = { id, sx: e.clientX, sy: e.clientY, ox: p.x, o
    dragRef.current = { id, sx: e.clientX, sy: e.clientY, ox: p.x, oy: p.y }
    // 处理;(e.target as Element).setPointerCapture?.(e.pointerId)
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function canvasDown(e: PointerEvent<SVGSVGElement>) {
    // 只有点在画布空白处（非节点）才平移；编辑模式不平移以免与节点拖动冲突
    if (editMode) return
    // 条件分支：节点，按判定结果选择执行路径
    if ((e.target as Element).closest('.sit-node')) return
    // 处理视图
    panRef.current = { sx: e.clientX, sy: e.clientY, ox: view.x, oy: view.y }
    // 处理;(e.target as Element).setPointerCapture?.(e.pointerId)
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function ptrMove(e: PointerEvent<SVGSVGElement>) {
    // 声明 rect：保存当前计算或界面状态
    const rect = svgRef.current?.getBoundingClientRect()
    // 条件分支：if (!rect) return，按判定结果选择执行路径
    if (!rect) return
    // 声明 d：保存当前计算或界面状态
    const d = dragRef.current
    // 条件分支：if (d) {，按判定结果选择执行路径
    if (d) {
      // 声明 dx：视图
      const dx = (e.clientX - d.sx) * (W / rect.width) / view.k
      // 声明 dy：视图
      const dy = (e.clientY - d.sy) * (H / rect.height) / view.k
      // 处理edits.setPositions(prev => ({ ...prev, [d.id]: { x: d.ox + dx, y
      edits.setPositions(prev => ({ ...prev, [d.id]: { x: d.ox + dx, y: d.oy + dy } }))
      // 处理return
      return
    }
    // 声明 pan：保存当前计算或界面状态
    const pan = panRef.current
    // 条件分支：if (pan) {，按判定结果选择执行路径
    if (pan) {
      // 声明 dx：保存当前计算或界面状态
      const dx = (e.clientX - pan.sx) * (W / rect.width)
      // 声明 dy：保存当前计算或界面状态
      const dy = (e.clientY - pan.sy) * (H / rect.height)
      // 处理setView(v => ({ ...v, x: pan.ox + dx, y: pan.oy + dy }))
      setView(v => ({ ...v, x: pan.ox + dx, y: pan.oy + dy }))
    }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function ptrUp() { dragRef.current = null; panRef.current = null }
  // 滚轮缩放用原生非被动监听器，避免 React 被动 onWheel 无法 preventDefault 导致页面同时滚动
  useEffect(() => {
    // 声明 el：保存当前计算或界面状态
    const el = svgEl
    // 条件分支：if (!el) return，按判定结果选择执行路径
    if (!el) return
    // 声明 handler：保存当前计算或界面状态
    const handler = (e: WheelEvent) => {
      // 处理e.preventDefault()
      e.preventDefault()
      // 声明 rect：保存当前计算或界面状态
      const rect = el.getBoundingClientRect()
      // 声明 mx：保存当前计算或界面状态
      const mx = (e.clientX - rect.left) * (W / rect.width)
      // 声明 my：保存当前计算或界面状态
      const my = (e.clientY - rect.top) * (H / rect.height)
      // 定义处理逻辑：setView(v => {，封装可复用行为
      setView(v => {
        // 声明 k：数学计算
        const k = Math.max(0.5, Math.min(5, v.k * (e.deltaY < 0 ? 1.12 : 0.89)))
        // 声明 x：保存当前计算或界面状态
        const x = mx - (mx - v.x) * (k / v.k)
        // 声明 y：保存当前计算或界面状态
        const y = my - (my - v.y) * (k / v.k)
        // 返回return { k, x, y }，交付给调用方或渲染层
        return { k, x, y }
      })
    }
    // 处理事件监听注册
    el.addEventListener('wheel', handler, { passive: false })
    // 返回return () => el.removeEventListener('wheel', handler)，交付给调用方或渲染层
    return () => el.removeEventListener('wheel', handler)
  // 处理}, [svgEl])
  }, [svgEl])
  // 定义处理逻辑：函数要素，封装可复用行为
  function resetView() { setView({ k: 1, x: 0, y: 0 }) }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doSave() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await edits.save()，获取或写入真实数据
      await edits.save()
      // 处理轻提示
      toast('已保存并通过一致性/完整性校核，实例数据已同步', 'success')
    // 处理} catch (e) {
    } catch (e) {
      // 处理轻提示
      toast((e as Error).message || '保存失败，请查看校核报告', 'error')
    }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function doReset() {
    // 异常保护：轻提示，避免界面崩溃
    try { await edits.reset(); toast('已恢复为原始数据', 'success') }
    // 异常保护：轻提示，避免界面崩溃
    catch (e) { toast((e as Error).message || '重置失败', 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function toggleKind(k: string) { setKinds(prev => ({ ...prev, [k]: !prev[k] })); setSelected(null) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function applySearch() { setAppliedKeyword(keyword.trim()); setSelected(null) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function resetAll() {
    // 处理知识实例、运行术语库、任务要素
    setKinds({ ontology: true, task: true, instance: true, statement: true, document: true })
    // 处理setDomain(''); setDocId(''); setKeyword(''); setAppliedKeyword('
    setDomain(''); setDocId(''); setKeyword(''); setAppliedKeyword(''); setSelected(null)
    // 处理setFocusHops(0); setLabelDensity('key'); resetView()
    setFocusHops(0); setLabelDensity('key'); resetView()
    // 处理轻提示
    toast('大屏已重置', 'success')
  }

  // 条件分支：加载占位，按判定结果选择执行路径
  if (loading) return <div className="card"><Loading text="加载知识大脑数据…" /></div>
  // 条件分支：错误提示框、图谱，按判定结果选择执行路径
  if (graph.error) return <div className="card"><ErrorBox message="知识大脑数据加载失败" onRetry={graph.reload} /></div>

  // HUD 统一用"总量"口径：实例总数取 scale.instances（非四维完整数），
  // 关系取新增的 instanceRelations（非本体边 ontologyEdges），避免对账歧义
  const instanceTotal = Number(scale.instances ?? g?.stats?.instances ?? 0)
  // 声明 instanceCovered：数值工具
  const instanceCovered = Number(dstat.coveredInstances ?? 0)
  // 声明 taskTotal：数值工具
  const taskTotal = Number(dstat.tasks ?? 0)
  // 声明 relationTotal：实例关系总数、数值工具
  const relationTotal = Number(scale.instanceRelations ?? scale.relations ?? 0)
  // 声明 nodeShown：保存当前计算或界面状态
  const nodeShown = nodes.length
  // 声明 maxDeg：对象工具、数学计算
  const maxDeg = Math.max(1, ...Object.values(degMap))
  // 声明 isChord：保存当前计算或界面状态
  const isChord = mode === 'chord'
  // 声明 isTerrain：保存当前计算或界面状态
  const isTerrain = mode === 'terrain'

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className={`situation${fullscreen ? ' situation-full' : ''}`}>
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="知识大脑" desc="条令知识工程 · 全景态势（图谱节点可编辑，保存前自动校核并回写实例数据）"
        actions={<div className="row" style={{ gap: 8 }}>
          <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`} onClick={() => { setEditMode(v => !v); setCruise(false) }}>
            <Pencil size={13} /> {editMode ? '退出编辑' : '编辑图谱'}
          </button>
          {editMode && <>
            <button className="btn btn-sm btn-primary" onClick={doSave} disabled={edits.saving}><Save size={13} /> {edits.saving ? '保存中…' : '保存校核'}</button>
            <button className="btn btn-sm" onClick={doReset}><RotateCcw size={13} /> 还原</button>
          </>}
          <button className={`btn btn-sm ${cruise ? 'btn-primary' : ''}`} onClick={() => setCruise(c => !c)} disabled={editMode}>
            {cruise ? <Pause size={13} /> : <Play size={13} />} {cruise ? '停止巡航' : '自动巡航'}
          </button>
          <button className="btn btn-sm" onClick={() => setFullscreen(f => !f)}><Maximize2 size={13} /> {fullscreen ? '退出全屏' : '沉浸模式'}</button>
          <button className="btn btn-sm" onClick={resetAll}>重置</button>
        </div>} />

      {/* 顶部 HUD 数据条 */}
      <div className="sit-hud">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="sit-hud-brand">
          {/* 界面元素 Radar：承载页面结构与交互控件 */}
          <Radar size={26} className="sit-pulse" />
          {/* 界面元素 div：标题 */}
          <div><div className="sit-hud-title">条令知识大脑 <span>DOCTRINE BRAIN</span></div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="sit-hud-sub">KNOWLEDGE GRAPH · LIVE SITUATION</div></div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="sit-hud-stats">
          {/* 界面元素 div：字符串工具、标题 */}
          <div title="有效文档数（未软删且密级可见）"><span>条令文档</span><b>{String(scale.documents ?? 0).padStart(3, '0')}</b></div>
          {/* 界面元素 div：字符串工具、标题 */}
          <div title={`知识实例总数；其中四维归属完整 ${instanceCovered} 条`}><span>知识实例</span><b>{String(instanceTotal).padStart(3, '0')}</b></div>
          {/* 界面元素 div：字符串工具、标题 */}
          <div title="实例关系数（不含本体语义边）"><span>语义关系</span><b>{String(relationTotal).padStart(4, '0')}</b></div>
          {/* 界面元素 div：字符串工具 */}
          <div title="标准术语集权威条目数（含 DoD 官方术语）"><span>标准术语</span><b>{String(stdStats.data?.total ?? 0).padStart(3, '0')}</b></div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="sit-hud-counter">
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="sit-hud-counter-label">领域任务本体节点</div>
          {/* 界面元素 Counter：承载页面结构与交互控件 */}
          <Counter value={taskTotal} pad={3} />
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：请求体 */}
      <div className="sit-body">
        {/* 左侧：领域 / 类型 / 词云 */}
        <aside className="sit-panel sit-left">
          {/* 界面元素 div：标题 */}
          <div className="sit-panel-title"><Layers3 size={14} /> 要素筛选 <span>FILTER</span></div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="sit-section-label">知识类型</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-tags">
            {/* 遍历处理：｛KINDS.map(k => (，逐项生成或校验结果 */}
            {KINDS.map(k => (
              // 界面元素 button：承载页面结构与交互控件
              <button key={k} className={`sit-tag ${kinds[k] ? 'on' : ''}`} style={{ '--tag': HUD[k] } as React.CSSProperties}
                onClick={() => toggleKind(k)}>
                {/* 界面元素 i：承载页面结构与交互控件 */}
                <i /> {KIND_LABEL[k]} <small>{g?.nodes.filter(n => n.kind === k).length ?? 0}</small>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="sit-section-label">领域维度</div>
          {/* 界面元素 div：领域来源集合 */}
          <div className="sit-domains">
            {/* 定义处理逻辑：领域来源，封装可复用行为 */}
            <button className={`sit-domain ${!domain ? 'on' : ''}`} onClick={() => { setDomain(''); setSelected(null) }}>全部领域</button>
            {/* 遍历处理：领域来源集合，逐项生成或校验结果 */}
            {(g?.domains || []).map(d => (
              // 定义处理逻辑：领域来源，封装可复用行为
              <button key={d} className={`sit-domain ${domain === d ? 'on' : ''}`} onClick={() => { setDomain(d); setSelected(null) }}>{dataGroupDisplay(d)}</button>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="sit-section-label">条令 / 文档</div>
          {/* 界面元素 div：领域来源集合 */}
          <div className="sit-domains">
            {/* 定义处理逻辑：领域来源，封装可复用行为 */}
            <button className={`sit-domain ${!docId ? 'on' : ''}`} onClick={() => { setDocId(''); setSelected(null) }}>全部条令</button>
            {/* 遍历处理：数据条目，逐项生成或校验结果 */}
            {(graphDocs.data?.items || []).map(d => (
              // 界面元素 button：文档标识、领域来源
              <button key={d.documentId} className={`sit-domain ${docId === d.documentId ? 'on' : ''}`}
                title={`${d.documentTitle} · ${d.instanceCount} 个实例`}
                onClick={() => { setDocId(d.documentId); setSelected(null) }}>
                {/* 表达式/配置：｛d.documentTitle｝ <small style=｛｛ opacity: 0.6 ｝｝>｛d.instanc，绑定数据与事件 */}
                {d.documentTitle} <small style={{ opacity: 0.6 }}>{d.instanceCount}</small>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="sit-section-label">高频要素</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-cloud">
            {/* 遍历处理：｛wordCloud.map(n => (，逐项生成或校验结果 */}
            {wordCloud.map(n => (
              // 界面元素 button：数学计算
              <button key={n.id} className="sit-cloud-item" style={{ fontSize: `${10 + Math.min(9, (degMap[n.id] || 0) * 0.7)}px`, color: HUD[n.kind] || '#38BDF8' }}
                onClick={() => setSelected(n.id)} title={n.label}>{n.label}</button>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-legend">
            {/* 遍历处理：｛KINDS.map(k => <span key=｛k｝><i style=｛｛ background: HUD[k]，逐项生成或校验结果 */}
            {KINDS.map(k => <span key={k}><i style={{ background: HUD[k] }} />{KIND_LABEL[k]}</span>)}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* M43：入口即中英双语口径说明与快捷入口 */}
          <div className="sit-legend" style={{ gap: 12 }}>
            <span>中英双语口径 · Bilingual View：中文优先、英文原文保留；关系与分区中英对照；无权威译名按「中文数据组 · 英文原文」展示</span>
            <Link to="/statements" style={{ color: 'var(--color-accent)' }}>条令规定（Statements）</Link>
            <Link to="/graph" style={{ color: 'var(--color-accent)' }}>语义网（Semantic Graph）</Link>
          </div>
        {/* 界面元素 aside：承载页面结构与交互控件 */}
        </aside>

        {/* 中间：多形式图谱画布 */}
        <section className="sit-stage">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-stage-top">
            {/* 界面元素 div：标题 */}
            <div className="sit-stage-title">
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className="sit-stage-idx">0{MODE_OPTIONS.findIndex(([k]) => k === mode) + 1} / {mode.toUpperCase()}</span>
              {/* 界面元素 b：字符串工具 */}
              <b>{String(modeInfo[1])}</b>
              {/* 表达式/配置：｛!!docId && <span className="sit-focus-doc">，绑定数据与事件 */}
              {!!docId && <span className="sit-focus-doc">
                {/* 处理文档标识、数据条目 */}
                条令聚焦：{graphDocs.data?.items.find(d => d.documentId === docId)?.documentTitle || `#${docId}`}
              {/* 界面元素 span：承载页面结构与交互控件 */}
              </span>}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="sit-search">
              {/* 界面元素 Search：承载页面结构与交互控件 */}
              <Search size={14} />
              {/* 定义处理逻辑：<input value=｛keyword｝ onChange=｛e => setKeyword(e.target.va，封装可复用行为 */}
              <input value={keyword} onChange={e => setKeyword(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') applySearch() }}
                placeholder="搜索实体 / 任务 / 术语，回车聚焦…" />
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button onClick={applySearch}>定位</button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-mode-bar">
            {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
            {MODE_OPTIONS.map(([k, label]) => (
              // 界面元素 button：中文字段标签映射
              <button key={k} className={`sit-mode ${mode === k ? 'on' : ''}`} onClick={() => setMode(k)}>{label}</button>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-tools">
            {/* 界面元素 span：中文字段标签映射 */}
            <span className="sit-tools-label">聚焦</span>
            {/* 遍历处理：｛([0, 1, 2] as const).map(h => (，逐项生成或校验结果 */}
            {([0, 1, 2] as const).map(h => (
              // 界面元素 button：承载页面结构与交互控件
              <button key={h} className={`sit-tool ${focusHops === h ? 'on' : ''}`} disabled={!selected && h > 0}
                title={h === 0 ? '显示全部节点' : `只看选中节点 ${h} 跳关系链`}
                onClick={() => setFocusHops(h)}>{h === 0 ? '全部' : `${h} 跳`}</button>
            ))}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="sit-tools-sep" />
            {/* 界面元素 span：中文字段标签映射 */}
            <span className="sit-tools-label">标签</span>
            {/* 遍历处理：｛([['key', '重点'], ['more', '较多'], ['all', '全部']] as const).m，逐项生成或校验结果 */}
            {([['key', '重点'], ['more', '较多'], ['all', '全部']] as const).map(([v, l]) => (
              // 界面元素 button：承载页面结构与交互控件
              <button key={v} className={`sit-tool ${labelDensity === v ? 'on' : ''}`}
                onClick={() => setLabelDensity(v)}>{l}</button>
            ))}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="sit-tools-sep" />
            {/* 界面元素 button：标题、数学计算 */}
            <button className="sit-tool" title="缩小" onClick={() => setView(v => ({ ...v, k: Math.max(0.5, v.k * 0.85) }))}>−</button>
            {/* 界面元素 span：视图、数学计算 */}
            <span className="sit-tool-zoom">{Math.round(view.k * 100)}%</span>
            {/* 界面元素 button：标题、数学计算 */}
            <button className="sit-tool" title="放大" onClick={() => setView(v => ({ ...v, k: Math.min(5, v.k * 1.18) }))}>＋</button>
            {/* 界面元素 button：标题 */}
            <button className="sit-tool" title="复位视图" onClick={resetView}>复位</button>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="sit-tools-hint">滚轮缩放 · 空白处拖动平移 · 点节点看详情</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 svg：承载页面结构与交互控件 */}
          <svg ref={setSvgRef} className="sit-svg"
            viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet"
            onPointerDown={canvasDown} onPointerMove={ptrMove} onPointerUp={ptrUp} onPointerLeave={ptrUp}>
            {/* 界面元素 defs：承载页面结构与交互控件 */}
            <defs>
              {/* 界面元素 filter：承载页面结构与交互控件 */}
              <filter id="sit-glow" x="-100%" y="-100%" width="300%" height="300%">
                {/* 界面元素 feGaussianBlur：结果 */}
                <feGaussianBlur stdDeviation="3.2" result="b" />
                {/* 界面元素 feMerge：承载页面结构与交互控件 */}
                <feMerge><feMergeNode in="b" /><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
              {/* 界面元素 filter：承载页面结构与交互控件 */}
              </filter>
              {/* 界面元素 radialGradient：偏移量 */}
              <radialGradient id="sit-halo"><stop offset="0%" stopColor="#38BDF8" stopOpacity="0.16" /><stop offset="100%" stopColor="#38BDF8" stopOpacity="0" /></radialGradient>
            {/* 界面元素 defs：承载页面结构与交互控件 */}
            </defs>
            {/* 界面元素 g：翻译、视图 */}
            <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
            {/* 表达式/配置：｛isTerrain && <>，绑定数据与事件 */}
            {isTerrain && <>
              {/* 界面元素 GridFloor：承载页面结构与交互控件 */}
              <GridFloor />
              {/* 界面元素 ellipse：承载页面结构与交互控件 */}
              <ellipse cx={W / 2} cy={H * 0.70} rx={W * 0.42} ry={H * 0.15} fill="url(#sit-halo)" />
            {/* 处理</>｝ */}
            </>}
            {/* 表达式/配置：数学计算，绑定数据与事件 */}
            {isChord && <circle cx={W / 2} cy={H / 2} r={Math.min(W, H) * 0.40} fill="none" stroke="#1B4A63" strokeWidth={0.8} opacity={0.6} />}
            {/* 遍历处理：数学计算，逐项生成或校验结果 */}
            {mode === 'radial' && [0.16, 0.28, 0.40].map(f => <circle key={f} cx={W / 2} cy={H / 2} r={Math.min(W, H) * f} fill="none" stroke="#1B4A63" strokeWidth={0.7} opacity={0.45} />)}
            {/* 定义处理逻辑：｛edges.map((e, i) => ｛，封装可复用行为 */}
            {edges.map((e, i) => {
              // 条件分支：if (focusIds && !(focusIds.has(e.source) && focusIds.has(e.t，按判定结果选择执行路径
              if (focusIds && !(focusIds.has(e.source) && focusIds.has(e.target))) return null
              // 声明 s：保存当前计算或界面状态
              const s = positions[e.source], t = positions[e.target]
              // 条件分支：if (!s || !t) return null，按判定结果选择执行路径
              if (!s || !t) return null
              // 声明 active：保存当前计算或界面状态
              const active = selected && (e.source === selected || e.target === selected)
              // 声明 color：保存当前计算或界面状态
              const color = active ? '#7DD3FC' : isChord ? (HUD[(nodeById[e.source] as GNode)?.kind] || '#1E5A78') : '#1E5A78'
              // 声明 common：保存当前计算或界面状态
              const common = { stroke: color, strokeWidth: active ? 1.6 : 0.7,
                // 处理边
                opacity: active ? 0.9 : selected ? 0.10 : isChord ? 0.28 : 0.42, className: active ? 'sit-edge-active' : '' }
              // 条件分支：if (isChord) {，按判定结果选择执行路径
              if (isChord) {
                // 声明 mx：保存当前计算或界面状态
                const mx = (s.x + t.x) / 2, my = (s.y + t.y) / 2
                // 声明 qx：保存当前计算或界面状态
                const qx = W / 2 + (mx - W / 2) * 0.15, qy = H / 2 + (my - H / 2) * 0.15
                // 返回return <path key={i} d={`M ${s.x} ${s.y} Q ${qx} ${qy} ${t.x，交付给调用方或渲染层
                return <path key={i} d={`M ${s.x} ${s.y} Q ${qx} ${qy} ${t.x} ${t.y}`} fill="none" {...common} />
              }
              // 返回return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y} {..，交付给调用方或渲染层
              return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y} {...common} />
            })}
            {/* 定义处理逻辑：｛nodes.map(n => ｛，封装可复用行为 */}
            {nodes.map(n => {
              // 条件分支：if (focusIds && !focusIds.has(n.id)) return null，按判定结果选择执行路径
              if (focusIds && !focusIds.has(n.id)) return null
              // 声明 p：保存当前计算或界面状态
              const p = positions[n.id]
              // 条件分支：if (!p) return null，按判定结果选择执行路径
              if (!p) return null
              // 声明 中文字段标签映射：中文字段标签映射
              const label = edits.labels[n.id] ?? n.displayLabel ?? n.label
              // 声明 isSel：保存当前计算或界面状态
              const isSel = n.id === selected
              // 声明 sizeOverride：保存当前计算或界面状态
              const sizeOverride = edits.sizes[n.id]
              // 声明 color：保存当前计算或界面状态
              const color = edits.colors[n.id] || HUD[n.kind || ''] || '#38BDF8'
              // 声明 baseR：保存当前计算或界面状态
              const baseR = layoutPositions[n.id]?.r ?? 5
              // 声明 r：保存当前计算或界面状态
              const r = sizeOverride ?? baseR
              // 声明 deg：保存当前计算或界面状态
              const deg = degMap[n.id] ?? 0
              // 声明 labelMin：保存当前计算或界面状态
              const labelMin = labelDensity === 'all' ? 0 : labelDensity === 'more' ? 5 : 12
              // 声明 showLabel：保存当前计算或界面状态
              const showLabel = isSel || deg >= labelMin
              // 返回return (，交付给调用方或渲染层
              return (
                // 界面元素 g：节点
                <g key={n.id} className={`sit-node ${isSel ? 'is-sel' : ''}`} onPointerDown={e => ptrDown(e, n.id)}>
                  {/* 表达式/配置：｛isTerrain && <line x1=｛p.x｝ y1=｛(layoutPositions[n.id] as M，绑定数据与事件 */}
                  {isTerrain && <line x1={p.x} y1={(layoutPositions[n.id] as ModePos)?.gy ?? p.y} x2={p.x} y2={p.y} stroke={color} strokeWidth={0.7} opacity={0.32} />}
                  {/* 表达式/配置：｛isSel && <circle cx=｛p.x｝ cy=｛p.y｝ r=｛r + 9｝ fill="none" st，绑定数据与事件 */}
                  {isSel && <circle cx={p.x} cy={p.y} r={r + 9} fill="none" stroke={color} strokeWidth={1} opacity={0.6} className="sit-sel-ring" />}
                  {/* 界面元素 circle：承载页面结构与交互控件 */}
                  <circle cx={p.x} cy={p.y} r={r} fill={color} opacity={isSel ? 1 : 0.82}
                    filter={isSel || deg >= 10 ? 'url(#sit-glow)' : undefined} />
                  {/* 界面元素 circle：数学计算 */}
                  <circle cx={p.x} cy={p.y} r={Math.max(1.2, r * 0.28)} fill="#EAFBFF" opacity={0.9} />
                  {/* 表达式/配置：｛showLabel && <text x=｛p.x｝ y=｛p.y - r - 5｝ textAnchor="midd，绑定数据与事件 */}
                  {showLabel && <text x={p.x} y={p.y - r - 5} textAnchor="middle" fill={isSel ? '#FFFFFF' : '#9CC5D9'}
                    fontSize={isSel ? 12 : 9.5} className="sit-node-label">{label.length > 16 ? label.slice(0, 15) + '…' : label}</text>}
                  {/* 透明命中热区：节点小时也能点中 */}
                  <circle cx={p.x} cy={p.y} r={Math.max(r + 8, 11)} fill="transparent" className="sit-hit" />
                {/* 界面元素 g：承载页面结构与交互控件 */}
                </g>
              )
            })}
            {/* 界面元素 g：承载页面结构与交互控件 */}
            </g>
          {/* 界面元素 svg：承载页面结构与交互控件 */}
          </svg>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="sit-stage-foot">
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span><b>{focusIds ? focusIds.size : nodeShown}</b> 节点</span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span><b>{focusIds ? edges.filter(e => focusIds.has(e.source) && focusIds.has(e.target)).length : edges.length}</b> 关系</span>
            {/* 表达式/配置：｛focusHops > 0 && <span className="sit-edit-hint">聚焦 ｛focusH，绑定数据与事件 */}
            {focusHops > 0 && <span className="sit-edit-hint">聚焦 {focusHops} 跳邻域</span>}
            {/* 表达式/配置：｛editMode && <span className="sit-edit-hint">编辑中：拖动节点改位置 · 下，绑定数据与事件 */}
            {editMode && <span className="sit-edit-hint">编辑中：拖动节点改位置 · 下方面板改名/增删关系</span>}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="sit-stage-hint">{editMode ? '保存前自动校核一致性/完整性' : '点击节点查看画像 · 切换上方形式 · 开启自动巡航'}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 section：承载页面结构与交互控件 */}
        </section>

        {/* 右侧：实体画像 */}
        <aside className="sit-panel sit-right">
          {/* 界面元素 div：标题 */}
          <div className="sit-panel-title"><Activity size={14} /> 实体画像 <span>PROFILE</span></div>
          {/* 表达式/配置：｛!selectedNode ? (，绑定数据与事件 */}
          {!selectedNode ? (
            // 界面元素 div：承载页面结构与交互控件
            <div className="sit-empty"><Target size={30} /><p>点击网络中的节点<br />查看实体多维分析</p></div>
          ) : (
            // 界面元素 div：承载页面结构与交互控件
            <div className="sit-profile">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="sit-profile-head">
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span className="sit-kind-badge" style={{ background: HUD[selectedNode.kind || ''] || '#38BDF8' }}>{KIND_LABEL[selectedNode.kind || ''] || '人工节点'}</span>
                {/* 界面元素 h3：中文字段标签映射 */}
                <h3>{edits.labels[selectedNode.id] ?? selectedNode.label}</h3>
                {/* 表达式/配置：对象工具，绑定数据与事件 */}
                {detail && <div className="sit-detail-note">实体详情 {Object.keys(detail).length} 字段 · REF #{(selectedNode as GNode).refId}</div>}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="sit-meta">
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div><span>连接度</span><b>{degMap[selectedNode.id] ?? 0}</b></div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div><span>类型</span><b>{selectedNode.kind || 'manual'}</b></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 表达式/配置：｛(selectedNode as GNode).documentTitle && (，绑定数据与事件 */}
              {(selectedNode as GNode).documentTitle && (
                // 界面元素 div：字符串工具
                <div className="sit-detail-note">所属条令：{String((selectedNode as GNode).documentTitle)}
                  {/* 表达式/配置：字符串工具，绑定数据与事件 */}
                  {(selectedNode as GNode).versionNo ? ` · 版本 ${String((selectedNode as GNode).versionNo)}` : ''}</div>
              )}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="sit-gauges">
                {/* 界面元素 Gauge：中文字段标签映射 */}
                <Gauge value={(degMap[selectedNode.id] ?? 0) / maxDeg} label="连接度" color={HUD[selectedNode.kind || ''] || '#38BDF8'} />
                {/* 界面元素 Gauge：数值工具、中文字段标签映射 */}
                <Gauge value={Number(quality.evidenceAnchorRate ?? 0)} label="证据锚定" color="#34D399" />
                {/* 界面元素 Gauge：数值工具、中文字段标签映射 */}
                <Gauge value={Number(quality.gatePassRate ?? 0)} label="闸门通过" color="#F5B642" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：中文字段标签映射 */}
              <div className="sit-section-label">关系构成</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="sit-bars">
                {/* 遍历处理：对象工具、排序，逐项生成或校验结果 */}
                {Object.entries(focus?.byType || {}).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([t, c]) => (
                  // 界面元素 div：承载页面结构与交互控件
                  <div key={t} className="sit-bar-row"><span>{t}</span>
                    {/* 界面元素 div：总条数、数学计算 */}
                    <div className="sit-bar-track"><i style={{ width: `${Math.min(100, c / Math.max(1, focus?.total || 1) * 100)}%` }} /></div>
                    {/* 界面元素 b：承载页面结构与交互控件 */}
                    <b>{c}</b></div>
                ))}
                {/* 表达式/配置：｛!focus && <div className="sit-empty-hint">—</div>｝，绑定数据与事件 */}
                {!focus && <div className="sit-empty-hint">—</div>}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：总条数、中文字段标签映射 */}
              <div className="sit-section-label">关联要素 <small>{focus?.total ?? 0}</small></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="sit-neighbors">
                {/* 遍历处理：｛(focus?.neighbors || []).map(nb => (，逐项生成或校验结果 */}
                {(focus?.neighbors || []).map(nb => (
                  // 界面元素 button：承载页面结构与交互控件
                  <button key={nb.id} className="sit-neighbor" onClick={() => setSelected(nb.id)}>
                    {/* 界面元素 i：承载页面结构与交互控件 */}
                    <i style={{ background: HUD[nb.kind] || '#38BDF8' }} />
                    {/* 界面元素 span：中文字段标签映射 */}
                    <span>{nb.label}</span><small>{nb.rel}</small><ChevronRight size={12} />
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  </button>
                ))}
                {/* 表达式/配置：｛!focus?.neighbors.length && <div className="sit-empty-hint"，绑定数据与事件 */}
                {!focus?.neighbors.length && <div className="sit-empty-hint">无关联要素</div>}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 表达式/配置：｛srcKind && srcId ? (，绑定数据与事件 */}
              {srcKind && srcId ? (
                // 处理<>
                <>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="sit-section-label">多维数据来源</div>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div className="sit-source-wrap">
                    {/* 界面元素 SourcePanel：九维来源面板 */}
                    <SourcePanel kind={srcKind} id={srcId} compact />
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                {/* 处理</> */}
                </>
              ) : (
                // 界面元素 div：承载页面结构与交互控件
                <div className="sit-detail-note">任务节点来源见「领域本体」页</div>
              )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 aside：承载页面结构与交互控件 */}
        </aside>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 编辑面板：编辑模式可见，走与语义网相同的校核 + 回写链 */}
      {editMode && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="sit-edit-wrap">
          {/* 界面元素 NodeEditPanel：承载页面结构与交互控件 */}
          <NodeEditPanel
            nodes={nodes.map(n => ({ id: n.id, label: edits.labels[n.id] ?? n.displayLabel ?? n.label, kind: n.kind,
              manual: !!(n as { manual?: boolean }).manual, size: edits.sizes[n.id], color: edits.colors[n.id] }))}
            selected={selected}
            labels={edits.labels} sizes={edits.sizes} colors={edits.colors}
            labelEns={edits.labelEns} definitions={edits.definitions}
            onSetLabelEn={edits.setLabelEn} onSetDefinition={edits.setDefinition}
            onRename={edits.rename} onResize={edits.resize} onRecolor={edits.recolor}
            onAddNode={edits.addNode} onRemoveNode={edits.removeNode}
            onAddLink={edits.addEdge} onRemoveLink={edits.removeEdge}
            links={edges.map(e => ({ source: e.source, target: e.target, manual: (e as { manual?: boolean }).manual }))}
            onSave={doSave} onReset={doReset} saving={edits.saving}
            title="知识大脑节点关系编辑" />
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 运行态势：合并原概览的数据质量 / 上线门禁 / 复核待办 */}
      <div className="sit-ops">
        {/* 界面元素 div：标题 */}
        <div className="sit-panel-title" style={{ marginTop: 14 }}><Activity size={14} /> 运行态势 <span>OPERATION</span></div>
        {/* 界面元素 div：运行指标 */}
        <div className="sit-ops-grid">
          {/* 界面元素 div：运行指标 */}
          <div className="sit-ops-card">
            {/* 界面元素 div：标题、运行指标 */}
            <div className="sit-ops-card-title">数据质量</div>
            {/* 表达式/配置：对象工具，绑定数据与事件 */}
            {Object.entries(quality).length === 0 && <div className="sit-empty-hint">暂无指标</div>}
            {/* 定义处理逻辑：对象工具，封装可复用行为 */}
            {Object.entries(quality).map(([k, v]) => {
              // 声明 num：数值工具
              const num = typeof v === 'number' ? v : Number(v)
              // 声明 pct：保存当前计算或界面状态
              const pct = num <= 1 ? num * 100 : num
              // 处理const QUALITY_LABEL: Record<string, string> = {
              const QUALITY_LABEL: Record<string, string> = {
                // 处理evidenceAnchorRate: '证据锚定率', gatePassRate: '闸门通过率',
                evidenceAnchorRate: '证据锚定率', gatePassRate: '闸门通过率',
                // 处理dimensionCompleteness: '四维归属完整率', conformsRate: '抽取合规率',
                dimensionCompleteness: '四维归属完整率', conformsRate: '抽取合规率',
                // 处理reviewRate: '人工复核率', publicationRate: '发布采纳率',
                reviewRate: '人工复核率', publicationRate: '发布采纳率',
              }
              // 返回运行指标，交付给调用方或渲染层
              return <div key={k} className="sit-ops-row"><span>{QUALITY_LABEL[k] || k}</span>
                {/* 界面元素 div：数学计算 */}
                <div className="sit-bar-track"><i style={{ width: `${Math.min(100, pct)}%` }} /></div>
                {/* 界面元素 b：字符串工具 */}
                <b>{typeof v === 'number' ? (v <= 1 ? `${(v * 100).toFixed(1)}%` : v) : String(v)}</b></div>
            })}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：运行指标 */}
          <div className="sit-ops-card">
            {/* 界面元素 div：标题、运行指标 */}
            <div className="sit-ops-card-title">上线门禁
              {/* 表达式/配置：｛report.data && <span className=｛`badge $｛report.data.goNoGo，绑定数据与事件 */}
              {report.data && <span className={`badge ${report.data.goNoGo === 'GO' ? 'badge-ok' : 'badge-warn'}`} style={{ float: 'right' }}>
                {/* 表达式/配置：字符串工具、总条数，绑定数据与事件 */}
                {report.data.goNoGo === 'GO' ? '通过（GO）' : '未通过'} {report.data.passed}/{report.data.total}</span>}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 遍历处理：｛(report.data?.checks || []).slice(0, 6).map((c, i) => (，逐项生成或校验结果 */}
            {(report.data?.checks || []).slice(0, 6).map((c, i) => (
              // 界面元素 div：字符串工具、名称、运行指标
              <div key={i} className="sit-ops-row"><span>{String(c.name || `检查 ${i + 1}`)}</span>
                {/* 界面元素 b：承载页面结构与交互控件 */}
                <b style={{ color: c.passed ? '#34D399' : '#F87171' }}>{c.passed ? <CheckCircle2 size={13} /> : <XCircle size={13} />}</b></div>
            ))}
            {/* 表达式/配置：｛!report.data && <div className="sit-empty-hint">门禁数据加载中…</d，绑定数据与事件 */}
            {!report.data && <div className="sit-empty-hint">门禁数据加载中…</div>}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：运行指标 */}
          <div className="sit-ops-card">
            {/* 界面元素 div：标题、运行指标 */}
            <div className="sit-ops-card-title">下一步行动</div>
            {/* 界面元素 Link：动作要素 */}
            <Link to="/documents" className="sit-action-link"><span>导入条令文档</span><ArrowRight size={13} /></Link>
            {/* 界面元素 Link：要素抽取、动作要素 */}
            <Link to="/extraction" className="sit-action-link"><span>启动要素抽取</span><ArrowRight size={13} /></Link>
            {/* 界面元素 Link：复核、动作要素 */}
            <Link to="/review" className="sit-action-link">
              {/* 界面元素 span：复核、总条数 */}
              <span>复核候选 · 待处理 {review.data?.total ?? 0} 条</span><ArrowRight size={13} /></Link>
            {/* 界面元素 Link：动作要素、运行指标 */}
            <Link to="/ops" className="sit-action-link"><span>运维中心与审计</span><ArrowRight size={13} /></Link>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 等距菱形网格地面（星图地形模式专用） */
function GridFloor() {
  // 处理const lines: React.ReactNode[] = []
  const lines: React.ReactNode[] = []
  // 声明 L：保存当前计算或界面状态
  const L = 720, step = 46
  // 声明 COS：数学计算
  const COS = Math.cos(Math.PI / 6), SIN = Math.sin(Math.PI / 6)
  // 声明 i：保存当前计算或界面状态
  for (let i = -13; i <= 13; i++) {
    // 声明 k：保存当前计算或界面状态
    const k = i * step
    // 处理lines.push(<line key={`a${i}`} x1={W / 2 + (-L - k) * COS} y1={H
    lines.push(<line key={`a${i}`} x1={W / 2 + (-L - k) * COS} y1={H * 0.70 + (-L + k) * SIN}
      x2={W / 2 + (L - k) * COS} y2={H * 0.70 + (L + k) * SIN} stroke="#1B4A63" strokeWidth={0.7} opacity={0.5} />)
    // 处理lines.push(<line key={`b${i}`} x1={W / 2 + (k + L) * COS} y1={H 
    lines.push(<line key={`b${i}`} x1={W / 2 + (k + L) * COS} y1={H * 0.70 + (k - L) * SIN}
      x2={W / 2 + (k - L) * COS} y2={H * 0.70 + (k + L) * SIN} stroke="#1B4A63" strokeWidth={0.7} opacity={0.5} />)
  }
  // 返回return <g className="sit-grid">{lines}</g>，交付给调用方或渲染层
  return <g className="sit-grid">{lines}</g>
}
