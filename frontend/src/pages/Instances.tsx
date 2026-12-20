import { useState } from 'react'
import { Boxes, FileSearch, Rocket, X, Pencil, Save, Layers3, Grid3x3, Network } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast, useDebounced } from '@/components/ui'
import { instancesApi } from '@/lib/api'
import { label, clearanceClass } from '@/lib/labels'
import Views from './Views'
import Graph from './Graph'
import type { Instance } from '@/types/api'

type ViewMode = 'list' | 'matrix' | 'graph'
const VIEW_MODES: { v: ViewMode; label: string; icon: typeof Boxes }[] = [
  { v: 'list', label: '实例列表', icon: Boxes },
  { v: 'matrix', label: '视图矩阵', icon: Grid3x3 },
  { v: 'graph', label: '语义网', icon: Network },
]

export default function Instances() {
  const toast = useToast()
  const [viewMode, setViewMode] = useState<ViewMode>('list')
  const [query, setQuery] = useState('')
  const search = useDebounced(query)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [detail, setDetail] = useState<Instance | null>(null)
  const [editing, setEditing] = useState(false)
  const [editForm, setEditForm] = useState({ label: '', labelEn: '', domains: '', tasks: '', views: '' })
  const instances = useAsync(
    () => instancesApi.list({ page, limit: pageSize, ...(search ? { q: search } : {}) }),
    [search, page, pageSize]
  )
  const fullDetail = useAsync(
    () => detail ? instancesApi.get(detail.id) : Promise.resolve(null),
    [detail?.id]
  )
  const evidence = useAsync(
    () => detail ? instancesApi.evidence(detail.id) : Promise.resolve({ items: [] }),
    [detail?.id]
  )

  async function publish(inst: Instance) {
    await instancesApi.publish({ targetType: 'instance', targetId: inst.id })
    toast(`已发布：${inst.label?.slice(0, 30) || '#' + inst.id}`)
    instances.reload()
  }

  function beginEdit() {
    const d = (fullDetail.data || {}) as Record<string, unknown>
    setEditForm({
      label: String(d.label ?? detail?.label ?? ''),
      labelEn: String(d.labelEn ?? ''),
      domains: ((d.domains as string[]) || []).join(','),
      tasks: ((d.tasks as string[]) || []).join(','),
      views: ((d.views as string[]) || []).join(','),
    })
    setEditing(true)
  }

  async function saveEdit() {
    if (!detail) return
    try {
      const split = (s: string) => s.split(/[,，]/).map(x => x.trim()).filter(Boolean)
      await instancesApi.patch(detail.id, {
        label: editForm.label,
        labelEn: editForm.labelEn,
        domains: split(editForm.domains),
        tasks: split(editForm.tasks),
        views: split(editForm.views),
      })
      toast('实例修订已保存', 'success')
      setEditing(false); instances.reload(); fullDetail.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const items = instances.data?.items || []
  const evidences = evidence.data?.items || []

  return (
    <div className="stack">
      <PageHead
        title="知识实例"
        desc="同一批数据的多种展示：列表核验证据、视图矩阵看投影、语义网看关联；复用统一的人工修订与校核"
        actions={
          viewMode === 'list'
            ? <input className="input" style={{ width: 220 }} value={query}
                onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="搜索标签…" />
            : undefined
        }
      />
      <div className="tabs">
        {VIEW_MODES.map(m => (
          <button key={m.v} className={`tab ${viewMode === m.v ? 'active' : ''}`} onClick={() => setViewMode(m.v)}>
            <m.icon size={14} /> {m.label}
          </button>
        ))}
      </div>

      {viewMode !== 'list' ? (
        viewMode === 'matrix' ? <Views embedded /> : <Graph embedded />
      ) : (
      <div className="grid" style={{ gridTemplateColumns: detail ? '1.4fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><Boxes size={14} style={{ verticalAlign: 'middle' }} /> 实例（{instances.data?.total ?? 0}）</div>
          {instances.loading ? <Loading /> : instances.error ? <ErrorBox message={instances.error} onRetry={instances.reload} /> :
            items.length === 0 ? <Empty text={search ? '没有匹配的实例' : '暂无实例，可先在要素抽取或复核队列中沉淀'} /> : (
              <>
                <div style={{ maxHeight: 620, overflow: 'auto' }}>
                  <table className="data-table">
                    <thead><tr><th>标签</th><th>层级</th><th>来源</th><th>置信度</th><th>生命周期</th><th>操作</th></tr></thead>
                    <tbody>
                      {items.map(inst => (
                        <tr key={inst.id} className={detail?.id === inst.id ? 'active' : ''}>
                          <td><a onClick={() => setDetail(inst)} style={{ cursor: 'pointer' }}>{inst.label}</a></td>
                          <td>{label('layer', inst.layer)}</td>
                          <td><span className="badge badge-info">{label('sourceChannel', inst.sourceChannel)}</span></td>
                          <td className="mono">{inst.confidence != null ? `${(inst.confidence * 100).toFixed(0)}%` : '—'}</td>
                          <td><span className={`badge ${inst.lifecycleState === 'approved' || inst.lifecycleState === 'published' ? 'badge-ok' : 'badge-warn'}`}>{label('lifecycleState', inst.lifecycleState)}</span></td>
                          <td className="row" style={{ gap: 4 }}>
                            <button className="btn btn-sm" onClick={() => { setDetail(inst); setEditing(false) }}><Pencil size={12} /> 修订</button>
                            <AsyncButton className="btn btn-sm" busyText="发布中…"
                              disabled={inst.lifecycleState === 'published' || inst.lifecycleState === 'approved'}
                              onRun={() => publish(inst)} icon={<Rocket size={13} />}>发布</AsyncButton>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination total={instances.data?.total} page={page} limit={pageSize}
                  onPage={setPage} onLimit={n => { setPageSize(n); setPage(1) }} />
              </>
            )}
        </div>

        {detail && (
          <div className="card">
            <div className="card-title spread">
              <span><FileSearch size={14} style={{ verticalAlign: 'middle' }} /> 证据链 · #{detail.id}</span>
              <button className="btn btn-sm" onClick={() => setDetail(null)} title="关闭"><X size={13} /></button>
            </div>
            <div className="stack">
              <div className="spread text-sm"><span className="text-muted">中文主名称</span><span>{detail.label}</span></div>
              <div className="spread text-sm"><span className="text-muted">英文名（详情）</span><span>{detail.labelEn || fullDetail.data?.labelEn || '—'}</span></div>
              <div className="spread text-sm"><span className="text-muted">复核状态</span><span className="badge">{label('reviewStatus', detail.reviewStatus)}</span></div>
              <div className="spread text-sm"><span className="text-muted">密级</span><span className={`badge ${clearanceClass(detail.classification)}`}>{label('classification', detail.classification)}</span></div>
              {!editing && (
                <div className="row mt-4"><button className="btn btn-sm btn-primary" onClick={beginEdit}><Pencil size={12} /> 人工修订归属</button></div>
              )}
            </div>
            {editing && (
              <div className="card mt-4">
                <div className="card-title"><Layers3 size={13} style={{ verticalAlign: 'middle' }} /> 人工修订</div>
                <div className="stack">
                  <div className="field" style={{ margin: 0 }}><label className="field-label">中文主名称</label>
                    <input className="input" value={editForm.label} onChange={e => setEditForm({ ...editForm, label: e.target.value })} /></div>
                  <div className="field" style={{ margin: 0 }}><label className="field-label">英文名（详情）</label>
                    <input className="input" value={editForm.labelEn} onChange={e => setEditForm({ ...editForm, labelEn: e.target.value })} /></div>
                  <div className="field" style={{ margin: 0 }}><label className="field-label">领域（逗号分隔）</label>
                    <input className="input" value={editForm.domains} onChange={e => setEditForm({ ...editForm, domains: e.target.value })} /></div>
                  <div className="field" style={{ margin: 0 }}><label className="field-label">任务码（逗号分隔）</label>
                    <input className="input" value={editForm.tasks} onChange={e => setEditForm({ ...editForm, tasks: e.target.value })} /></div>
                  <div className="field" style={{ margin: 0 }}><label className="field-label">视图代号（逗号分隔）</label>
                    <input className="input" value={editForm.views} onChange={e => setEditForm({ ...editForm, views: e.target.value })} /></div>
                  <div className="row" style={{ gap: 8 }}>
                    <button className="btn btn-sm btn-primary" onClick={saveEdit}><Save size={12} /> 保存修订</button>
                    <button className="btn btn-sm" onClick={() => setEditing(false)}>取消</button>
                  </div>
                </div>
              </div>
            )}
            <div className="card-title mt-4">证据锚点（{evidences.length}）</div>
            {evidence.loading ? <Loading /> : evidence.error ? <ErrorBox message={evidence.error} onRetry={evidence.reload} /> :
              evidences.length === 0 ? <Empty text="暂无证据锚点" /> : (
                <div className="stack">
                  {evidences.map((e, i) => (
                    <div className="evidence-item" key={i}>
                      <div className="spread text-xs text-muted">
                        <span>第 {String(e.pageNo ?? e.page_no ?? '—')} 页 · 字符 {String(e.charStart ?? e.char_start ?? '—')}–{String(e.charEnd ?? e.char_end ?? '—')}</span>
                      </div>
                      <div className="text-sm" style={{ marginTop: 4 }}>“{String(e.quote ?? '—')}”</div>
                    </div>
                  ))}
                </div>
              )}
          </div>
        )}
      </div>
      )}
    </div>
  )
}
