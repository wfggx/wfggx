/** 复核队列面板：逐条核对 AI 抽取候选与原文证据，采纳后沉淀为知识实例。
 *  独立页与"要素加工"工作台复用。 */
// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { ClipboardCheck, Check, X, ChevronLeft, ChevronRight，供本文件使用
import { ClipboardCheck, Check, X, ChevronLeft, ChevronRight } from 'lucide-react'
// 模块依赖：异步提交按钮、异步数据加载、消息提示、错误提示框、加载占位，供本文件使用
import { Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { reviewApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label, clearanceClass } from '@/lib/labels'
// 模块依赖：后端接口客户端，供本文件使用
import type { ReviewItem } from '@/types/api'

// 声明 PAGE_SIZE：保存当前计算或界面状态
const PAGE_SIZE = 20

// 模块依赖：函数要素、导出，供本文件使用
export default function ReviewPanel() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：状态，状态变化触发界面重绘
  const [status, setStatus] = useState<string>('pending')
  // 组件状态：页码，状态变化触发界面重绘
  const [page, setPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [busyId, setBusyId] = useState<number | null>(null)

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const queue = useAsync(
    // 处理状态、页码
    () => reviewApi.queue(status, page, PAGE_SIZE),
    // 处理状态、页码
    [status, page]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  async function decide(item: ReviewItem, decision: 'approved' | 'rejected') {
    // 处理setBusyId(item.id)
    setBusyId(item.id)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：保存当前计算或界面状态
      const res = await reviewApi.decide(item.targetType, item.targetId, decision) as { message?: string; reason?: string }
      // 处理轻提示
      toast(res?.message || (decision === 'approved' ? '已采纳并提升为知识实例' : '已拒绝该候选'))
      // 处理queue.reload()
      queue.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setBusyId(null) }
    finally { setBusyId(null) }
  }

  // 声明 数据条目：数据条目
  const items = queue.data?.items || []
  // 声明 总条数：总条数
  const total = queue.data?.total || 0
  // 声明 totalPages：总条数、数学计算
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
        {/* 界面元素 select：状态 */}
        <select className="select" style={{ width: 140 }} value={status}
          onChange={e => { setStatus(e.target.value); setPage(1) }}>
          {/* 界面元素 option：承载页面结构与交互控件 */}
          <option value="pending">待复核</option>
          {/* 界面元素 option：承载页面结构与交互控件 */}
          <option value="done">已处理</option>
          {/* 界面元素 option：承载页面结构与交互控件 */}
          <option value="">全部</option>
        {/* 界面元素 select：承载页面结构与交互控件 */}
        </select>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title spread">
          {/* 界面元素 span：总条数 */}
          <span><ClipboardCheck size={14} style={{ verticalAlign: 'middle' }} /> 待决策（共 {total} 条）</span>
          {/* 界面元素 span：页码 */}
          <span className="text-sm text-muted">第 {page} / {totalPages} 页</span>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 表达式/配置：加载占位，绑定数据与事件 */}
        {queue.loading ? <Loading text="加载复核队列…" /> :
          // 处理错误提示框
          queue.error ? <ErrorBox message={queue.error} onRetry={queue.reload} /> :
          // 处理状态、数据条目、空态占位
          items.length === 0 ? <Empty text={status === 'pending' ? '太好了，当前没有待复核候选' : '该状态下暂无记录'} /> : (
            // 界面元素 div：复核
            <div className="review-list">
              {/* 遍历处理：数据条目，逐项生成或校验结果 */}
              {items.map(it => (
                // 界面元素 div：复核
                <div className="review-card" key={it.id}>
                  {/* 界面元素 div：复核 */}
                  <div className="review-card-head spread">
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="row" style={{ gap: 8 }}>
                      {/* 界面元素 span：中文字段标签映射 */}
                      <span className="badge badge-info">{label('targetType', it.targetType)}</span>
                      {/* 界面元素 span：密级、中文字段标签映射 */}
                      <span className={`badge ${clearanceClass(it.classification)}`}>{label('classification', it.classification)}</span>
                      {/* 表达式/配置：七要素合规校验，绑定数据与事件 */}
                      {it.conforms === true && <span className="badge badge-ok">校验通过</span>}
                      {/* 表达式/配置：七要素合规校验，绑定数据与事件 */}
                      {it.conforms === false && <span className="badge badge-warn">待核</span>}
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    </span>
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="text-xs text-muted">#{it.id} · 优先级 {it.priority}</span>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>

                  {/* 界面元素 div：复核、请求体 */}
                  <div className="review-body">
                    {/* 界面元素 div：复核 */}
                    <div className="review-field">
                      {/* 界面元素 span：复核、中文字段标签映射 */}
                      <span className="review-label">候选要素</span>
                      {/* 界面元素 div：复核、中文字段标签映射 */}
                      <div className="review-value">{it.label || <span className="text-muted">（无摘要，编号 #{it.targetId}）</span>}</div>
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                    {/* 表达式/配置：｛it.evidenceQuote && (，绑定数据与事件 */}
                    {it.evidenceQuote && (
                      // 界面元素 div：复核
                      <div className="review-field">
                        {/* 界面元素 span：复核、中文字段标签映射 */}
                        <span className="review-label">原文证据{it.pageNo ? ` · 第 ${it.pageNo} 页` : ''}</span>
                        {/* 界面元素 div：复核 */}
                        <div className="review-quote">“{it.evidenceQuote}”</div>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                    )}
                    {/* 界面元素 div：复核 */}
                    <div className="review-meta row" style={{ gap: 16, flexWrap: 'wrap' }}>
                      {/* 表达式/配置：置信度，绑定数据与事件 */}
                      {it.confidence != null && <span>置信度 <b className="mono">{(it.confidence * 100).toFixed(0)}%</b></span>}
                      {/* 表达式/配置：｛(it.evidenceCount ?? 0) > 0 && <span>证据 <b className="mono"，绑定数据与事件 */}
                      {(it.evidenceCount ?? 0) > 0 && <span>证据 <b className="mono">{it.evidenceCount}</b> 处</span>}
                      {/* 表达式/配置：｛it.taskCode && <span className="badge badge-info">任务 ART ｛i，绑定数据与事件 */}
                      {it.taskCode && <span className="badge badge-info">任务 ART {it.taskCode}</span>}
                      {/* 表达式/配置：｛it.domainCoverage != null && (，绑定数据与事件 */}
                      {it.domainCoverage != null && (
                        // 界面元素 span：承载页面结构与交互控件
                        <span className={`badge ${it.domainCoverage >= 1 ? 'badge-ok' : 'badge-warn'}`}>
                          {/* 处理领域覆盖 ｛(it.domainCoverage * 100).toFixed(0)｝% */}
                          领域覆盖 {(it.domainCoverage * 100).toFixed(0)}%
                        {/* 界面元素 span：承载页面结构与交互控件 */}
                        </span>
                      )}
                      {/* 表达式/配置：｛(it.missingRoles || []).length > 0 && (，绑定数据与事件 */}
                      {(it.missingRoles || []).length > 0 && (
                        // 遍历处理：中文字段标签映射，逐项生成或校验结果
                        <span className="text-xs text-muted">缺：{it.missingRoles?.map(r => label('semanticRole', r)).join('、')}</span>
                      )}
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>

                  {/* 界面元素 div：复核 */}
                  <div className="review-actions row">
                    {/* 表达式/配置：状态，绑定数据与事件 */}
                    {it.status === 'done' ? (
                      // 界面元素 span：承载页面结构与交互控件
                      <span className="text-sm text-muted"><Check size={13} /> 已处理，无需操作</span>
                    ) : (
                      // 处理<>
                      <>
                        {/* 界面元素 AsyncButton：异步提交按钮 */}
                        <AsyncButton className="btn btn-sm btn-primary" busyText="采纳中…"
                          disabled={busyId !== null && busyId !== it.id}
                          onRun={() => decide(it, 'approved')} icon={<Check size={13} />}>
                          采纳为实例
                        {/* 界面元素 AsyncButton：异步提交按钮 */}
                        </AsyncButton>
                        {/* 界面元素 AsyncButton：异步提交按钮 */}
                        <AsyncButton className="btn btn-sm btn-danger" busyText="拒绝中…"
                          disabled={busyId !== null && busyId !== it.id}
                          onRun={() => decide(it, 'rejected')} icon={<X size={13} />}>
                          拒绝
                        {/* 界面元素 AsyncButton：异步提交按钮 */}
                        </AsyncButton>
                      {/* 处理</> */}
                      </>
                    )}
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )
        }

        {/* 表达式/配置：｛totalPages > 1 && (，绑定数据与事件 */}
        {totalPages > 1 && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="pager spread" style={{ marginTop: 12 }}>
            {/* 界面元素 button：页码 */}
            <button className="btn btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>
              {/* 界面元素 ChevronLeft：承载页面结构与交互控件 */}
              <ChevronLeft size={13} /> 上一页
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
            {/* 界面元素 span：总条数 */}
            <span className="text-sm text-muted">共 {total} 条</span>
            {/* 界面元素 button：页码 */}
            <button className="btn btn-sm" disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>
              {/* 处理下一页 <ChevronRight size=｛13｝ /> */}
              下一页 <ChevronRight size={13} />
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
