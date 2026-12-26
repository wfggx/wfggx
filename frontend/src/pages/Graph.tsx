// 模块依赖：副作用钩子、组件状态、记忆化计算、可变引用，供本文件使用
import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
// 模块依赖：M41 支持从条令知识条目按实例编号跳转定位
import { useSearchParams } from 'react-router-dom'
// 模块依赖：import { Network, Filter, Maximize2, RotateCcw, Pencil } fro，供本文件使用
import { Network, Filter, Maximize2, RotateCcw, Pencil } from 'lucide-react'
// 模块依赖：异步提交按钮、异步数据加载、消息提示、页面标题栏、错误提示框，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { documentsApi, graphApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label, relationDisplay, enumDisplay, dataGroupDisplay } from '@/lib/labels'
// 模块依赖：import { layout, bubbleRadius, KIND_COLOR, KIND_LABEL, SKELE，供本文件使用
import { layoutWithRegions, bubbleRadius, KIND_COLOR, KIND_LABEL, SKELETON_EDGES, TASK_EDGES,
  // 处理图谱
  RELATION_OPTIONS, STYLE_OPTIONS, type GNode, type GEdge, type GraphData } from './graph/graphLayout'
// 模块依赖：import { useNodeDrag } from '@/components/graphNode/useNodeD，供本文件使用
import { useNodeDrag } from '@/components/graphNode/useNodeDrag'
// 模块依赖：import { useGraphEdits } from '@/components/graphNode/useGra，供本文件使用
import { useGraphEdits } from '@/components/graphNode/useGraphEdits'
// 模块依赖：import GraphNode from '@/components/graphNode/GraphNode'，供本文件使用
import GraphNode from '@/components/graphNode/GraphNode'
// 模块依赖：import GraphFx from '@/components/graphNode/GraphFx'，供本文件使用
import GraphFx from '@/components/graphNode/GraphFx'
// 模块依赖：import NodeEditPanel from '@/components/graphNode/NodeEditPa，供本文件使用
import NodeEditPanel from '@/components/graphNode/NodeEditPanel'

