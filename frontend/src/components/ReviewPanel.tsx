/** 复核队列面板：逐条核对 AI 抽取候选与原文证据，采纳后沉淀为知识实例。
 *  独立页与"要素加工"工作台复用。 */
import { useState } from 'react'
import { ClipboardCheck, Check, X, ChevronLeft, ChevronRight } from 'lucide-react'
import { Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
import { reviewApi } from '@/lib/api'
import { label, clearanceClass } from '@/lib/labels'
import type { ReviewItem } from '@/types/api'

const PAGE_SIZE = 20

export default function ReviewPanel() {
  const toast = useToast()
  const [status, setStatus] = useState<string>('pending')
  const [page, setPage] = useState(1)
  const [busyId, setBusyId] = useState<number | null>(null)

  const queue = useAsync(
    () => reviewApi.queue(status, page, PAGE_SIZE),
    [status, page]
  )

  async function decide(item: ReviewItem, decision: 'approved' | 'rejected') {
    setBusyId(item.id)
    try {
      const res = await reviewApi.decide(item.targetType, item.targetId, decision) as { message?: string; reason?: string }
      toast(res?.message || (decision === 'approved' ? '已采纳并提升为知识实例' : '已拒绝该候选'))
      queue.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setBusyId(null) }
  }

  const items = queue.data?.items || []
  const total = queue.data?.total || 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="stack">
      <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
        <select className="select" style={{ width: 140 }} value={status}
          onChange={e => { setStatus(e.target.value); setPage(1) }}>
          <option value="pending">待复核</option>
          <option value="done">已处理</option>
          <option value="">全部</option>
        </select>
      </div>

      <div className="card">
        <div className="card-title spread">
          <span><ClipboardCheck size={14} style={{ verticalAlign: 'middle' }} /> 待决策（共 {total} 条）</span>
          <span className="text-sm text-muted">第 {page} / {totalPages} 页</span>
        </div>
        {queue.loading ? <Loading text="加载复核队列…" /> :
          queue.error ? <ErrorBox message={queue.error} onRetry={queue.reload} /> :
          items.length === 0 ? <Empty text={status === 'pending' ? '太好了，当前没有待复核候选' : '该状态下暂无记录'} /> : (
            <div className="review-list">
              {items.map(it => (
                <div className="review-card" key={it.id}>
                  <div className="review-card-head spread">
                    <span className="row" style={{ gap: 8 }}>
                      <span className="badge badge-info">{label('targetType', it.targetType)}</span>
                      <span className={`badge ${clearanceClass(it.classification)}`}>{label('classification', it.classification)}</span>
                      {it.conforms === true && <span className="badge badge-ok">校验通过</span>}
                      {it.conforms === false && <span className="badge badge-warn">待核</span>}
                    </span>
                    <span className="text-xs text-muted">#{it.id} · 优先级 {it.priority}</span>
                  </div>

                  <div className="review-body">
                    <div className="review-field">
                      <span className="review-label">候选要素</span>
                      <div className="review-value">{it.label || <span className="text-muted">（无摘要，编号 #{it.targetId}）</span>}</div>
                    </div>
                    {it.evidenceQuote && (
                      <div className="review-field">
                        <span className="review-label">原文证据{it.pageNo ? ` · 第 ${it.pageNo} 页` : ''}</span>
                        <div className="review-quote">“{it.evidenceQuote}”</div>
                      </div>
                    )}
                    <div className="review-meta row" style={{ gap: 16, flexWrap: 'wrap' }}>
                      {it.confidence != null && <span>置信度 <b className="mono">{(it.confidence * 100).toFixed(0)}%</b></span>}
                      {(it.evidenceCount ?? 0) > 0 && <span>证据 <b className="mono">{it.evidenceCount}</b> 处</span>}
                      {it.taskCode && <span className="badge badge-info">任务 ART {it.taskCode}</span>}
                      {it.domainCoverage != null && (
                        <span className={`badge ${it.domainCoverage >= 1 ? 'badge-ok' : 'badge-warn'}`}>
                          领域覆盖 {(it.domainCoverage * 100).toFixed(0)}%
                        </span>
                      )}
                      {(it.missingRoles || []).length > 0 && (
                        <span className="text-xs text-muted">缺：{it.missingRoles?.map(r => label('semanticRole', r)).join('、')}</span>
                      )}
                    </div>
                  </div>

                  <div className="review-actions row">
                    {it.status === 'done' ? (
                      <span className="text-sm text-muted"><Check size={13} /> 已处理，无需操作</span>
                    ) : (
                      <>
                        <AsyncButton className="btn btn-sm btn-primary" busyText="采纳中…"
                          disabled={busyId !== null && busyId !== it.id}
                          onRun={() => decide(it, 'approved')} icon={<Check size={13} />}>
                          采纳为实例
                        </AsyncButton>
                        <AsyncButton className="btn btn-sm btn-danger" busyText="拒绝中…"
                          disabled={busyId !== null && busyId !== it.id}
                          onRun={() => decide(it, 'rejected')} icon={<X size={13} />}>
                          拒绝
                        </AsyncButton>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )
        }

        {totalPages > 1 && (
          <div className="pager spread" style={{ marginTop: 12 }}>
            <button className="btn btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>
              <ChevronLeft size={13} /> 上一页
            </button>
            <span className="text-sm text-muted">共 {total} 条</span>
            <button className="btn btn-sm" disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>
              下一页 <ChevronRight size={13} />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
