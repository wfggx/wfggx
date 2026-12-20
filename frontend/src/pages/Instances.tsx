import { useState } from 'react'
import { Boxes, FileSearch, Rocket, X, Pencil, Save, Layers3, Grid3x3, Network, GitMerge, RefreshCw, Database } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast, useDebounced } from '@/components/ui'
import { documentsApi, instancesApi } from '@/lib/api'
import { label, clearanceClass } from '@/lib/labels'
import SourcePanel from '@/components/SourcePanel'
import Views from './Views'
import Graph from './Graph'
import type { Instance } from '@/types/api'

type ViewMode = 'list' | 'matrix' | 'graph' | 'duplicates'
const VIEW_MODES: { v: ViewMode; label: string; icon: typeof Boxes }[] = [
  { v: 'list', label: '实例列表', icon: Boxes },
  { v: 'matrix', label: '视图矩阵', icon: Grid3x3 },
  { v: 'graph', label: '语义网', icon: Network },
  { v: 'duplicates', label: '冲突与重复', icon: GitMerge },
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
  const [documentId, setDocumentId] = useState<number | ''>('')
  const [dupVersion, setDupVersion] = useState(0)
  const [editForm, setEditForm] = useState({ label: '', labelEn: '', domains: '', tasks: '', views: '' })
  const docs = useAsync(() => documentsApi.list({ page: 1, limit: 100 }), [])
  const instances = useAsync(
    () => instancesApi.list({ page, limit: pageSize, ...(search ? { q: search } : {}),
      ...(documentId ? { documentId } : {}) }),
    [search, page, pageSize, documentId]
  )
  const duplicates = useAsync(
    () => viewMode === 'duplicates'
      ? instancesApi.duplicates({ page: 1, limit: 100 })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [viewMode, dupVersion]
  )
  const fullDetail = useAsync(
    () => detail ? instancesApi.get(detail.id) : Promise.resolve(null),
    [detail?.id]
  )
  const evidence = useAsync(
    () => detail ? instancesApi.evidence(detail.id) : Promise.resolve({ items: [] }),
    [detail?.id]
  )

  async function scanDuplicates() {
    try {
      const r = await instancesApi.scanDuplicates()
      toast(`扫描完成：${r.scanned} 个实例，新增 ${r.newCandidates} 个候选`, 'success')
      setDupVersion(v => v + 1)
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function decideDuplicate(id: number, decision: string) {
    try {
      await instancesApi.decideDuplicate(id, decision)
      toast('已处理候选', 'success')
      setDupVersion(v => v + 1); instances.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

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
          viewMode === 'list' ? (
            <div className="row" style={{ gap: 8 }}>
              <select className="input" style={{ width: 200 }} value={documentId}
                onChange={e => { setDocumentId(e.target.value ? Number(e.target.value) : ''); setPage(1) }}>
                <option value="">全部文档范围</option>
                {(docs.data?.items || []).map((d: { id: number; title: string }) => (
                  <option key={d.id} value={d.id}>{d.title}</option>
                ))}
              </select>
              <input className="input" style={{ width: 200 }} value={query}
                onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="搜索标签…" />
            </div>
          ) : viewMode === 'duplicates' ? (
            <button className="btn btn-sm" onClick={scanDuplicates}><RefreshCw size={13} /> 重新扫描</button>
          ) : undefined
        }
      />
      <div className="tabs">
        {VIEW_MODES.map(m => (
          <button key={m.v} className={`tab ${viewMode === m.v ? 'active' : ''}`} onClick={() => setViewMode(m.v)}>
            <m.icon size={14} /> {m.label}
          </button>
        ))}
      </div>

      {viewMode === 'duplicates' ? (
        <div className="card">
          <div className="card-title"><GitMerge size={14} style={{ verticalAlign: 'middle' }} /> 重复与冲突候选（{duplicates.data?.total ?? 0}）</div>
          <p className="text-sm text-muted">同名同本体判为重复，可合并；同名不同本体判为冲突，只能人工裁决后标记已处理。同本体证据重叠≥2 段也列入疑似重复。</p>
          {duplicates.loading ? <Loading /> : duplicates.error ? <ErrorBox message={duplicates.error} onRetry={duplicates.reload} /> :
            (duplicates.data?.items || []).length === 0 ? <Empty text="暂无候选，点击右上角“重新扫描”检测全要素重复与冲突" /> : (
              <div style={{ overflow: 'auto', maxHeight: 620 }}>
                <table className="data-table">
                  <thead><tr><th>类型</th><th>主名</th><th>实例 A</th><th>实例 B</th><th>相似度</th><th>证据重叠</th><th>状态</th><th>操作</th></tr></thead>
                  <tbody>
                    {(duplicates.data?.items || []).map((c: Record<string, unknown>) => (
                      <tr key={Number(c.id)}>
                        <td><span className={`badge ${c.type === 'duplicate' ? 'badge-warn' : 'badge-danger'}`}>{c.type === 'duplicate' ? '重复' : '冲突'}</span></td>
                        <td>{String(c.label || '')}</td>
                        <td>#{String(c.source_a)} {String(c.label_a || '')}<div className="text-xs text-muted">{String(c.document_a || '未挂文档')}</div></td>
                        <td>#{String(c.source_b)} {String(c.label_b || '')}<div className="text-xs text-muted">{String(c.document_b || '未挂文档')}</div></td>
                        <td className="mono">{Number(c.similarity || 0).toFixed(2)}</td>
                        <td className="mono">{String(c.evidence_overlap ?? 0)}</td>
                        <td>{String(c.status)}</td>
                        <td className="row" style={{ gap: 4 }}>
                          {c.status === 'pending' && c.type === 'duplicate' && (
                            <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'merge')}>合并</button>
                          )}
                          {c.status === 'pending' && (
                            <>
                              <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'resolve')}>已裁决</button>
                              <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'dismiss')}>忽略</button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
        </div>
      ) : viewMode !== 'list' ? (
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
                    <thead><tr><th>标签</th><th>来源文档</th><th>层级</th><th>来源</th><th>置信度</th><th>生命周期</th><th>操作</th></tr></thead>
                    <tbody>
                      {items.map(inst => (
                        <tr key={inst.id} className={detail?.id === inst.id ? 'active' : ''}>
                          <td><a onClick={() => setDetail(inst)} style={{ cursor: 'pointer' }}>{inst.label}</a></td>
                          <td>{inst.documentTitle ? String(inst.documentTitle) : '—'}</td>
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
            <div className="card-title mt-4"><Database size={14} style={{ verticalAlign: 'middle' }} /> 多维数据来源</div>
            <SourcePanel kind="instance" id={detail.id} />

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
