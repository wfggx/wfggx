// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Database, FileText, Layers, Tag, GitBranch, Sparkle，供本文件使用
import { Database, FileText, Layers, Tag, GitBranch, Sparkles, UserRound, BookOpen, ChevronDown } from 'lucide-react'
// 模块依赖：后端接口客户端，供本文件使用
import { provenanceApi, type ProvenanceData, type ProvenanceSource } from '@/lib/api'
// 模块依赖：异步数据加载，供本文件使用
import { useAsync } from '@/components/ui'

// 定义数据结构 Kind：知识实例、运行术语库
type Kind = 'instance' | 'ontology' | 'term'

// 处理const KIND_ICON: Record<string, typeof Database> = {
const KIND_ICON: Record<string, typeof Database> = {
  // 处理浏览器文档对象、版本
  document: FileText, version: FileText, channel: Sparkles, provider: Sparkles,
  // 处理证据锚点、审计、运行术语库
  evidence: BookOpen, ontology: Layers, audit: UserRound, term: Tag,
  // 处理术语对齐
  alignment: GitBranch, source_ref: Database,
}
// 处理const KIND_COLOR: Record<string, string> = {
const KIND_COLOR: Record<string, string> = {
  // 处理浏览器文档对象、版本
  document: 'var(--color-accent)', version: 'var(--color-accent)',
  // 处理channel: 'var(--color-signal)', provider: 'var(--color-signal)',
  channel: 'var(--color-signal)', provider: 'var(--color-signal)',
  // 处理证据锚点
  evidence: 'var(--color-success)', ontology: 'var(--color-info)',
  // 处理审计、运行术语库
  audit: 'var(--color-warn)', term: 'var(--color-info)',
  // 处理术语对齐
  alignment: 'var(--color-accent)', source_ref: 'var(--color-muted)',
}

