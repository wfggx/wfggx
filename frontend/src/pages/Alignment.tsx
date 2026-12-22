// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { GitMerge, Sparkles, Check, X, Filter } from 'lucide，供本文件使用
import { GitMerge, Sparkles, Check, X, Filter } from 'lucide-react'
// 模块依赖：异步提交按钮、分页控件、异步数据加载、消息提示、页面标题栏，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { alignmentApi, documentsApi } from '@/lib/api'
// 模块依赖：后端接口客户端，供本文件使用
import type { AlignmentItem } from '@/types/api'

// 处理const MATCH_LABEL: Record<string, string> = {
const MATCH_LABEL: Record<string, string> = {
  // 处理existing: '已存在术语',
  existing: '已存在术语',
  // 处理synonym_acronym: '同义/缩写',
  synonym_acronym: '同义/缩写',
  // 处理new: '新术语（待建）',
  new: '新术语（待建）',
  // 处理冲突检测
  conflict: '多义冲突（待裁）',
  // 处理domain_extension: '领域扩展',
  domain_extension: '领域扩展',
}
// 处理const MATCH_CLASS: Record<string, string> = {
const MATCH_CLASS: Record<string, string> = {
  // 处理existing: 'badge-ok', synonym_acronym: 'badge-info', new: 'badge
  existing: 'badge-ok', synonym_acronym: 'badge-info', new: 'badge-warn',
  // 处理冲突检测
  conflict: 'badge-danger', domain_extension: 'badge-info',
}
// 处理const DECISION_LABEL: Record<string, string> = {
const DECISION_LABEL: Record<string, string> = {
  // 处理approved: '已采纳', accepted: '已采纳', rejected: '已拒绝', pending: '待裁定
  approved: '已采纳', accepted: '已采纳', rejected: '已拒绝', pending: '待裁定',
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Alignment() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const docs = useAsync(() => documentsApi.list(), [])
  // 组件状态：状态变化触发界面重绘
  const [docId, setDocId] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [analyzing, setAnalyzing] = useState(false)
  // 组件状态：页码，状态变化触发界面重绘
  const [page, setPage] = useState(1)
  // 组件状态：分页上限，状态变化触发界面重绘
  const [limit, setLimit] = useState(20)
  // 组件状态：状态变化触发界面重绘
  const [matchType, setMatchType] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [decision, setDecision] = useState('')

  // 异步加载数据：异步数据加载、数据条目，依赖变化时重新请求后端
  const items = useAsync(
    // 处理() => docId
    () => docId
      // 处理? alignmentApi.list(docId, {
      ? alignmentApi.list(docId, {
          // 处理分页上限、页码
          page, limit,
          // 处理...(matchType ? { match_type: matchType } : {}),
          ...(matchType ? { match_type: matchType } : {}),
          // 处理...(decision ? { decision } : {}),
          ...(decision ? { decision } : {}),
        })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as AlignmentItem[], total: 0 }),
    // 处理分页上限、页码
    [docId, page, limit, matchType, decision]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doAnalyze() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!docId) { toast('请先选择文档', 'error'); return }
    // 处理setAnalyzing(true)
    setAnalyzing(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await alignmentApi.analyze(docId)，获取或写入真实数据
      await alignmentApi.analyze(docId)
      // 处理轻提示
      toast('术语对齐分析完成')
      // 处理setPage(1)
      setPage(1)
      // 处理数据条目
      items.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setAnalyzing(false) }
    finally { setAnalyzing(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doDecide(id: number, value: string) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await alignmentApi.decide(id, value)，获取或写入真实数据
      await alignmentApi.decide(id, value)
      // 处理轻提示
      toast(value === 'approved' ? '已采纳为领域术语' : '已拒绝该候选')
      // 处理数据条目
      items.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 docList：数据条目
  const docList = docs.data?.items || []
  // 声明 rows：数据条目
  const rows = items.data?.items || []

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="术语对齐" desc="将文档术语与本体标准术语对齐，五分类识别后人工裁定" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">选择文档</label>
            {/* 定义处理逻辑：<select className="select" value=｛docId ?? ''｝ onChange=｛e =，封装可复用行为 */}
            <select className="select" value={docId ?? ''} onChange={e => {
              setDocId(Number(e.target.value) || null); setPage(1)
            }}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">— 请选择 —</option>
              {/* 遍历处理：标题，逐项生成或校验结果 */}
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-primary" onClick={doAnalyze} disabled={analyzing || !docId}>
            {/* 界面元素 Sparkles：承载页面结构与交互控件 */}
            <Sparkles size={14} /> {analyzing ? '分析中…' : '分析对齐'}
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row mt-4">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label"><Filter size={12} /> 对齐分类</label>
            {/* 定义处理逻辑：<select className="select" value=｛matchType｝ onChange=｛e => ，封装可复用行为 */}
            <select className="select" value={matchType} onChange={e => { setMatchType(e.target.value); setPage(1) }}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部分类</option>
              {/* 遍历处理：对象工具，逐项生成或校验结果 */}
              {Object.entries(MATCH_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">裁定状态</label>
            {/* 定义处理逻辑：<select className="select" value=｛decision｝ onChange=｛e => ｛，封装可复用行为 */}
            <select className="select" value={decision} onChange={e => { setDecision(e.target.value); setPage(1) }}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部状态</option>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="pending">待裁定</option>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="approved">已采纳</option>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="rejected">已拒绝</option>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 定义处理逻辑：<button className="btn" onClick=｛() => ｛ setMatchType(''); s，封装可复用行为 */}
          <button className="btn" onClick={() => { setMatchType(''); setDecision(''); setPage(1) }}>清除筛选</button>
          {/* 界面元素 span：数据条目、总条数 */}
          <span className="text-sm text-muted">共 {items.data?.total ?? 0} 条候选</span>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><GitMerge size={14} style={{ verticalAlign: 'middle' }} /> 对齐候选</div>
        {/* 表达式/配置：空态占位，绑定数据与事件 */}
        {docId === null ? <Empty text="请选择文档以查看对齐候选" /> :
          // 处理错误提示框、加载占位、数据条目
          items.loading ? <Loading /> : items.error ? <ErrorBox message={items.error} onRetry={items.reload} /> :
          // 处理空态占位
          rows.length === 0 ? <Empty text="暂无候选，可点击「分析对齐」生成" /> : (
            // 处理<>
            <>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div style={{ overflow: 'auto', maxHeight: 620 }}>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                <table className="data-table">
                  {/* 界面元素 thead：承载页面结构与交互控件 */}
                  <thead><tr>
                    {/* 界面元素 th：承载页面结构与交互控件 */}
                    <th>#</th><th>文档术语（surface）</th><th>对齐候选</th><th>分类</th>
                    {/* 界面元素 th：承载页面结构与交互控件 */}
                    <th>页码</th><th>置信度</th><th>裁定</th><th>操作</th>
                  {/* 界面元素 tr：承载页面结构与交互控件 */}
                  </tr></thead>
                  {/* 界面元素 tbody：承载页面结构与交互控件 */}
                  <tbody>
                    {/* 定义处理逻辑：｛rows.map((it, i) => ｛，封装可复用行为 */}
                    {rows.map((it, i) => {
                      // 声明 candidate：保存当前计算或界面状态
                      const candidate = it.targetCanonical
                        // 处理? `${it.targetCanonical}${it.targetLabelEn ? `（${it.targetLabelE
                        ? `${it.targetCanonical}${it.targetLabelEn ? `（${it.targetLabelEn}）` : ''}`
                        // 处理: MATCH_LABEL[it.matchType] || '—'
                        : MATCH_LABEL[it.matchType] || '—'
                      // 声明 detail：保存当前计算或界面状态
                      const detail = it.targetDefinition || it.targetCanonical || candidate
                      // 返回return (，交付给调用方或渲染层
                      return (
                        // 界面元素 tr：承载页面结构与交互控件
                        <tr key={it.id ?? i}>
                          {/* 界面元素 td：分页上限、页码 */}
                          <td className="mono text-muted">{(page - 1) * limit + i + 1}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td><b>{it.surface}</b></td>
                          {/* 界面元素 td：标题 */}
                          <td title={detail}>{candidate}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td><span className={`badge ${MATCH_CLASS[it.matchType] || ''}`}>
                            {/* 表达式/配置：｛MATCH_LABEL[it.matchType] || it.matchType｝，绑定数据与事件 */}
                            {MATCH_LABEL[it.matchType] || it.matchType}
                          {/* 界面元素 span：承载页面结构与交互控件 */}
                          </span></td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td className="mono">{it.pageNo ?? '—'}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td className="mono">
                            {/* 表达式/配置：置信度，绑定数据与事件 */}
                            {it.confidence != null ? `${(it.confidence * 100).toFixed(0)}%` : '—'}
                            {/* 表达式/配置：｛it.needsReview && <span className="badge badge-warn" style=，绑定数据与事件 */}
                            {it.needsReview && <span className="badge badge-warn" style={{ marginLeft: 6 }}>需复核</span>}
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          </td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td><span className={`badge ${it.decision === 'approved' ? 'badge-ok'
                            : it.decision === 'rejected' ? 'badge-warn' : ''}`}>
                            {/* 表达式/配置：｛DECISION_LABEL[it.decision || 'pending'] || it.decision｝，绑定数据与事件 */}
                            {DECISION_LABEL[it.decision || 'pending'] || it.decision}
                          {/* 界面元素 span：承载页面结构与交互控件 */}
                          </span></td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td>
                            {/* 界面元素 div：承载页面结构与交互控件 */}
                            <div className="row">
                              {/* 界面元素 AsyncButton：异步提交按钮 */}
                              <AsyncButton className="btn btn-sm" busyText="处理中…"
                                disabled={Boolean(it.decision && it.decision !== 'pending')}
                                onRun={() => doDecide(it.id, 'approved')}
                                icon={<Check size={13} />}>采纳</AsyncButton>
                              {/* 界面元素 AsyncButton：异步提交按钮 */}
                              <AsyncButton className="btn btn-sm btn-danger" busyText="处理中…"
                                disabled={Boolean(it.decision && it.decision !== 'pending')}
                                onRun={() => doDecide(it.id, 'rejected')}
                                icon={<X size={13} />}>拒绝</AsyncButton>
                            {/* 界面元素 div：承载页面结构与交互控件 */}
                            </div>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          </td>
                        {/* 界面元素 tr：承载页面结构与交互控件 */}
                        </tr>
                      )
                    })}
                  {/* 界面元素 tbody：承载页面结构与交互控件 */}
                  </tbody>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                </table>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 Pagination：分页控件、数据条目、总条数、分页上限、页码 */}
              <Pagination total={items.data?.total} page={page} limit={limit}
                onPage={setPage} onLimit={n => { setLimit(n); setPage(1) }} />
            {/* 处理</> */}
            </>
          )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
