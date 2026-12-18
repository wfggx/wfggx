import { Activity, CheckCircle2, XCircle, ArrowRight, ClipboardCheck, FileText, ScanSearch } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHead, KpiCard, Loading, ErrorBox, useAsync } from '@/components/ui'
import { opsApi, acceptanceApi, systemApi, reviewApi } from '@/lib/api'

/** 单个区块失败只降级该区块，不再整页白屏（原实现任一接口失败整页不可用）。 */
function Section({ data, children, label }: {
  data: { loading: boolean; error: string; reload: () => void } | null
  children: React.ReactNode
  label: string
}) {
  if (data?.loading) return <div className="card"><Loading text={`加载${label}…`} /></div>
  if (data?.error) return <div className="card"><ErrorBox message={`${label}加载失败`} onRetry={data.reload} /></div>
  return <>{children}</>
}

export default function Dashboard() {
  const metrics = useAsync(() => opsApi.metrics(), [])
  const report = useAsync(() => acceptanceApi.report(), [])
  const stages = useAsync(() => acceptanceApi.stages(), [])
  const health = useAsync(() => systemApi.health(), [])
  const review = useAsync(() => reviewApi.queue('pending', 1, 1), [])

  const m = metrics.data
  const r = report.data
  const scale = m?.scale || {}
  const quality = m?.quality || {}
  const isGO = r?.goNoGo === 'GO'
  const pendingCount = review.data?.total ?? 0

  const actions = [
    { to: '/documents', icon: FileText, label: '导入条令文档', hint: '开始 processing 第一步', show: (scale.documents ?? 0) === 0 },
    { to: '/review', icon: ClipboardCheck, label: `复核候选（${pendingCount} 条待处理）`, hint: '采纳后沉淀为知识实例', show: pendingCount > 0 },
    { to: '/extraction', icon: ScanSearch, label: '启动要素抽取', hint: '从文档段落抽取候选', show: pendingCount === 0 },
  ].filter(a => a.show)

  return (
    <div className="stack">
      <PageHead
        title="概览工作台"
        desc={`系统状态：${health.data?.status === 'healthy' ? '运行正常' : health.data?.status || '检测中'} · 数据库：${health.data?.db || '—'}`}
        actions={r ? <span className={`badge ${isGO ? 'badge-ok' : 'badge-warn'}`}>
          {isGO ? <CheckCircle2 size={12} /> : <XCircle size={12} />} 上线验收 {r.goNoGo} {r.passed}/{r.total}
        </span> : null}
      />

      {/* 下一步行动：业务人员进来就知道该做什么 */}
      {actions.length > 0 && (
        <div className="card action-card">
          <div className="card-title">下一步建议</div>
          <div className="action-list">
            {actions.map(a => (
              <Link to={a.to} className="action-item" key={a.label}>
                <span className="row" style={{ gap: 10 }}>
                  <a.icon size={16} />
                  <span><b>{a.label}</b><span className="text-sm text-muted" style={{ display: 'block' }}>{a.hint}</span></span>
                </span>
                <ArrowRight size={15} />
              </Link>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-kpi">
        <KpiCard label={m?.northStarLabel || '北极星指标'} value={m?.northStar ?? '—'} hint="可追溯已发布知识条数" />
        <KpiCard label="文档" value={scale.documents ?? 0} hint={`段落 ${scale.paragraphs ?? 0}`} />
        <KpiCard label="知识实例" value={scale.instances ?? 0} hint={`已发布 ${scale.publishedInstances ?? 0}`} />
        <KpiCard label="关系" value={scale.relations ?? 0} hint="语义关联" />
      </div>

      <div className="grid grid-2">
        <Section data={metrics} label="数据质量">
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
        </Section>

        <Section data={report} label="上线门禁">
          <div className="card">
            <div className="card-title">上线门禁</div>
            <div className="stack">
              {(r?.checks || []).map((c) => (
                <div key={c.name} className="spread">
                  <span className="text-sm">
                    {c.passed ? <CheckCircle2 size={14} color="var(--color-success)" /> : <XCircle size={14} color="var(--color-danger)" />} {c.name}
                  </span>
                  <span className={`badge ${c.passed ? 'badge-ok' : 'badge-danger'}`}>{c.passed ? '通过' : '未过'}</span>
                </div>
              ))}
            </div>
          </div>
        </Section>
      </div>

      <Section data={stages} label="八段进度">
        <div className="card">
          <div className="card-title"><Activity size={14} style={{ verticalAlign: 'middle' }} /> 八段加工进度</div>
          {(stages.data || []).length === 0 ? <div className="empty-hint">暂无阶段数据</div> : (
            <div className="stack">
              {(stages.data || []).map((s, i) => {
                const obj = s as Record<string, unknown>
                const name = String(obj.name || obj.stage || `阶段 ${i + 1}`)
                const passed = Boolean(obj.passed)
                return (
                  <div key={i} className="spread text-sm">
                    <span className="row" style={{ gap: 8 }}>
                      {passed ? <CheckCircle2 size={13} color="var(--color-success)" /> : <span className="text-muted">○</span>}
                      {name}
                    </span>
                    <span className="text-muted">{String(obj.detail ?? obj.count ?? (passed ? '已完成' : '待完成'))}</span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </Section>
    </div>
  )
}
