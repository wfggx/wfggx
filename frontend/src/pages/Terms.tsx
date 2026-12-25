// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { BookMarked, Network, Plus, Layers, Pencil, CheckCir，供本文件使用
import { BookMarked, Network, Plus, Layers, Pencil, CheckCircle2, ShieldCheck, Database, RefreshCw, Orbit } from 'lucide-react'
// 模块依赖：防抖输入、分页控件、异步数据加载、消息提示、页面标题栏，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, Pagination, KpiCard, useAsync, useToast, useDebounced } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { ontologyGraphApi, standardTermApi, termsApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label } from '@/lib/labels'
// 模块依赖：九维来源面板，供本文件使用
import SourcePanel from '@/components/SourcePanel'
// 模块依赖：本体图谱结构画布，供本文件使用
import OntologyGraph from '@/components/OntologyGraph'

// 模块依赖：函数要素、导出，供本文件使用
export default function Terms() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：查询条件，状态变化触发界面重绘
  const [query, setQuery] = useState('')
  // 防抖处理：防抖输入、查询条件，减少高频输入触发的查询
  const search = useDebounced(query)
  // 组件状态：状态变化触发界面重绘
  const [termPage, setTermPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [termLimit, setTermLimit] = useState(20)
  // 组件状态：状态变化触发界面重绘
  const [ontoPage, setOntoPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [ontoLimit, setOntoLimit] = useState(20)
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<Set<number>>(new Set())
  // 组件状态：标准、组件状态，状态变化触发界面重绘
  const [tab, setTab] = useState<'foundation' | 'terms' | 'candidates' | 'ontology' | 'standard' | 'translations'>('foundation')
  // 组件状态：候选译名复核状态与分页
  const [trStatus, setTrStatus] = useState('draft')
  const [trPage, setTrPage] = useState(1)
  const [trBusy, setTrBusy] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [relFilter, setRelFilter] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [tierFilter, setTierFilter] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [stdType, setStdType] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [stdPage, setStdPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [stdLimit, setStdLimit] = useState(20)
  // 组件状态：状态变化触发界面重绘
  const [newTerm, setNewTerm] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null)
  // 组件状态：权威定义、组件状态、英文标签、领域来源，状态变化触发界面重绘
  const [form, setForm] = useState({ canonical: '', labelEn: '', definition: '', domain: '' })
  // 组件状态：状态变化触发界面重绘
  const [selOnto, setSelOnto] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [selTerm, setSelTerm] = useState<number | null>(null)

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const terms = useAsync(
    // 处理() => termsApi.list({
    () => termsApi.list({
      // 处理分页上限、页码
      page: termPage, limit: termLimit,
      // 处理...(search ? { search } : {}),
      ...(search ? { search } : {}),
      // 处理...(tab === 'candidates' ? { workflowStatus: 'candidate' } : {})
      ...(tab === 'candidates' ? { workflowStatus: 'candidate' } : {}),
    }),
    // 处理[search, termPage, termLimit, tab]
    [search, termPage, termLimit, tab]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const nodes = useAsync(
    // 处理() => tab === 'ontology'
    () => tab === 'ontology'
      // 处理分页上限、页码
      ? termsApi.ontologyNodes({ page: ontoPage, limit: ontoLimit })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[tab, ontoPage, ontoLimit]
    [tab, ontoPage, ontoLimit]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const foundation = useAsync(
    // 处理() => tab === 'foundation'
    () => tab === 'foundation'
      // 处理关系码
      ? ontologyGraphApi.foundation(relFilter ? { relationCode: relFilter } : undefined)
      // 处理异步承诺
      : Promise.resolve(null as Record<string, any> | null),
    // 处理[tab, relFilter]
    [tab, relFilter]
  )

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const stdStats = useAsync(
    // 处理标准、异步承诺
    () => tab === 'standard' ? standardTermApi.stats() : Promise.resolve({} as Record<string, unknown>),
    // 处理[tab]
    [tab]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const stdTerms = useAsync(
    // 处理标准
    () => tab === 'standard'
      // 处理? standardTermApi.list({
      ? standardTermApi.list({
          // 处理分页上限、页码
          page: stdPage, limit: stdLimit,
          // 处理本体要素类型
          ...(stdType ? { elementType: stdType } : {}),
          // 处理...(search ? { search } : {}),
          ...(search ? { search } : {}),
        })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[tab, stdPage, stdLimit, stdType, search]
    [tab, stdPage, stdLimit, stdType, search]
  )

  // 异步加载数据：中文候选译名复核队列
  const translations = useAsync(
    () => tab === 'translations'
      ? standardTermApi.translationCandidates({ status: trStatus, page: trPage, limit: 30 })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0, page: 1, limit: 30, counts: {} as Record<string, number> }),
    [tab, trStatus, trPage]
  )

  // 定义处理逻辑：人工复核候选译名，批准后回写标准术语并回填实例
  async function decideTranslation(id: number, decision: 'approved' | 'rejected') {
    try {
      setTrBusy(true)
      const r = await standardTermApi.decideTranslation(id, decision)
      toast(`${decision === 'approved' ? '已批准并同步' : '已拒绝'}：${r.candidateZh || ''}${r.instanceLabelsBackfilled ? `，回填实例 ${r.instanceLabelsBackfilled} 条` : ''}`, 'success')
      translations.reload()
      stdTerms.reload()
    } catch (e: any) { toast(e?.message || '复核失败', 'error') }
    finally { setTrBusy(false) }
  }

  // 定义处理逻辑：调用真实 Ollama 模型批量生成候选译名
  async function generateTranslations() {
    try {
      setTrBusy(true)
      const r = await standardTermApi.generateTranslations(50)
      toast(`真实模型翻译完成：处理 ${r.scanned ?? 0} 条，入队 ${r.inserted ?? 0} 条`, 'success')
      translations.reload()
    } catch (e: any) { toast(e?.message || '译名生成失败', 'error') }
    finally { setTrBusy(false) }
  }

  // 声明 数据条目：数据条目
  const items = terms.data?.items || []
  // 声明 stdRows：数据条目
  const stdRows = (stdTerms.data?.items || []) as Record<string, unknown>[]
  // 声明 byType：保存当前计算或界面状态
  const byType = (stdStats.data?.byType || {}) as Record<string, number>

  // 定义处理逻辑：函数要素，封装可复用行为
  async function rebuildStandard() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：保存当前计算或界面状态
      const r = await standardTermApi.rebuild()
      // 处理轻提示
      toast(`标准术语集已同步：${r.standardTerms ?? 0} 条，DM2 骨架边 +${r.addedEdges ?? 0}`, 'success')
      // 处理stdStats.reload(); stdTerms.reload(); terms.reload(); nodes.relo
      stdStats.reload(); stdTerms.reload(); terms.reload(); nodes.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function toOntology(termId: number | null) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：保存当前计算或界面状态
      const r = termId
        // 处理? await termsApi.toOntology(termId)
        ? await termsApi.toOntology(termId)
        // 处理: await termsApi.batchToOntology({ termIds: [...selected] })
        : await termsApi.batchToOntology({ termIds: [...selected] })
      // 声明 created：已提升为正式知识实例
      const created = (r as { created?: number; count?: number; promoted?: number })?.created
        // 处理已提升为正式知识实例
        ?? (r as { count?: number })?.count ?? (r as { promoted?: number })?.promoted
      // 处理轻提示
      toast(created != null
        // 处理? `已沉淀 ${created} 个术语为 L1 领域本体节点`
        ? `已沉淀 ${created} 个术语为 L1 领域本体节点`
        // 处理: '术语已进入领域本体')
        : '术语已进入领域本体')
      // 处理terms.reload(); nodes.reload(); setSelected(new Set())
      terms.reload(); nodes.reload(); setSelected(new Set())
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function addTerm() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!newTerm.trim()) { toast('请输入术语', 'error'); return }
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：密级，获取或写入真实数据
      await termsApi.create({ canonical: newTerm.trim(), language: 'en', classification: 0 })
      // 处理轻提示
      toast('术语已创建'); setNewTerm(''); terms.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function startEdit(t: Record<string, unknown>) {
    // 处理setEditing(t)
    setEditing(t)
    // 处理setForm({
    setForm({
      // 处理字符串工具
      canonical: String(t.canonical ?? ''),
      // 处理英文标签、字符串工具
      labelEn: String(t.labelEn ?? ''),
      // 处理权威定义、字符串工具
      definition: String(t.definition ?? ''),
      // 处理领域来源、字符串工具
      domain: String(t.domain ?? ''),
    })
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveEdit() {
    // 条件分支：if (!editing) return，按判定结果选择执行路径
    if (!editing) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：数值工具，获取或写入真实数据
      await termsApi.update(Number(editing.id), form)
      // 处理轻提示
      toast('候选术语已修订', 'success'); setEditing(null); terms.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function confirmCandidate(t: Record<string, unknown>) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：数值工具
      const r = await termsApi.confirm(Number(t.id)) as Record<string, unknown>
      // 处理轻提示
      toast(`已确认并发布为冻结领域本体节点 #${r.ontologyNodeId ?? '—'}`, 'success')
      // 处理terms.reload(); nodes.reload()
      terms.reload(); nodes.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="本体管理" desc="DM2 基础本体（L0 冻结底座）、标准术语集与运行术语库的一体化管理" />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="tabs">
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`tab ${tab === 'foundation' ? 'active' : ''}`} onClick={() => setTab('foundation')}><Orbit size={14} /> 基础本体图谱</button>
          {/* 定义处理逻辑：标准，封装可复用行为 */}
          <button className={`tab ${tab === 'standard' ? 'active' : ''}`} onClick={() => { setTab('standard'); setStdPage(1) }}><BookMarked size={14} /> 标准术语集</button>
          {/* 界面元素 button：中文译名候选复核入口 */}
          <button className={`tab ${tab === 'translations' ? 'active' : ''}`} onClick={() => { setTab('translations'); setTrPage(1) }}><ShieldCheck size={14} /> 译名复核</button>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`tab ${tab === 'terms' ? 'active' : ''}`} onClick={() => setTab('terms')}><BookMarked size={14} /> 术语库</button>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`tab ${tab === 'candidates' ? 'active' : ''}`} onClick={() => setTab('candidates')}><Pencil size={14} /> 待确认候选</button>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`tab ${tab === 'ontology' ? 'active' : ''}`} onClick={() => setTab('ontology')}><Layers size={14} /> 领域本体节点</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛tab === 'foundation' ? (，绑定数据与事件 */}
      {tab === 'foundation' ? (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))' }}>
            {/* 界面元素 KpiCard：DM2 数据组范围集合、指标卡片、中文字段标签映射 */}
            <KpiCard label="DM2 数据组" value={foundation.data?.stats?.dataGroups ?? 12} hint="L0 冻结底座" />
            {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
            <KpiCard label="官方关系契约" value={foundation.data?.stats?.officialRelations ?? 37} hint="R01~R37" />
            {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
            <KpiCard label="L0 骨架边" value={foundation.data?.stats?.l0Edges ?? 0} hint="契约域值落边" />
            {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
            <KpiCard label="当前可见边" value={foundation.data?.stats?.visibleEdges ?? 0} hint={relFilter ? `筛选 ${relFilter}` : '按端点聚合'} />
            {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
            <KpiCard label="严格校验" value={foundation.data?.verify?.ok ? '通过' : '未通过'} hint="12 组 / 37 关系 / 全冻结" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title spread">
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 基础本体图谱结构 · DM2 12 数据组</span>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className="row" style={{ gap: 8 }}>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={relFilter} onChange={e => setRelFilter(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部 R01~R37 关系（聚合视图）</option>
                  {/* 遍历处理：｛(foundation.data?.relations || []).map((r: Record<string, a，逐项生成或校验结果 */}
                  {(foundation.data?.relations || []).map((r: Record<string, any>) => (
                    // 界面元素 option：中文标签、编码
                    <option key={r.code} value={r.code}>{r.code} {r.labelZh} · {r.l0EdgeCount} 边</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-sm" onClick={foundation.reload}><RefreshCw size={13} /> 重新核验</button>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              </span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
            {foundation.loading ? <Loading /> : foundation.error ? <ErrorBox message={foundation.error} onRetry={foundation.reload} /> : foundation.data ? (
              // 界面元素 OntologyGraph：本体图谱结构画布
              <OntologyGraph mode="foundation" nodes={foundation.data.nodes} edges={foundation.data.edges}
                relationFilter={relFilter || null} />
            // 处理空态占位
            ) : <Empty />}
            {/* 界面元素 p：承载页面结构与交互控件 */}
            <p className="text-sm text-muted mt-4">
              基础本体依据 DoDAF v2.02 Vol.II DM2 12 数据组与 R01~R37 官方关系契约建立，L0 节点冻结不可编辑；领域本体（L1）均挂载于此底座。
            {/* 界面元素 p：承载页面结构与交互控件 */}
            </p>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title spread">
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> DM2 关系契约（{foundation.data?.relations?.length ?? 37}）</span>
              {/* 界面元素 select：承载页面结构与交互控件 */}
              <select className="select" value={tierFilter} onChange={e => setTierFilter(e.target.value)}>
                {/* 界面元素 option：承载页面结构与交互控件 */}
                <option value="">全部来源层级</option>
                {/* 界面元素 option：承载页面结构与交互控件 */}
                <option value="A_owl">A 类 · OWL 原生</option>
                {/* 界面元素 option：承载页面结构与交互控件 */}
                <option value="B_datasemantic">B 类 · 数据语义</option>
                {/* 界面元素 option：承载页面结构与交互控件 */}
                <option value="C_engineering">C 类 · 工程约束</option>
              {/* 界面元素 select：承载页面结构与交互控件 */}
              </select>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div style={{ maxHeight: 420, overflow: 'auto' }}>
              {/* 界面元素 table：承载页面结构与交互控件 */}
              <table className="data-table">
                {/* 界面元素 thead：承载页面结构与交互控件 */}
                <thead><tr><th>编码</th><th>关系名</th><th>定义域→值域</th><th>层级</th><th>L0 边</th><th>实现</th><th>权威出处</th></tr></thead>
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                <tbody>{(foundation.data?.relations || []).filter((r: Record<string, any>) =>
                  // 处理字符串工具
                  !tierFilter || String(r.sourceTier).startsWith(tierFilter.split('_')[0])
                // 遍历处理：).map((r: Record<string, any>) => (，逐项生成或校验结果
                ).map((r: Record<string, any>) => (
                  // 界面元素 tr：编码
                  <tr key={r.code}>
                    {/* 界面元素 td：编码 */}
                    <td className="mono"><b>{r.code}</b></td>
                    {/* 界面元素 td：中文标签、名称 */}
                    <td>{r.labelZh} <span className="text-xs text-muted">{r.name}</span></td>
                    {/* 界面元素 td：承载页面结构与交互控件 */}
                    <td className="mono text-xs">{r.domainRange}</td>
                    {/* 界面元素 td：承载页面结构与交互控件 */}
                    <td><span className="badge badge-info">{r.sourceTier}</span></td>
                    {/* 界面元素 td：承载页面结构与交互控件 */}
                    <td className="mono">{r.l0EdgeCount}</td>
                    {/* 界面元素 td：承载页面结构与交互控件 */}
                    <td><span className={`badge ${r.implementation === 'implemented' ? 'badge-ok' : ''}`}>{r.implementation}</span></td>
                    {/* 界面元素 td：字符串工具 */}
                    <td className="text-xs text-muted">{String(r.sourceNote || '').slice(0, 60)}</td>
                  {/* 界面元素 tr：承载页面结构与交互控件 */}
                  </tr>
                // 处理))}</tbody>
                ))}</tbody>
              {/* 界面元素 table：承载页面结构与交互控件 */}
              </table>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 处理</> */}
        </>
      // 处理标准
      ) : tab === 'standard' ? (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Database size={14} style={{ verticalAlign: 'middle' }} /> 标准术语集 ↔ 术语库 ↔ 领域本体（主数据与运行投影）</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="text-sm" style={{ lineHeight: 1.8 }}>
              {/* 界面元素 div：数值工具、总条数 */}
              <div><b>标准术语集（主数据，{Number(stdStats.data?.total || 0)} 条）</b>：定名、定类、定归属。其中内部中英双语标准术语 {Number(((stdStats.data as any)?.byStatus || {}).internalStandard || 0)} 条、DoD JP 1-02 权威术语 {Number(((stdStats.data as any)?.byStatus || {}).dodOfficial || 0)} 条，附 {Number(stdStats.data?.aliasCount || 0)} 条别名；每条绑定六类要素、DM2 12 数据组与 R01~R37 关系码。</div>
              {/* 界面元素 div：标准术语编码、数值工具 */}
              <div><b>术语库（运行词表，{Number(stdStats.data?.runningTermCount || 0)} 条）</b>：由标准术语集同步投影生成，承载中英主名、别名、缩写与抽取/对齐候选；全部 {Number(stdStats.data?.standardMappedTermCount || 0)} 条均通过 <span className="mono">standard_term_code</span> 强绑定标准术语集，绝非两套并行数据。</div>
              {/* 界面元素 div：术语与本体节点关联表、数值工具 */}
              <div><b>领域本体（L1，{Number(stdStats.data?.l1NodeCount || 0)} 节点）</b>：标准术语生成 L1 节点并通过 R02 挂载 L0 基础本体；术语库经 <span className="mono">term_ontology_link</span> 关联本体节点，抽取与对齐共用同一套词典索引。</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(120px,1fr))' }}>
            {/* 界面元素 KpiCard：指标卡片、数值工具、总条数、中文字段标签映射 */}
            <KpiCard label="标准术语" value={Number(stdStats.data?.total || 0)} hint="中英双语 + DoD 权威" />
            {/* 界面元素 KpiCard：标准术语编码、指标卡片、数值工具、中文字段标签映射 */}
            <KpiCard label="运行术语库" value={Number(stdStats.data?.runningTermCount || 0)} hint="standard_term_code 映射" />
            {/* 界面元素 KpiCard：指标卡片、实体要素、数值工具、中文字段标签映射 */}
            <KpiCard label="实体" value={Number(byType.entity || 0)} hint="entity" />
            {/* 界面元素 KpiCard：关系、指标卡片、数值工具、中文字段标签映射 */}
            <KpiCard label="关系" value={Number(byType.relation || 0)} hint="DM2 R01~R37" />
            {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射、规则通道 */}
            <KpiCard label="规则" value={Number(byType.rule || 0)} hint="rule" />
            {/* 界面元素 KpiCard：指标卡片、数值工具、公理要素、中文字段标签映射 */}
            <KpiCard label="公理" value={Number(byType.axiom || 0)} hint="axiom" />
            {/* 界面元素 KpiCard：函数要素、指标卡片、数值工具、中文字段标签映射 */}
            <KpiCard label="函数" value={Number(byType.function || 0)} hint="function" />
            {/* 界面元素 KpiCard：指标卡片、动作要素、数值工具、中文字段标签映射 */}
            <KpiCard label="动作" value={Number(byType.action || 0)} hint="action" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title spread">
              {/* 界面元素 span：总条数 */}
              <span><BookMarked size={14} style={{ verticalAlign: 'middle' }} /> 内部标准术语集（{stdTerms.data?.total ?? 0}）</span>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className="btn btn-sm" onClick={rebuildStandard}><RefreshCw size={13} /> 同步 DM2 本体</button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="form-row">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 220, flex: 1, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">搜索中英文名 / 别名 / 编码</label>
                {/* 定义处理逻辑：查询条件，封装可复用行为 */}
                <input className="input" value={query} onChange={e => { setQuery(e.target.value); setStdPage(1) }} placeholder="如：火力 / fire support / R08" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 180, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">本体要素类型</label>
                {/* 定义处理逻辑：<select className="input" value=｛stdType｝ onChange=｛e => ｛ s，封装可复用行为 */}
                <select className="input" value={stdType} onChange={e => { setStdType(e.target.value); setStdPage(1) }}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部六类要素</option>
                  {/* 界面元素 option：实体要素 */}
                  <option value="entity">实体 entity</option>
                  {/* 界面元素 option：关系 */}
                  <option value="relation">关系 relation</option>
                  {/* 界面元素 option：规则通道 */}
                  <option value="rule">规则 rule</option>
                  {/* 界面元素 option：公理要素 */}
                  <option value="axiom">公理 axiom</option>
                  {/* 界面元素 option：函数要素 */}
                  <option value="function">函数 function</option>
                  {/* 界面元素 option：动作要素 */}
                  <option value="action">动作 action</option>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
            {stdTerms.loading ? <Loading /> : stdTerms.error ? <ErrorBox message={stdTerms.error} onRetry={stdTerms.reload} /> :
              // 处理空态占位
              stdRows.length === 0 ? <Empty text="没有匹配的标准术语" /> : (
                // 处理<>
                <>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div style={{ maxHeight: 600, overflow: 'auto' }}>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    <table className="data-table">
                      {/* 界面元素 thead：承载页面结构与交互控件 */}
                      <thead><tr><th>编码</th><th>中文标准名</th><th>英文标准名</th><th>要素</th><th>DM2 数据组</th><th>DM2 关系</th><th>别名</th><th>本体节点</th></tr></thead>
                      {/* 遍历处理：<tbody>｛stdRows.map(t => (，逐项生成或校验结果 */}
                      <tbody>{stdRows.map(t => (
                        // 界面元素 tr：字符串工具
                        <tr key={String(t.id)}>
                          {/* 界面元素 td：字符串工具 */}
                          <td className="mono text-xs">{String(t.term_code)}</td>
                          {/* 界面元素 td：中文标准名、字符串工具 */}
                          <td><b>{String(t.canonical_zh)}</b></td>
                          {/* 界面元素 td：英文标准名、字符串工具 */}
                          <td className="text-sm">{String(t.canonical_en)}</td>
                          {/* 界面元素 td：本体要素类型、字符串工具 */}
                          <td><span className="badge badge-info">{String((t.element_type_zh as string) || t.element_type)}</span></td>
                          {/* 界面元素 td：字符串工具 */}
                          <td>{String(t.dm2_group ?? '—')}</td>
                          {/* 界面元素 td：字符串工具 */}
                          <td className="mono text-xs">{String(t.dm2_relation_code ?? '—')}</td>
                          {/* 遍历处理：别名、中文字段标签映射，逐项生成或校验结果 */}
                          <td className="text-xs text-muted">{((t.aliases as { alias?: string; label?: string }[]) || []).map(a => a.alias ?? a.label ?? '').filter(Boolean).slice(0, 3).join('、') || '—'}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td className="mono text-xs">{t.node_id ? `L1 #${t.node_id}` : '—'}</td>
                        {/* 界面元素 tr：承载页面结构与交互控件 */}
                        </tr>
                      // 处理))}</tbody>
                      ))}</tbody>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    </table>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                  {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                  <Pagination total={stdTerms.data?.total} page={stdPage} limit={stdLimit}
                    onPage={setStdPage} onLimit={n => { setStdLimit(n); setStdPage(1) }} />
                {/* 处理</> */}
                </>
              )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 处理</> */}
        </>
      ) : tab === 'translations' ? (
        // 真实模型候选译名复核：机器译名不直接覆盖权威主名
        <div className="card">
          <div className="card-title spread">
            <span><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> 中文译名复核（待复核 {Number(translations.data?.counts?.draft || 0)} / 已批准 {Number(translations.data?.counts?.approved || 0)} / 已拒绝 {Number(translations.data?.counts?.rejected || 0)}）</span>
            <div className="row" style={{ gap: 8 }}>
              <select className="input" style={{ width: 130 }} value={trStatus} onChange={e => { setTrStatus(e.target.value); setTrPage(1) }}>
                <option value="draft">待复核</option>
                <option value="approved">已批准</option>
                <option value="rejected">已拒绝</option>
                <option value="">全部</option>
              </select>
              <button className="btn btn-sm" disabled={trBusy} onClick={generateTranslations}><RefreshCw size={13} /> 生成 50 条候选</button>
            </div>
          </div>
          <div className="text-sm text-muted" style={{ marginBottom: 10 }}>
            真实 Ollama 模型逐批生成候选译名，保留模型与来源留痕；<span className="mono">批准</span> 后才回写标准术语中文主名、同步运行术语库并回填实例中文标签，原文与证据锚点始终不变。
          </div>
          {translations.loading ? <Loading /> : translations.error ? <ErrorBox message={translations.error} onRetry={translations.reload} /> :
            (translations.data?.items || []).length === 0 ? <Empty text="当前状态无候选译名，可点击「生成 50 条候选」" /> : (
              <>
                <div style={{ maxHeight: 560, overflow: 'auto' }}>
                  <table className="data-table">
                    <thead><tr><th>编码</th><th>英文标准名</th><th>候选中文译名</th><th>通道 / 模型</th><th>状态</th><th>复核</th></tr></thead>
                    <tbody>{(translations.data?.items || []).map(c => (
                      <tr key={String(c.id)}>
                        <td className="mono text-xs">{String(c.term_code)}</td>
                        <td>{String(c.canonical_en)}</td>
                        <td><b>{String(c.candidate_zh)}</b></td>
                        <td className="text-xs text-muted">{String(c.channel)} / {String(c.model || '—')}</td>
                        <td><span className={`badge ${c.status === 'approved' ? 'badge-ok' : c.status === 'rejected' ? 'badge-info' : 'badge-warn'}`}>{String(c.status)}</span></td>
                        <td>{c.status === 'draft' ? (
                          <div className="row" style={{ gap: 6 }}>
                            <button className="btn btn-sm btn-primary" disabled={trBusy} onClick={() => decideTranslation(Number(c.id), 'approved')}>批准</button>
                            <button className="btn btn-sm" disabled={trBusy} onClick={() => decideTranslation(Number(c.id), 'rejected')}>拒绝</button>
                          </div>
                        ) : <span className="text-xs text-muted">{String(c.reviewed_at || '—')}</span>}</td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
                <Pagination total={translations.data?.total} page={trPage} limit={30} onPage={setTrPage} onLimit={() => undefined} />
              </>
            )}
        </div>
      ) : tab !== 'ontology' ? (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="form-row">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 220, flex: 1, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">搜索术语</label>
                {/* 界面元素 input：查询条件 */}
                <input className="input" value={query}
                  onChange={e => { setQuery(e.target.value); setTermPage(1) }} placeholder="canonical 或别名" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 220, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">新增术语</label>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="row"><input className="input" value={newTerm} onChange={e => setNewTerm(e.target.value)} placeholder="输入英文术语" />
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  <button className="btn btn-sm" onClick={addTerm}><Plus size={13} /></button></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row mt-4">
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className="btn btn-sm btn-primary" disabled={selected.size === 0} onClick={() => toOntology(null)}>
                {/* 界面元素 Network：承载页面结构与交互控件 */}
                <Network size={13} /> 选中进本体（{selected.size}）
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
              {/* 界面元素 span：标准术语编码 */}
              <span className="text-sm text-muted">术语库是标准术语集的运行投影（中英主名/别名/缩写/候选），全部以 standard_term_code 绑定；进入本体后可在语义网中呈现</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><BookMarked size={14} style={{ verticalAlign: 'middle' }} />
              {/* 表达式/配置：总条数，绑定数据与事件 */}
              {tab === 'candidates' ? '待人工确认的抽取候选' : '术语'}（{terms.data?.total ?? 0}）</div>
            {/* 表达式/配置：｛tab === 'candidates' && (，绑定数据与事件 */}
            {tab === 'candidates' && (
              // 界面元素 p：承载页面结构与交互控件
              <p className="text-sm text-muted">抽取生成的候选可人工修订；点击“确认发布”后才成为冻结领域本体，之后用户使用时不可再改。</p>
            )}
            {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
            {terms.loading ? <Loading /> : terms.error ? <ErrorBox message={terms.error} onRetry={terms.reload} /> :
              // 处理数据条目、空态占位
              items.length === 0 ? <Empty text={search ? '没有匹配的术语' : '暂无术语'} /> : (
                // 处理<>
                <>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div style={{ maxHeight: 600, overflow: 'auto' }}>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    <table className="data-table">
                      {/* 界面元素 thead：承载页面结构与交互控件 */}
                      <thead><tr><th></th><th>中文主名称</th><th>英文名（详情）</th><th>领域</th><th>状态</th><th>本体归属</th><th>来源</th><th>操作</th></tr></thead>
                      {/* 定义处理逻辑：数据条目，封装可复用行为 */}
                      <tbody>{items.map((t: Record<string, unknown>) => {
                        // 声明 linked：保存当前计算或界面状态
                        const linked = (t.ontologyNodeIds as number[]) || []
                        // 声明 candidate：保存当前计算或界面状态
                        const candidate = t.workflowStatus === 'candidate'
                        // 返回return (，交付给调用方或渲染层
                        return (
                          // 界面元素 tr：字符串工具
                          <tr key={String(t.id)}>
                            {/* 定义处理逻辑：数值工具，封装可复用行为 */}
                            <td><input type="checkbox" checked={selected.has(Number(t.id))} onChange={e => {
                              const s = new Set(selected); e.target.checked ? s.add(Number(t.id)) : s.delete(Number(t.id)); setSelected(s)
                            }} /></td>
                            {/* 界面元素 td：字符串工具 */}
                            <td><b>{String(t.canonical)}</b></td>
                            {/* 界面元素 td：英文标签、字符串工具 */}
                            <td className="text-sm">{String(t.labelEn ?? '—')}</td>
                            {/* 界面元素 td：领域来源、字符串工具 */}
                            <td>{String(t.domain ?? '—')}</td>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td>{candidate ? <span className="badge badge-warn">待确认</span> : <span className="badge badge-ok">已确认</span>}</td>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td>{linked.length > 0 ? <span className="badge badge-info">L1 #{linked[0]} · 冻结</span> : <span className="badge">未归属</span>}</td>
                            {/* 界面元素 td：数值工具 */}
                            <td><button className={`btn btn-sm ${selTerm === Number(t.id) ? 'btn-primary' : ''}`}
                              onClick={() => setSelTerm(selTerm === Number(t.id) ? null : Number(t.id))}>来源</button></td>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td className="row" style={{ gap: 4 }}>
                              {/* 表达式/配置：｛candidate ? (，绑定数据与事件 */}
                              {candidate ? (
                                // 处理<>
                                <>
                                  {/* 界面元素 button：承载页面结构与交互控件 */}
                                  <button className="btn btn-sm" onClick={() => startEdit(t)}><Pencil size={12} /> 修订</button>
                                  {/* 界面元素 button：承载页面结构与交互控件 */}
                                  <button className="btn btn-sm btn-primary" onClick={() => confirmCandidate(t)}><CheckCircle2 size={12} /> 确认发布</button>
                                {/* 处理</> */}
                                </>
                              // 处理) : linked.length > 0 ? <span className="text-xs text-muted"><Sh
                              ) : linked.length > 0 ? <span className="text-xs text-muted"><ShieldCheck size={12} /> 稳定只读</span> : (
                                // 界面元素 button：数值工具
                                <button className="btn btn-sm" onClick={() => toOntology(Number(t.id))}><Network size={12} /> 进本体</button>
                              )}
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            </td>
                          {/* 界面元素 tr：承载页面结构与交互控件 */}
                          </tr>
                        )
                      // 处理})}</tbody>
                      })}</tbody>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    </table>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                  {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                  <Pagination total={terms.data?.total} page={termPage} limit={termLimit}
                    onPage={setTermPage} onLimit={n => { setTermLimit(n); setTermPage(1) }} />
                {/* 处理</> */}
                </>
              )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：｛selTerm != null && (，绑定数据与事件 */}
          {selTerm != null && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="card">
              {/* 界面元素 div：标题 */}
              <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 术语来源 · #{selTerm}</span>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-sm" onClick={() => setSelTerm(null)}>关闭</button></div>
              {/* 界面元素 SourcePanel：九维来源面板、运行术语库 */}
              <SourcePanel kind="term" id={selTerm} />
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
          {/* 表达式/配置：｛editing && (，绑定数据与事件 */}
          {editing && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="card">
              {/* 界面元素 div：字符串工具、标题 */}
              <div className="card-title"><Pencil size={14} style={{ verticalAlign: 'middle' }} /> 修订候选 · #{String(editing.id)}</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="form-row">
                {/* 界面元素 div：中文字段标签映射 */}
                <div className="field" style={{ minWidth: 200, margin: 0 }}><label className="field-label">中文主名称</label>
                  {/* 界面元素 input：承载页面结构与交互控件 */}
                  <input className="input" value={form.canonical} onChange={e => setForm({ ...form, canonical: e.target.value })} /></div>
                {/* 界面元素 div：中文字段标签映射 */}
                <div className="field" style={{ minWidth: 200, margin: 0 }}><label className="field-label">英文名（详情）</label>
                  {/* 界面元素 input：英文标签 */}
                  <input className="input" value={form.labelEn} onChange={e => setForm({ ...form, labelEn: e.target.value })} /></div>
                {/* 界面元素 div：中文字段标签映射 */}
                <div className="field" style={{ minWidth: 140, margin: 0 }}><label className="field-label">领域</label>
                  {/* 界面元素 input：领域来源 */}
                  <input className="input" value={form.domain} onChange={e => setForm({ ...form, domain: e.target.value })} /></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：中文字段标签映射 */}
              <div className="field mt-4" style={{ margin: 0 }}><label className="field-label">定义</label>
                {/* 界面元素 input：权威定义 */}
                <input className="input" value={form.definition} onChange={e => setForm({ ...form, definition: e.target.value })} /></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row mt-4" style={{ gap: 8 }}>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-primary" onClick={saveEdit}>保存修订</button>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn" onClick={() => setEditing(null)}>取消</button>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 处理</> */}
        </>
      ) : (
        // 界面元素 div：承载页面结构与交互控件
        <div className="grid" style={{ gridTemplateColumns: selOnto != null ? '1.4fr 1fr' : '1fr' }}>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题、总条数 */}
            <div className="card-title"><Layers size={14} style={{ verticalAlign: 'middle' }} /> 本体节点（{nodes.data?.total ?? 0}）</div>
            {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
            {nodes.loading ? <Loading /> : nodes.error ? <ErrorBox message={nodes.error} onRetry={nodes.reload} /> :
              // 处理数据条目、空态占位
              (nodes.data?.items || []).length === 0 ? <Empty text="暂无本体节点，可在术语库勾选术语后批量沉淀" /> : (
                // 处理<>
                <>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div style={{ maxHeight: 620, overflow: 'auto' }}>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    <table className="data-table">
                      {/* 界面元素 thead：承载页面结构与交互控件 */}
                      <thead><tr><th>ID</th><th>名称</th><th>英文名</th><th>层级</th><th>数据组</th><th>语义角色</th><th>来源</th></tr></thead>
                      {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                      <tbody>{(nodes.data?.items || []).map((n: Record<string, unknown>) => (
                        // 界面元素 tr：字符串工具、数值工具
                        <tr key={String(n.id)} className={selOnto === Number(n.id) ? 'active' : ''} onClick={() => setSelOnto(Number(n.id))} style={{ cursor: 'pointer' }}>
                          {/* 界面元素 td：字符串工具 */}
                          <td className="mono">{String(n.id)}</td>
                          {/* 界面元素 td：中文标签、字符串工具 */}
                          <td>{String(n.label_zh)}</td>
                          {/* 界面元素 td：英文标签、字符串工具 */}
                          <td className="text-sm">{String(n.label_en ?? '—')}</td>
                          {/* 界面元素 td：本体层级、中文字段标签映射 */}
                          <td><span className={`badge ${n.layer === 'L0' ? 'badge-info' : 'badge-ok'}`}>{label('layer', n.layer)}</span></td>
                          {/* 界面元素 td：DM2 数据组、字符串工具 */}
                          <td>{String(n.data_group ?? '—')}</td>
                          {/* 遍历处理：语义角色码、字符串工具、中文字段标签映射，逐项生成或校验结果 */}
                          <td className="text-sm">{String(n.semantic_role).split(',').map((r: string) => label('semanticRole', r.trim())).join('、') || '—'}</td>
                          {/* 界面元素 td：字符串工具 */}
                          <td>{n.source_ref && String(n.source_ref).toLowerCase() !== 'null'
                            // 处理字符串工具、标题
                            ? <span className="badge badge-info" title={String(n.source_ref)}>有引用</span>
                            // 处理冻结不可编辑
                            : <span className="text-xs text-muted">{n.frozen ? '基线' : '—'}</span>}</td>
                        {/* 界面元素 tr：承载页面结构与交互控件 */}
                        </tr>
                      // 处理))}</tbody>
                      ))}</tbody>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    </table>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                  {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                  <Pagination total={nodes.data?.total} page={ontoPage} limit={ontoLimit}
                    onPage={setOntoPage} onLimit={n => { setOntoLimit(n); setOntoPage(1) }} />
                {/* 处理</> */}
                </>
              )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：｛selOnto != null && (，绑定数据与事件 */}
          {selOnto != null && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="card">
              {/* 界面元素 div：标题 */}
              <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 本体来源 · #{selOnto}</span>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-sm" onClick={() => setSelOnto(null)}>关闭</button></div>
              {/* 界面元素 SourcePanel：九维来源面板 */}
              <SourcePanel kind="ontology" id={selOnto} />
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
