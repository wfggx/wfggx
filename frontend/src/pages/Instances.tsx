import { useState } from 'react'
import { Boxes, FileSearch, Rocket } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { instancesApi } from '@/lib/api'
import type { Instance } from '@/types/api'

export default function Instances() {
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [detail, setDetail] = useState<Instance | null>(null)
  const instances = useAsync(() => instancesApi.list(search ? { q: search } : undefined), [search])
  const evidence = useAsync(
    () => detail ? instancesApi.evidence(detail.id) : Promise.resolve({ items: [] }),
    [detail?.id]
  )

  async function publish(inst: Instance) {
    try {
      await instancesApi.publish({ targetType: 'instance', targetId: inst.id })
      toast('已发布')
      instances.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const items = instances.data?.items || []

  return (
    <div className="stack">
      <PageHead
        title="知识实例"
        desc="浏览已抽取知识，查看证据链与生命周期状态"
        actions={
          <input className="input" style={{ width: 220 }} value={search}
            onChange={e => setSearch(e.target.value)} placeholder="搜索标签…" />
        }
      />
      <div className="grid" style={{ gridTemplateColumns: detail ? '1.4fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><Boxes size={14} style={{ verticalAlign: 'middle' }} /> 实例（{items.length}）</div>
          {instances.loading ? <Loading /> : instances.error ? <ErrorBox message={instances.error} onRetry={instances.reload} /> :
            items.length === 0 ? <Empty text="暂无实例" /> : (
              <table className="data-table">
                <thead><tr><th>标签</th><th>层级</th><th>来源</th><th>置信度</th><th>生命周期</th><th>操作</th></tr></thead>
                <tbody>
                  {items.map(inst => (
                    <tr key={inst.id} className={detail?.id === inst.id ? 'active' : ''}>
                      <td>
                        <a onClick={() => setDetail(inst)} style={{ cursor: 'pointer' }}>{inst.label}</a>
                      </td>
                      <td className="mono">{inst.layer || '—'}</td>
                      <td><span className="badge badge-info">{inst.sourceChannel}</span></td>
                      <td className="mono">{inst.confidence != null ? `${(inst.confidence * 100).toFixed(0)}%` : '—'}</td>
                      <td><span className={`badge ${inst.lifecycleState === 'approved' ? 'badge-ok' : 'badge-warn'}`}>{inst.lifecycleState}</span></td>
                      <td>
                        <button className="btn btn-sm" disabled={inst.lifecycleState === 'approved'}
                          onClick={() => publish(inst)}><Rocket size={13} /> 发布</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
        </div>

        {detail && (
          <div className="card">
            <div className="card-title"><FileSearch size={14} style={{ verticalAlign: 'middle' }} /> 证据链 · #{detail.id}</div>
            <div className="stack">
              <div className="spread text-sm"><span className="text-muted">标签</span><span>{detail.label}</span></div>
              <div className="spread text-sm"><span className="text-muted">复核状态</span><span className="badge">{detail.reviewStatus}</span></div>
              <div className="spread text-sm"><span className="text-muted">密级</span><span className="mono">{detail.classification}</span></div>
            </div>
            <div className="card-title mt-4">证据锚点</div>
            {evidence.loading ? <Loading /> : evidence.error ? <ErrorBox message={evidence.error} /> :
              (evidence.data?.items || []).length === 0 ? <Empty text="暂无证据" /> : (
                <div className="stack">
                  {(evidence.data?.items || []).map((e, i) => (
                    <div key={i} className="text-sm" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 6 }}>
                      {JSON.stringify(e).slice(0, 160)}
                    </div>
                  ))}
                </div>
              )}
          </div>
        )}
      </div>
    </div>
  )
}