// 定义处理逻辑：函数要素，封装可复用行为
function SourceRow({ s }: { s: ProvenanceSource }) {
  // 组件状态：状态变化触发界面重绘
  const [open, setOpen] = useState(false)
  // 声明 Icon：保存当前计算或界面状态
  const Icon = KIND_ICON[s.kind] || Database
  // 声明 color：保存当前计算或界面状态
  const color = KIND_COLOR[s.kind] || 'var(--color-muted)'
  // 声明 hasExtra：对象工具
  const hasExtra = Object.keys(s.extra || {}).length > 0
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="src-row">
      {/* 界面元素 button：承载页面结构与交互控件 */}
      <button className="src-row-head" onClick={() => hasExtra && setOpen(o => !o)} disabled={!hasExtra}>
        {/* 界面元素 Icon：承载页面结构与交互控件 */}
        <Icon size={13} style={{ color, flexShrink: 0 }} />
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="src-dim" style={{ color }}>{s.dim}</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="src-ref mono">{s.ref}</span>
        {/* 表达式/配置：｛hasExtra && <ChevronDown size=｛12｝ className=｛open ? 'src-c，绑定数据与事件 */}
        {hasExtra && <ChevronDown size={12} className={open ? 'src-chev open' : 'src-chev'} />}
      {/* 界面元素 button：承载页面结构与交互控件 */}
      </button>
      {/* 界面元素 div：请求体 */}
      <div className="src-body">
        {/* 界面元素 div：中文字段标签映射 */}
        <div className="src-label">{s.label}</div>
        {/* 表达式/配置：｛s.detail && <div className="src-detail">｛s.detail｝</div>｝，绑定数据与事件 */}
        {s.detail && <div className="src-detail">{s.detail}</div>}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛open && hasExtra && (，绑定数据与事件 */}
      {open && hasExtra && (
        // 界面元素 pre：JSON 编解码
        <pre className="src-extra">{JSON.stringify(s.extra, null, 2)}</pre>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 一件知识对象的多维来源。kind + id 即可复用。 */
export default function SourcePanel({ kind, id, compact = false }: {
  // 处理kind: Kind; id: number | null; compact?: boolean
  kind: Kind; id: number | null; compact?: boolean
}) {
  // 声明 data：异步数据加载
  const data = useAsync<ProvenanceData | null>(
    // 处理() => id != null
    () => id != null
      // 处理知识实例
      ? (kind === 'instance' ? provenanceApi.instance(id)
        // 处理运行术语库
        : kind === 'ontology' ? provenanceApi.ontology(id) : provenanceApi.term(id))
      // 处理异步承诺
      : Promise.resolve(null),
    // 处理[kind, id]
    [kind, id]
  )

  // 条件分支：if (id == null) return <div className="src-empty">选择一条记录查看来源，按判定结果选择执行路径
  if (id == null) return <div className="src-empty">选择一条记录查看来源</div>
  // 条件分支：if (data.loading) return <div className="src-empty">加载来源…</d，按判定结果选择执行路径
  if (data.loading) return <div className="src-empty">加载来源…</div>
  // 条件分支：if (data.error) return <div className="src-empty" style={{ c，按判定结果选择执行路径
  if (data.error) return <div className="src-empty" style={{ color: 'var(--color-danger)' }}>
    {/* 表达式/配置：｛data.error｝ <button className="btn btn-sm" onClick=｛() => d，绑定数据与事件 */}
    {data.error} <button className="btn btn-sm" onClick={() => data.reload()}>重试</button>
  {/* 界面元素 div：承载页面结构与交互控件 */}
  </div>
  // 声明 sources：保存当前计算或界面状态
  const sources = data.data?.sources || []
  // 声明 dimensions：保存当前计算或界面状态
  const dimensions = data.data?.dimensions || []
  // 条件分支：if (sources.length === 0) return <div className="src-empty">，按判定结果选择执行路径
  if (sources.length === 0) return <div className="src-empty">暂无来源信息</div>

  // 按维度分组，保留首次出现顺序
  const groups: { dim: string; items: ProvenanceSource[] }[] = []
  // 遍历处理：for (const s of sources) {，逐项生成或校验结果
  for (const s of sources) {
    // 声明 g：保存当前计算或界面状态
    let g = groups.find(x => x.dim === s.dim)
    // 条件分支：数据条目，按判定结果选择执行路径
    if (!g) { g = { dim: s.dim, items: [] }; groups.push(g) }
    // 处理数据条目
    g.items.push(s)
  }
  // 声明 covered：保存当前计算或界面状态
  const covered = dimensions.filter(d => d.present).length

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className={compact ? 'src-panel src-compact' : 'src-panel'}>
      {/* 表达式/配置：｛dimensions.length > 0 && (，绑定数据与事件 */}
      {dimensions.length > 0 && (
        // 界面元素 div：标题
        <div className="src-dim-map" title="统一九维来源契约：有值高亮，无值显式标注">
          {/* 界面元素 span：标题 */}
          <span className="src-dim-map-title">来源维度 {covered}/{dimensions.length}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="src-dim-chips">
            {/* 遍历处理：｛dimensions.map(d => (，逐项生成或校验结果 */}
            {dimensions.map(d => (
              // 界面元素 span：承载页面结构与交互控件
              <span key={d.dim} className={`src-dim-chip ${d.present ? 'on' : 'off'}`}>
                {/* 表达式/配置：｛d.present ? '✓' : '—'｝ ｛d.dim｝，绑定数据与事件 */}
                {d.present ? '✓' : '—'} {d.dim}
              {/* 界面元素 span：承载页面结构与交互控件 */}
              </span>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
      {/* 遍历处理：｛groups.map(g => (，逐项生成或校验结果 */}
      {groups.map(g => (
        // 界面元素 div：承载页面结构与交互控件
        <div className="src-group" key={g.dim}>
          {/* 界面元素 div：标题 */}
          <div className="src-group-title">
            {/* 表达式/配置：数据条目，绑定数据与事件 */}
            {g.dim} <span className="src-count">{g.items.length}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：数据条目 */}
          <div className="src-items">
            {/* 遍历处理：数据条目，逐项生成或校验结果 */}
            {g.items.map((s, i) => <SourceRow key={`${s.kind}-${s.ref}-${i}`} s={s} />)}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      ))}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
