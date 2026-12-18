import { useState } from 'react'
import { Database, History, ListFilter, Camera } from 'lucide-react'
import { PageHead, KpiCard, Loading, ErrorBox, Empty, DataView, AsyncButton, useAsync } from '@/components/ui'
import { opsApi } from '@/lib/api'
import type { AuditItem } from '@/types/api'

export default function Ops() {
  const [tab, setTab] = useState<'audit' | 'backups' | 'snapshots'>('audit')
  const metrics = useAsync(() => opsApi.metrics(), [])
  const audit = useAsync(() => opsApi.audit({ limit: 50 }), [])
  const backups = useAsync(() => opsApi.backups(), [])
  const snapshots = useAsync(() => opsApi.snapshots(), [])

  async function doBackup() {
    await opsApi.backup(); backups.reload()
  }
  async function doSnapshot() {
    await opsApi.snapshot(); snapshots.reload()
  }

  const m = metrics.data

  return (
    <div className="stack">
      <PageHead
        title="运维中心"
        desc="审计追溯、指标监控、备份与快照"
        actions={
          <div className="row">
            <AsyncButton className="btn btn-sm" busyText="备份中…" onRun={doBackup} icon={<Database size={14} />}>立即备份</AsyncButton>
            <AsyncButton className="btn btn-sm" busyText="生成中…" onRun={doSnapshot} icon={<Camera size={14} />}>生成快照</AsyncButton>
          </div>
        }
      />

      {m && (
        <div className="grid grid-kpi">
          <KpiCard label="北极星" value={m.northStar} hint={m.northStarLabel} />
          <KpiCard label="文档" value={m.scale?.documents ?? 0} />
          <KpiCard label="实例" value={m.scale?.instances ?? 0} />
          <KpiCard label="审计记录" value={audit.data?.total ?? 0} hint="操作留痕总数" />
        </div>
      )}

      <div className="card">
        <div className="tabs">
          <div className={`tab ${tab === 'audit' ? 'active' : ''}`} onClick={() => setTab('audit')}><ListFilter size={13} /> 审计日志</div>
          <div className={`tab ${tab === 'backups' ? 'active' : ''}`} onClick={() => setTab('backups')}><Database size={13} /> 备份</div>
          <div className={`tab ${tab === 'snapshots' ? 'active' : ''}`} onClick={() => setTab('snapshots')}><History size={13} /> 指标快照</div>
        </div>

        {tab === 'audit' && (
          audit.loading ? <Loading /> : audit.error ? <ErrorBox message={audit.error} onRetry={audit.reload} /> :
            (audit.data?.items || []).length === 0 ? <Empty text="暂无审计记录" /> : (
              <table className="data-table">
                <thead><tr><th>#</th><th>操作者</th><th>动作</th><th>资源</th><th>密级</th><th>IP</th><th>时间</th></tr></thead>
                <tbody>
                  {(audit.data?.items || []).map((a: AuditItem) => (
                    <tr key={a.id}>
                      <td className="mono text-muted">{a.id}</td>
                      <td>{a.actorName}</td>
                      <td><span className="badge badge-info">{a.action}</span></td>
                      <td className="mono">{a.resourceType}#{a.resourceId}</td>
                      <td className="mono">{a.clearance}</td>
                      <td className="mono text-sm">{a.ip}</td>
                      <td className="mono text-sm text-muted">{a.createdAt?.slice(0, 19)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
        )}

        {tab === 'backups' && (
          backups.loading ? <Loading /> : backups.error ? <ErrorBox message={backups.error} onRetry={backups.reload} /> :
            (backups.data?.items || []).length === 0 ? <Empty text="暂无备份，点击右上角「立即备份」创建" /> : (
              <div style={{ padding: 8 }}><DataView data={backups.data} /></div>
            )
        )}

        {tab === 'snapshots' && (
          snapshots.loading ? <Loading /> : snapshots.error ? <ErrorBox message={snapshots.error} onRetry={snapshots.reload} /> :
            (snapshots.data?.items || []).length === 0 ? <Empty text="暂无快照，点击右上角「生成快照」创建" /> : (
              <div style={{ padding: 8 }}><DataView data={snapshots.data} /></div>
            )
        )}
      </div>
    </div>
  )
}
