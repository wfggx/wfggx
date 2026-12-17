import { Activity, CheckCircle2, XCircle } from 'lucide-react'
import { PageHead, KpiCard, Loading, ErrorBox, useAsync } from '@/components/ui'
import { opsApi, acceptanceApi, systemApi } from '@/lib/api'

export default function Dashboard() {
  const metrics = useAsync(() => opsApi.metrics(), [])
  const report = useAsync(() => acceptanceApi.report(), [])
  const stages = useAsync(() => acceptanceApi.stages(), [])
  const health = useAsync(() => systemApi.health(), [])

  const err = metrics.error || report.error || stages.error || health.error
  if (err) return <><PageHead title="概览工作台" /><ErrorBox message={err} onRetry={() => { metrics.reload(); report.reload(); stages.reload(); health.reload() }} /></>
  if (!metrics.data || !report.data) return <Loading />

  const m = metrics.data
  const r = report.data
  const scale = m.scale || {}
  const quality = m.quality || {}
  const isGO = r.goNoGo === 'GO'

  return (
    <div className="stack">
      <PageHead
        title="概览工作台"
        desc={`系统状态：${health.data?.status === 'healthy' ? '运行正常' : health.data?.status || '检测中'} · 数据库：${health.data?.db || '—'}`}
        actions={<span className={`badge ${isGO ? 'badge-ok' : 'badge-warn'}`}>{isGO ? <CheckCircle2 size={12} /> : <XCircle size={12} />} 上线验收 {r.goNoGo} {r.passed}/{r.total}</span>}
      />

      <div className="grid grid-kpi">
        <KpiCard label={m.northStarLabel || '北极星指标'} value={m.northStar} hint="可追溯已发布知识条数" />
        <KpiCard label="文档" value={scale.documents ?? 0} hint={`段落 ${scale.paragraphs ?? 0}`} />
        <KpiCard label="知识实例" value={scale.instances ?? 0} hint={`已发布 ${scale.publishedInstances ?? 0}`} />
        <KpiCard label="关系" value={scale.relations ?? 0} hint="语义关联" />
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">数据质量</div>
          <div className="stack">
            {Object.entries(quality).map(([k, v]) => (
              <div key={k} className="spread">
                <span className="text-sm text-muted">{k}</span>
                <span className="mono">{typeof v === 'number' ? (v <= 1 ? `${(v * 100).toFixed(1)}%` : v) : v}</span>
              </div>
            ))}
            {Object.keys(quality).length === 0 && <div className="empty-hint">暂无质量指标</div>}
          </div>
        </div>

        <div className="card">
          <div className="card-title">上线门禁</div>
          <div className="stack">
            {r.checks.map(c => (
              <div key={c.name} className="spread">
                <span className="text-sm">
                  {c.passed ? <CheckCircle2 size={14} color="var(--color-success)" /> : <XCircle size={14} color="var(--color-danger)" />}{' '}
                  {c.name}
                </span>
                <span className={`badge ${c.passed ? 'badge-ok' : 'badge-danger'}`}>{c.passed ? '通过' : '未过'}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><Activity size={14} style={{ verticalAlign: 'middle' }} /> 八段加工进度</div>
        {stages.data && Array.isArray(stages.data) ? (
          <div className="stack">
            {stages.data.map((s, i) => {
              const done = Boolean((s as Record<string, unknown>).passed || (s as Record<string, unknown>).done || (s as Record<string, unknown>).count)
              const label = String((s as Record<string, unknown>).name || (s as Record<string, unknown>).stage || `阶段 ${i + 1}`)
              const detail = String((s as Record<string, unknown>).detail ?? (s as Record<string, unknown>).count ?? '')
              return (
                <div key={i}>
                  <div className="spread text-sm">
                    <span>{label}</span>
                    <span className="text-muted">{detail}</span>
                  </div>
                  <div className="progress-track mt-4" style={{ marginTop: 6 }}>
                    <div className={`progress-fill${done ? ' ok' : ''}`} style={{ width: done ? '100%' : '8%' }} />
                  </div>
                </div>
              )
            })}
          </div>
        ) : <Loading text="加载阶段进度…" />}
      </div>
    </div>
  )
}
