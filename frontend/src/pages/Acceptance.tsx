import { ShieldCheck, CheckCircle2, XCircle, ChevronRight } from 'lucide-react'
import { PageHead, Loading, ErrorBox, useAsync } from '@/components/ui'
import { acceptanceApi } from '@/lib/api'

export default function Acceptance() {
  const report = useAsync(() => acceptanceApi.report(), [])
  const stages = useAsync(() => acceptanceApi.stages(), [])

  const err = report.error || stages.error
  if (err) return <><PageHead title="上线验收" /><ErrorBox message={err} onRetry={() => { report.reload(); stages.reload() }} /></>
  if (!report.data) return <Loading />

  const r = report.data
  const isGO = r.goNoGo === 'GO'

  return (
    <div className="stack">
      <PageHead title="上线验收" desc="Go / No-Go 门禁：种子断言、八段数据、证据追溯、四维完整率、验证数据零残留" />

      <div className="card" style={{ borderLeft: `4px solid ${isGO ? 'var(--color-success)' : 'var(--color-warn)'}` }}>
        <div className="spread">
          <div className="row">
            {isGO ? <CheckCircle2 size={28} color="var(--color-success)" /> : <XCircle size={28} color="var(--color-warn)" />}
            <div>
              <div style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-3xl)', fontWeight: 590 }}>
                {r.goNoGo}
              </div>
              <div className="text-sm text-muted">通过 {r.passed} / {r.total} 项门禁</div>
            </div>
          </div>
          <div className="progress-track" style={{ width: 200 }}>
            <div className={`progress-fill${isGO ? ' ok' : ''}`} style={{ width: `${(r.passed / r.total) * 100}%` }} />
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> 门禁明细</div>
        <div className="stack">
          {r.checks.map((c, i) => (
            <div key={i} className="spread" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 10 }}>
              <div className="row">
                {c.passed ? <CheckCircle2 size={16} color="var(--color-success)" /> : <XCircle size={16} color="var(--color-danger)" />}
                <div>
                  <div className="text-sm">{c.name}</div>
                  <div className="text-xs text-muted">{c.detail}</div>
                </div>
              </div>
              <span className={`badge ${c.passed ? 'badge-ok' : 'badge-danger'}`}>{c.passed ? '通过' : '未过'}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-title">八段加工进度</div>
        {stages.loading ? <Loading /> : stages.error ? <ErrorBox message={stages.error} /> :
          (stages.data || []).length === 0 ? <div className="empty-hint">暂无阶段数据</div> : (
            <div className="stack">
              {(stages.data || []).map((s, i) => {
                const obj = s as Record<string, unknown>
                return (
                  <div key={i} className="spread text-sm">
                    <span className="row"><ChevronRight size={14} className="text-muted" />{String(obj.name || obj.stage || `阶段 ${i + 1}`)}</span>
                    <span className="mono text-muted">{String(obj.detail ?? obj.count ?? '')}</span>
                  </div>
                )
              })}
            </div>
          )}
      </div>
    </div>
  )
}