// 模块依赖：函数要素、导出，供本文件使用
export default function Graph({ embedded = false }: { embedded?: boolean }) {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // M41：读取条令知识页面传入的实例编号，自动定位对应节点
  const [searchParams] = useSearchParams()
  const queryInstance = searchParams.get('instance')  // M43：图谱双语渲染
  // 观察口径：默认实例聚焦，避免全量 9000+ 节点一次加载导致无法阅读
  const [focus, setFocus] = useState<'instance' | 'ontology' | 'term' | 'statement' | 'full'>('instance')
  // 组件状态：领域来源，状态变化触发界面重绘
  const [domain, setDomain] = useState('')
  // 组件状态：本体层级，状态变化触发界面重绘
  const [layer, setLayer] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [taskCode, setTaskCode] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [keyword, setKeyword] = useState('')
  // 组件状态：文档标识、组件状态，状态变化触发界面重绘
  const [documentId, setDocumentId] = useState<number | ''>('')
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<string | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [style, setStyle] = useState('cluster')
  // 组件状态：状态变化触发界面重绘
  const [hops, setHops] = useState(2)
  // 组件状态：状态变化触发界面重绘
  const [relations, setRelations] = useState<string[]>([])
  // 组件状态：状态变化触发界面重绘
  const [subgraph, setSubgraph] = useState<GraphData | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [subLoading, setSubLoading] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [detailLoading, setDetailLoading] = useState(false)
  // 视图缩放/平移：viewBox = [x, y, w, h]
  const [view, setView] = useState({ x: 0, y: 0, w: 900, h: 620 })
  // 声明 svgRef：可变引用
  const svgRef = useRef<SVGSVGElement | null>(null)
  // 声明 viewRef：可变引用、视图
  const viewRef = useRef(view)
  // 声明 zoomRef：可变引用
  const zoomRef = useRef<(factor: number, cx?: number, cy?: number) => void>(() => {})
  // 声明 pan：可变引用
  const pan = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [panning, setPanning] = useState(false)
  // 组件状态：文档标识、组件状态、领域来源、本体层级，状态变化触发界面重绘
  const [applied, setApplied] = useState({ domain: '', layer: '', taskCode: '', keyword: '', documentId: '' as number | '' })
  // 组件状态：状态变化触发界面重绘
  const [showWeak, setShowWeak] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [editMode, setEditMode] = useState(false)
  // 大数据量降噪：节点类型开关 + 度数阈值（仅渲染层过滤，不改编辑数据/布局）
  const [visibleKinds, setVisibleKinds] = useState<Record<string, boolean>>({
    // 处理知识实例、运行术语库、任务要素
    ontology: true, task: true, instance: true, term: true,
    // M43：规定级与来源文档默认可见，避免双语节点被图例过滤隐藏
    statement: true, document: true,
  })
  // 组件状态：状态变化触发界面重绘
  const [minDegree, setMinDegree] = useState(0)
  // 组件状态：状态变化触发界面重绘
  const [bundleMode, setBundleMode] = useState(true)
  // 组件状态：状态变化触发界面重绘
  const [expandedPairs, setExpandedPairs] = useState<Set<string>>(new Set())
  // 组件状态：状态变化触发界面重绘
  const [presentation, setPresentation] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [autoGuard, setAutoGuard] = useState(false)
  // 组件状态：实例量大时默认限流展示，按需一键展开全量真实实例
  const [expandAll, setExpandAll] = useState(false)

  // 异步加载数据：异步数据加载、分页上限、页码，依赖变化时重新请求后端
  const docs = useAsync(() => documentsApi.list({ page: 1, limit: 100 }), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const data = useAsync(
    // 处理() => graphApi.data({
    () => graphApi.data({
      // M40：有筛选或主动展开时加载全量实例（10000 上限），默认限流保证流畅
      maxNodes: expandAll || applied.domain || applied.layer || applied.taskCode || applied.keyword || applied.documentId ? 10000 : 1500,
      // 观察口径随请求下发，后端按真实邻域裁剪
      focus,
      // 处理showWeak,
      showWeak,
      // 处理领域来源
      ...(applied.domain ? { domain: applied.domain } : {}),
      // 处理本体层级
      ...(applied.layer ? { layer: applied.layer } : {}),
      // 处理...(applied.taskCode ? { taskCode: applied.taskCode } : {}),
      ...(applied.taskCode ? { taskCode: applied.taskCode } : {}),
      // 处理...(applied.keyword ? { keyword: applied.keyword } : {}),
      ...(applied.keyword ? { keyword: applied.keyword } : {}),
      // 处理文档标识
      ...(applied.documentId ? { documentId: applied.documentId } : {}),
    // 处理异步承诺
    }) as Promise<GraphData>,
    // 处理文档标识、领域来源、本体层级
    [applied.domain, applied.layer, applied.taskCode, applied.keyword, applied.documentId, showWeak, focus, expandAll]
  )

  // 声明 W：保存当前计算或界面状态
  const W = 900, H = 620
  // 声明 active：保存当前计算或界面状态
  const active = subgraph || data.data
  // 声明 baseNodes：记忆化计算
  const baseNodes = useMemo(() => (active?.nodes || []).map(n => ({
    // 处理本体层级、中文字段标签映射
    id: n.id, label: n.label, labelZh: n.labelZh, labelEn: n.labelEn, displayLabel: n.displayLabel,
    kind: n.kind, layer: n.layer,  // M43：图谱双语渲染
    // 处理DM2 数据组、领域来源（M43：中英双语字段）
    dataGroup: n.dataGroup, dataGroupZh: n.dataGroupZh, dataGroupEn: n.dataGroupEn,
    domain: n.domain, refId: n.refId, documentTitle: n.documentTitle,  // M43：图谱双语渲染
    // 处理密级
    lifecycleState: n.lifecycleState, classification: n.classification,
  // 处理})), [active])
  })), [active])
  // 声明 baseEdges：记忆化计算
  const baseEdges = useMemo<GEdge[]>(() => active?.edges || [], [active])
  // 布局只依赖样式/数据，不依赖 selected——避免选中节点时重算布局并清空人工编辑
  const { pos: layoutPositions, regions: layoutRegions } = useMemo(
    () => layoutWithRegions(baseNodes as GNode[], baseEdges, W, H, style, subgraph?.root as string || undefined),
    [baseNodes, baseEdges, style, subgraph]  // M43：图谱双语渲染
  )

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
  const nodes = edits.nodes as GNode[]
  // 声明 edges：保存当前计算或界面状态
  const edges = edits.edges
  // 声明 positions：保存当前计算或界面状态
  const positions = edits.positions
  // 声明 nodeById：记忆化计算
  const nodeById = useMemo(() => {
    // 处理const m: Record<string, GNode> = {}
    const m: Record<string, GNode> = {}
    // 遍历处理：nodes.forEach(n => (m[n.id] = n as GNode))，逐项生成或校验结果
    nodes.forEach(n => (m[n.id] = n as GNode))
    // 返回return m，交付给调用方或渲染层
    return m
  // 处理}, [nodes])
  }, [nodes])
  // 声明 selectedNode：保存当前计算或界面状态
  const selectedNode = selected ? nodeById[selected] : null

  // M41：从条令规定下钻到语义网实例节点时，自动选中并展开链路
  useEffect(() => {
    // 条件分支：存在实例编号且节点已加载，按判定结果选择执行路径
    if (queryInstance && nodeById[`i:${queryInstance}`]) setSelected(`i:${queryInstance}`)
  }, [queryInstance, nodeById])  // M43：图谱双语渲染

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 onLocate：保存当前计算或界面状态
    const onLocate = (e: Event) => {
      // 声明 id：保存当前计算或界面状态
      const id = (e as CustomEvent<string>).detail
      // 条件分支：if (id && nodeById[id]) setSelected(id)，按判定结果选择执行路径
      if (id && nodeById[id]) setSelected(id)
    }
    // 处理事件监听注册、校核验证、浏览器窗口对象
    window.addEventListener('dkg:validation-locate', onLocate)
    // 返回校核验证、浏览器窗口对象，交付给调用方或渲染层
    return () => window.removeEventListener('dkg:validation-locate', onLocate)
  // 处理}, [nodeById])
  }, [nodeById])

  // 降噪：按类型开关 + 度数阈值（编辑模式不过滤，保证可编辑全部节点）
  const degreeMap = useMemo(() => {
    // 处理const d: Record<string, number> = {}
    const d: Record<string, number> = {}
    // 定义处理逻辑：nodes.forEach(n => { d[n.id] = 0 })，封装可复用行为
    nodes.forEach(n => { d[n.id] = 0 })
    // 定义处理逻辑：edges.forEach(e => {，封装可复用行为
    edges.forEach(e => {
      // 条件分支：if (d[e.source] != null) d[e.source]++，按判定结果选择执行路径
      if (d[e.source] != null) d[e.source]++
      // 条件分支：if (d[e.target] != null) d[e.target]++，按判定结果选择执行路径
      if (d[e.target] != null) d[e.target]++
    })
    // 返回return d，交付给调用方或渲染层
    return d
  // 处理}, [nodes, edges])
  }, [nodes, edges])
  // 声明 isVisible：保存当前计算或界面状态
  const isVisible = (n: GNode) => {
    // 条件分支：if (editMode) return true，按判定结果选择执行路径
    if (editMode) return true
    // 条件分支：if (!visibleKinds[n.kind || '']) return false，按判定结果选择执行路径
    if (visibleKinds[n.kind || ''] === false) return false
    // 条件分支：if (minDegree > 0 && (degreeMap[n.id] ?? 0) < minDegree) ret，按判定结果选择执行路径
    if (minDegree > 0 && (degreeMap[n.id] ?? 0) < minDegree) return false
    // 返回return true，交付给调用方或渲染层
    return true
  }
  // 声明 toggleKind：保存当前计算或界面状态
  const toggleKind = (k: string) => setVisibleKinds(prev => ({ ...prev, [k]: !prev[k] }))

  // 大数据量守卫：超过 600 节点自动开启度数过滤与关系束，避免主线程与视觉双重过载
  useEffect(() => {
    // 条件分支：if (nodes.length > 600 && !autoGuard) {，按判定结果选择执行路径
    if (nodes.length > 600 && !autoGuard) {
      // 处理setAutoGuard(true); setBundleMode(true); setMinDegree(1)
      setAutoGuard(true); setBundleMode(true); setMinDegree(1)
    }
  // 处理}, [nodes.length, autoGuard])
  }, [nodes.length, autoGuard])

  // 定义处理逻辑：函数要素，封装可复用行为
  function togglePair(key: string) {
    // 定义处理逻辑：setExpandedPairs(prev => {，封装可复用行为
    setExpandedPairs(prev => {
      // 声明 next：保存当前计算或界面状态
      const next = new Set(prev)
      // 条件分支：if (next.has(key)) next.delete(key); else next.add(key)，按判定结果选择执行路径
      if (next.has(key)) next.delete(key); else next.add(key)
      // 返回return next，交付给调用方或渲染层
      return next
    })
  }

  // 拖动节点：编辑模式下启用；画布平移与节点拖动共存
  const nodeDrag = useNodeDrag({
    // 处理视图
    svgRef, viewBox: view, positions,
    // 处理setPositions: edits.setPositions,
    setPositions: edits.setPositions,
    // M40：默认模式即可拖动节点调整布局查看链路；是否写库仍由编辑模式控制
    enabled: true,
    // 处理bounds: { w: W, h: H, pad: 14 },
    bounds: { w: W, h: H, pad: 14 },
    // 定义处理逻辑：onNodePointerDown: id => { setSelected(id) },，封装可复用行为
    onNodePointerDown: id => { setSelected(id) },
    // 定义处理逻辑：onNodeClick: id => { if (!editMode && nodeById[id]) void onP，封装可复用行为
    onNodeClick: id => { if (!editMode && nodeById[id]) void onPick(nodeById[id]) },
  })

  // 定义处理逻辑：函数要素，封装可复用行为
  async function onPick(n: GNode) {
    // 处理setSelected(n.id); setDetail(null); setDetailLoading(true)
    setSelected(n.id); setDetail(null); setDetailLoading(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 d：节点
      const d = await graphApi.node(n.kind, n.refId) as Record<string, unknown>
      // 处理setDetail(d)
      setDetail(d)
    // 处理} catch (e) {
    } catch (e) {
      // 处理轻提示
      toast((e as Error).message || '节点详情加载失败', 'error')
    // 处理} finally {
    } finally {
      // 处理setDetailLoading(false)
      setDetailLoading(false)
    }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function focusNode(id: string) {
    // 处理setSelected(id); setSubLoading(true)
    setSelected(id); setSubLoading(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：保存当前计算或界面状态
      const res = await graphApi.subgraph(id, 1, relations) as GraphData
      // 处理setSubgraph(res); resetView()
      setSubgraph(res); resetView()
      // 处理轻提示
      toast(`已聚焦 1 跳邻域：${res.nodes.length} 节点 / ${res.edges.length} 边`, 'success')
    // 处理轻提示
    } catch (e) { toast((e as Error).message || '邻域加载失败', 'error') }
    // 处理finally { setSubLoading(false) }
    finally { setSubLoading(false) }
  }

  // 定义处理逻辑：文档标识、函数要素、领域来源、本体层级，封装可复用行为
  function apply() { setApplied({ domain, layer, taskCode, keyword, documentId }); setSubgraph(null); resetView() }
  // 定义处理逻辑：函数要素，封装可复用行为
  function reset() {
    // 处理setDomain(''); setLayer(''); setTaskCode(''); setKeyword(''); se
    setDomain(''); setLayer(''); setTaskCode(''); setKeyword(''); setDocumentId('')
    // 处理文档标识、领域来源、本体层级
    setApplied({ domain: '', layer: '', taskCode: '', keyword: '', documentId: '' })
    // 处理setSelected(null); setDetail(null); setSubgraph(null); resetView
    setSelected(null); setDetail(null); setSubgraph(null); resetView()
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function applySubgraph() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!selectedNode) { toast('请先点击一个节点作为起点', 'error'); return }
    // 处理setSubLoading(true)
    setSubLoading(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：保存当前计算或界面状态
      const res = await graphApi.subgraph(selectedNode.id, hops, relations) as GraphData
      // 处理setSubgraph(res); resetView()
      setSubgraph(res); resetView()
      // 处理轻提示
      toast(`已按 ${hops} 跳裁剪：${res.nodes.length} 节点 / ${res.edges.length} 边`, 'success')
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setSubLoading(false) }
    finally { setSubLoading(false) }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function toggleRelation(r: string) {
    // 处理setRelations(prev => prev.includes(r) ? prev.filter(x => x !== r
    setRelations(prev => prev.includes(r) ? prev.filter(x => x !== r) : [...prev, r])
  }

  // ---- 缩放 / 平移 ----
  function resetView() { setView({ x: 0, y: 0, w: W, h: H }) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function zoom(factor: number, cx?: number, cy?: number) {
    // 定义处理逻辑：setView(v => {，封装可复用行为
    setView(v => {
      // 声明 nw：数学计算
      const nw = Math.max(160, Math.min(W * 2.5, v.w * factor))
      // 声明 nh：保存当前计算或界面状态
      const nh = nw * (H / W)
      // 声明 ax：保存当前计算或界面状态
      const ax = cx ?? v.x + v.w / 2, ay = cy ?? v.y + v.h / 2
      // 返回return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y)，交付给调用方或渲染层
      return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y) * (nh / v.h), w: nw, h: nh }
    })
  }
  // 处理视图
  viewRef.current = view
  // 处理zoomRef.current = zoom
  zoomRef.current = zoom
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 el：保存当前计算或界面状态
    const el = svgRef.current
    // 条件分支：if (!el) return，按判定结果选择执行路径
    if (!el) return
    // 声明 handler：保存当前计算或界面状态
    const handler = (e: WheelEvent) => {
      // 处理e.preventDefault()
      e.preventDefault()
      // 声明 rect：保存当前计算或界面状态
      const rect = el.getBoundingClientRect()
      // 声明 v：保存当前计算或界面状态
      const v = viewRef.current
      // 声明 px：保存当前计算或界面状态
      const px = (e.clientX - rect.left) / rect.width * v.w + v.x
      // 声明 py：保存当前计算或界面状态
      const py = (e.clientY - rect.top) / rect.height * v.h + v.y
      // 处理zoomRef.current(e.deltaY > 0 ? 1.15 : 0.87, px, py)
      zoomRef.current(e.deltaY > 0 ? 1.15 : 0.87, px, py)
    }
    // 处理事件监听注册
    el.addEventListener('wheel', handler, { passive: false })
    // 返回return () => el.removeEventListener('wheel', handler)，交付给调用方或渲染层
    return () => el.removeEventListener('wheel', handler)
  // 处理}, [data.loading, nodes.length])
  }, [data.loading, nodes.length])

  // 节点拖动优先，否则画布平移
  function onPointerDown(e: PointerEvent<SVGSVGElement>) {
    // 条件分支：if (e.button !== 0) return，按判定结果选择执行路径
    if (e.button !== 0) return
    // 声明 id：保存当前计算或界面状态
    const id = nodeDrag.nodeIdFrom(e)
    // 条件分支：if (id) {，按判定结果选择执行路径
    if (id) {
      nodeDrag.handlers.onPointerDown(e) // 记录 tap，并允许拖动节点调整布局
      return // 节点交互优先于画布平移
    }
    // 处理视图
    pan.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, vw: view.w, vh: view.h, moved: false }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerMove(e: PointerEvent<SVGSVGElement>) {
    // 条件分支：if (nodeDrag.isDragging()) { nodeDrag.handlers.onPointerMove，按判定结果选择执行路径
    if (nodeDrag.isDragging()) { nodeDrag.handlers.onPointerMove(e); return }
    // 声明 d：保存当前计算或界面状态
    const d = pan.current
    // 条件分支：if (!d) return，按判定结果选择执行路径
    if (!d) return
    // 条件分支：数学计算，按判定结果选择执行路径
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4) return
    // 条件分支：if (!d.moved) { d.moved = true; setPanning(true); e.currentT，按判定结果选择执行路径
    if (!d.moved) { d.moved = true; setPanning(true); e.currentTarget.setPointerCapture(e.pointerId) }
    // 声明 rect：保存当前计算或界面状态
    const rect = e.currentTarget.getBoundingClientRect()
    // 声明 dx：保存当前计算或界面状态
    const dx = (e.clientX - d.x) / rect.width * d.vw
    // 声明 dy：保存当前计算或界面状态
    const dy = (e.clientY - d.y) / rect.height * d.vh
    // 处理setView({ x: d.vx - dx, y: d.vy - dy, w: d.vw, h: d.vh })
    setView({ x: d.vx - dx, y: d.vy - dy, w: d.vw, h: d.vh })
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerUp(e: PointerEvent<SVGSVGElement>) {
    // 条件分支：if (nodeDrag.isDragging() || nodeDrag.hasTap()) {，按判定结果选择执行路径
    if (nodeDrag.isDragging() || nodeDrag.hasTap()) {
      nodeDrag.handlers.onPointerUp(e) // 内部触发 onNodeClick（未拖动时）
    }
    // 声明 d：保存当前计算或界面状态
    const d = pan.current
    // 条件分支：if (d?.moved && e.currentTarget.hasPointerCapture(e.pointerI，按判定结果选择执行路径
    if (d?.moved && e.currentTarget.hasPointerCapture(e.pointerId)) {
      // 处理e.currentTarget.releasePointerCapture(e.pointerId)
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    // 处理pan.current = null
    pan.current = null
    // 处理setPanning(false)
    setPanning(false)
  }

  // 任务边/实例边按关系码轮转抽样，放大展开，选中时完整呈现直接链路
  const visibleEdgeIndexes = useMemo(() => {
    // 声明 ids：保存当前计算或界面状态
    const ids = new Set<number>()
    // 声明 zoomed：视图
    const zoomed = view.w <= W * 0.55
    // 声明 large：大规模图谱放大默认抽样额度，避免只见节点不见链路
    const large = edges.length > 600
    // 声明 taskBudget：保存当前计算或界面状态
    const taskBudget = zoomed ? 260 : large ? 40 : 90
    // 声明 instBudget：保存当前计算或界面状态
    const instBudget = zoomed ? 320 : large ? 120 : 240
    // 按关系码分桶，轮转抽样防止单一关系淹没视图
    const taskByCode: Record<string, number[]> = {}
    const instByCode: Record<string, number[]> = {}
    edges.forEach((e, i) => {
      // 条件分支：if (SKELETON_EDGES.has(e.type || '')) return，按判定结果选择执行路径
      if (SKELETON_EDGES.has(e.type || '')) return
      // 声明 touching：保存当前计算或界面状态
      const touching = !!selected && (e.source === selected || e.target === selected)
      // 声明 isTask：保存当前计算或界面状态
      const isTask = TASK_EDGES.has(e.type || '')
      // 选中节点时完整展示其直接链路（含实例关系与任务挂接）
      if (selected) {
        if (touching && ids.size < 48) ids.add(i)
        return  // M43：图谱双语渲染
      }
      // 归入对应关系码桶
      const bucket = isTask ? taskByCode : instByCode
      const key = e.relation || e.type || 'other'  // M43：图谱双语渲染
      ;(bucket[key] || (bucket[key] = [])).push(i)  // M43：图谱双语渲染
    })
    // 轮转取遍各关系码，直至达到预算
    const roundRobin = (bucket: Record<string, number[]>, budget: number) => {
      const keys = Object.keys(bucket)  // M43：图谱双语渲染
      let taken = 0  // M43：图谱双语渲染
      for (let round = 0; taken < budget; round++) {
        let progressed = false  // M43：图谱双语渲染
        for (const k of keys) {  // M43：图谱双语渲染
          const arr = bucket[k]  // M43：图谱双语渲染
          if (round < arr.length) {
            ids.add(arr[round]); taken++; progressed = true  // M43：图谱双语渲染
            if (taken >= budget) break
          }
        }
        if (!progressed) break  // M43：图谱双语渲染
      }
    }
    roundRobin(taskByCode, taskBudget)  // M43：图谱双语渲染
    roundRobin(instByCode, instBudget)  // M43：图谱双语渲染
    // 返回return ids，交付给调用方或渲染层
    return ids
  // 处理视图
  }, [edges, selected, view.w, W])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveEdits() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await edits.save()，获取或写入真实数据
      await edits.save()
      // 处理轻提示
      toast('语义网修订已保存', 'success')
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function resetEdits() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await edits.reset()，获取或写入真实数据
      await edits.reset()
      // 处理轻提示
      toast('已恢复默认布局与内容', 'success')
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 bubbleR：记忆化计算
  const bubbleR = useMemo(
    // 处理() => style === 'bubble' ? bubbleRadius(baseNodes as GNode[], ba
    () => style === 'bubble' ? bubbleRadius(baseNodes as GNode[], baseEdges, W, H) : {},
    // 处理[style, baseNodes, baseEdges]
    [style, baseNodes, baseEdges]
  )
  // 声明 baseRadius：运行术语库、任务要素
  const baseRadius = (n: GNode) => bubbleR[n.id] ?? (n.kind === 'ontology' ? 8 : n.kind === 'task' ? 6 : n.kind === 'term' ? 5 : 3)

  // 关系束：同一对节点的多条关系合并为一条可展开的束，显著降低大图边数
  type RenderEdge = {
    // 处理关系
    source: string; target: string; relation: string; type?: string; implStatus?: string;
    // 处理manual?: boolean; count: number; relations: string[]; bundleKey:
    manual?: boolean; count: number; relations: string[]; bundleKey: string; index: number
  }
  // 定义处理逻辑：const displayEdges: RenderEdge[] = (() => {，封装可复用行为
  const displayEdges: RenderEdge[] = (() => {
    // 声明 filtered：保存当前计算或界面状态
    const filtered = edges.map((e, index) => ({ ...e, index })).filter(e => {
      // 声明 s：保存当前计算或界面状态
      const s = positions[e.source], t = positions[e.target]
      // 条件分支：if (!s || !t) return false，按判定结果选择执行路径
      if (!s || !t) return false
      // 条件分支：if (!editMode && (!isVisible(nodeById[e.source]) || !isVisib，按判定结果选择执行路径
      if (!editMode && (!isVisible(nodeById[e.source]) || !isVisible(nodeById[e.target]))) return false
      // 声明 isSkeleton：保存当前计算或界面状态
      const isSkeleton = SKELETON_EDGES.has(e.type || '')
      // 声明 isManual：保存当前计算或界面状态
      const isManual = !!e.manual
      // 条件分支：if (!isSkeleton && !isManual && !visibleEdgeIndexes.has(e.in，按判定结果选择执行路径
      if (!isSkeleton && !isManual && !visibleEdgeIndexes.has(e.index)) return false
      // 返回return true，交付给调用方或渲染层
      return true
    })
    // 条件分支：if (!bundleMode) return filtered.map(e => ({ ...e, count: 1,，按判定结果选择执行路径
    if (!bundleMode) return filtered.map(e => ({ ...e, count: 1,
      // 处理关系
      relations: [e.relation], bundleKey: `${e.source}->${e.target}` }))
    // 声明 map：保存当前计算或界面状态
    const map = new Map<string, RenderEdge>()
    // 定义处理逻辑：filtered.forEach(e => {，封装可复用行为
    filtered.forEach(e => {
      // 声明 key：保存当前计算或界面状态
      const key = `${e.source}->${e.target}`
      // 条件分支：if (expandedPairs.has(key)) {，按判定结果选择执行路径
      if (expandedPairs.has(key)) {
        // 处理关系
        map.set(`${key}#${e.index}`, { ...e, count: 1, relations: [e.relation], bundleKey: key })
        // 处理return
        return
      }
      // 声明 cur：保存当前计算或界面状态
      const cur = map.get(key)
      // 条件分支：if (cur) {，按判定结果选择执行路径
      if (cur) {
        // 处理关系
        cur.count++; cur.relations.push(e.relation)
        // 条件分支：if (SKELETON_EDGES.has(e.type || '')) cur.type = 'ontology'，按判定结果选择执行路径
        if (SKELETON_EDGES.has(e.type || '')) cur.type = 'ontology'
      // 处理} else {
      } else {
        // 处理关系
        map.set(key, { ...e, count: 1, relations: [e.relation], bundleKey: key })
      }
    })
    // 返回return [...map.values()]，交付给调用方或渲染层
    return [...map.values()]
  })()

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 表达式/配置：页面标题栏，绑定数据与事件 */}
      {!embedded && <PageHead
        title="全要素语义网"  // M43：图谱双语渲染
        desc="本体节点 + 知识实例 + 术语构成一张语义网，按业务领域边界裁剪与浏览；可进入编辑模式拖动/改名/增删节点与关系"  // M43：图谱双语渲染
        actions={  // M43：图谱双语渲染
          <div className="row" style={{ gap: 8 }}>
            <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`}
              onClick={() => setEditMode(v => !v)}>
              <Pencil size={13} /> {editMode ? '退出编辑' : '编辑节点'}
            </button>
            <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 重置</button>
          </div>
        }
      />}
      {/* 表达式/配置：｛embedded && (，绑定数据与事件 */}
      {embedded && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`} onClick={() => setEditMode(v => !v)}>
            {/* 界面元素 Pencil：承载页面结构与交互控件 */}
            <Pencil size={13} /> {editMode ? '退出编辑' : '编辑节点'}
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 重置</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 业务领域边界裁剪</div>
        {/* 观察口径：先按实例/本体/术语分层阅读，必要时再切全量语义网 */}
        <div className="row" style={{ gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
          <span className="text-sm text-muted">观察口径：</span>
          {([['instance', '实例聚焦'], ['statement', '规定级'], ['ontology', '本体骨架'], ['term', '术语锚点'], ['full', '全量语义网']] as const).map(([k, label]) => (
            <button key={k} className={`btn btn-sm ${focus === k ? 'btn-primary' : ''}`} onClick={() => { setFocus(k); setSubgraph(null) }}>
              {label}
            </button>
          ))}
          {data.data?.fullStats && (
            <span className="text-sm text-muted">
              当前显示 {data.data.nodes?.length || 0} 节点 / 全量 {(data.data.fullStats as Record<string, number>).ontologyNodes +
                (data.data.fullStats as Record<string, number>).domainTasks +
                (data.data.fullStats as Record<string, number>).instances +
                (data.data.fullStats as Record<string, number>).terms +
                (data.data.fullStats as Record<string, number>).statements +
                (data.data.fullStats as Record<string, number>).documents} 节点
            </span>
          )}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 180, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">文档范围</label>
            {/* 界面元素 select：文档标识、数值工具 */}
            <select className="select" value={documentId} onChange={e => setDocumentId(e.target.value ? Number(e.target.value) : '')}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全局（全部文档）</option>
              {/* 遍历处理：标题、数据条目，逐项生成或校验结果 */}
              {(docs.data?.items || []).map((d: { id: number; title: string }) => (
                // 界面元素 option：标题
                <option key={d.id} value={d.id}>{d.title}</option>
              ))}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 160, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">领域</label>
            {/* 界面元素 select：领域来源 */}
            <select className="select" value={domain} onChange={e => setDomain(e.target.value)}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部领域</option>
              {/* 遍历处理：领域来源集合，逐项生成或校验结果 */}
              {(data.data?.domains || []).map(d => <option key={d} value={d}>{dataGroupDisplay(d)}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">层级</label>
            {/* 界面元素 select：本体层级 */}
            <select className="select" value={layer} onChange={e => setLayer(e.target.value)}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部层级</option>
              {/* 遍历处理：｛['L0', 'L1', 'L2', 'L3', 'L4', 'L5'].map(l => <option key=｛，逐项生成或校验结果 */}
              {['L0', 'L1', 'L2', 'L3', 'L4', 'L5'].map(l => <option key={l} value={l}>{l} {l === 'L0' ? '基础本体' : '任务'}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 140, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">任务码前缀</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" value={taskCode} onChange={e => setTaskCode(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && apply()} placeholder="如 1.1.1" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 160, flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">关键词</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" value={keyword} onChange={e => setKeyword(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && apply()} placeholder="按标签过滤实例" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-primary" onClick={apply}><Maximize2 size={14} /> 应用裁剪</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 表达式/配置：｛data.data?.stats && (，绑定数据与事件 */}
        {data.data?.stats && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="row mt-4" style={{ gap: 20 }}>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm text-muted">基础本体 <b>{data.data.stats.ontologyNodes}</b></span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm text-muted">领域任务 <b>{data.data.stats.domainTasks}</b></span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm text-muted">实例 <b>{data.data.stats.instances}</b></span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm text-muted">术语 <b>{data.data.stats.terms}</b></span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm text-muted">关系边 <b>{data.data.stats.edges}</b></span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 展示样式与链路裁剪
          {/* M40：大规模实例下提供按筛选/全量展开的便捷操作与规模口径 */}
          <span className="row" style={{ marginLeft: 'auto', gap: 8 }}>
            <span className="text-xs text-muted">当前 {(active?.nodes || []).length} 节点 / {(active?.edges || []).length} 边</span>
            <button className={`btn btn-sm ${expandAll ? 'btn-primary' : ''}`}
              onClick={() => setExpandAll(v => !v)}>{expandAll ? '恢复流畅视图' : '展开全部实例'}</button>
          </span>
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">展示样式</label>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            <select className="select" value={style} onChange={e => setStyle(e.target.value)}>
              {/* 遍历处理：｛STYLE_OPTIONS.map(([v, l]) => <option key=｛v｝ value=｛v｝>｛l｝，逐项生成或校验结果 */}
              {STYLE_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 110, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">跳数</label>
            {/* 界面元素 select：数值工具 */}
            <select className="select" value={hops} onChange={e => setHops(Number(e.target.value))}>
              {/* 遍历处理：｛[1, 2, 3, 4].map(n => <option key=｛n｝ value=｛n｝>｛n｝ 跳</opti，逐项生成或校验结果 */}
              {[1, 2, 3, 4].map(n => <option key={n} value={n}>{n} 跳</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">链路类型（不选=全部）</label>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
              {/* 遍历处理：｛RELATION_OPTIONS.map(([v, l]) => (，逐项生成或校验结果 */}
              {RELATION_OPTIONS.map(([v, l]) => (
                // 界面元素 label：中文字段标签映射
                <label key={v} className="text-sm" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  {/* 界面元素 input：承载页面结构与交互控件 */}
                  <input type="checkbox" checked={relations.includes(v)} onChange={() => toggleRelation(v)} />{l}
                {/* 界面元素 label：中文字段标签映射 */}
                </label>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 AsyncButton：异步提交按钮 */}
          <AsyncButton className="btn btn-primary" busyText="裁剪中…" onRun={applySubgraph}>按当前节点裁剪</AsyncButton>
          {/* 定义处理逻辑：<button className="btn" onClick=｛() => ｛ setSubgraph(null); ，封装可复用行为 */}
          <button className="btn" onClick={() => { setSubgraph(null); setRelations([]); resetView() }}>恢复全图</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 p：承载页面结构与交互控件 */}
        <p className="text-sm text-muted mt-4">
          {/* 处理中文字段标签映射 */}
          先在图中点击一个节点作为起点，再选择展示样式、跳数和链路类型；当前起点：{selectedNode ? selectedNode.label : '未选择'}。
          {/* 表达式/配置：｛editMode && ' 编辑模式：拖动节点改位置，双击改名，右侧面板可增删节点与关系。'｝，绑定数据与事件 */}
          {editMode && ' 编辑模式：拖动节点改位置，双击改名，右侧面板可增删节点与关系。'}
        {/* 界面元素 p：承载页面结构与交互控件 */}
        </p>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: (selectedNode || editMode) ? '1.6fr 1fr' : '1fr' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">
            {/* 界面元素 Network：承载页面结构与交互控件 */}
            <Network size={14} style={{ verticalAlign: 'middle' }} /> 语义网（{nodes.length} 节点 / {edges.length} 边）
            {/* 表达式/配置：｛nodes.length !== (baseNodes.length) && <span className="bad，绑定数据与事件 */}
            {nodes.length !== (baseNodes.length) && <span className="badge badge-warn" style={{ marginLeft: 8 }}>已人工修订</span>}
            {/* 表达式/配置：｛autoGuard && <span className="badge badge-warn" style=｛｛ ma，绑定数据与事件 */}
            {autoGuard && <span className="badge badge-warn" style={{ marginLeft: 8 }}>大数据量：已自动开启度数过滤与关系束</span>}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {data.loading || subLoading ? <Loading /> : data.error ? <ErrorBox message={data.error} onRetry={data.reload} /> :
            // 处理空态占位
            nodes.length === 0 ? <Empty text="当前裁剪条件下无节点" /> : (
              // 界面元素 div：图谱
              <div className={`graph-wrap ${presentation ? 'kg-present' : ''}`}>
                {/* 表达式/配置：｛presentation && <button className="btn btn-sm kg-present-ex，绑定数据与事件 */}
                {presentation && <button className="btn btn-sm kg-present-exit" onClick={() => setPresentation(false)}>退出演示</button>}
                {/* 界面元素 div：图谱 */}
                <div className="graph-toolbar">
                  {/* 界面元素 button：标题 */}
                  <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
                  {/* 界面元素 button：标题 */}
                  <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
                  {/* 界面元素 button：标题 */}
                  <button className="btn btn-sm" onClick={resetView} title="重置视图">适应</button>
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  <button className={`btn btn-sm ${presentation ? 'btn-primary' : ''}`}
                    onClick={() => setPresentation(p => !p)} title="隐藏工具栏，专注演示">演示模式</button>
                  {/* 界面元素 label：中文字段标签映射 */}
                  <label className="text-xs text-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                    {/* 界面元素 input：承载页面结构与交互控件 */}
                    <input type="checkbox" checked={bundleMode} onChange={e => setBundleMode(e.target.checked)} />
                    关系束
                  {/* 界面元素 label：中文字段标签映射 */}
                  </label>
                  {/* 界面元素 label：中文字段标签映射 */}
                  <label className="text-xs text-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                    {/* 界面元素 input：承载页面结构与交互控件 */}
                    <input type="checkbox" checked={showWeak} onChange={e => setShowWeak(e.target.checked)} />
                    弱关系（同本体族）
                  {/* 界面元素 label：中文字段标签映射 */}
                  </label>
                  {/* 界面元素 span：标题 */}
                  <span className="text-xs text-muted" title="隐藏度数低于阈值的孤立节点，让大图更清晰">
                    度数≥
                    {/* 界面元素 select：承载页面结构与交互控件 */}
                    <select className="select" style={{ width: 52, padding: '2px 4px', marginLeft: 4 }}
                      value={minDegree} onChange={e => setMinDegree(Number(e.target.value))}>
                      {/* 遍历处理：｛[0, 1, 2, 3, 5].map(d => <option key=｛d｝ value=｛d｝>｛d｝</opt，逐项生成或校验结果 */}
                      {[0, 1, 2, 3, 5].map(d => <option key={d} value={d}>{d}</option>)}
                    {/* 界面元素 select：承载页面结构与交互控件 */}
                    </select>
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  </span>
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className="text-xs text-muted">滚轮缩放 · 拖动节点调布局 · 点击节点看实体详情与证据 · 拖空白处平移 · 选节点后可裁剪 N 跳链路{editMode ? ' · 编辑模式双击改名并保存' : ''}</span>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
                {/* 界面元素 svg：视图 */}
                <svg ref={svgRef} className="kg-canvas" viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
                  onPointerDown={onPointerDown} onPointerMove={onPointerMove}
                  onPointerUp={onPointerUp} onPointerCancel={onPointerUp}
                  style={{ width: '100%', height: 560, borderRadius: 'var(--radius-md)', touchAction: 'none',
                    cursor: editMode ? (nodeDrag.draggingId ? 'grabbing' : 'grab') : (panning ? 'grabbing' : 'grab') }}>
                  {/* 界面元素 GraphFx：承载页面结构与交互控件 */}
                  <GraphFx />
                  {/* 界面元素 defs：承载页面结构与交互控件 */}
                  <defs>
                    {/* HUD 网格：细网格 + 粗网格双层 */}
                    <pattern id="kg-grid" width="40" height="40" patternUnits="userSpaceOnUse">
                      {/* 界面元素 path：承载页面结构与交互控件 */}
                      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--color-border)" strokeWidth="0.6" opacity="0.5" />
                    {/* 界面元素 pattern：承载页面结构与交互控件 */}
                    </pattern>
                    {/* 界面元素 pattern：承载页面结构与交互控件 */}
                    <pattern id="kg-grid-major" width="200" height="200" patternUnits="userSpaceOnUse">
                      {/* 界面元素 rect：承载页面结构与交互控件 */}
                      <rect width="200" height="200" fill="url(#kg-grid)" />
                      {/* 界面元素 path：承载页面结构与交互控件 */}
                      <path d="M 200 0 L 0 0 0 200" fill="none" stroke="var(--color-border-strong)" strokeWidth="1" opacity="0.5" />
                    {/* 界面元素 pattern：承载页面结构与交互控件 */}
                    </pattern>
                    {/* 中心光晕 */}
                    <radialGradient id="kg-halo" cx="50%" cy="48%" r="62%">
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.12" />
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="55%" stopColor="var(--color-accent)" stopOpacity="0.035" />
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
                    {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
                    </radialGradient>
                    {/* 雷达扫描带 */}
                    <linearGradient id="kg-scan" x1="0" y1="0" x2="0" y2="1">
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0" />
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="70%" stopColor="var(--color-accent)" stopOpacity="0.05" />
                      {/* 界面元素 stop：偏移量 */}
                      <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0.22" />
                    {/* 界面元素 linearGradient：承载页面结构与交互控件 */}
                    </linearGradient>
                    {/* 遍历处理：对象工具，逐项生成或校验结果 */}
                    {(Object.keys(KIND_COLOR)).map(k => (
                      // 界面元素 marker：承载页面结构与交互控件
                      <marker key={k} id={`arrow-${k}`} viewBox="0 0 10 10" refX="9" refY="5"
                        markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                        {/* 界面元素 path：承载页面结构与交互控件 */}
                        <path d="M 0 0 L 10 5 L 0 10 z" fill={KIND_COLOR[k]} opacity="0.65" />
                      {/* 界面元素 marker：承载页面结构与交互控件 */}
                      </marker>
                    ))}
                  {/* 界面元素 defs：承载页面结构与交互控件 */}
                  </defs>
                  {/* HUD 背景层：网格 + 中心光晕 + 扫描带（均为 rect/path，不产生 circle/line） */}
                  <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#kg-grid-major)" pointerEvents="none" />
                  {/* 界面元素 rect：视图 */}
                  <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#kg-halo)" pointerEvents="none" />
                  {/* 界面元素 rect：视图 */}
                  <rect className="kg-scanline" x={view.x} y={view.y} width={view.w} height={view.h * 0.16}
                    fill="url(#kg-scan)" pointerEvents="none"
                    style={{ ['--scan-dist' as string]: `${view.h}px` }} />
                  {/* 大规模分区区块：按 DM2 数据组划分带留白的岛，并标注分组名称与真实节点数 */}
                  {layoutRegions.map(r => (
                    <g key={r.name} pointerEvents="none">
                      <rect x={r.x} y={r.y} width={r.w} height={r.h} rx={8}
                        fill="var(--color-surface)" fillOpacity={0.42}
                        stroke="var(--color-border-strong)" strokeWidth={0.8} strokeOpacity={0.7} />
                      <text x={r.x + 12} y={r.y + 17} fill="var(--color-fg-2)"
                        fontSize={10} fontWeight={600}>{r.name.length > 22 ? r.name.slice(0, 22) + '…' : r.name} · {r.count}</text>
                    </g>
                  ))}
                  {/* 定义处理逻辑：｛displayEdges.map(e => ｛，封装可复用行为 */}
                  {displayEdges.map(e => {
                    // 声明 s：保存当前计算或界面状态
                    const s = positions[e.source], t = positions[e.target]
                    // 条件分支：if (!s || !t) return null，按判定结果选择执行路径
                    if (!s || !t) return null
                    // 声明 touching：保存当前计算或界面状态
                    const touching = selected && (e.source === selected || e.target === selected)
                    // 声明 isSkeleton：保存当前计算或界面状态
                    const isSkeleton = SKELETON_EDGES.has(e.type || '')
                    // 声明 isManual：保存当前计算或界面状态
                    const isManual = !!e.manual
                    // 声明 dim：保存当前计算或界面状态
                    const dim = selected && !touching
                    // 声明 instanceEdge：保存当前计算或界面状态
                    const instanceEdge = !isSkeleton && !isManual
                    // 声明 edgeColor：保存当前计算或界面状态
                    const edgeColor = isManual ? 'var(--color-warn)'
                      // 处理: e.type === 'task_hierarchy' ? 'var(--color-signal)'
                      : e.type === 'task_hierarchy' ? 'var(--color-signal)'
                      // 处理: KIND_COLOR[nodeById[e.source]?.kind || ''] || 'var(--color-bor
                      : KIND_COLOR[nodeById[e.source]?.kind || ''] || 'var(--color-border)'
                    // 仅选中边发光；骨架边密集，发光 filter 叠加会形成中心白斑，故只保留流光
                    const glow = !dim && touching && !instanceEdge
                    // 声明 bundle：保存当前计算或界面状态
                    const bundle = e.count > 1
                    // 返回return (，交付给调用方或渲染层
                    return (
                      // 界面元素 line：承载页面结构与交互控件
                      <line key={`${e.bundleKey}-${e.index}`}
                        className={`${isSkeleton && !dim ? 'kg-edge-flow ' : ''}${glow ? 'kg-edge-glow' : ''}${touching && !dim ? ' kg-edge-focus' : ''}`}
                        x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                        pointerEvents={bundle ? 'stroke' : 'none'}
                        onClick={bundle ? () => togglePair(e.bundleKey) : undefined}
                        style={bundle ? { cursor: 'pointer' } : undefined}
                        stroke={edgeColor}
                        strokeWidth={(touching && !instanceEdge ? 2.2 : isManual ? 1.8 : e.type === 'ontology' ? 1.4 : 0.8)
                          + Math.min(1.2, (e.count - 1) * 0.25)}
                        opacity={dim ? 0.06 : touching && !instanceEdge ? 0.92 : instanceEdge ? 0.32 : e.type === 'ontology' ? 0.55 : 0.22}
                        strokeDasharray={isManual ? '5 3' : e.type === 'term_ontology' ? '3 3' : undefined}>
                        {/* 界面元素 title：标题 */}
                        <title>{e.relations.slice(0, 8).map(r => relationDisplay(r, active?.dictionary?.relations)).join(' / ')}{bundle ? ` · 共 ${e.count} 条，点击展开` : ''}</title>
                      {/* 界面元素 line：承载页面结构与交互控件 */}
                      </line>
                    )
                  })}
                  {/* 定义处理逻辑：｛nodes.map(n => ｛，封装可复用行为 */}
                  {nodes.map(n => {
                    // 声明 p：保存当前计算或界面状态
                    const p = positions[n.id]
                    // 条件分支：if (!p || !isVisible(n as GNode)) return null，按判定结果选择执行路径
                    if (!p || !isVisible(n as GNode)) return null
                    // 声明 r：保存当前计算或界面状态
                    const r = edits.sizes[n.id] ?? baseRadius(n as GNode)
                    // 声明 showLabel：大规模分区仅显示 L0 骨架与选中节点标签，放大后再展开全部标签
                    const showLabel = style === 'bubble' || style === 'org'
                      || (nodes.length <= 300 && ((n as GNode).kind === 'ontology' || (n as GNode).kind === 'task'))
                      || (nodes.length > 300 && (n as GNode).kind === 'ontology' && (n as GNode).layer === 'L0')
                      || selected === n.id || view.w < W * 0.5
                    // 声明 svgColor：保存当前计算或界面状态
                    const svgColor = edits.colors[n.id]
                    // type=color 需转成具体色值；此处若保存的是 CSS 变量字符串直接用
                    const color = svgColor || KIND_COLOR[(n as GNode).kind || ''] || 'var(--color-data-primary)'
                    // 声明 lc：保存当前计算或界面状态
                    const lc = (n as GNode).lifecycleState
                    // 声明 状态：状态
                    const status = lc === 'conflicted' ? 'conflicted'
                      // 处理: lc === 'approved' || lc === 'published' ? 'approved' : undefin
                      : lc === 'approved' || lc === 'published' ? 'approved' : undefined
                    // 返回return (，交付给调用方或渲染层
                    return (
                      // 界面元素 GraphNode：承载页面结构与交互控件
                      <GraphNode key={n.id}
                        node={{
                          id: n.id, label: edits.labels[n.id] ?? (n as GNode).displayLabel ?? n.label, x: p.x, y: p.y, r,
                          color, kind: (n as GNode).kind,
                          selected: selected === n.id,
                          dimmed: !!selected && selected !== n.id,
                          manual: !!(n as { manual?: boolean }).manual,
                          status,
                          showLabel,
                        }}
                        onDoubleClick={id => {
                          if (!editMode) { void focusNode(id); return }
                          setSelected(id)
                          const cur = edits.labels[id] ?? nodeById[id]?.label ?? ''
                          const next = window.prompt('重命名节点', cur)
                          if (next != null && next.trim()) edits.rename(id, next.trim())
                        }} />
                    )
                  })}
                {/* 界面元素 svg：承载页面结构与交互控件 */}
                </svg>
                {/* 界面元素 div：标题 */}
                <div className="kg-minimap" title="缩略图：外框为当前视口">
                  {/* 界面元素 svg：承载页面结构与交互控件 */}
                  <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
                    {/* 界面元素 rect：视图 */}
                    <rect x={view.x} y={view.y} width={view.w} height={view.h} className="kg-minimap-view" />
                    {/* 定义处理逻辑：｛nodes.filter(n => isVisible(n as GNode)).map(n => ｛，封装可复用行为 */}
                    {nodes.filter(n => isVisible(n as GNode)).map(n => {
                      // 声明 p：保存当前计算或界面状态
                      const p = positions[n.id]
                      // 条件分支：if (!p) return null，按判定结果选择执行路径
                      if (!p) return null
                      // 返回return <circle key={n.id} cx={p.x} cy={p.y}，交付给调用方或渲染层
                      return <circle key={n.id} cx={p.x} cy={p.y}
                        r={(n as GNode).kind === 'ontology' ? 4 : 2}
                        fill={KIND_COLOR[(n as GNode).kind || ''] || 'var(--color-border)'} />
                    })}
                  {/* 界面元素 svg：承载页面结构与交互控件 */}
                  </svg>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="row mt-4" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className="text-xs text-muted">点击图例筛选类型：</span>
                  {/* 遍历处理：对象工具，逐项生成或校验结果 */}
                  {Object.keys(KIND_LABEL).map(k => (
                    // 界面元素 button：承载页面结构与交互控件
                    <button key={k} className={`btn btn-sm kind-filter ${visibleKinds[k] ? '' : 'kind-filter-off'}`}
                      onClick={() => toggleKind(k)} title={`${visibleKinds[k] ? '隐藏' : '显示'}${KIND_LABEL[k]}`}>
                      {/* 界面元素 span：承载页面结构与交互控件 */}
                      <span style={{ width: 10, height: 10, borderRadius: '50%', background: KIND_COLOR[k], display: 'inline-block' }} />
                      {/* 界面元素 span：承载页面结构与交互控件 */}
                      <span className="text-sm">{KIND_LABEL[k]}</span>
                    {/* 界面元素 button：承载页面结构与交互控件 */}
                    </button>
                  ))}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 表达式/配置：｛editMode ? (，绑定数据与事件 */}
        {editMode ? (
          // 界面元素 NodeEditPanel：承载页面结构与交互控件
          <NodeEditPanel
            nodes={nodes.map(n => ({ id: n.id, label: n.label, kind: (n as GNode).kind,
              manual: !!(n as { manual?: boolean }).manual }))}
            selected={selected}
            labels={edits.labels} sizes={edits.sizes} colors={edits.colors}
            viewCode="__semantic__" labelEns={edits.labelEns} definitions={edits.definitions}
            onSetLabelEn={edits.setLabelEn} onSetDefinition={edits.setDefinition}
            onRename={edits.rename} onResize={edits.resize} onRecolor={edits.recolor}
            onAddNode={label => { const id = edits.addNode(label); if (id) setSelected(id) }}
            onRemoveNode={id => { edits.removeNode(id); setSelected(null) }}
            onAddLink={(s, t) => {
              if (!edits.addEdge(s, t)) toast('关系已存在或端点无效', 'error')
            }}
            onRemoveLink={edits.removeEdge}
            links={edges}
            onSave={saveEdits} onReset={resetEdits} saving={edits.saving}
            title="语义网节点编辑"
          />
        // 处理) : selectedNode ? (
        ) : selectedNode ? (
          // 界面元素 div：承载页面结构与交互控件
          <div className="card">
            {/* 界面元素 div：标题、中文字段标签映射 */}
            <div className="card-title">{KIND_LABEL[selectedNode.kind || ''] || '节点'} · {edits.labels[selectedNode.id] ?? selectedNode.displayLabel ?? selectedNode.label}</div>
            {/* 表达式/配置：加载占位，绑定数据与事件 */}
            {detailLoading && <Loading text="加载节点详情…" />}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="stack text-sm">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="spread"><span className="text-muted">ID</span><span className="mono">{selectedNode.id}</span></div>
              {/* 表达式/配置：｛selectedNode.taskCode && <div className="spread"><span clas，绑定数据与事件 */}
              {selectedNode.taskCode && <div className="spread"><span className="text-muted">任务码</span><span className="mono">ART {selectedNode.taskCode}</span></div>}
              {/* 表达式/配置：｛selectedNode.parentCode && <div className="spread"><span cl，绑定数据与事件 */}
              {selectedNode.parentCode && <div className="spread"><span className="text-muted">上级任务</span><span className="mono">ART {selectedNode.parentCode}</span></div>}
              {/* 表达式/配置：｛selectedNode.semanticRoles && selectedNode.semanticRoles.le，绑定数据与事件 */}
              {selectedNode.semanticRoles && selectedNode.semanticRoles.length > 0 && (
                // 界面元素 div：承载页面结构与交互控件
                <div className="spread"><span className="text-muted">期望七要素</span>
                  {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
                  <span>{selectedNode.semanticRoles.map(r => label('semanticRole', r)).join('、')}</span></div>
              )}
              {/* 表达式/配置：本体层级、中文字段标签映射，绑定数据与事件 */}
              {selectedNode.layer && <div className="spread"><span className="text-muted">层级</span><span>{enumDisplay('layer', selectedNode.layer)}</span></div>}
              {/* M43：DM2 数据组中英并列 */}
              {selectedNode.dataGroup && <div className="spread"><span className="text-muted">数据组</span>
                <span>{selectedNode.dataGroupZh || label('dataGroup', selectedNode.dataGroup)}（{selectedNode.dataGroupEn || selectedNode.dataGroup}）</span></div>}
              {/* M43：规范强度与极性中英并列 */}
              {Boolean(detail?.normativeStrength) && <div className="spread"><span className="text-muted">规范强度</span><span>{enumDisplay('normativeStrength', String(detail?.normativeStrength))}</span></div>}
              {Boolean(detail?.polarity) && <div className="spread"><span className="text-muted">极性</span><span>{enumDisplay('polarity', String(detail?.polarity))}</span></div>}
              {/* 表达式/配置：领域来源，绑定数据与事件 */}
              {selectedNode.domain && <div className="spread"><span className="text-muted">领域</span><span>{selectedNode.domain}</span></div>}
              {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
              {selectedNode.lifecycleState && <div className="spread"><span className="text-muted">生命周期</span><span className="badge">{label('lifecycleState', selectedNode.lifecycleState)}</span></div>}
              {/* 表达式/配置：权威定义，绑定数据与事件 */}
              {detail && (detail.definition as string) && <div className="spread" style={{ display: 'block' }}>
                {/* 界面元素 div：权威定义 */}
                <div className="text-muted">定义</div><div style={{ marginTop: 4 }}>{detail.definition as string}</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>}
              {/* 表达式/配置：证据锚点、数组工具，绑定数据与事件 */}
              {detail && Array.isArray(detail.evidence) && (detail.evidence as unknown[]).length > 0 && (
                // 处理<>
                <>
                  {/* 界面元素 div：证据锚点、标题 */}
                  <div className="card-title mt-4">证据链（{(detail.evidence as unknown[]).length}）</div>
                  {/* 遍历处理：证据锚点，逐项生成或校验结果 */}
                  {(detail.evidence as { quote?: string; page_no?: number }[]).slice(0, 8).map((e, i) => (
                    // 界面元素 div：承载页面结构与交互控件
                    <div key={i} className="text-sm" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 6 }}>
                      {/* 界面元素 span：编码 */}
                      <span className="code">P{e.page_no ?? '—'}</span> {e.quote?.slice(0, 90)}
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                  ))}
                {/* 处理</> */}
                </>
              )}
              {/* 定义处理逻辑：｛(() => ｛，封装可复用行为 */}
              {(() => {
                // 声明 neighborCount：保存当前计算或界面状态
                const neighborCount = edges.filter(e => e.source === selectedNode!.id || e.target === selectedNode!.id).length
                // 声明 apiNeighbors：数组工具
                const apiNeighbors = detail && Array.isArray(detail.neighborIds) ? (detail.neighborIds as unknown[]).length : 0
                // 返回return (，交付给调用方或渲染层
                return (
                  // 界面元素 div：承载页面结构与交互控件
                  <div className="spread"><span className="text-muted">一跳邻居</span>
                    {/* 界面元素 span：数学计算 */}
                    <span className="mono">{Math.max(neighborCount, apiNeighbors)}</span></div>
                )
              })()}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        // 处理) : null}
        ) : null}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
