import { useState } from 'react'
import { GitMerge, Sparkles, Check, X } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, useAsync, useToast } from '@/components/ui'
import { alignmentApi, documentsApi } from '@/lib/api'
import type { AlignmentItem } from '@/types/api'

export default function Alignment() {
  const toast = useToast()
  const docs = useAsync(() => documentsApi.list(), [])
  const [docId, setDocId] = useState<number | null>(null)
  const [analyzing, setAnalyzing] = useState(false)

  const items = useAsync(
    () => docId ? alignmentApi.list(docId) : Promise.resolve({ items: [] as AlignmentItem[] }),
    [docId]
  )

  async function doAnalyze() {
    if (!docId) { toast('请先选择文档', 'error'); return }
    setAnalyzing(true)
    try {
      await alignmentApi.analyze(docId)
      toast('术语对齐分析完成')
      items.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setAnalyzing(false) }
  }

  async function decide(id: number, decision: string) {
    try {
      await alignmentApi.decide(id, decision)
      toast(`已${decision === 'accepted' ? '采纳' : '拒绝'}`)
      items.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const docList = docs.data?.items || []

  return (
    <div className="stack">
      <PageHead title="术语对齐" desc="将文档术语与本体标准术语对齐，五分类识别后人工裁定" />
      <div className="card">
        <div className="form-row">
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            <label className="field-label">选择文档</label>
            <select className="select" value={docId ?? ''} onChange={e => setDocId(Number(e.target.value) || null)}>
              <option value="">— 请选择 —</option>
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
          </div>
          <button className="btn btn-primary" onClick={doAnalyze} disabled={analyzing || !docId}>
            <Sparkles size={14} /> {analyzing ? '分析中…' : '分析对齐'}
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><GitMerge size={14} style={{ verticalAlign: 'middle' }} /> 对齐候选</div>
        {docId === null ? <Empty text="请选择文档以查看对齐候选" /> :
          items.loading ? <Loading /> : items.error ? <ErrorBox message={items.error} onRetry={items.reload} /> :
          (items.data?.items || []).length === 0 ? <Empty text="暂无候选，可点击「分析对齐」生成" /> : (
            <table className="data-table">
              <thead><tr><th>#</th><th>术语</th><th>候选</th><th>置信度</th><th>裁定</th><th>操作</th></tr></thead>
              <tbody>
                {(items.data?.items || []).map((it, i) => (
                  <tr key={it.id ?? i}>
                    <td className="mono text-muted">{i + 1}</td>
                    <td>{it.term ?? '—'}</td>
                    <td>{it.candidate ?? '—'}</td>
                    <td className="mono">{it.confidence != null ? `${(it.confidence * 100).toFixed(0)}%` : '—'}</td>
                    <td>
                      {it.decision
                        ? <span className={`badge ${it.decision === 'accepted' ? 'badge-ok' : 'badge-warn'}`}>{it.decision === 'accepted' ? '已采纳' : it.decision === 'rejected' ? '已拒绝' : it.decision}</span>
                        : <span className="badge">待裁定</span>}
                    </td>
                    <td>
                      <div className="row">
                        <AsyncButton className="btn btn-sm" busyText="处理中…" title="采纳"
                          disabled={Boolean(it.decision)} onRun={() => decide(it.id, 'accepted')} icon={<Check size={13} />}>采纳</AsyncButton>
                        <AsyncButton className="btn btn-sm btn-danger" busyText="处理中…" title="拒绝"
                          disabled={Boolean(it.decision)} onRun={() => decide(it.id, 'rejected')} icon={<X size={13} />}>拒绝</AsyncButton>
                      </div>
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
