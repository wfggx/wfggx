// 模块依赖：副作用钩子、组件状态，供本文件使用
import { useEffect, useState } from 'react'
// 模块依赖：import { ScanSearch, Play, Tags, Database, CheckCircle2, Cli，供本文件使用
import { ScanSearch, Play, Tags, Database, CheckCircle2, ClipboardCheck, Layers } from 'lucide-react'
// 模块依赖：异步提交按钮、分页控件、异步数据加载、消息提示、页面标题栏，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { documentsApi, extractionApi, ontologyGraphApi, termsApi, termExtractionApi } from '@/lib/api'
// 模块依赖：import ReviewPanel from '@/components/ReviewPanel'，供本文件使用
import ReviewPanel from '@/components/ReviewPanel'
// 模块依赖：后端接口客户端，供本文件使用
import type { ExtractionResult, DocumentItem, ExtractionJob } from '@/types/api'

// 模块依赖：函数要素、导出，供本文件使用
export default function Extraction() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const docs = useAsync(() => documentsApi.list(), [])
  // 异步加载数据：异步数据加载、分页上限，依赖变化时重新请求后端
  const terms = useAsync(() => termsApi.list({ limit: 200 }), [])
  // 组件状态：复核，状态变化触发界面重绘
  const [stage, setStage] = useState<'extract' | 'review'>('extract')
  // 组件状态：运行术语库，状态变化触发界面重绘
  const [tab, setTab] = useState<'general' | 'term'>('general')
  // 组件状态：状态变化触发界面重绘
  const [docId, setDocId] = useState<number | null>(null)
  // 组件状态：任务标识，状态变化触发界面重绘
  const [jobId, setJobId] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [job, setJob] = useState<ExtractionJob | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [running, setRunning] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<Set<number>>(new Set())
  // 组件状态：状态变化触发界面重绘
  const [termSel, setTermSel] = useState<Set<string>>(new Set())
  // 组件状态：状态变化触发界面重绘
  const [termJobId, setTermJobId] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [resultPage, setResultPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [scopeType, setScopeType] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [scopeGroup, setScopeGroup] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [scopeDomain, setScopeDomain] = useState('')
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const facets = useAsync(() => ontologyGraphApi.facets(), [])
  // 声明 RESULT_LIMIT：保存当前计算或界面状态
  const RESULT_LIMIT = 50

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const results = useAsync(
    // 处理状态、任务标识
    () => jobId && job?.status === 'done'
      // 处理异步承诺、数据条目、总条数、分页上限、任务标识
      ? extractionApi.results(jobId, { page: resultPage, limit: RESULT_LIMIT }) as Promise<{ items: ExtractionResult[]; total: number }>
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as ExtractionResult[], total: 0 }),
    // 处理状态、任务标识
    [jobId, job?.status, resultPage]
  )
  // 换作业后结果页码归 1
  useEffect(() => { setResultPage(1) }, [jobId])

  // 抽取是异步任务：提交后轮询状态，运行中显示进度，完成后再加载结果
  useEffect(() => {
    // 条件分支：状态、任务标识，按判定结果选择执行路径
    if (jobId === null || job?.status === 'done') return
    // 声明 alive：保存当前计算或界面状态
    let alive = true
    // 声明 timer：浏览器窗口对象
    const timer = window.setInterval(async () => {
      // 异常保护：try {，避免界面崩溃
      try {
        // 声明 j：任务标识
        const j = await extractionApi.getJob(jobId)
        // 条件分支：if (!alive) return，按判定结果选择执行路径
        if (!alive) return
        // 处理setJob(j)
        setJob(j)
        // 条件分支：状态、浏览器窗口对象，按判定结果选择执行路径
        if (j.status === 'done' || j.status === 'failed') window.clearInterval(timer)
      } catch { /* 轮询失败不打断，下轮重试 */ }
    // 处理}, 1500)
    }, 1500)
    // 定义处理逻辑：浏览器窗口对象，封装可复用行为
    return () => { alive = false; window.clearInterval(timer) }
  // 处理状态、任务标识
  }, [jobId, job?.status])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const termResults = useAsync(
    // 处理异步承诺、数据条目
    () => termJobId ? termExtractionApi.results(termJobId) : Promise.resolve({ items: [] as Record<string, unknown>[] }),
    // 处理[termJobId]
    [termJobId]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  async function runJob() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!docId) { toast('请先选择文档', 'error'); return }
    // 画像门禁前置提示：避免用户只看到后端 42200 而不知去哪里确认
    const chosenDoc = docList.find(d => d.id === docId)
    if (chosenDoc?.profileStatus !== 'confirmed') {
      toast('该文档画像未确认：请先在「文档管理 → 选中文档 → 管理属性」确认画像后再抽取', 'error')
      return
    }
    // 处理setRunning(true)
    setRunning(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 detail：版本标识
      const detail = await documentsApi.get(docId) as DocumentItem & { versionId?: number }
      // 条件分支：版本标识、轻提示，按判定结果选择执行路径
      if (!detail.versionId) { toast('文档无版本，请先导入并解析', 'error'); return }
      // 处理const scope: Record<string, string[]> = {}
      const scope: Record<string, string[]> = {}
      // 条件分支：本体要素类型集合，按判定结果选择执行路径
      if (scopeType) scope.elementTypes = [scopeType]
      // 条件分支：DM2 数据组范围集合，按判定结果选择执行路径
      if (scopeGroup) scope.dataGroups = [scopeGroup]
      // 条件分支：领域来源集合，按判定结果选择执行路径
      if (scopeDomain) scope.domains = [scopeDomain]
      // 声明 j：版本标识
      const j = await extractionApi.createJob(docId, detail.versionId,
        // 处理对象工具
        Object.keys(scope).length ? scope : undefined)
      // 处理setJobId(j.id)
      setJobId(j.id)
      // 处理状态
      setJob({ ...j, status: j.status || 'running' })
      // 处理setSelected(new Set())
      setSelected(new Set())
      // 抽取为同步任务：返回时已完成，直接展示真实进度而非含糊的"提交中"
      const prog = (j as { progress?: { done?: number; total?: number; conforms?: number } }).progress
      // 声明 anchors：领域本体抽取范围
      const anchors = (j as { ontologyScope?: { anchorCount?: number } }).ontologyScope?.anchorCount
      // 条件分支：状态，按判定结果选择执行路径
      if (j.status === 'done' && prog?.done != null) {
        // 处理七要素合规校验、总条数、轻提示
        toast(`领域本体锚定抽取完成：${anchors ?? '—'} 个本体锚点，已处理 ${prog.done}/${prog.total ?? '?'} 段，合规 ${prog.conforms ?? 0} 条`)
      // 处理} else {
      } else {
        // 处理轻提示
        toast('抽取任务已提交，正在处理…')
      }
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setRunning(false) }
    finally { setRunning(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doToTerms(all: boolean) {
    // 条件分支：任务标识，按判定结果选择执行路径
    if (jobId === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：任务标识
      const r = await extractionApi.toTerms(jobId, all ? { all: true } : { resultIds: [...selected] })
      // 处理轻提示
      toast(`已批量进入术语：${(r as { adopted?: number }).adopted ?? 0} 条`)
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doToInstances(all: boolean) {
    // 条件分支：任务标识，按判定结果选择执行路径
    if (jobId === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：任务标识
      const r = await extractionApi.toInstances(jobId, all ? { all: true } : { resultIds: [...selected] })
      // 处理已提升数量、已提升为正式知识实例、轻提示
      toast(`已传入知识实例：${r.promoted ?? 0} 条（已存在 ${r.alreadyPromoted ?? 0}、无证据跳过 ${r.skipped ?? 0}）`, 'success')
      // 处理results.reload()
      results.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 allTermSurfaces：字符串工具、数据条目
  const allTermSurfaces = (terms.data?.items || []).map((t: Record<string, unknown>) => String(t.canonical))

  // 定义处理逻辑：函数要素，封装可复用行为
  async function runTermExtraction() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!docId) { toast('请先选择文档', 'error'); return }
    // 处理setRunning(true)
    setRunning(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 detail：版本标识
      const detail = await documentsApi.get(docId) as DocumentItem & { versionId?: number }
      // 条件分支：版本标识、轻提示，按判定结果选择执行路径
      if (!detail.versionId) { toast('文档无版本', 'error'); return }
      // 声明 picked：保存当前计算或界面状态
      const picked = termSel.size > 0 ? [...termSel] : allTermSurfaces.slice(0, 20)
      // 条件分支：轻提示，按判定结果选择执行路径
      if (picked.length === 0) { toast('请先维护术语库', 'error'); return }
      // 声明 r：版本标识、任务标识
      const r = await termExtractionApi.create(docId, detail.versionId, picked) as { jobId: number; candidateCount: number }
      // 处理任务标识
      setTermJobId(r.jobId)
      // 处理轻提示
      toast(`术语抽取完成：${r.candidateCount} 个候选`)
      // 处理termResults.reload()
      termResults.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setRunning(false) }
    finally { setRunning(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doSaveInstances() {
    // 条件分支：if (termJobId === null) return，按判定结果选择执行路径
    if (termJobId === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：已提升为正式知识实例
      const r = await termExtractionApi.saveInstances(termJobId, { all: true }) as { promoted?: number }
      // 处理已提升为正式知识实例、轻提示
      toast(`已保存进知识实例：${r.promoted ?? 0} 条`)
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 docList：数据条目
  const docList = docs.data?.items || []
  // 声明 resultList：数据条目
  const resultList = results.data?.items || []
  // 声明 tResults：数据条目
  const tResults = termResults.data?.items || []

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="要素加工" desc="依据 L1 领域本体（六类要素 + DM2 关系契约）锚定抽取实例候选，复核后沉淀为知识实例" />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="tabs">
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className={`tab ${stage === 'extract' ? 'active' : ''}`} onClick={() => setStage('extract')}>
          {/* 界面元素 ScanSearch：承载页面结构与交互控件 */}
          <ScanSearch size={14} /> ① 要素抽取
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 界面元素 button：复核 */}
        <button className={`tab ${stage === 'review' ? 'active' : ''}`} onClick={() => setStage('review')}>
          {/* 界面元素 ClipboardCheck：承载页面结构与交互控件 */}
          <ClipboardCheck size={14} /> ② 复核裁定
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：复核，绑定数据与事件 */}
      {stage === 'review' ? <ReviewPanel /> : (
      // 处理<>
      <>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="tabs">
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`tab ${tab === 'general' ? 'active' : ''}`} onClick={() => setTab('general')}>
            {/* 界面元素 ScanSearch：承载页面结构与交互控件 */}
            <ScanSearch size={14} /> 通用要素抽取（基于领域本体）
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
          {/* 界面元素 button：运行术语库 */}
          <button className={`tab ${tab === 'term' ? 'active' : ''}`} onClick={() => setTab('term')}>
            {/* 界面元素 Tags：承载页面结构与交互控件 */}
            <Tags size={14} /> 术语定向抽取（辅助补抽）
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 表达式/配置：｛tab === 'general' && (，绑定数据与事件 */}
        {tab === 'general' && (
          // 处理<>
          <>
            {/* 界面元素 div：标题 */}
            <div className="card-title mt-4"><Layers size={14} style={{ verticalAlign: 'middle' }} /> 抽取依据 · 领域本体范围（L1 节点 / DM2 关系契约）</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="form-row">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 140, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">本体要素类型</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={scopeType} onChange={e => setScopeType(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部六类要素</option>
                  {/* 遍历处理：本体要素类型集合、任务要素，逐项生成或校验结果 */}
                  {(facets.data?.elementTypes || []).filter((o: any) => o.value !== 'task').map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">DM2 数据组范围</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={scopeGroup} onChange={e => setScopeGroup(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部 12 组</option>
                  {/* 遍历处理：DM2 数据组范围集合，逐项生成或校验结果 */}
                  {(facets.data?.dataGroups || []).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 180, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">领域来源</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={scopeDomain} onChange={e => setScopeDomain(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">内部标准 + DoD 权威</option>
                  {/* 表达式/配置：领域来源集合，绑定数据与事件 */}
                  {(facets.data?.domains || []).filter((o: any) =>
                    // 遍历处理：['internal_standard', 'dod_official'].includes(o.value)).map，逐项生成或校验结果
                    ['internal_standard', 'dod_official'].includes(o.value)).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 表达式/配置：领域本体抽取范围，绑定数据与事件 */}
              {(job as any)?.ontologyScope?.anchorCount != null && (
                // 界面元素 div：承载页面结构与交互控件
                <div className="field" style={{ minWidth: 160, margin: 0 }}>
                  {/* 界面元素 label：中文字段标签映射 */}
                  <label className="field-label">本次本体锚点</label>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div className="badge badge-info" style={{ marginTop: 6 }}>
                    {/* 表达式/配置：领域本体抽取范围，绑定数据与事件 */}
                    {(job as any).ontologyScope.anchorCount} 条 · 依据 {(job as any).ontologyScope.basis || 'domain_ontology'}
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 处理</> */}
          </>
        )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row mt-4">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">选择文档</label>
            {/* 定义处理逻辑：数值工具，封装可复用行为 */}
            <select className="select" value={docId ?? ''} onChange={e => { setDocId(Number(e.target.value) || null); setJobId(null); setJob(null); setTermJobId(null) }}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">— 请选择 —</option>
              {/* 遍历处理：标题，逐项生成或校验结果 */}
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：当前文档画像状态，未确认时直接指引操作路径 */}
          {docId && (() => {
            // 查找选中文档的画像状态
            const st = docList.find(d => d.id === docId)?.profileStatus
            // 返回状态徽章
            return st === 'confirmed'
              ? <span className="badge badge-ok" style={{ alignSelf: 'flex-end', marginBottom: 8 }}>画像已确认</span>
              : <span className="badge badge-warn" style={{ alignSelf: 'flex-end', marginBottom: 8 }}>画像未确认 · 请到文档管理确认</span>
          })()}
          {/* 表达式/配置：｛tab === 'general'，绑定数据与事件 */}
          {tab === 'general'
            // 处理? <button className="btn btn-primary" onClick={runJob} disabled=
            ? <button className="btn btn-primary" onClick={runJob} disabled={running || !docId}><Play size={14} /> {running ? '提交中…' : '启动抽取'}</button>
            // 处理: <button className="btn btn-primary" onClick={runTermExtraction
            : <button className="btn btn-primary" onClick={runTermExtraction} disabled={running || !docId}><Tags size={14} /> {running ? '抽取中…' : '术语抽取'}</button>}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛tab === 'general' ? (，绑定数据与事件 */}
      {tab === 'general' ? (
        // 界面元素 div：承载页面结构与交互控件
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">
            {/* 界面元素 ScanSearch：总条数 */}
            <ScanSearch size={14} style={{ verticalAlign: 'middle' }} /> 抽取结果（{results.data?.total ?? resultList.length}）
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="row" style={{ float: 'right', gap: 8 }}>
              {/* 界面元素 AsyncButton：异步提交按钮、任务标识 */}
              <AsyncButton className="btn btn-sm" busyText="处理中…" disabled={jobId === null || selected.size === 0}
                onRun={() => doToInstances(false)} icon={<CheckCircle2 size={13} />}>选中进知识实例（{selected.size}）</AsyncButton>
              {/* 界面元素 AsyncButton：异步提交按钮、任务标识 */}
              <AsyncButton className="btn btn-sm btn-primary" busyText="处理中…" disabled={jobId === null || resultList.length === 0}
                onRun={() => doToInstances(true)} icon={<Database size={13} />}>全部合规候选进知识实例</AsyncButton>
              {/* 界面元素 AsyncButton：异步提交按钮、任务标识 */}
              <AsyncButton className="btn btn-sm" busyText="处理中…" disabled={jobId === null || selected.size === 0}
                onRun={() => doToTerms(false)} icon={<Tags size={13} />}>进术语</AsyncButton>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            </span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：任务标识、空态占位，绑定数据与事件 */}
          {jobId === null ? <Empty text="选择文档与领域本体范围，点击「启动抽取」生成带本体锚点的实例候选" /> :
            // 处理状态
            job?.status === 'running' || job?.status === 'queued' ? (
              // 界面元素 div：承载页面结构与交互控件
              <div className="state-box">
                {/* 界面元素 Loading：加载占位 */}
                <Loading text="正在抽取，请稍候…" />
                {/* 表达式/配置：｛job?.progress != null && (，绑定数据与事件 */}
                {job?.progress != null && (
                  // 界面元素 div：承载页面结构与交互控件
                  <div className="text-sm text-muted mt-4">
                    {/* 处理数值工具、总条数 */}
                    已处理 {Number((job.progress as Record<string, unknown>).done ?? 0)} / {Number((job.progress as Record<string, unknown>).total ?? 0)} 段
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            // 处理状态
            ) : job?.status === 'failed' ? (
              // 界面元素 ErrorBox：错误提示框、字符串工具
              <ErrorBox message={job.error ? String(job.error) : '抽取失败'} />
            // 处理错误提示框、加载占位
            ) : results.loading ? <Loading /> : results.error ? <ErrorBox message={results.error} onRetry={results.reload} /> :
            // 处理空态占位
            resultList.length === 0 ? <Empty text="本次未抽取到候选，可尝试术语定向抽取" /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div style={{ maxHeight: 560, overflow: 'auto' }}>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                <table className="data-table">
                  {/* 界面元素 thead：承载页面结构与交互控件 */}
                  <thead><tr>
                    {/* 界面元素 th：承载页面结构与交互控件 */}
                    <th></th><th>#</th><th>要素实例文本</th><th>本体要素</th><th>DM2 组</th><th>本体锚点</th><th>关系码</th><th>领域核对</th><th>置信度</th><th>合规</th>
                  {/* 界面元素 tr：承载页面结构与交互控件 */}
                  </tr></thead>
                  {/* 定义处理逻辑：<tbody>｛resultList.map((r, i) => ｛，封装可复用行为 */}
                  <tbody>{resultList.map((r, i) => {
                    // 声明 p：结构化载荷
                    const p = (r.payload || {}) as Record<string, any>
                    // 声明 dc：保存当前计算或界面状态
                    const dc = p.domainCheck as Record<string, any> | undefined
                    // 返回return (，交付给调用方或渲染层
                    return (
                    // 界面元素 tr：承载页面结构与交互控件
                    <tr key={r.id ?? i}>
                      {/* 定义处理逻辑：<td><input type="checkbox" checked=｛selected.has(r.id)｝ onCh，封装可复用行为 */}
                      <td><input type="checkbox" checked={selected.has(r.id)} onChange={e => {
                        const s = new Set(selected); e.target.checked ? s.add(r.id) : s.delete(r.id); setSelected(s)
                      }} /></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono text-muted">{i + 1}</td>
                      {/* 界面元素 td：中文字段标签映射、运行术语库 */}
                      <td><b>{p.label || r.label || p.text || r.text || '—'}</b> <span className="text-xs text-muted">{p.term || ''}</span></td>
                      {/* 界面元素 td：本体要素类型、本体层级 */}
                      <td><span className="badge badge-info">{p.elementType || p.layer || '—'}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="text-xs">{p.dm2Group || '—'}</td>
                      {/* 界面元素 td：本体节点锚点 */}
                      <td className="mono text-xs">{p.ontology_node_id ? `L1 #${p.ontology_node_id}` : p.standardTermCode || '—'}</td>
                      {/* 界面元素 td：关系 */}
                      <td className="mono text-xs">{p.dm2RelationCode || p.relation?.type || '—'}</td>
                      {/* 界面元素 td：七要素合规校验、状态 */}
                      <td className="text-xs">{dc ? (dc.status === 'conforms' ? '覆盖完整' : dc.status === 'partial' ? '部分覆盖' : '未匹配任务') : '—'}</td>
                      {/* 界面元素 td：置信度 */}
                      <td className="mono">{r.confidence != null ? `${(r.confidence * 100).toFixed(0)}%` : '—'}</td>
                      {/* 界面元素 td：七要素合规校验 */}
                      <td>{r.conforms ? <span className="badge badge-ok">合规</span> : <span className="badge badge-warn">待核</span>}</td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                    )
                  // 处理})}</tbody>
                  })}</tbody>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                </table>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
          {/* 表达式/配置：总条数，绑定数据与事件 */}
          {(results.data?.total ?? 0) > RESULT_LIMIT && (
            // 界面元素 Pagination：分页控件、总条数、分页上限、页码
            <Pagination total={results.data?.total ?? 0} page={resultPage} limit={RESULT_LIMIT} onPage={setResultPage} />
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      ) : (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Tags size={14} style={{ verticalAlign: 'middle' }} /> 参与抽取的术语（勾选；不选则用术语库前 20）</div>
            {/* 表达式/配置：加载占位、空态占位，绑定数据与事件 */}
            {terms.loading ? <Loading /> : allTermSurfaces.length === 0 ? <Empty text="术语库为空，请先在术语对齐中采纳术语" /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
                {/* 遍历处理：｛allTermSurfaces.map((t, i) => (，逐项生成或校验结果 */}
                {allTermSurfaces.map((t, i) => (
                  // 界面元素 button：承载页面结构与交互控件
                  <button key={i} className={`btn btn-sm ${termSel.has(t) ? 'btn-primary' : ''}`}
                    onClick={() => { const s = new Set(termSel); s.has(t) ? s.delete(t) : s.add(t); setTermSel(s) }}>
                    {/* 表达式/配置：｛t｝，绑定数据与事件 */}
                    {t}
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  </button>
                ))}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title">
              {/* 界面元素 Database：承载页面结构与交互控件 */}
              <Database size={14} style={{ verticalAlign: 'middle' }} /> 术语抽取候选（{tResults.length}）
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className="btn btn-sm btn-primary" style={{ float: 'right' }}
                disabled={termJobId === null || tResults.length === 0} onClick={doSaveInstances}>
                {/* 界面元素 CheckCircle2：承载页面结构与交互控件 */}
                <CheckCircle2 size={13} /> 全部保存进知识实例
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：空态占位，绑定数据与事件 */}
            {termJobId === null ? <Empty text="运行术语抽取后查看候选" /> :
              // 处理加载占位、空态占位
              termResults.loading ? <Loading /> : tResults.length === 0 ? <Empty text="未命中术语" /> : (
                // 界面元素 div：承载页面结构与交互控件
                <div style={{ maxHeight: 520, overflow: 'auto' }}>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  <table className="data-table">
                    {/* 界面元素 thead：承载页面结构与交互控件 */}
                    <thead><tr><th>#</th><th>术语</th><th>命中标签</th><th>页</th><th>置信度</th><th>证据</th></tr></thead>
                    {/* 遍历处理：<tbody>｛tResults.map((r, i) => (，逐项生成或校验结果 */}
                    <tbody>{tResults.map((r, i) => (
                      // 界面元素 tr：承载页面结构与交互控件
                      <tr key={i}>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td className="mono text-muted">{i + 1}</td>
                        {/* 界面元素 td：字符串工具、中文字段标签映射 */}
                        <td>{String(r.label ?? '—')}</td>
                        {/* 界面元素 td：字符串工具、运行术语库 */}
                        <td className="text-sm">{String(r.term ?? '—')}</td>
                        {/* 界面元素 td：字符串工具 */}
                        <td className="mono">{String(r.pageNo ?? '—')}</td>
                        {/* 界面元素 td：置信度、数值工具 */}
                        <td className="mono">{r.confidence != null ? `${(Number(r.confidence) * 100).toFixed(0)}%` : '—'}</td>
                        {/* 界面元素 td：字符串工具 */}
                        <td><span className="badge badge-info">锚点 {String(r.evidenceCount ?? 0)}</span></td>
                      {/* 界面元素 tr：承载页面结构与交互控件 */}
                      </tr>
                    // 处理))}</tbody>
                    ))}</tbody>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  </table>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 处理</> */}
        </>
      )}
      {/* 处理</> */}
      </>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
