/** 可编辑图视图：拖动节点、编辑标签、增删关系、调整大小/颜色、流程动态流转。
 *  节点交互复用 graphNode 共享组件，与全要素语义网一致。 */
// 模块依赖：副作用钩子、组件状态、记忆化计算、可变引用，供本文件使用
import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
// 模块依赖：import { Play, Pause, RotateCcw } from 'lucide-react'，供本文件使用
import { Play, Pause, RotateCcw } from 'lucide-react'
// 模块依赖：消息提示、空态占位，供本文件使用
import { Empty, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { graphApi, viewsApi, type ViewEdits } from '@/lib/api'
// M43：关系码与数据组统一中英并列
import { relationDisplay, dataGroupDisplay, enumDisplay } from '@/lib/labels'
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
  // 组件状态：点击节点后展示真实实体详情与直接链路
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  // 组件状态：实体详情加载中
  const [detailLoading, setDetailLoading] = useState(false)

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
    // M40：大规模节点按分组网格铺开，避免树/环布局把上千节点压成一条线
    // 分组标题集合：供大图渲染分区名称与真实节点数
    const headers: { name: string; x: number; y: number; count: number }[] = []
    // 按分组网格铺开节点，保证上千实例可读可点选
    const gridLayout = (arr: typeof rest) => {
      // 按真实分组（七要素类型）聚合节点
      const byGroup: Record<string, typeof rest> = {}
      // 逐节点归入所属分组
      arr.forEach(n => { (byGroup[n.group || '未分类'] || (byGroup[n.group || '未分类'] = [])).push(n) })
      // 分组名称稳定排序，保证布局可复现
      const groups = Object.keys(byGroup).sort()
      // 节点间距、区块间隔与标题行高度
      const cell = 68, blockPad = 48, headerH = 34
      // 当前区块起始横坐标
      let gx = 40
      // 记录最高区块行数以扩展画布
      let maxRows = 1
      // 逐分区排布节点
      groups.forEach(g => {
        // 当前分组节点列表
        const list = byGroup[g]
        // 列数按画布宽高比自适应，避免单组节点排成细长竖线
        const cols = Math.max(1, Math.ceil(Math.sqrt(list.length * (BASE_W / BASE_H))))
        // 当前分组占用行数
        const rows = Math.ceil(list.length / cols)
        // 更新全局最大行数
        maxRows = Math.max(maxRows, rows)
        // 记录分区标题与真实节点数
        headers.push({ name: dataGroupDisplay(g), x: gx, y: 24, count: list.length })
        // 网格坐标写入布局表
        list.forEach((n, i) => { pos[n.id] = { x: gx + (i % cols) * cell, y: headerH + 40 + Math.floor(i / cols) * cell } })
        // 推进到下一个分区起点
        gx += cols * cell + blockPad
      })
      // 高度占位节点：供后续 contentH 自动扩展，不参与真实节点渲染
      pos['__layout_h__'] = { x: 0, y: maxRows * cell + headerH + 90 }
      // 宽度占位节点：供后续 contentW 自动扩展
      pos['__layout_w__'] = { x: gx, y: 0 }
    }
    // 超过 60 个节点即启用分组网格布局
    const large = rest.length > 60
    // 条件分支：if (mode === 'org' || mode === 'tree') {，按判定结果选择执行路径
    if (mode === 'org' || mode === 'tree') {
      if (large) { gridLayout(rest) } else {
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
      }
    // 处理} else if (mode === 'flow') {
    } else if (mode === 'flow') {
      if (large) {
        gridLayout(rest) // 大规模流程节点同样按网格铺开
      } else {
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
      }
    // 处理} else {
    } else {
      // 声明 总条数：总条数
      const total = rest.length || 1
      // M40：大规模节点按分组网格铺开，避免圆环挤成不可读的竖线/实心团
      if (large) {
        gridLayout(rest)
      } else {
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
    // 返回return { pos, contentW, contentH, headers }，交付给调用方或渲染层
    return { pos, contentW, contentH, headers }
  // 处理}, [data.nodes, mode])
  }, [data.nodes, mode])
  // 声明 layoutPos：保存当前计算或界面状态
  const layoutPos = layout.pos
  // 声明 contentW：保存当前计算或界面状态
  const contentW = layout.contentW, contentH = layout.contentH
  // 声明 largeGraph：大规模图隐藏常驻标签并缩小节点，保证点选与链路可读
  const largeGraph = data.nodes.length > 120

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
    // M40：默认可拖动节点调布局查看链路；写库仍由编辑模式控制
    setPositions: g.setPositions, enabled: true,
    // 处理bounds: { w: contentW, h: contentH, pad: 10 },
    bounds: { w: contentW, h: contentH, pad: 10 },
    // 处理onNodePointerDown: id => setSelected(id),
    onNodePointerDown: id => setSelected(id),
  })

  // 实体详情：点击实例节点后加载真实定义、来源与证据锚点
  useEffect(() => {
    setDetail(null)
    const node = (data.nodes || []).find(n => n.id === selected)
    const m = node ? /^i(\d+)$/.exec(node.id) : null
    if (!m) return
    let alive = true
    setDetailLoading(true)
    void (graphApi.node('instance', Number(m[1])) as Promise<Record<string, unknown>>)
      .then(d => { if (alive) setDetail(d) })
      .catch(() => { if (alive) setDetail(null) })
      .finally(() => { if (alive) setDetailLoading(false) })
    return () => { alive = false }
  }, [selected, data.nodes])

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
      return // 节点交互优先于画布平移，默认即可拖节点看链路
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
        {/* 大规模分组标题：清晰标出七要素类型与真实节点数 */}
        {largeGraph && layout.headers.length > 0 && layout.headers.map((h, i) => ( // 逐分区渲染标题
          <g key={`${h.name}-${i}`} pointerEvents="none"> {/* 标题不拦截节点拖拽 */}
            {/* 标题底板与边框 */}
            <rect x={h.x - 8} y={h.y - 16} width={Math.max(120, h.name.length * 12 + 76)} height={26} rx={6}
              fill="var(--color-surface-raised)" stroke="var(--color-border-strong)" strokeWidth={0.8} />
            {/* 分区名称与真实节点数 */}
            <text x={h.x} y={h.y + 2} fill="var(--color-fg-2)" fontSize={12} fontWeight={600}>
              {h.name} · {h.count}
            </text>
          </g>
        ))}
        {/* 定义处理逻辑：｛g.edges.map((l, i) => ｛，封装可复用行为 */}
        {g.edges.map((l, i) => {
          // 声明 s：保存当前计算或界面状态
          const s = g.positions[l.source], t = g.positions[l.target]
          // 条件分支：if (!s || !t || !g.nodeMap[l.source] || !g.nodeMap[l.target]，按判定结果选择执行路径
          if (!s || !t || !g.nodeMap[l.source] || !g.nodeMap[l.target]) return null
          // 声明 active：保存当前计算或界面状态
          const active = current && (l.target === current || l.source === current)
          // 声明 touching：选中节点的直接链路高亮，其余退为底图
          const touching = !!selected && (l.target === selected || l.source === selected)
          // 声明 taskLink：关系
          const taskLink = l.relation === 'subtask_of' || l.relation === 'instance_of_task' || !!l.manual
          // 返回边，交付给调用方或渲染层
          return <line key={i} className={`${taskLink || touching ? 'kg-edge-flow' : ''}${active || touching ? ' kg-edge-glow' : ''}`}
            x1={s.x} y1={s.y} x2={t.x} y2={t.y}
            stroke={active || touching || l.manual ? 'var(--color-signal)' : taskLink ? 'var(--color-signal)' : 'var(--color-border-strong)'}
            strokeWidth={active || touching ? 2.4 : taskLink ? 1.8 : 1}
            opacity={selected && !touching ? 0.08 : active || touching ? 1 : taskLink ? 0.75 : largeGraph ? 0.28 : 0.5}
            strokeDasharray={l.manual ? '4 3' : undefined}
            pointerEvents={touching ? 'stroke' : 'none'} />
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
          // 声明 showLabel：大图只在选中或放大到细节时显示标签，避免千余标签糊成一片
          const showLabel = !largeGraph || selected === n.id || view.w < contentW * 0.35
          // 返回return (，交付给调用方或渲染层
          return (
            // 界面元素 GraphNode：承载页面结构与交互控件
            <GraphNode key={n.id}
              node={{
                id: n.id, label: g.labels[n.id] ?? n.label, x: p.x, y: p.y,
                r: g.sizes[n.id] ?? (largeGraph && selected !== n.id ? 6 : n.manual ? 11 : 12), color: c,
                kind: n.kind, selected: selected === n.id, active: isCurrent,
                dimmed: (!!isFlow && done.has(n.id) && !isCurrent) || (!!selected && selected !== n.id),
                manual: !!n.manual, labelPos: 'center',
                showLabel, labelColor: 'var(--color-accent-on)',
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

      {/* M40 实体信息卡：点击节点即可查看真实属性、来源与直接链路 */}
      {selected && !editMode && (() => { // 非编辑态点击节点展示实体卡
        // 查找选中节点与直接相连的真实链路
        const node = (data.nodes || []).find(n => n.id === selected)
        if (!node) return null // 节点不存在则不渲染
        // 节点编号 → 中文标签索引
        const byId = Object.fromEntries((data.nodes || []).map(n => [n.id, n.label]))
        // 过滤出以当前节点为一端的真实关系
        const links = (data.links || []).filter(l => l.source === selected || l.target === selected)
        // 异步加载的定义与证据详情
        const d = detail || {}
        return ( // 返回实体信息卡
          <div className="card mt-4"> {/* 卡片容器 */}
            {/* 实体标题 */}
            <div className="card-title">实体信息 · {node.label}</div>
            <div className="stack text-sm"> {/* 属性与链路列表 */}
              {/* 七要素分组 */}
              <div className="spread"><span className="text-muted">分组</span><span>{dataGroupDisplay(node.group)}</span></div>
              {/* 本体层级（存在时显示，M43 中英并列） */}
              {node.layer && <div className="spread"><span className="text-muted">本体层级</span><span>{enumDisplay('layer', node.layer)}</span></div>}
              {/* 详情加载提示 */}
              {detailLoading && <span className="text-xs text-muted">正在加载实体详情…</span>}
              {/* 权威定义（字符串时显示） */}
              {typeof d.definition === 'string' && d.definition && <div className="spread" style={{ display: 'block' }}>
                {/* 定义标签与正文 */}
                <div className="text-muted">定义</div><div style={{ marginTop: 4 }}>{d.definition}</div>
              </div>}
              {/* 证据锚点列表 */}
              {Array.isArray(d.evidence) && d.evidence.length > 0 && (
                <div className="spread" style={{ display: 'block' }}> {/* 证据容器 */}
                  {/* 证据条数 */}
                  <div className="text-muted">证据锚点（{d.evidence.length}）</div>
                  {/* 最多展示 5 条真实原文引用 */}
                  {(d.evidence as { quote?: string; page_no?: number }[]).slice(0, 5).map((e, i) => (
                    <div key={i} className="text-xs" style={{ marginTop: 4 }}> {/* 单条证据 */}
                      {/* 页码与原文摘录 */}
                      <span className="code">P{e.page_no ?? '—'}</span> {e.quote?.slice(0, 100)}
                    </div>
                  ))}
                </div>
              )}
              {/* 直接链路标题与真实条数 */}
              <div className="card-title mt-4">直接链路（{links.length}）</div>
              {/* 空态或链路明细 */}
              {links.length === 0 ? <span className="text-xs text-muted">该节点在当前视图无直接关系</span> :
                links.slice(0, 40).map((l, i) => ( // 最多展示 40 条直接关系
                  <div key={i} className="spread text-xs"> {/* 单条关系 */}
                    {/* 方向、对端标签与关系码 */}
                    <span>{l.source === selected ? '→' : '←'} {byId[l.source === selected ? l.target : l.source] || (l.source === selected ? l.target : l.source)}</span>
                    {/* M43：真实关系码中英并列 */}
                    <span className="code">{relationDisplay(l.relation)}</span>
                  </div>
                ))}
            </div>
          </div>
        )
      })()}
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
