import { useState } from 'react'
import { GitBranch, ListTree, Search, ShieldCheck, RefreshCw, CheckCircle2, Orbit, Database } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, KpiCard, Pagination, useAsync, useDebounced, useToast, AsyncButton, ConfirmButton } from '@/components/ui'
import { domainOntologyApi, ontologyGraphApi } from '@/lib/api'
import { label } from '@/lib/labels'
import OntologyGraph from '@/components/OntologyGraph'
import SourcePanel from '@/components/SourcePanel'

type TaskRow = {
  task_code: string; parent_code: string | null; level: number;
  title_zh: string; title_en: string; foundation_group: string | null;
  source_doc: string | null; source_page: number | null;
  instance_count?: number; semanticRoles?: string[];
}
type TaskDetail = {
  task: TaskRow
  elements: { semantic_role: string; foundation_group: string; foundationLabel: string; roleLabel: string }[]
  children: { task_code: string; title_zh: string }[]
  instances: { id: number; label: string; lifecycle_state: string }[]
}
type CheckResult = {
  taskCode: string | null; expectedRoles: string[]; observedRoles: string[];
  missingRoles: string[]; coverage: number; conforms: boolean; status: string;
}
const ROLES = ['SR-01', 'SR-02', 'SR-03', 'SR-04', 'SR-05', 'SR-06', 'SR-07']

