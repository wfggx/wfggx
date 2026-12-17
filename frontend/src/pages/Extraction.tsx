import { useState } from 'react'
import { ScanSearch, Play } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { documentsApi, extractionApi } from '@/lib/api'
import type { ExtractionResult, DocumentItem } from '@/types/api'

export default function Extraction() {
  const toast = useToast()
  const docs = useAsync(() => documentsApi.list(), [])
  const [docId, setDocId] = useState<number | null>(null)
  const [jobId, setJobId] = useState<number | null>(null)
  const [running, setRunning] = useState(false)

  const results = useAsync(
    () => jobId ? extractionApi.results(jobId) : Promise.resolve({ items: [] as ExtractionResult[] }),
    [jobId]
  )

  async function runJob() {
    if (!docId) { toast('请先选择文档', 'error'); return }
    setRunning(true)
    try {
      const detail = await documentsApi.get(docId) as DocumentItem & { versionId?: number }
      const vid = detail.versionId || 1
      const job = await extractionApi.createJob(docId, vid)
      setJobId(job.id ?? (job as unknown as number))
      toast('抽取任务已创建')
      results.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setRunning(false) }
  }

  const docList = docs.data?.items || []
  const resultList = results.data?.items || []

  return (
    <div className="stack">
      <PageHead title="要素抽取" desc="AI 三通道抽取要素，经闸门校验后进入复核队列" />
      <div className="card">
        <div className="form-row">
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            <label className="field-label">选择文档</label>
            <select className="select" value={docId ?? ''} onChange={e => setDocId(Number(e.target.value) || null)}>
              <option value="">— 请选择 —</option>
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
          </div>
          <button className="btn btn-primary" onClick={runJob} disabled={running || !docId}>
            <Play size={14} /> {running ? '提交中…' : '启动抽取'}
          </button>
        </div>
        {jobId !== null && <div className="text-sm text-muted mt-4">当前任务：<span className="mono">#{jobId}</span></div>}
      </div>

      <div className="card">
        <div className="card-title"><ScanSearch size={14} style={{ verticalAlign: 'middle' }} /> 抽取结果（{resultList.length}）</div>
        {jobId === null ? <Empty text="启动抽取任务后查看结果" /> :
          results.loading ? <Loading /> : results.error ? <ErrorBox message={results.error} onRetry={results.reload} /> :
          resultList.length === 0 ? <Empty text="暂无抽取结果" /> : (
            <table className="data-table">
              <thead><tr><th>#</th><th>要素文本</th><th>来源通道</th><th>置信度</th><th>合规</th></tr></thead>
              <tbody>
                {resultList.map((r, i) => (
                  <tr key={r.id ?? i}>
                    <td className="mono text-muted">{i + 1}</td>
                    <td>{r.label || r.text || '—'}</td>
                    <td><span className="badge badge-info">{r.sourceChannel || '—'}</span></td>
                    <td className="mono">{r.confidence != null ? `${(r.confidence * 100).toFixed(0)}%` : '—'}</td>
                    <td>{r.conforms === 1 ? <span className="badge badge-ok">合规</span> : <span className="badge badge-warn">待核</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </div>
  )
}
