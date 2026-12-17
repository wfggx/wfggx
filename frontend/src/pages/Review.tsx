import { useState } from 'react'
import { ClipboardCheck, Check, X, RotateCcw } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { reviewApi } from '@/lib/api'
import type { ReviewItem } from '@/types/api'

export default function Review() {
  const toast = useToast()
  const [status, setStatus] = useState<string>('pending')
  const queue = useAsync(() => reviewApi.queue(status), [status])

  async function decide(item: ReviewItem, decision: string) {
    try {
      await reviewApi.decide(item.targetType, item.targetId, decision)
      toast(`已${decision === 'approved' ? '采纳' : decision === 'rejected' ? '拒绝' : '处理'}`)
      queue.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const items = queue.data?.items || []

  return (
    <div className="stack">
      <PageHead
        title="复核队列"
        desc="人工复核 AI 抽取候选，采纳后提升为正式知识实例"
        actions={
          <select className="select" style={{ width: 140 }} value={status} onChange={e => setStatus(e.target.value)}>
            <option value="pending">待复核</option>
            <option value="done">已处理</option>
            <option value="">全部</option>
          </select>
        }
      />
      <div className="card">
        <div className="card-title"><ClipboardCheck size={14} style={{ verticalAlign: 'middle' }} /> 队列（{items.length}）</div>
        {queue.loading ? <Loading /> : queue.error ? <ErrorBox message={queue.error} onRetry={queue.reload} /> :
          items.length === 0 ? <Empty text="当前没有待复核项" /> : (
            <table className="data-table">
              <thead><tr><th>#</th><th>目标类型</th><th>目标 ID</th><th>优先级</th><th>密级</th><th>状态</th><th>操作</th></tr></thead>
              <tbody>
                {items.map(it => (
                  <tr key={it.id}>
                    <td className="mono text-muted">{it.id}</td>
                    <td><span className="badge">{it.targetType}</span></td>
                    <td className="mono">#{it.targetId}</td>
                    <td className="mono">{it.priority}</td>
                    <td><span className="badge badge-info">{it.classification}</span></td>
                    <td><span className={`badge ${it.status === 'done' ? 'badge-ok' : 'badge-warn'}`}>{it.status}</span></td>
                    <td>
                      {it.status !== 'done' ? (
                        <div className="row">
                          <button className="btn btn-sm" title="采纳" onClick={() => decide(it, 'approved')}><Check size={13} /></button>
                          <button className="btn btn-sm btn-danger" title="拒绝" onClick={() => decide(it, 'rejected')}><X size={13} /></button>
                        </div>
                      ) : <RotateCcw size={14} className="text-muted" />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </div>
  )
}
