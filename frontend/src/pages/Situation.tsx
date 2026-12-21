import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Radar, Activity, Layers3, Target, Search, Maximize2, Pause, Play, ChevronRight,
  CheckCircle2, XCircle, ArrowRight, Pencil, Save, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHead, Loading, ErrorBox, useAsync, useToast } from '@/components/ui'
import { graphApi, opsApi, domainOntologyApi, acceptanceApi, reviewApi } from '@/lib/api'
import { KIND_LABEL, type GNode, type GEdge, type GraphData } from './graph/graphLayout'
import { layoutMode, MODE_OPTIONS, type ModeKey, type ModePos } from './graph/graphModes'
import { useGraphEdits, type BaseNode } from '@/components/graphNode/useGraphEdits'
import NodeEditPanel from '@/components/graphNode/NodeEditPanel'
import SourcePanel from '@/components/SourcePanel'

/** 大屏固定配色（青蓝 HUD，不随明暗主题切换） */
const HUD: Record<string, string> = {
  ontology: '#38BDF8', task: '#F5B642', instance: '#22D3EE', term: '#A78BFA',
  manual: '#F472B6',
}
const KINDS = ['ontology', 'task', 'instance', 'term']
const W = 1000, H = 660

/** 环形仪表：显示比例 */
function Gauge({ value, label, color = '#38BDF8' }: { value: number; label: string; color?: string }) {
  const r = 30, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(1, value))
  return (
    <div className="sit-gauge">
      <svg viewBox="0 0 80 80" width="80" height="80">
        <circle cx="40" cy="40" r={r} fill="none" stroke="#123246" strokeWidth="6" />
        <circle cx="40" cy="40" r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={`${c * pct} ${c}`} transform="rotate(-90 40 40)" className="sit-gauge-arc" />
        <text x="40" y="44" textAnchor="middle" fill="#E6F4FF" fontSize="16" fontFamily="var(--font-mono)">{Math.round(pct * 100)}%</text>
      </svg>
      <span className="sit-gauge-label">{label}</span>
    </div>
  )
}

/** 数字跳动显示（真实统计值，用等宽字体模拟计数器） */
function Counter({ value, pad = 0 }: { value: number; pad?: number }) {
  const s = String(value).padStart(pad, '0')
  return <span className="sit-counter">{s.split('').map((ch, i) => <b key={i}>{ch}</b>)}</span>
}

