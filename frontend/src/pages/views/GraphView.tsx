/** 可编辑图视图：拖动节点、编辑标签、增删关系、调整大小/颜色、流程动态流转。
 *  节点交互复用 graphNode 共享组件，与全要素语义网一致。 */
// 模块依赖：副作用钩子、组件状态、记忆化计算、可变引用，供本文件使用
import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
// 模块依赖：import { Play, Pause, RotateCcw } from 'lucide-react'，供本文件使用
import { Play, Pause, RotateCcw } from 'lucide-react'
// 模块依赖：消息提示、空态占位，供本文件使用
import { Empty, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { viewsApi, type ViewEdits } from '@/lib/api'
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
// 模块依赖：import { MODE_LABEL, FLOW_MODES, type GraphData } from './sh，供本文件使用
import { MODE_LABEL, FLOW_MODES, type GraphData } from './shared'

// 模块依赖：图谱视图、函数要素、导出、编码，供本文件使用
export function GraphView({ data, code, mode, editable, edits, reload }: {
  // 处理编码
  data: GraphData; code: string; mode: string; editable?: boolean;
  // 处理edits?: ViewEdits; reload: () => void
  edits?: ViewEdits; reload: () => void
}) {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 声明 BASE_W：保存当前计算或界面状态
  const BASE_W = 640, BASE_H = 420
  const VIEW_H = 520 // 画布显示高度（px），viewBox 在此区域内缩放/平移
  // 声明 svgRef：可变引用
  const svgRef = useRef<SVGSVGElement | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<string | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [editMode, setEditMode] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [playing, setPlaying] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [step, setStep] = useState(0)
  // 组件状态：状态变化触发界面重绘
  const [speed, setSpeed] = useState(1200)
  // 缩放/平移：viewBox = [x, y, w, h]，默认 fit 到全部内容
  const [view, setView] = useState({ x: 0, y: 0, w: BASE_W, h: BASE_H })
  // 声明 viewRef：可变引用、视图
  const viewRef = useRef(view); viewRef.current = view
  // 声明 zoomRef：可变引用
  const zoomRef = useRef<(factor: number, cx?: number, cy?: number) => void>(() => {})
  // 声明 pan：可变引用
  const pan = useRef<{ x: number; y: number; vx: number; vy: number; vw: number; vh: number; moved: boolean } | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [panning, setPanning] = useState(false)

  // 声明 baseNodes：记忆化计算
  const baseNodes = useMemo(() => data.nodes.map(n => ({
    // 处理中文字段标签映射
    id: n.id, label: n.label, kind: n.kind, group: n.group, x: n.x, y: n.y, manual: n.manual,
  // 处理})), [data.nodes])
  })), [data.nodes])
  // 声明 baseEdges：记忆化计算
  const baseEdges = useMemo(() => data.links, [data.links])

  // 布局：固定坐标优先；否则按 mode 计算初始位置。
  // 画布尺寸随节点数自适应（尤其 flow：132 节点不再挤在 420 高度内），返回内容与边界。
  const layout = useMemo(() => {
    // 处理const pos: Record<string, { x: number; y: number }> = {}
    const pos: Record<string, { x: number; y: number }> = {}
    // 声明 fixed：保存当前计算或界面状态
    const fixed = data.nodes.filter(n => n.x != null && n.y != null)
    // 定义处理逻辑：fixed.forEach(n => { pos[n.id] = { x: n.x as number, y: n.y ，封装可复用行为
    fixed.forEach(n => { pos[n.id] = { x: n.x as number, y: n.y as number } })
    // 声明 rest：保存当前计算或界面状态
    const rest = data.nodes.filter(n => n.x == null || n.y == null)
    // 条件分支：if (mode === 'org' || mode === 'tree') {，按判定结果选择执行路径
    if (mode === 'org' || mode === 'tree') {
      // 处理const layers: Record<string, typeof rest> = {}
      const layers: Record<string, typeof rest> = {}
      // 定义处理逻辑：rest.forEach(n => {，封装可复用行为
      rest.forEach(n => {
        // 声明 k：本体层级
        const k = n.layer || (n as unknown as { level?: string }).level || 'L0'
        // 处理;(layers[k] || (layers[k] = [])).push(n)
        ;(layers[k] || (layers[k] = [])).push(n)
      })
      // 声明 keys：对象工具、排序
      const keys = Object.keys(layers).sort()
      // 声明 rowH：保存当前计算或界面状态
      const rowH = 96
      // 定义处理逻辑：keys.forEach((k, li) => {，封装可复用行为
      keys.forEach((k, li) => {
        // 声明 arr：保存当前计算或界面状态
        const arr = layers[k]
        // 声明 y：保存当前计算或界面状态
        const y = 56 + li * rowH
        // 定义处理逻辑：arr.forEach((n, i) => {，封装可复用行为
        arr.forEach((n, i) => {
          // 声明 x：数学计算
          const x = BASE_W / 2 + (i - (arr.length - 1) / 2) * Math.min(92, (BASE_W - 80) / Math.max(1, arr.length))
          // 处理pos[n.id] = { x, y }
          pos[n.id] = { x, y }
        })
      })
    // 处理} else if (mode === 'flow') {
    } else if (mode === 'flow') {
      // 声明 perRow：数学计算
      const perRow = Math.max(3, Math.floor((BASE_W - 60) / 96))
      // 定义处理逻辑：rest.forEach((n, i) => {，封装可复用行为
      rest.forEach((n, i) => {
        // 声明 row：数学计算
        const row = Math.floor(i / perRow), col = i % perRow
        // 声明 inRow：数学计算
        const inRow = Math.min(perRow, rest.length - row * perRow)
        // 处理pos[n.id] = { x: BASE_W / 2 + (col - (inRow - 1) / 2) * 92, y: 6
        pos[n.id] = { x: BASE_W / 2 + (col - (inRow - 1) / 2) * 92, y: 60 + row * 96 }
      })
    // 处理} else {
    } else {
      // 声明 总条数：总条数
      const total = rest.length || 1
      // 声明 r：数学计算
      const r = Math.max(150, Math.min(BASE_W, BASE_H) * 0.42)
      // 定义处理逻辑：rest.forEach((n, i) => {，封装可复用行为
      rest.forEach((n, i) => {
        // 声明 a：总条数、数学计算
        const a = (i / total) * Math.PI * 2
        // 处理数学计算
        pos[n.id] = { x: BASE_W / 2 + Math.cos(a) * r, y: BASE_H / 2 + Math.sin(a) * r }
      })
    }
    // 内容边界：覆盖所有节点 + 边距，作为 fit 与拖拽边界
    let contentW = BASE_W, contentH = BASE_H
    // 定义处理逻辑：对象工具，封装可复用行为
    Object.values(pos).forEach(p => {
      // 处理数学计算
      contentW = Math.max(contentW, p.x + 90)
      // 处理数学计算
      contentH = Math.max(contentH, p.y + 90)
    })
    // 返回return { pos, contentW, contentH }，交付给调用方或渲染层
    return { pos, contentW, contentH }
  // 处理}, [data.nodes, mode])
  }, [data.nodes, mode])
  // 声明 layoutPos：保存当前计算或界面状态
  const layoutPos = layout.pos
  // 声明 contentW：保存当前计算或界面状态
  const contentW = layout.contentW, contentH = layout.contentH

  // 声明 initialEdits：可变引用
  const initialEdits = useRef<ViewEdits>(edits || { nodes: [], edges: [] })
  // 声明 g：保存当前计算或界面状态
  const g = useGraphEdits(baseNodes, baseEdges, {
    // 处理load: async () => initialEdits.current,
    load: async () => initialEdits.current,
    // 处理编码、请求体
    save: body => viewsApi.saveEdits(code, body),
    // 处理编码
    reset: () => viewsApi.resetEdits(code),
  // 处理}, layoutPos)
  }, layoutPos)

  // 声明 nodeDrag：保存当前计算或界面状态
  const nodeDrag = useNodeDrag({
    // 处理视图
    svgRef, viewBox: view, positions: g.positions,
    // 处理setPositions: g.setPositions, enabled: editMode,
    setPositions: g.setPositions, enabled: editMode,
    // 处理bounds: { w: contentW, h: contentH, pad: 10 },
    bounds: { w: contentW, h: contentH, pad: 10 },
    // 处理onNodePointerDown: id => setSelected(id),
    onNodePointerDown: id => setSelected(id),
  })

  // ---- 缩放 / 平移 / 适应画布 ----
  function fitView() { setView({ x: 0, y: 0, w: contentW, h: contentH }) }
  // 定义处理逻辑：函数要素，封装可复用行为
  function zoom(factor: number, cx?: number, cy?: number) {
    // 定义处理逻辑：setView(v => {，封装可复用行为
    setView(v => {
      // 声明 aspect：保存当前计算或界面状态
      const aspect = contentH / contentW
      // 声明 nw：数学计算
      const nw = Math.max(120, Math.min(contentW * 2, v.w * factor))
      // 声明 nh：保存当前计算或界面状态
      const nh = nw * aspect
      // 声明 ax：保存当前计算或界面状态
      const ax = cx ?? v.x + v.w / 2, ay = cy ?? v.y + v.h / 2
      // 返回return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y)，交付给调用方或渲染层
      return { x: ax - (ax - v.x) * (nw / v.w), y: ay - (ay - v.y) * (nh / v.h), w: nw, h: nh }
    })
  }
  // 处理zoomRef.current = zoom
  zoomRef.current = zoom
  // 布局尺寸变化时自动 fit，保证节点增减后仍完整可见
  useEffect(() => { fitView() }, [contentW, contentH])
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
  // 处理}, [contentW, contentH])
  }, [contentW, contentH])

  // 节点拖动优先，否则画布平移
  function onPointerDown(e: ReactPointerEvent<SVGSVGElement>) {
    // 条件分支：if (e.button !== 0) return，按判定结果选择执行路径
    if (e.button !== 0) return
    // 声明 id：保存当前计算或界面状态
    const id = nodeDrag.nodeIdFrom(e)
    // 条件分支：if (id) {，按判定结果选择执行路径
    if (id) {
      // 处理nodeDrag.handlers.onPointerDown(e)
      nodeDrag.handlers.onPointerDown(e)
      // 条件分支：if (editMode) return，按判定结果选择执行路径
      if (editMode) return
    }
    // 处理视图
    pan.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, vw: view.w, vh: view.h, moved: false }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function onPointerMove(e: ReactPointerEvent<SVGSVGElement>) {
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
  function onPointerUp(e: ReactPointerEvent<SVGSVGElement>) {
    // 条件分支：if (nodeDrag.isDragging() || nodeDrag.hasTap()) nodeDrag.han，按判定结果选择执行路径
    if (nodeDrag.isDragging() || nodeDrag.hasTap()) nodeDrag.handlers.onPointerUp(e)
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

  // 声明 flowOrder：记忆化计算
  const flowOrder = useMemo(() => {
    // 处理const indeg: Record<string, number> = {}
    const indeg: Record<string, number> = {}
    // 定义处理逻辑：g.nodes.forEach(n => { indeg[n.id] = 0 })，封装可复用行为
    g.nodes.forEach(n => { indeg[n.id] = 0 })
    // 定义处理逻辑：g.edges.forEach(l => { if (indeg[l.target] != null) indeg[l.，封装可复用行为
    g.edges.forEach(l => { if (indeg[l.target] != null) indeg[l.target]++ })
    // 声明 queue：保存当前计算或界面状态
    const queue = g.nodes.filter(n => indeg[n.id] === 0).map(n => n.id)
    // 处理const out: string[] = []
    const out: string[] = []
    // 遍历处理：while (queue.length) {，逐项生成或校验结果
    while (queue.length) {
      // 声明 id：保存当前计算或界面状态
      const id = queue.shift() as string
      // 处理out.push(id)
      out.push(id)
      // 定义处理逻辑：g.edges.filter(l => l.source === id).forEach(l => {，封装可复用行为
      g.edges.filter(l => l.source === id).forEach(l => {
        // 条件分支：if (indeg[l.target] != null && --indeg[l.target] === 0) queu，按判定结果选择执行路径
        if (indeg[l.target] != null && --indeg[l.target] === 0) queue.push(l.target)
      })
    }
    // 定义处理逻辑：g.nodes.forEach(n => { if (!out.includes(n.id)) out.push(n.i，封装可复用行为
    g.nodes.forEach(n => { if (!out.includes(n.id)) out.push(n.id) })
    // 返回return out，交付给调用方或渲染层
    return out
  // 处理}, [g.nodes, g.edges])
  }, [g.nodes, g.edges])
  // 声明 isFlow：保存当前计算或界面状态
  const isFlow = FLOW_MODES.has(mode)
  // 声明 current：数学计算
  const current = isFlow ? flowOrder[step % Math.max(1, flowOrder.length)] : null

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 条件分支：if (!playing || !isFlow) return，按判定结果选择执行路径
    if (!playing || !isFlow) return
    // 声明 timer：浏览器窗口对象
    const timer = window.setInterval(
      // 处理数学计算
      () => setStep(s => (s + 1) % Math.max(1, flowOrder.length)), speed
    )
    // 返回浏览器窗口对象，交付给调用方或渲染层
    return () => window.clearInterval(timer)
  // 处理}, [playing, isFlow, speed, flowOrder.length])
  }, [playing, isFlow, speed, flowOrder.length])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function save() {
    // 异常保护：轻提示，避免界面崩溃
    try { await g.save(); toast('视图修订已保存', 'success'); reload() }
    // 异常保护：轻提示，避免界面崩溃
    catch (e) { toast((e as Error).message, 'error') }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function reset() {
    // 异常保护：轻提示，避免界面崩溃
    try { await g.reset(); toast('已恢复原始投影', 'success'); reload() }
    // 异常保护：轻提示，避免界面崩溃
    catch (e) { toast((e as Error).message, 'error') }
  }

  // 条件分支：空态占位，按判定结果选择执行路径
  if (g.nodes.length === 0) return <Empty text="该视图暂无可展示的图数据" />

  // 声明 done：数学计算
  const done = new Set(flowOrder.slice(0, step % Math.max(1, flowOrder.length)))
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="badge badge-info">布局：{MODE_LABEL[mode] || data.layout}</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="text-sm text-muted">{g.nodes.length} 节点 / {g.edges.length} 关系</span>
        {/* 表达式/配置：｛data.edited && <span className="badge badge-warn">已人工修订</sp，绑定数据与事件 */}
        {data.edited && <span className="badge badge-warn">已人工修订</span>}
        {/* 界面元素 span：标题 */}
        <span className="row" style={{ gap: 4, marginLeft: 'auto' }} title="滚轮缩放 / 拖动空白处平移">
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" onClick={() => zoom(0.8)} title="放大">＋</button>
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" onClick={() => zoom(1.25)} title="缩小">－</button>
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" onClick={fitView} title="适应画布">适应画布</button>
          {/* 界面元素 span：标题、视图、数学计算 */}
          <span className="badge" title="当前画布缩放比例（适应画布=100%）">{Math.round(contentW / view.w * 100)}%</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        </span>
        {/* 表达式/配置：｛isFlow && (，绑定数据与事件 */}
        {isFlow && (
          // 处理<>
          <>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
              {/* 表达式/配置：｛playing ? <Pause size=｛13｝ /> : <Play size=｛13｝ />｝｛playing，绑定数据与事件 */}
              {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停' : '播放流转'}
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            <select className="select" style={{ width: 92 }} value={speed}
              onChange={e => setSpeed(Number(e.target.value))} aria-label="流转速度">
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value={2000}>慢速</option><option value={1200}>中速</option><option value={600}>快速</option>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="badge badge-ok">
              {/* 处理数学计算 */}
              步骤 {(step % Math.max(1, flowOrder.length)) + 1}/{flowOrder.length}
              {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
              {current && ` · ${g.labels[current] || g.nodeMap[current]?.label || current}`}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            </span>
          {/* 处理</> */}
          </>
        )}
        {/* 表达式/配置：｛editable && (，绑定数据与事件 */}
        {editable && (
          // 处理<>
          <>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className={`btn btn-sm ${editMode ? 'btn-primary' : ''}`}
              onClick={() => setEditMode(v => !v)}>
              {/* 表达式/配置：｛editMode ? '退出编辑' : '编辑节点关系'｝，绑定数据与事件 */}
              {editMode ? '退出编辑' : '编辑节点关系'}
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className="btn btn-sm" onClick={reset}><RotateCcw size={13} /> 恢复原始投影</button>
          {/* 处理</> */}
          </>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 svg：视图 */}
      <svg ref={svgRef} className="kg-canvas" viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp}
        style={{ width: '100%', height: VIEW_H,
          borderRadius: 'var(--radius-md)', touchAction: 'none',
          cursor: panning ? 'grabbing' : editMode ? 'grab' : 'default' }}>
        {/* 界面元素 GraphFx：承载页面结构与交互控件 */}
        <GraphFx />
        {/* 界面元素 defs：承载页面结构与交互控件 */}
        <defs>
          {/* 界面元素 pattern：承载页面结构与交互控件 */}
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
          {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
          <radialGradient id="kg-halo" cx="50%" cy="48%" r="62%">
            {/* 界面元素 stop：偏移量 */}
            <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.12" />
            {/* 界面元素 stop：偏移量 */}
            <stop offset="55%" stopColor="var(--color-accent)" stopOpacity="0.035" />
            {/* 界面元素 stop：偏移量 */}
            <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
          {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
          </radialGradient>
          {/* 界面元素 linearGradient：承载页面结构与交互控件 */}
          <linearGradient id="kg-scan" x1="0" y1="0" x2="0" y2="1">
            {/* 界面元素 stop：偏移量 */}
            <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0" />
            {/* 界面元素 stop：偏移量 */}
            <stop offset="70%" stopColor="var(--color-accent)" stopOpacity="0.05" />
            {/* 界面元素 stop：偏移量 */}
            <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0.22" />
          {/* 界面元素 linearGradient：承载页面结构与交互控件 */}
          </linearGradient>
        {/* 界面元素 defs：承载页面结构与交互控件 */}
        </defs>
        {/* 界面元素 rect：承载页面结构与交互控件 */}
        <rect x={0} y={0} width={contentW} height={contentH} fill="url(#kg-grid-major)" pointerEvents="none" />
        {/* 界面元素 rect：承载页面结构与交互控件 */}
        <rect x={0} y={0} width={contentW} height={contentH} fill="url(#kg-halo)" pointerEvents="none" />
        {/* 界面元素 rect：承载页面结构与交互控件 */}
        <rect className="kg-scanline" x={0} y={0} width={contentW} height={contentH * 0.16}
          fill="url(#kg-scan)" pointerEvents="none" style={{ ['--scan-dist' as string]: `${contentH}px` }} />
        {/* 定义处理逻辑：｛g.edges.map((l, i) => ｛，封装可复用行为 */}
        {g.edges.map((l, i) => {
          // 声明 s：保存当前计算或界面状态
          const s = g.positions[l.source], t = g.positions[l.target]
          // 条件分支：if (!s || !t || !g.nodeMap[l.source] || !g.nodeMap[l.target]，按判定结果选择执行路径
          if (!s || !t || !g.nodeMap[l.source] || !g.nodeMap[l.target]) return null
          // 声明 active：保存当前计算或界面状态
          const active = current && (l.target === current || l.source === current)
          // 声明 taskLink：关系
          const taskLink = l.relation === 'subtask_of' || l.relation === 'instance_of_task' || !!l.manual
          // 返回边，交付给调用方或渲染层
          return <line key={i} className={`${taskLink ? 'kg-edge-flow' : ''}${active ? ' kg-edge-glow' : ''}`}
            x1={s.x} y1={s.y} x2={t.x} y2={t.y}
            stroke={active || l.manual ? 'var(--color-signal)' : taskLink ? 'var(--color-signal)' : 'var(--color-border-strong)'}
            strokeWidth={active ? 3 : taskLink ? 1.8 : 1.2}
            opacity={active ? 1 : taskLink ? 0.75 : 0.5}
            strokeDasharray={l.manual ? '4 3' : undefined} />
        })}
        {/* 定义处理逻辑：｛g.nodes.map(n => ｛，封装可复用行为 */}
        {g.nodes.map(n => {
          // 声明 p：保存当前计算或界面状态
          const p = g.positions[n.id] || { x: contentW / 2, y: contentH / 2 }
          // 声明 isCurrent：保存当前计算或界面状态
          const isCurrent = current === n.id
          // 声明 c：任务要素
          const c = g.colors[n.id] || (n.kind === 'task' ? 'var(--color-signal)'
            // 处理: n.manual ? 'var(--color-accent)' : 'var(--color-data-primary)'
            : n.manual ? 'var(--color-accent)' : 'var(--color-data-primary)')
          // 返回return (，交付给调用方或渲染层
          return (
            // 界面元素 GraphNode：承载页面结构与交互控件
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
      {/* 界面元素 svg：承载页面结构与交互控件 */}
      </svg>

      {/* 表达式/配置：｛data.groups && (，绑定数据与事件 */}
      {data.groups && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          {/* 遍历处理：名称，逐项生成或校验结果 */}
          {data.groups.map(gp => <span key={gp.name} className="badge">{gp.name} · {gp.count}</span>)}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 表达式/配置：｛editMode && editable && (，绑定数据与事件 */}
      {editMode && editable && (
        // 界面元素 NodeEditPanel：承载页面结构与交互控件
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
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