export default function TaskOntology() {
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [level, setLevel] = useState('')
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const debouncedSearch = useDebounced(search, 300)
  const [selectedCode, setSelectedCode] = useState<string | null>(null)

  const stats = useAsync(() => domainOntologyApi.stats(), [])
  const tasks = useAsync(
    () => domainOntologyApi.tasks({
      ...(debouncedSearch ? { search: debouncedSearch } : {}),
      ...(level ? { level: Number(level) } : {}),
      page, limit,
    }),
    [debouncedSearch, level, page, limit]
  )
  const detail = useAsync(
    () => selectedCode ? domainOntologyApi.detail(selectedCode) as Promise<TaskDetail> : Promise.resolve(null),
    [selectedCode]
  )

  const [checkCode, setCheckCode] = useState('')
  const [checkRoles, setCheckRoles] = useState<string[]>([])
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null)
  const [checkError, setCheckError] = useState('')

  // 领域本体图谱结构：按类型 / 范围 / 领域 / 层级 / 关系码组合筛选
  const [tab, setTab] = useState<'graph' | 'tasks'>('graph')
  const [gType, setGType] = useState('')
  const [gGroup, setGGroup] = useState('')
  const [gDomain, setGDomain] = useState('')
  const [gLayer, setGLayer] = useState('')
  const [gRel, setGRel] = useState('')
  const [gSearch, setGSearch] = useState('')
  const [gLimit, setGLimit] = useState(180)
  const [gSelOnto, setGSelOnto] = useState<number | null>(null)
  const gQuery = useDebounced(gSearch, 300)
  const facets = useAsync(() => tab === 'graph' ? ontologyGraphApi.facets() : Promise.resolve({} as Record<string, any>), [tab])
  const graph = useAsync(
    () => tab === 'graph' ? ontologyGraphApi.domain({
      ...(gType ? { elementType: gType } : {}),
      ...(gGroup ? { dataGroup: gGroup } : {}),
      ...(gDomain ? { domain: gDomain } : {}),
      ...(gLayer ? { layer: gLayer } : {}),
      ...(gRel ? { relationCode: gRel } : {}),
      ...(gQuery ? { search: gQuery } : {}),
      limit: gLimit,
    }) : Promise.resolve(null as Record<string, any> | null),
    [tab, gType, gGroup, gDomain, gLayer, gRel, gQuery, gLimit]
  )

  function pick(t: TaskRow) {
    setSelectedCode(t.task_code)
    setCheckCode(t.task_code)
    setCheckRoles((t.semanticRoles || []).filter(r => ROLES.includes(r)))
    setCheckResult(null); setCheckError('')
  }
  function toggleRole(r: string) {
    setCheckRoles(prev => prev.includes(r) ? prev.filter(x => x !== r) : [...prev, r])
  }
  async function runCheck() {
    setCheckError(''); setCheckResult(null)
    try {
      const res = await domainOntologyApi.check({ taskCode: checkCode, semanticRoles: checkRoles }) as CheckResult
      setCheckResult(res)
      toast(res.conforms ? '七要素覆盖完整' : '存在未覆盖要素，请补充抽取', res.conforms ? 'success' : 'error')
    } catch (e) {
      setCheckError((e as Error).message || '核对失败')
    }
  }
  async function rebuild() {
    const res = await domainOntologyApi.rebuild() as Record<string, unknown>
    toast(`任务本体已重建：${res.tasks ?? 0} 个任务`, 'success')
    stats.reload(); tasks.reload()
  }

  const s = (stats.data || {}) as Record<string, unknown>
  const levels = (s.levels || {}) as Record<string, number>
  const edges = (s.edges || {}) as Record<string, number>
  const rows = (tasks.data?.items || []) as TaskRow[]
  const d = detail.data

  return (
    <div className="stack">
      <PageHead
        title="领域本体"
        desc="L1 领域本体图谱结构（按类型、范围、领域多维查看）与 ADRP 1-03 ART 任务清单"
        actions={
          <ConfirmButton className="btn btn-sm" confirmText="重建会重算任务节点与映射，继续？" onConfirm={rebuild}>
            <RefreshCw size={13} /> 重建任务本体
          </ConfirmButton>
        }
      />

      <div className="tabs">
        <button className={`tab ${tab === 'graph' ? 'active' : ''}`} onClick={() => setTab('graph')}>
          <Orbit size={14} /> 领域本体图谱结构
        </button>
        <button className={`tab ${tab === 'tasks' ? 'active' : ''}`} onClick={() => setTab('tasks')}>
          <ListTree size={14} /> ART 任务清单与核对
        </button>
      </div>

      {tab === 'graph' ? (
        <>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))' }}>
            <KpiCard label="L1 领域本体节点" value={Number(facets.data?.totalL1 || 0)} hint="挂载 L0 基础本体" />
            <KpiCard label="当前命中" value={Number(graph.data?.stats?.matchedNodes || 0)} hint="按组合条件筛选" />
            <KpiCard label="画布节点" value={Number(graph.data?.stats?.visibleNodes || 0)} hint={graph.data?.truncated ? `上限 ${gLimit}` : '完整呈现'} />
            <KpiCard label="画布关系边" value={Number(graph.data?.stats?.visibleEdges || 0)} hint="真实本体语义边" />
            <KpiCard label="内部标准 / DoD" value={`${facets.data?.domains?.find((d: any) => d.value === 'internal_standard')?.count ?? 0} / ${facets.data?.domains?.find((d: any) => d.value === 'dod_official')?.count ?? 0}`} hint="权威来源构成" />
          </div>
          <div className="card">
            <div className="card-title"><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 多维筛选（类型 × 范围 × 领域）</div>
            <div className="form-row">
              <div className="field" style={{ minWidth: 140, margin: 0 }}>
                <label className="field-label">本体要素类型</label>
                <select className="select" value={gType} onChange={e => setGType(e.target.value)}>
                  <option value="">全部类型</option>
                  {(facets.data?.elementTypes || []).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                <label className="field-label">DM2 数据组范围</label>
                <select className="select" value={gGroup} onChange={e => setGGroup(e.target.value)}>
                  <option value="">全部 12 组</option>
                  {(facets.data?.dataGroups || []).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: 170, margin: 0 }}>
                <label className="field-label">领域来源</label>
                <select className="select" value={gDomain} onChange={e => setGDomain(e.target.value)}>
                  <option value="">全部领域</option>
                  {(facets.data?.domains || []).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="form-row mt-4">
              <div className="field" style={{ minWidth: 130, margin: 0 }}>
                <label className="field-label">层级</label>
                <select className="select" value={gLayer} onChange={e => setGLayer(e.target.value)}>
                  <option value="">L0 + L1</option>
                  <option value="L1">仅 L1 领域本体</option>
                  <option value="L0">仅 L0 基础本体</option>
                </select>
              </div>
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                <label className="field-label">DM2 关系码</label>
                <select className="select" value={gRel} onChange={e => setGRel(e.target.value)}>
                  <option value="">全部关系</option>
                  {(facets.data?.relationCodes || []).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ flex: 1, minWidth: 160, margin: 0 }}>
                <label className="field-label">名称 / 编码检索</label>
                <input className="input" value={gSearch} onChange={e => setGSearch(e.target.value)} placeholder="如：火力 / fire / R08" />
              </div>
              <div className="field" style={{ minWidth: 110, margin: 0 }}>
                <label className="field-label">画布上限</label>
                <select className="select" value={gLimit} onChange={e => setGLimit(Number(e.target.value))}>
                  {[80, 180, 360, 800].map(n => <option key={n} value={n}>{n} 节点</option>)}
                </select>
              </div>
            </div>
          </div>
          <div className="card">
            <div className="card-title spread">
              <span><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 领域本体图谱结构</span>
              <button className="btn btn-sm" onClick={graph.reload}><RefreshCw size={13} /> 刷新</button>
            </div>
            {graph.loading ? <Loading /> : graph.error ? <ErrorBox message={graph.error} onRetry={graph.reload} /> : graph.data ? (
              <OntologyGraph mode="domain" nodes={graph.data.nodes} edges={graph.data.edges} relationFilter={gRel || null} />
            ) : <Empty />}
          </div>
          <div className="grid" style={{ gridTemplateColumns: gSelOnto != null ? '1.4fr 1fr' : '1fr' }}>
            <div className="card">
              <div className="card-title">当前画布本体节点（{graph.data?.nodes?.length ?? 0}）</div>
              <div style={{ maxHeight: 380, overflow: 'auto' }}>
                <table className="data-table">
                  <thead><tr><th>名称</th><th>类型</th><th>DM2 组</th><th>领域来源</th><th>关系码</th><th>来源</th></tr></thead>
                  <tbody>{(graph.data?.nodes || []).slice(0, 80).map((n: any) => (
                    <tr key={n.id} className={gSelOnto === n.id ? 'selected' : ''}
                      onClick={() => setGSelOnto(gSelOnto === n.id ? null : n.id)} style={{ cursor: 'pointer' }}>
                      <td><b>{n.labelZh}</b> <span className="text-xs text-muted">{n.labelEn || ''}</span></td>
                      <td><span className="badge badge-info">{n.elementTypeZh}</span></td>
                      <td>{n.groupZh}</td>
                      <td>{n.domainZh}</td>
                      <td className="mono text-xs">{n.dm2RelationCode || '—'}</td>
                      <td>{n.sourceRef ? <span className="badge badge-ok">有依据</span> : '—'}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </div>
            {gSelOnto != null && (
              <div className="card">
                <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 领域本体节点来源 · #{gSelOnto}</span>
                  <button className="btn btn-sm" onClick={() => setGSelOnto(null)}>关闭</button></div>
                <SourcePanel kind="ontology" id={gSelOnto} />
              </div>
            )}
          </div>
        </>
      ) : (
        <>
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(140px,1fr))' }}>
        <KpiCard label="ART 任务" value={Number(s.tasks || 0)} hint="领域本体节点" />
        <KpiCard label="任务层级边" value={Number(edges.TASK_SUBTASK || 0)} hint="上下级任务分解" />
        <KpiCard label="基础本体映射" value={Number(edges.TASK_FOUNDATION || 0)} hint="任务→DM2 数据组" />
        <KpiCard label="已挂接实例" value={Number(s.coveredInstances || 0)} hint="任务维回填" />
        <KpiCard label="L1/L2/L3" value={`${levels['1'] || 0}/${levels['2'] || 0}/${levels['3'] || 0}`} hint="任务层级分布" />
        <KpiCard label="平均覆盖率" value={`${((Number(s.avgCoverage || 0)) * 100).toFixed(0)}%`} hint={`${s.checks || 0} 次核对`} />
      </div>

      <div className="grid" style={{ gridTemplateColumns: selectedCode ? '1.15fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><ListTree size={14} style={{ verticalAlign: 'middle' }} /> 任务清单（{tasks.data?.total || 0}）</div>
          <div className="form-row">
            <div className="field" style={{ flex: 1, margin: 0 }}>
              <label className="field-label">搜索任务</label>
              <div className="row" style={{ gap: 6 }}>
                <Search size={14} />
                <input className="input" style={{ flex: 1 }} value={search}
                  onChange={e => { setSearch(e.target.value); setPage(1) }}
                  placeholder="任务码或中英文名称" />
              </div>
            </div>
            <div className="field" style={{ minWidth: 110, margin: 0 }}>
              <label className="field-label">层级</label>
              <select className="select" value={level} onChange={e => { setLevel(e.target.value); setPage(1) }}>
                <option value="">全部</option>
                {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>L{n}</option>)}
              </select>
            </div>
          </div>
          {stats.loading ? <Loading /> : stats.error ? <ErrorBox message={stats.error} onRetry={stats.reload} /> :
            tasks.loading ? <Loading /> : tasks.error ? <ErrorBox message={tasks.error} onRetry={tasks.reload} /> :
              rows.length === 0 ? <Empty text="没有匹配的任务" /> : (
                <>
                  <table className="data-table mt-4">
                    <thead><tr><th>任务码</th><th>任务名称</th><th>层级</th><th>实例</th></tr></thead>
                    <tbody>
                      {rows.map(t => (
                        <tr key={t.task_code} className={selectedCode === t.task_code ? 'selected' : ''}
                          onClick={() => pick(t as TaskRow)} style={{ cursor: 'pointer' }}>
                          <td className="mono">ART {t.task_code}</td>
                          <td>{String(t.title_zh || t.title_en || '').slice(0, 52)}</td>
                          <td>L{t.level}</td>
                          <td>{t.instance_count ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <Pagination total={tasks.data?.total || 0} page={page} limit={limit}
                    onPage={setPage} onLimit={n => { setLimit(n); setPage(1) }} />
                </>
              )}
        </div>

        {selectedCode && (
          <div className="card">
            <div className="card-title"><GitBranch size={14} style={{ verticalAlign: 'middle' }} /> 任务详情 · ART {selectedCode}</div>
            {detail.loading ? <Loading text="加载任务详情…" /> : detail.error ? <ErrorBox message={detail.error} onRetry={detail.reload} /> : !d ? <Empty /> : (
              <div className="stack text-sm">
                <div style={{ fontWeight: 600, lineHeight: 1.5 }}>{d.task.title_zh}</div>
                <div className="spread"><span className="text-muted">英文名</span><span>{d.task.title_en}</span></div>
                <div className="spread"><span className="text-muted">上级任务</span><span className="mono">{d.task.parent_code || '—'}</span></div>
                <div className="spread"><span className="text-muted">基础本体组</span><span>{d.task.foundation_group || '—'}</span></div>
                <div className="spread"><span className="text-muted">来源</span><span>{d.task.source_doc || '—'} P{d.task.source_page ?? '—'}</span></div>

                <div className="card-title mt-4"><ShieldCheck size={13} style={{ verticalAlign: 'middle' }} /> 期望七要素（{d.elements.length}）</div>
                {d.elements.length ? (
                  <table className="data-table">
                    <thead><tr><th>要素</th><th>基础本体数据组</th></tr></thead>
                    <tbody>{d.elements.map(e => (
                      <tr key={e.semantic_role}>
                        <td>{e.roleLabel || label('semanticRole', e.semantic_role)}</td>
                        <td>{e.foundationLabel || e.foundation_group}</td>
                      </tr>
                    ))}</tbody>
                  </table>
                ) : <Empty text="暂无七要素定义" />}

                <div className="card-title mt-4">下级任务（{d.children.length}）</div>
                <div className="row" style={{ flexWrap: 'wrap', gap: 6 }}>
                  {d.children.length === 0 ? <span className="text-muted">无</span> : d.children.map(c => (
                    <button key={c.task_code} className="btn btn-sm" onClick={() => pick({
                      task_code: c.task_code, title_zh: c.title_zh, level: 0, parent_code: null,
                      title_en: '', foundation_group: null, source_doc: null, source_page: null,
                    })}>{c.task_code}</button>
                  ))}
                </div>

                <div className="card-title mt-4">挂接实例（{d.instances.length}）</div>
                {d.instances.length === 0 ? <span className="text-muted">暂无实例</span> : d.instances.slice(0, 8).map(i => (
                  <div key={i.id} className="spread" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 4 }}>
                    <span>#{i.id} {String(i.label).slice(0, 40)}</span>
                    <span className="badge">{i.lifecycle_state}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-title"><CheckCircle2 size={14} style={{ verticalAlign: 'middle' }} /> 抽取候选七要素覆盖核对</div>
        <p className="text-sm text-muted">输入本段命中的 ART 任务码，勾选抽取到的七要素，核对是否覆盖领域本体期望。</p>
        <div className="form-row">
          <div className="field" style={{ minWidth: 180, margin: 0 }}>
            <label className="field-label">任务码</label>
            <input className="input" value={checkCode} onChange={e => setCheckCode(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && runCheck()} placeholder="如 1.1.1" />
          </div>
          <div className="field" style={{ flex: 1, margin: 0 }}>
            <label className="field-label">抽取到的七要素</label>
            <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
              {ROLES.map(r => (
                <label key={r} className="text-sm" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  <input type="checkbox" checked={checkRoles.includes(r)} onChange={() => toggleRole(r)} />
                  {label('semanticRole', r)}
                </label>
              ))}
            </div>
          </div>
          <AsyncButton className="btn btn-primary" onRun={runCheck}>核对覆盖</AsyncButton>
        </div>
        {checkError && <ErrorBox message={checkError} />}
        {checkResult && (
          <div className="mt-4">
            <div className="row" style={{ gap: 12 }}>
              <span className={`badge ${checkResult.conforms ? 'badge-ok' : 'badge-warn'}`}>
                {checkResult.conforms ? '覆盖完整' : '覆盖不足'}
              </span>
              <span className="text-sm">覆盖率 <b>{(checkResult.coverage * 100).toFixed(0)}%</b></span>
              <span className="text-sm text-muted">状态 {checkResult.status}</span>
            </div>
            <div className="mt-4 text-sm">
              <div><span className="text-muted">期望要素：</span>{checkResult.expectedRoles.map(r => label('semanticRole', r)).join('、') || '—'}</div>
              <div><span className="text-muted">实际要素：</span>{checkResult.observedRoles.map(r => label('semanticRole', r)).join('、') || '—'}</div>
              <div><span className="text-muted">缺失要素：</span>{checkResult.missingRoles.map(r => label('semanticRole', r)).join('、') || '无'}</div>
            </div>
          </div>
        )}
      </div>
        </>
      )}
    </div>
  )
}