export default function Situation() {
  const toast = useToast()
  const [kinds, setKinds] = useState<Record<string, boolean>>({ ontology: true, task: true, instance: true, term: true })
  const [domain, setDomain] = useState('')
  const [docId, setDocId] = useState<number | ''>('')
  const [keyword, setKeyword] = useState('')
  const [appliedKeyword, setAppliedKeyword] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  const [cruise, setCruise] = useState(false)
  const [fullscreen, setFullscreen] = useState(false)
  const [mode, setMode] = useState<ModeKey>('terrain')
  const [editMode, setEditMode] = useState(false)
  const svgRef = useRef<SVGSVGElement | null>(null)
  const [svgEl, setSvgEl] = useState<SVGSVGElement | null>(null)
  const setSvgRef = useCallback((el: SVGSVGElement | null) => { svgRef.current = el; setSvgEl(el) }, [])
  const dragRef = useRef<{ id: string; sx: number; sy: number; ox: number; oy: number } | null>(null)
  const panRef = useRef<{ sx: number; sy: number; ox: number; oy: number } | null>(null)
  const [view, setView] = useState({ k: 1, x: 0, y: 0 })
  const [focusHops, setFocusHops] = useState<0 | 1 | 2>(0)
  const [labelDensity, setLabelDensity] = useState<'key' | 'more' | 'all'>('key')

  const graph = useAsync(
    // maxNodes 覆盖全量实例（约 530），确保按条令筛选后数量完整；画布仍只渲染 top 150 降噪
    () => graphApi.data({ maxNodes: 800, showWeak: false, ...(docId ? { documentId: docId } : {}) }) as Promise<GraphData>,
    [docId]
  )
  const graphDocs = useAsync(() => graphApi.documents(), [])
  const metrics = useAsync(() => opsApi.metrics(), [])
  const dstats = useAsync(() => domainOntologyApi.stats(), [])
  const report = useAsync(() => acceptanceApi.report(), [])
  const review = useAsync(() => reviewApi.queue('pending', 1, 1), [])

  const g = graph.data
  const scale = metrics.data?.scale || {}
  const quality = metrics.data?.quality || {}
  const dstat = dstats.data || {}

  // 筛选 + 取高连接度节点，避免视觉过载
  const filtered = useMemo(() => {
    if (!g) return null
    let nodes = g.nodes.filter(n => kinds[n.kind])
    if (domain) nodes = nodes.filter(n => n.domain === domain || n.kind === 'instance')
    if (appliedKeyword) {
      const q = appliedKeyword.toLowerCase()
      nodes = nodes.filter(n => n.label.toLowerCase().includes(q) || (n.labelEn || '').toLowerCase().includes(q))
    }
    const deg: Record<string, number> = {}
    nodes.forEach(n => { deg[n.id] = 0 })
    g.edges.forEach(e => { if (deg[e.source] != null) deg[e.source]++; if (deg[e.target] != null) deg[e.target]++ })
    const top = [...nodes].sort((a, b) => (deg[b.id] ?? 0) - (deg[a.id] ?? 0)).slice(0, 150)
    const ids = new Set(top.map(n => n.id))
    const edges = g.edges.filter(e => ids.has(e.source) && ids.has(e.target))
    return { nodes: top, edges, deg }
  }, [g, kinds, domain, appliedKeyword])

  const baseNodes = useMemo<BaseNode[]>(() => (filtered?.nodes || []).map(n => ({
    id: n.id, label: n.label, kind: n.kind, group: n.domain,
    refId: n.refId, documentId: n.documentId, documentTitle: n.documentTitle, versionNo: n.versionNo,
  })), [filtered])
  const baseEdges = useMemo<GEdge[]>(() => filtered?.edges || [], [filtered])

  // 布局只依赖数据 + 模式，不依赖 selected——避免点选节点时重置人工编辑
  const layoutPositions = useMemo<Record<string, ModePos>>(
    () => layoutMode(mode, baseNodes, baseEdges, W, H), [mode, baseNodes, baseEdges])

  const edits = useGraphEdits(baseNodes, baseEdges, {
    load: () => graphApi.edits(),
    save: body => graphApi.saveEdits(body),
    reset: () => graphApi.resetEdits(),
  }, layoutPositions)

  const nodes = edits.nodes as (BaseNode & { kind?: string })[]
  const edges = edits.edges
  const positions = edits.positions
  const nodeById = useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes])

  // 供右侧/词云使用的度数表（合并人工节点）
  const degMap = useMemo(() => {
    const d: Record<string, number> = {}
    nodes.forEach(n => { d[n.id] = 0 })
    edges.forEach(e => { if (d[e.source] != null) d[e.source]++; if (d[e.target] != null) d[e.target]++ })
    return d
  }, [nodes, edges])

  // 自动巡航：轮播高连接度节点（编辑模式关闭，避免干扰拖动）
  useEffect(() => {
    if (!cruise || editMode || nodes.length < 3) return
    const timer = setInterval(() => {
      const pool = [...nodes].sort((a, b) => (degMap[b.id] ?? 0) - (degMap[a.id] ?? 0)).slice(0, 12)
      setSelected(prev => {
        const i = pool.findIndex(n => n.id === prev)
        return pool[(i + 1) % pool.length]?.id || prev
      })
    }, 2600)
    return () => clearInterval(timer)
  }, [cruise, editMode, nodes, degMap])

  // 选中节点详情（读取人工修订后的名称）
  useEffect(() => {
    if (!selected) { setDetail(null); return }
    const n = nodeById[selected]
    if (!n) return
    let alive = true
    const kind = n.kind || 'instance'
    const refId = Number((filtered?.nodes.find(x => x.id === selected) as GNode | undefined)?.refId || 0)
    if (!refId) { setDetail({ label: n.label, kind, manual: true }); return }
    graphApi.node(kind, refId).then(d => { if (alive) setDetail(d as Record<string, unknown>) })
      .catch(() => { if (alive) setDetail({ label: n.label, kind }) })
    return () => { alive = false }
  }, [selected, nodeById, filtered])

  // 右侧：该节点关系类型分布 + 关联节点（用人工修订后的边）
  const focus = useMemo(() => {
    if (!selected) return null
    const byType: Record<string, number> = {}
    const neighbors: { id: string; label: string; kind: string; rel: string }[] = []
    edges.forEach(e => {
      if (e.source !== selected && e.target !== selected) return
      const t = (e as GEdge).type || e.relation || '关系'
      byType[t] = (byType[t] || 0) + 1
      const otherId = e.source === selected ? e.target : e.source
      const other = nodeById[otherId]
      if (other) neighbors.push({ id: other.id, label: edits.labels[other.id] ?? other.label, kind: other.kind || 'manual', rel: t })
    })
    return { byType, neighbors: neighbors.slice(0, 8), total: neighbors.length }
  }, [selected, edges, nodeById, edits.labels])

  // 聚焦邻域：选中节点后按 hops 计算可见节点集合（0 = 不聚焦，全部可见）
  const focusIds = useMemo(() => {
    if (!selected || focusHops === 0) return null
    const adj: Record<string, Set<string>> = {}
    edges.forEach(e => {
      if (!adj[e.source]) adj[e.source] = new Set()
      if (!adj[e.target]) adj[e.target] = new Set()
      adj[e.source].add(e.target)
      adj[e.target].add(e.source)
    })
    const seen = new Set([selected])
    let frontier = [selected]
    for (let h = 0; h < focusHops; h++) {
      const next: string[] = []
      frontier.forEach(id => (adj[id] || []).forEach(nb => { if (!seen.has(nb)) { seen.add(nb); next.push(nb) } }))
      frontier = next
    }
    return seen
  }, [selected, focusHops, edges])

  const wordCloud = useMemo(() => {
    if (!filtered) return []
    return [...filtered.nodes]
      .filter(n => n.label.length <= 12 && n.kind === 'instance')
      .sort((a, b) => (degMap[b.id] ?? 0) - (degMap[a.id] ?? 0))
      .slice(0, 16)
      .map(n => ({ ...n, label: edits.labels[n.id] ?? n.label }))
  }, [filtered, degMap, edits.labels])

  const selectedNode = nodeById[selected || '']
  const loading = graph.loading || metrics.loading || dstats.loading
  const modeInfo = MODE_OPTIONS.find(([k]) => k === mode) || MODE_OPTIONS[0]
  // 来源面板：任务节点暂无独立来源接口，其余映射为实例/本体/术语
  const srcKind = selectedNode && (selectedNode.kind === 'instance' || selectedNode.kind === 'ontology' || selectedNode.kind === 'term')
    ? selectedNode.kind : null
  const srcId = (selectedNode as GNode | undefined)?.refId || null

  // ---- 节点点选/拖动（编辑模式）+ 画布平移 ----
  function ptrDown(e: PointerEvent<SVGGElement>, id: string) {
    setSelected(id)
    if (!editMode) return
    e.stopPropagation()
    const p = positions[id]
    if (!p) return
    dragRef.current = { id, sx: e.clientX, sy: e.clientY, ox: p.x, oy: p.y }
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }
  function canvasDown(e: PointerEvent<SVGSVGElement>) {
    // 只有点在画布空白处（非节点）才平移；编辑模式不平移以免与节点拖动冲突
    if (editMode) return
    if ((e.target as Element).closest('.sit-node')) return
    panRef.current = { sx: e.clientX, sy: e.clientY, ox: view.x, oy: view.y }
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }
  function ptrMove(e: PointerEvent<SVGSVGElement>) {
    const rect = svgRef.current?.getBoundingClientRect()
    if (!rect) return
    const d = dragRef.current
    if (d) {
      const dx = (e.clientX - d.sx) * (W / rect.width) / view.k
      const dy = (e.clientY - d.sy) * (H / rect.height) / view.k
      edits.setPositions(prev => ({ ...prev, [d.id]: { x: d.ox + dx, y: d.oy + dy } }))
      return
    }
    const pan = panRef.current
    if (pan) {
      const dx = (e.clientX - pan.sx) * (W / rect.width)
      const dy = (e.clientY - pan.sy) * (H / rect.height)
      setView(v => ({ ...v, x: pan.ox + dx, y: pan.oy + dy }))
    }
  }
  function ptrUp() { dragRef.current = null; panRef.current = null }
  // 滚轮缩放用原生非被动监听器，避免 React 被动 onWheel 无法 preventDefault 导致页面同时滚动
  useEffect(() => {
    const el = svgEl
    if (!el) return
    const handler = (e: WheelEvent) => {
      e.preventDefault()
      const rect = el.getBoundingClientRect()
      const mx = (e.clientX - rect.left) * (W / rect.width)
      const my = (e.clientY - rect.top) * (H / rect.height)
      setView(v => {
        const k = Math.max(0.5, Math.min(5, v.k * (e.deltaY < 0 ? 1.12 : 0.89)))
        const x = mx - (mx - v.x) * (k / v.k)
        const y = my - (my - v.y) * (k / v.k)
        return { k, x, y }
      })
    }
    el.addEventListener('wheel', handler, { passive: false })
    return () => el.removeEventListener('wheel', handler)
  }, [svgEl])
  function resetView() { setView({ k: 1, x: 0, y: 0 }) }

  async function doSave() {
    try {
      await edits.save()
      toast('已保存并通过一致性/完整性校核，实例数据已同步', 'success')
    } catch (e) {
      toast((e as Error).message || '保存失败，请查看校核报告', 'error')
    }
  }
  async function doReset() {
    try { await edits.reset(); toast('已恢复为原始数据', 'success') }
    catch (e) { toast((e as Error).message || '重置失败', 'error') }
  }

  function toggleKind(k: string) { setKinds(prev => ({ ...prev, [k]: !prev[k] })); setSelected(null) }
  function applySearch() { setAppliedKeyword(keyword.trim()); setSelected(null) }
  function resetAll() {
    setKinds({ ontology: true, task: true, instance: true, term: true })
    setDomain(''); setDocId(''); setKeyword(''); setAppliedKeyword(''); setSelected(null)
    setFocusHops(0); setLabelDensity('key'); resetView()
    toast('大屏已重置', 'success')
  }

  if (loading) return <div className="card"><Loading text="加载知识大脑数据…" /></div>
  if (graph.error) return <div className="card"><ErrorBox message="知识大脑数据加载失败" onRetry={graph.reload} /></div>

  // HUD 统一用"总量"口径：实例总数取 scale.instances（非四维完整数），
  // 关系取新增的 instanceRelations（非本体边 ontologyEdges），避免对账歧义
  const instanceTotal = Number(scale.instances ?? g?.stats?.instances ?? 0)
  const instanceCovered = Number(dstat.coveredInstances ?? 0)
  const taskTotal = Number(dstat.tasks ?? 0)
  const relationTotal = Number(scale.instanceRelations ?? scale.relations ?? 0)
  const nodeShown = nodes.length
  const maxDeg = Math.max(1, ...Object.values(degMap))
  const isChord = mode === 'chord'
  const isTerrain = mode === 'terrain'

  return (
    <div className={`situation${fullscreen ? ' situation-full' : ''}`}>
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
        <div className="sit-hud-brand">
          <Radar size={26} className="sit-pulse" />
          <div><div className="sit-hud-title">条令知识大脑 <span>DOCTRINE BRAIN</span></div>
            <div className="sit-hud-sub">KNOWLEDGE GRAPH · LIVE SITUATION</div></div>
        </div>
        <div className="sit-hud-stats">
          <div title="有效文档数（未软删且密级可见）"><span>条令文档</span><b>{String(scale.documents ?? 0).padStart(3, '0')}</b></div>
          <div title={`知识实例总数；其中四维归属完整 ${instanceCovered} 条`}><span>知识实例</span><b>{String(instanceTotal).padStart(3, '0')}</b></div>
          <div title="实例关系数（不含本体语义边）"><span>语义关系</span><b>{String(relationTotal).padStart(4, '0')}</b></div>
          <div><span>术语节点</span><b>{String(g?.stats?.terms ?? 0).padStart(3, '0')}</b></div>
        </div>
        <div className="sit-hud-counter">
          <div className="sit-hud-counter-label">领域任务本体节点</div>
          <Counter value={taskTotal} pad={3} />
        </div>
      </div>

      <div className="sit-body">
        {/* 左侧：领域 / 类型 / 词云 */}
        <aside className="sit-panel sit-left">
          <div className="sit-panel-title"><Layers3 size={14} /> 要素筛选 <span>FILTER</span></div>
          <div className="sit-section-label">知识类型</div>
          <div className="sit-tags">
            {KINDS.map(k => (
              <button key={k} className={`sit-tag ${kinds[k] ? 'on' : ''}`} style={{ '--tag': HUD[k] } as React.CSSProperties}
                onClick={() => toggleKind(k)}>
                <i /> {KIND_LABEL[k]} <small>{g?.nodes.filter(n => n.kind === k).length ?? 0}</small>
              </button>
            ))}
          </div>
          <div className="sit-section-label">领域维度</div>
          <div className="sit-domains">
            <button className={`sit-domain ${!domain ? 'on' : ''}`} onClick={() => { setDomain(''); setSelected(null) }}>全部领域</button>
            {(g?.domains || []).map(d => (
              <button key={d} className={`sit-domain ${domain === d ? 'on' : ''}`} onClick={() => { setDomain(d); setSelected(null) }}>{d}</button>
            ))}
          </div>
          <div className="sit-section-label">条令 / 文档</div>
          <div className="sit-domains">
            <button className={`sit-domain ${!docId ? 'on' : ''}`} onClick={() => { setDocId(''); setSelected(null) }}>全部条令</button>
            {(graphDocs.data?.items || []).map(d => (
              <button key={d.documentId} className={`sit-domain ${docId === d.documentId ? 'on' : ''}`}
                title={`${d.documentTitle} · ${d.instanceCount} 个实例`}
                onClick={() => { setDocId(d.documentId); setSelected(null) }}>
                {d.documentTitle} <small style={{ opacity: 0.6 }}>{d.instanceCount}</small>
              </button>
            ))}
          </div>
          <div className="sit-section-label">高频要素</div>
          <div className="sit-cloud">
            {wordCloud.map(n => (
              <button key={n.id} className="sit-cloud-item" style={{ fontSize: `${10 + Math.min(9, (degMap[n.id] || 0) * 0.7)}px`, color: HUD[n.kind] || '#38BDF8' }}
                onClick={() => setSelected(n.id)} title={n.label}>{n.label}</button>
            ))}
          </div>
          <div className="sit-legend">
            {KINDS.map(k => <span key={k}><i style={{ background: HUD[k] }} />{KIND_LABEL[k]}</span>)}
          </div>
        </aside>

        {/* 中间：多形式图谱画布 */}
        <section className="sit-stage">
          <div className="sit-stage-top">
            <div className="sit-stage-title">
              <span className="sit-stage-idx">0{MODE_OPTIONS.findIndex(([k]) => k === mode) + 1} / {mode.toUpperCase()}</span>
              <b>{String(modeInfo[1])}</b>
              <span className="sit-stage-desc">{String(modeInfo[2])}</span>
              {!!docId && <span className="sit-focus-doc">
                条令聚焦：{graphDocs.data?.items.find(d => d.documentId === docId)?.documentTitle || `#${docId}`}
              </span>}
            </div>
            <div className="sit-search">
              <Search size={14} />
              <input value={keyword} onChange={e => setKeyword(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') applySearch() }}
                placeholder="搜索实体 / 任务 / 术语，回车聚焦…" />
              <button onClick={applySearch}>定位</button>
            </div>
          </div>
          <div className="sit-mode-bar">
            {MODE_OPTIONS.map(([k, label]) => (
              <button key={k} className={`sit-mode ${mode === k ? 'on' : ''}`} onClick={() => setMode(k)}>{label}</button>
            ))}
          </div>
          <div className="sit-tools">
            <span className="sit-tools-label">聚焦</span>
            {([0, 1, 2] as const).map(h => (
              <button key={h} className={`sit-tool ${focusHops === h ? 'on' : ''}`} disabled={!selected && h > 0}
                title={h === 0 ? '显示全部节点' : `只看选中节点 ${h} 跳关系链`}
                onClick={() => setFocusHops(h)}>{h === 0 ? '全部' : `${h} 跳`}</button>
            ))}
            <span className="sit-tools-sep" />
            <span className="sit-tools-label">标签</span>
            {([['key', '重点'], ['more', '较多'], ['all', '全部']] as const).map(([v, l]) => (
              <button key={v} className={`sit-tool ${labelDensity === v ? 'on' : ''}`}
                onClick={() => setLabelDensity(v)}>{l}</button>
            ))}
            <span className="sit-tools-sep" />
            <button className="sit-tool" title="缩小" onClick={() => setView(v => ({ ...v, k: Math.max(0.5, v.k * 0.85) }))}>−</button>
            <span className="sit-tool-zoom">{Math.round(view.k * 100)}%</span>
            <button className="sit-tool" title="放大" onClick={() => setView(v => ({ ...v, k: Math.min(5, v.k * 1.18) }))}>＋</button>
            <button className="sit-tool" title="复位视图" onClick={resetView}>复位</button>
            <span className="sit-tools-hint">滚轮缩放 · 空白处拖动平移 · 点节点看详情</span>
          </div>
          <svg ref={setSvgRef} className="sit-svg"
            viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet"
            onPointerDown={canvasDown} onPointerMove={ptrMove} onPointerUp={ptrUp} onPointerLeave={ptrUp}>
            <defs>
              <filter id="sit-glow" x="-100%" y="-100%" width="300%" height="300%">
                <feGaussianBlur stdDeviation="3.2" result="b" />
                <feMerge><feMergeNode in="b" /><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
              <radialGradient id="sit-halo"><stop offset="0%" stopColor="#38BDF8" stopOpacity="0.16" /><stop offset="100%" stopColor="#38BDF8" stopOpacity="0" /></radialGradient>
            </defs>
            <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
            {isTerrain && <>
              <GridFloor />
              <ellipse cx={W / 2} cy={H * 0.70} rx={W * 0.42} ry={H * 0.15} fill="url(#sit-halo)" />
            </>}
            {isChord && <circle cx={W / 2} cy={H / 2} r={Math.min(W, H) * 0.40} fill="none" stroke="#1B4A63" strokeWidth={0.8} opacity={0.6} />}
            {mode === 'radial' && [0.16, 0.28, 0.40].map(f => <circle key={f} cx={W / 2} cy={H / 2} r={Math.min(W, H) * f} fill="none" stroke="#1B4A63" strokeWidth={0.7} opacity={0.45} />)}
            {edges.map((e, i) => {
              if (focusIds && !(focusIds.has(e.source) && focusIds.has(e.target))) return null
              const s = positions[e.source], t = positions[e.target]
              if (!s || !t) return null
              const active = selected && (e.source === selected || e.target === selected)
              const color = active ? '#7DD3FC' : isChord ? (HUD[(nodeById[e.source] as GNode)?.kind] || '#1E5A78') : '#1E5A78'
              const common = { stroke: color, strokeWidth: active ? 1.6 : 0.7,
                opacity: active ? 0.9 : selected ? 0.10 : isChord ? 0.28 : 0.42, className: active ? 'sit-edge-active' : '' }
              if (isChord) {
                const mx = (s.x + t.x) / 2, my = (s.y + t.y) / 2
                const qx = W / 2 + (mx - W / 2) * 0.15, qy = H / 2 + (my - H / 2) * 0.15
                return <path key={i} d={`M ${s.x} ${s.y} Q ${qx} ${qy} ${t.x} ${t.y}`} fill="none" {...common} />
              }
              return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y} {...common} />
            })}
            {nodes.map(n => {
              if (focusIds && !focusIds.has(n.id)) return null
              const p = positions[n.id]
              if (!p) return null
              const label = edits.labels[n.id] ?? n.label
              const isSel = n.id === selected
              const sizeOverride = edits.sizes[n.id]
              const color = edits.colors[n.id] || HUD[n.kind || ''] || '#38BDF8'
              const baseR = layoutPositions[n.id]?.r ?? 5
              const r = sizeOverride ?? baseR
              const deg = degMap[n.id] ?? 0
              const labelMin = labelDensity === 'all' ? 0 : labelDensity === 'more' ? 5 : 12
              const showLabel = isSel || deg >= labelMin
              return (
                <g key={n.id} className={`sit-node ${isSel ? 'is-sel' : ''}`} onPointerDown={e => ptrDown(e, n.id)}>
                  {isTerrain && <line x1={p.x} y1={(layoutPositions[n.id] as ModePos)?.gy ?? p.y} x2={p.x} y2={p.y} stroke={color} strokeWidth={0.7} opacity={0.32} />}
                  {isSel && <circle cx={p.x} cy={p.y} r={r + 9} fill="none" stroke={color} strokeWidth={1} opacity={0.6} className="sit-sel-ring" />}
                  <circle cx={p.x} cy={p.y} r={r} fill={color} opacity={isSel ? 1 : 0.82}
                    filter={isSel || deg >= 10 ? 'url(#sit-glow)' : undefined} />
                  <circle cx={p.x} cy={p.y} r={Math.max(1.2, r * 0.28)} fill="#EAFBFF" opacity={0.9} />
                  {showLabel && <text x={p.x} y={p.y - r - 5} textAnchor="middle" fill={isSel ? '#FFFFFF' : '#9CC5D9'}
                    fontSize={isSel ? 12 : 9.5} className="sit-node-label">{label.length > 16 ? label.slice(0, 15) + '…' : label}</text>}
                  {/* 透明命中热区：节点小时也能点中 */}
                  <circle cx={p.x} cy={p.y} r={Math.max(r + 8, 11)} fill="transparent" className="sit-hit" />
                </g>
              )
            })}
            </g>
          </svg>
          <div className="sit-stage-foot">
            <span><b>{focusIds ? focusIds.size : nodeShown}</b> 节点</span>
            <span><b>{focusIds ? edges.filter(e => focusIds.has(e.source) && focusIds.has(e.target)).length : edges.length}</b> 关系</span>
            {focusHops > 0 && <span className="sit-edit-hint">聚焦 {focusHops} 跳邻域</span>}
            {editMode && <span className="sit-edit-hint">编辑中：拖动节点改位置 · 下方面板改名/增删关系</span>}
            <span className="sit-stage-hint">{editMode ? '保存前自动校核一致性/完整性' : '点击节点查看画像 · 切换上方形式 · 开启自动巡航'}</span>
          </div>
        </section>

        {/* 右侧：实体画像 */}
        <aside className="sit-panel sit-right">
          <div className="sit-panel-title"><Activity size={14} /> 实体画像 <span>PROFILE</span></div>
          {!selectedNode ? (
            <div className="sit-empty"><Target size={30} /><p>点击网络中的节点<br />查看实体多维分析</p></div>
          ) : (
            <div className="sit-profile">
              <div className="sit-profile-head">
                <span className="sit-kind-badge" style={{ background: HUD[selectedNode.kind || ''] || '#38BDF8' }}>{KIND_LABEL[selectedNode.kind || ''] || '人工节点'}</span>
                <h3>{edits.labels[selectedNode.id] ?? selectedNode.label}</h3>
                {detail && <div className="sit-detail-note">实体详情 {Object.keys(detail).length} 字段 · REF #{(selectedNode as GNode).refId}</div>}
              </div>
              <div className="sit-meta">
                <div><span>连接度</span><b>{degMap[selectedNode.id] ?? 0}</b></div>
                <div><span>类型</span><b>{selectedNode.kind || 'manual'}</b></div>
              </div>
              {(selectedNode as GNode).documentTitle && (
                <div className="sit-detail-note">所属条令：{String((selectedNode as GNode).documentTitle)}
                  {(selectedNode as GNode).versionNo ? ` · 版本 ${String((selectedNode as GNode).versionNo)}` : ''}</div>
              )}
              <div className="sit-gauges">
                <Gauge value={(degMap[selectedNode.id] ?? 0) / maxDeg} label="连接度" color={HUD[selectedNode.kind || ''] || '#38BDF8'} />
                <Gauge value={Number(quality.evidenceAnchorRate ?? 0)} label="证据锚定" color="#34D399" />
                <Gauge value={Number(quality.gatePassRate ?? 0)} label="闸门通过" color="#F5B642" />
              </div>
              <div className="sit-section-label">关系构成</div>
              <div className="sit-bars">
                {Object.entries(focus?.byType || {}).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([t, c]) => (
                  <div key={t} className="sit-bar-row"><span>{t}</span>
                    <div className="sit-bar-track"><i style={{ width: `${Math.min(100, c / Math.max(1, focus?.total || 1) * 100)}%` }} /></div>
                    <b>{c}</b></div>
                ))}
                {!focus && <div className="sit-empty-hint">—</div>}
              </div>
              <div className="sit-section-label">关联要素 <small>{focus?.total ?? 0}</small></div>
              <div className="sit-neighbors">
                {(focus?.neighbors || []).map(nb => (
                  <button key={nb.id} className="sit-neighbor" onClick={() => setSelected(nb.id)}>
                    <i style={{ background: HUD[nb.kind] || '#38BDF8' }} />
                    <span>{nb.label}</span><small>{nb.rel}</small><ChevronRight size={12} />
                  </button>
                ))}
                {!focus?.neighbors.length && <div className="sit-empty-hint">无关联要素</div>}
              </div>
              {srcKind && srcId ? (
                <>
                  <div className="sit-section-label">多维数据来源</div>
                  <div className="sit-source-wrap">
                    <SourcePanel kind={srcKind} id={srcId} compact />
                  </div>
                </>
              ) : (
                <div className="sit-detail-note">任务节点来源见「领域本体」页</div>
              )}
            </div>
          )}
        </aside>
      </div>

      {/* 编辑面板：编辑模式可见，走与语义网相同的校核 + 回写链 */}
      {editMode && (
        <div className="sit-edit-wrap">
          <NodeEditPanel
            nodes={nodes.map(n => ({ id: n.id, label: edits.labels[n.id] ?? n.label, kind: n.kind,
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
        </div>
      )}

      {/* 运行态势：合并原概览的数据质量 / 上线门禁 / 复核待办 */}
      <div className="sit-ops">
        <div className="sit-panel-title" style={{ marginTop: 14 }}><Activity size={14} /> 运行态势 <span>OPERATION</span></div>
        <div className="sit-ops-grid">
          <div className="sit-ops-card">
            <div className="sit-ops-card-title">数据质量</div>
            {Object.entries(quality).length === 0 && <div className="sit-empty-hint">暂无指标</div>}
            {Object.entries(quality).map(([k, v]) => {
              const num = typeof v === 'number' ? v : Number(v)
              const pct = num <= 1 ? num * 100 : num
              const QUALITY_LABEL: Record<string, string> = {
                evidenceAnchorRate: '证据锚定率', gatePassRate: '闸门通过率',
                dimensionCompleteness: '四维归属完整率', conformsRate: '抽取合规率',
                reviewRate: '人工复核率', publicationRate: '发布采纳率',
              }
              return <div key={k} className="sit-ops-row"><span>{QUALITY_LABEL[k] || k}</span>
                <div className="sit-bar-track"><i style={{ width: `${Math.min(100, pct)}%` }} /></div>
                <b>{typeof v === 'number' ? (v <= 1 ? `${(v * 100).toFixed(1)}%` : v) : String(v)}</b></div>
            })}
          </div>
          <div className="sit-ops-card">
            <div className="sit-ops-card-title">上线门禁
              {report.data && <span className={`badge ${report.data.goNoGo === 'GO' ? 'badge-ok' : 'badge-warn'}`} style={{ float: 'right' }}>
                {String(report.data.goNoGo)} {report.data.passed}/{report.data.total}</span>}
            </div>
            {(report.data?.checks || []).slice(0, 6).map((c, i) => (
              <div key={i} className="sit-ops-row"><span>{String(c.name || `检查 ${i + 1}`)}</span>
                <b style={{ color: c.passed ? '#34D399' : '#F87171' }}>{c.passed ? <CheckCircle2 size={13} /> : <XCircle size={13} />}</b></div>
            ))}
            {!report.data && <div className="sit-empty-hint">门禁数据加载中…</div>}
          </div>
          <div className="sit-ops-card">
            <div className="sit-ops-card-title">下一步行动</div>
            <Link to="/documents" className="sit-action-link"><span>导入条令文档</span><ArrowRight size={13} /></Link>
            <Link to="/extraction" className="sit-action-link"><span>启动要素抽取</span><ArrowRight size={13} /></Link>
            <Link to="/review" className="sit-action-link">
              <span>复核候选 · 待处理 {review.data?.total ?? 0} 条</span><ArrowRight size={13} /></Link>
            <Link to="/ops" className="sit-action-link"><span>运维中心与审计</span><ArrowRight size={13} /></Link>
          </div>
        </div>
      </div>
    </div>
  )
}

/** 等距菱形网格地面（星图地形模式专用） */
function GridFloor() {
  const lines: React.ReactNode[] = []
  const L = 720, step = 46
  const COS = Math.cos(Math.PI / 6), SIN = Math.sin(Math.PI / 6)
  for (let i = -13; i <= 13; i++) {
    const k = i * step
    lines.push(<line key={`a${i}`} x1={W / 2 + (-L - k) * COS} y1={H * 0.70 + (-L + k) * SIN}
      x2={W / 2 + (L - k) * COS} y2={H * 0.70 + (L + k) * SIN} stroke="#1B4A63" strokeWidth={0.7} opacity={0.5} />)
    lines.push(<line key={`b${i}`} x1={W / 2 + (k + L) * COS} y1={H * 0.70 + (k - L) * SIN}
      x2={W / 2 + (k - L) * COS} y2={H * 0.70 + (k + L) * SIN} stroke="#1B4A63" strokeWidth={0.7} opacity={0.5} />)
  }
  return <g className="sit-grid">{lines}</g>
}
