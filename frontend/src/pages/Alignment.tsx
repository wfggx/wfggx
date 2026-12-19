import { useState } from 'react'
import { GitMerge, Sparkles, Check, X, Filter } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast } from '@/components/ui'
import { alignmentApi, documentsApi } from '@/lib/api'
import type { AlignmentItem } from '@/types/api'

const MATCH_LABEL: Record<string, string> = {
  existing: '已存在术语',
  synonym_acronym: '同义/缩写',
  new: '新术语（待建）',
  conflict: '多义冲突（待裁）',
  domain_extension: '领域扩展',
}
const MATCH_CLASS: Record<string, string> = {
  existing: 'badge-ok', synonym_acronym: 'badge-info', new: 'badge-warn',
  conflict: 'badge-danger', domain_extension: 'badge-info',
}
const DECISION_LABEL: Record<string, string> = {
  approved: '已采纳', accepted: '已采纳', rejected: '已拒绝', pending: '待裁定',
}

export default function Alignment() {
  const toast = useToast()
  const docs = useAsync(() => documentsApi.list(), [])
  const [docId, setDocId] = useState<number | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const [matchType, setMatchType] = useState('')
  const [decision, setDecision] = useState('')

  const items = useAsync(
    () => docId
      ? alignmentApi.list(docId, {
          page, limit,
          ...(matchType ? { match_type: matchType } : {}),
          ...(decision ? { decision } : {}),
        })
      : Promise.resolve({ items: [] as AlignmentItem[], total: 0 }),
    [docId, page, limit, matchType, decision]
  )

  async function doAnalyze() {
    if (!docId) { toast('请先选择文档', 'error'); return }
    setAnalyzing(true)
    try {
      await alignmentApi.analyze(docId)
      toast('术语对齐分析完成')
      setPage(1)
      items.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setAnalyzing(false) }
  }

  async function doDecide(id: number, value: string) {
    try {
      await alignmentApi.decide(id, value)
      toast(value === 'approved' ? '已采纳为领域术语' : '已拒绝该候选')
      items.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const docList = docs.data?.items || []
  const rows = items.data?.items || []

  return (
    <div className="stack">
      <PageHead title="术语对齐" desc="将文档术语与本体标准术语对齐，五分类识别后人工裁定" />
      <div className="card">
        <div className="form-row">
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            <label className="field-label">选择文档</label>
            <select className="select" value={docId ?? ''} onChange={e => {
              setDocId(Number(e.target.value) || null); setPage(1)
            }}>
              <option value="">— 请选择 —</option>
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
          </div>
          <button className="btn btn-primary" onClick={doAnalyze} disabled={analyzing || !docId}>
            <Sparkles size={14} /> {analyzing ? '分析中…' : '分析对齐'}
          </button>
        </div>
        <div className="form-row mt-4">
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            <label className="field-label"><Filter size={12} /> 对齐分类</label>
            <select className="select" value={matchType} onChange={e => { setMatchType(e.target.value); setPage(1) }}>
              <option value="">全部分类</option>
              {Object.entries(MATCH_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 130, margin: 0 }}>
            <label className="field-label">裁定状态</label>
            <select className="select" value={decision} onChange={e => { setDecision(e.target.value); setPage(1) }}>
              <option value="">全部状态</option>
              <option value="pending">待裁定</option>
              <option value="approved">已采纳</option>
              <option value="rejected">已拒绝</option>
            </select>
          </div>
          <button className="btn" onClick={() => { setMatchType(''); setDecision(''); setPage(1) }}>清除筛选</button>
          <span className="text-sm text-muted">共 {items.data?.total ?? 0} 条候选</span>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><GitMerge size={14} style={{ verticalAlign: 'middle' }} /> 对齐候选</div>
        {docId === null ? <Empty text="请选择文档以查看对齐候选" /> :
          items.loading ? <Loading /> : items.error ? <ErrorBox message={items.error} onRetry={items.reload} /> :
          rows.length === 0 ? <Empty text="暂无候选，可点击「分析对齐」生成" /> : (
            <>
              <div style={{ overflow: 'auto', maxHeight: 620 }}>
                <table className="data-table">
                  <thead><tr>
                    <th>#</th><th>文档术语（surface）</th><th>对齐候选</th><th>分类</th>
                    <th>页码</th><th>置信度</th><th>裁定</th><th>操作</th>
                  </tr></thead>
                  <tbody>
                    {rows.map((it, i) => {
                      const candidate = it.targetCanonical
                        ? `${it.targetCanonical}${it.targetLabelEn ? `（${it.targetLabelEn}）` : ''}`
                        : MATCH_LABEL[it.matchType] || '—'
                      const detail = it.targetDefinition || it.targetCanonical || candidate
                      return (
                        <tr key={it.id ?? i}>
                          <td className="mono text-muted">{(page - 1) * limit + i + 1}</td>
                          <td><b>{it.surface}</b></td>
                          <td title={detail}>{candidate}</td>
                          <td><span className={`badge ${MATCH_CLASS[it.matchType] || ''}`}>
                            {MATCH_LABEL[it.matchType] || it.matchType}
                          </span></td>
                          <td className="mono">{it.pageNo ?? '—'}</td>
                          <td className="mono">
                            {it.confidence != null ? `${(it.confidence * 100).toFixed(0)}%` : '—'}
                            {it.needsReview && <span className="badge badge-warn" style={{ marginLeft: 6 }}>需复核</span>}
                          </td>
                          <td><span className={`badge ${it.decision === 'approved' ? 'badge-ok'
                            : it.decision === 'rejected' ? 'badge-warn' : ''}`}>
                            {DECISION_LABEL[it.decision || 'pending'] || it.decision}
                          </span></td>
                          <td>
                            <div className="row">
                              <AsyncButton className="btn btn-sm" busyText="处理中…"
                                disabled={Boolean(it.decision && it.decision !== 'pending')}
                                onRun={() => doDecide(it.id, 'approved')}
                                icon={<Check size={13} />}>采纳</AsyncButton>
                              <AsyncButton className="btn btn-sm btn-danger" busyText="处理中…"
                                disabled={Boolean(it.decision && it.decision !== 'pending')}
                                onRun={() => doDecide(it.id, 'rejected')}
                                icon={<X size={13} />}>拒绝</AsyncButton>
                            </div>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
              <Pagination total={items.data?.total} page={page} limit={limit}
                onPage={setPage} onLimit={n => { setLimit(n); setPage(1) }} />
            </>
          )}
      </div>
    </div>
  )
}
