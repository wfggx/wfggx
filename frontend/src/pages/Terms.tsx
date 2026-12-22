import { useState } from 'react'
import { BookMarked, Network, Plus, Layers, Pencil, CheckCircle2, ShieldCheck, Database, RefreshCw, Orbit } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, Pagination, KpiCard, useAsync, useToast, useDebounced } from '@/components/ui'
import { ontologyGraphApi, standardTermApi, termsApi } from '@/lib/api'
import { label } from '@/lib/labels'
import SourcePanel from '@/components/SourcePanel'
import OntologyGraph from '@/components/OntologyGraph'

export default function Terms() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const search = useDebounced(query)
  const [termPage, setTermPage] = useState(1)
  const [termLimit, setTermLimit] = useState(20)
  const [ontoPage, setOntoPage] = useState(1)
  const [ontoLimit, setOntoLimit] = useState(20)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [tab, setTab] = useState<'foundation' | 'terms' | 'candidates' | 'ontology' | 'standard'>('foundation')
  const [relFilter, setRelFilter] = useState('')
  const [tierFilter, setTierFilter] = useState('')
  const [stdType, setStdType] = useState('')
  const [stdPage, setStdPage] = useState(1)
  const [stdLimit, setStdLimit] = useState(20)
  const [newTerm, setNewTerm] = useState('')
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null)
  const [form, setForm] = useState({ canonical: '', labelEn: '', definition: '', domain: '' })
  const [selOnto, setSelOnto] = useState<number | null>(null)
  const [selTerm, setSelTerm] = useState<number | null>(null)

  const terms = useAsync(
    () => termsApi.list({
      page: termPage, limit: termLimit,
      ...(search ? { search } : {}),
      ...(tab === 'candidates' ? { workflowStatus: 'candidate' } : {}),
    }),
    [search, termPage, termLimit, tab]
  )
  const nodes = useAsync(
    () => tab === 'ontology'
      ? termsApi.ontologyNodes({ page: ontoPage, limit: ontoLimit })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [tab, ontoPage, ontoLimit]
  )
  const foundation = useAsync(
    () => tab === 'foundation'
      ? ontologyGraphApi.foundation(relFilter ? { relationCode: relFilter } : undefined)
      : Promise.resolve(null as Record<string, any> | null),
    [tab, relFilter]
  )

  const stdStats = useAsync(
    () => tab === 'standard' ? standardTermApi.stats() : Promise.resolve({} as Record<string, unknown>),
    [tab]
  )
  const stdTerms = useAsync(
    () => tab === 'standard'
      ? standardTermApi.list({
          page: stdPage, limit: stdLimit,
          ...(stdType ? { elementType: stdType } : {}),
          ...(search ? { search } : {}),
        })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [tab, stdPage, stdLimit, stdType, search]
  )

  const items = terms.data?.items || []
  const stdRows = (stdTerms.data?.items || []) as Record<string, unknown>[]
  const byType = (stdStats.data?.byType || {}) as Record<string, number>

  async function rebuildStandard() {
    try {
      const r = await standardTermApi.rebuild()
      toast(`标准术语集已同步：${r.standardTerms ?? 0} 条，DM2 骨架边 +${r.addedEdges ?? 0}`, 'success')
      stdStats.reload(); stdTerms.reload(); terms.reload(); nodes.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function toOntology(termId: number | null) {
    try {
      const r = termId
        ? await termsApi.toOntology(termId)
        : await termsApi.batchToOntology({ termIds: [...selected] })
      const created = (r as { created?: number; count?: number; promoted?: number })?.created
        ?? (r as { count?: number })?.count ?? (r as { promoted?: number })?.promoted
      toast(created != null
        ? `已沉淀 ${created} 个术语为 L1 领域本体节点`
        : '术语已进入领域本体')
      terms.reload(); nodes.reload(); setSelected(new Set())
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function addTerm() {
    if (!newTerm.trim()) { toast('请输入术语', 'error'); return }
    try {
      await termsApi.create({ canonical: newTerm.trim(), language: 'en', classification: 0 })
      toast('术语已创建'); setNewTerm(''); terms.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  function startEdit(t: Record<string, unknown>) {
    setEditing(t)
    setForm({
      canonical: String(t.canonical ?? ''),
      labelEn: String(t.labelEn ?? ''),
      definition: String(t.definition ?? ''),
      domain: String(t.domain ?? ''),
    })
  }

  async function saveEdit() {
    if (!editing) return
    try {
      await termsApi.update(Number(editing.id), form)
      toast('候选术语已修订', 'success'); setEditing(null); terms.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function confirmCandidate(t: Record<string, unknown>) {
    try {
      const r = await termsApi.confirm(Number(t.id)) as Record<string, unknown>
      toast(`已确认并发布为冻结领域本体节点 #${r.ontologyNodeId ?? '—'}`, 'success')
      terms.reload(); nodes.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  return (
    <div className="stack">
      <PageHead title="本体管理" desc="DM2 基础本体（L0 冻结底座）、标准术语集与运行术语库的一体化管理" />

      <div className="card">
        <div className="tabs">
          <button className={`tab ${tab === 'foundation' ? 'active' : ''}`} onClick={() => setTab('foundation')}><Orbit size={14} /> 基础本体图谱</button>
          <button className={`tab ${tab === 'standard' ? 'active' : ''}`} onClick={() => { setTab('standard'); setStdPage(1) }}><BookMarked size={14} /> 标准术语集</button>
          <button className={`tab ${tab === 'terms' ? 'active' : ''}`} onClick={() => setTab('terms')}><BookMarked size={14} /> 术语库</button>
          <button className={`tab ${tab === 'candidates' ? 'active' : ''}`} onClick={() => setTab('candidates')}><Pencil size={14} /> 待确认候选</button>
          <button className={`tab ${tab === 'ontology' ? 'active' : ''}`} onClick={() => setTab('ontology')}><Layers size={14} /> 领域本体节点</button>
        </div>
      </div>

      {tab === 'foundation' ? (
        <>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))' }}>
            <KpiCard label="DM2 数据组" value={foundation.data?.stats?.dataGroups ?? 12} hint="L0 冻结底座" />
            <KpiCard label="官方关系契约" value={foundation.data?.stats?.officialRelations ?? 37} hint="R01~R37" />
            <KpiCard label="L0 骨架边" value={foundation.data?.stats?.l0Edges ?? 0} hint="契约域值落边" />
            <KpiCard label="当前可见边" value={foundation.data?.stats?.visibleEdges ?? 0} hint={relFilter ? `筛选 ${relFilter}` : '按端点聚合'} />
            <KpiCard label="严格校验" value={foundation.data?.verify?.ok ? '通过' : '未通过'} hint="12 组 / 37 关系 / 全冻结" />
          </div>
          <div className="card">
            <div className="card-title spread">
              <span><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 基础本体图谱结构 · DM2 12 数据组</span>
              <span className="row" style={{ gap: 8 }}>
                <select className="select" value={relFilter} onChange={e => setRelFilter(e.target.value)}>
                  <option value="">全部 R01~R37 关系（聚合视图）</option>
                  {(foundation.data?.relations || []).map((r: Record<string, any>) => (
                    <option key={r.code} value={r.code}>{r.code} {r.labelZh} · {r.l0EdgeCount} 边</option>
                  ))}
                </select>
                <button className="btn btn-sm" onClick={foundation.reload}><RefreshCw size={13} /> 重新核验</button>
              </span>
            </div>
            {foundation.loading ? <Loading /> : foundation.error ? <ErrorBox message={foundation.error} onRetry={foundation.reload} /> : foundation.data ? (
              <OntologyGraph mode="foundation" nodes={foundation.data.nodes} edges={foundation.data.edges}
                relationFilter={relFilter || null} />
            ) : <Empty />}
            <p className="text-sm text-muted mt-4">
              基础本体依据 DoDAF v2.02 Vol.II DM2 12 数据组与 R01~R37 官方关系契约建立，L0 节点冻结不可编辑；领域本体（L1）均挂载于此底座。
            </p>
          </div>
          <div className="card">
            <div className="card-title spread">
              <span><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> DM2 关系契约（{foundation.data?.relations?.length ?? 37}）</span>
              <select className="select" value={tierFilter} onChange={e => setTierFilter(e.target.value)}>
                <option value="">全部来源层级</option>
                <option value="A_owl">A 类 · OWL 原生</option>
                <option value="B_datasemantic">B 类 · 数据语义</option>
                <option value="C_engineering">C 类 · 工程约束</option>
              </select>
            </div>
            <div style={{ maxHeight: 420, overflow: 'auto' }}>
              <table className="data-table">
                <thead><tr><th>编码</th><th>关系名</th><th>定义域→值域</th><th>层级</th><th>L0 边</th><th>实现</th><th>权威出处</th></tr></thead>
                <tbody>{(foundation.data?.relations || []).filter((r: Record<string, any>) =>
                  !tierFilter || String(r.sourceTier).startsWith(tierFilter.split('_')[0])
                ).map((r: Record<string, any>) => (
                  <tr key={r.code}>
                    <td className="mono"><b>{r.code}</b></td>
                    <td>{r.labelZh} <span className="text-xs text-muted">{r.name}</span></td>
                    <td className="mono text-xs">{r.domainRange}</td>
                    <td><span className="badge badge-info">{r.sourceTier}</span></td>
                    <td className="mono">{r.l0EdgeCount}</td>
                    <td><span className={`badge ${r.implementation === 'implemented' ? 'badge-ok' : ''}`}>{r.implementation}</span></td>
                    <td className="text-xs text-muted">{String(r.sourceNote || '').slice(0, 60)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        </>
      ) : tab === 'standard' ? (
        <>
          <div className="card">
            <div className="card-title"><Database size={14} style={{ verticalAlign: 'middle' }} /> 标准术语集 ↔ 术语库 ↔ 领域本体（主数据与运行投影）</div>
            <div className="text-sm" style={{ lineHeight: 1.8 }}>
              <div><b>标准术语集（主数据，{Number(stdStats.data?.total || 0)} 条）</b>：定名、定类、定归属。其中内部中英双语标准术语 {Number(((stdStats.data as any)?.byStatus || {}).internalStandard || 0)} 条、DoD JP 1-02 权威术语 {Number(((stdStats.data as any)?.byStatus || {}).dodOfficial || 0)} 条，附 {Number(stdStats.data?.aliasCount || 0)} 条别名；每条绑定六类要素、DM2 12 数据组与 R01~R37 关系码。</div>
              <div><b>术语库（运行词表，{Number(stdStats.data?.runningTermCount || 0)} 条）</b>：由标准术语集同步投影生成，承载中英主名、别名、缩写与抽取/对齐候选；全部 {Number(stdStats.data?.standardMappedTermCount || 0)} 条均通过 <span className="mono">standard_term_code</span> 强绑定标准术语集，绝非两套并行数据。</div>
              <div><b>领域本体（L1，{Number(stdStats.data?.l1NodeCount || 0)} 节点）</b>：标准术语生成 L1 节点并通过 R02 挂载 L0 基础本体；术语库经 <span className="mono">term_ontology_link</span> 关联本体节点，抽取与对齐共用同一套词典索引。</div>
            </div>
          </div>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(120px,1fr))' }}>
            <KpiCard label="标准术语" value={Number(stdStats.data?.total || 0)} hint="中英双语 + DoD 权威" />
            <KpiCard label="运行术语库" value={Number(stdStats.data?.runningTermCount || 0)} hint="standard_term_code 映射" />
            <KpiCard label="实体" value={Number(byType.entity || 0)} hint="entity" />
            <KpiCard label="关系" value={Number(byType.relation || 0)} hint="DM2 R01~R37" />
            <KpiCard label="规则" value={Number(byType.rule || 0)} hint="rule" />
            <KpiCard label="公理" value={Number(byType.axiom || 0)} hint="axiom" />
            <KpiCard label="函数" value={Number(byType.function || 0)} hint="function" />
            <KpiCard label="动作" value={Number(byType.action || 0)} hint="action" />
          </div>
          <div className="card">
            <div className="card-title spread">
              <span><BookMarked size={14} style={{ verticalAlign: 'middle' }} /> 内部标准术语集（{stdTerms.data?.total ?? 0}）</span>
              <button className="btn btn-sm" onClick={rebuildStandard}><RefreshCw size={13} /> 同步 DM2 本体</button>
            </div>
            <div className="form-row">
              <div className="field" style={{ minWidth: 220, flex: 1, margin: 0 }}>
                <label className="field-label">搜索中英文名 / 别名 / 编码</label>
                <input className="input" value={query} onChange={e => { setQuery(e.target.value); setStdPage(1) }} placeholder="如：火力 / fire support / R08" />
              </div>
              <div className="field" style={{ minWidth: 180, margin: 0 }}>
                <label className="field-label">本体要素类型</label>
                <select className="input" value={stdType} onChange={e => { setStdType(e.target.value); setStdPage(1) }}>
                  <option value="">全部六类要素</option>
                  <option value="entity">实体 entity</option>
                  <option value="relation">关系 relation</option>
                  <option value="rule">规则 rule</option>
                  <option value="axiom">公理 axiom</option>
                  <option value="function">函数 function</option>
                  <option value="action">动作 action</option>
                </select>
              </div>
            </div>
            {stdTerms.loading ? <Loading /> : stdTerms.error ? <ErrorBox message={stdTerms.error} onRetry={stdTerms.reload} /> :
              stdRows.length === 0 ? <Empty text="没有匹配的标准术语" /> : (
                <>
                  <div style={{ maxHeight: 600, overflow: 'auto' }}>
                    <table className="data-table">
                      <thead><tr><th>编码</th><th>中文标准名</th><th>英文标准名</th><th>要素</th><th>DM2 数据组</th><th>DM2 关系</th><th>别名</th><th>本体节点</th></tr></thead>
                      <tbody>{stdRows.map(t => (
                        <tr key={String(t.id)}>
                          <td className="mono text-xs">{String(t.term_code)}</td>
                          <td><b>{String(t.canonical_zh)}</b></td>
                          <td className="text-sm">{String(t.canonical_en)}</td>
                          <td><span className="badge badge-info">{String((t.element_type_zh as string) || t.element_type)}</span></td>
                          <td>{String(t.dm2_group ?? '—')}</td>
                          <td className="mono text-xs">{String(t.dm2_relation_code ?? '—')}</td>
                          <td className="text-xs text-muted">{((t.aliases as { alias?: string; label?: string }[]) || []).map(a => a.alias ?? a.label ?? '').filter(Boolean).slice(0, 3).join('、') || '—'}</td>
                          <td className="mono text-xs">{t.node_id ? `L1 #${t.node_id}` : '—'}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </div>
                  <Pagination total={stdTerms.data?.total} page={stdPage} limit={stdLimit}
                    onPage={setStdPage} onLimit={n => { setStdLimit(n); setStdPage(1) }} />
                </>
              )}
          </div>
        </>
      ) : tab !== 'ontology' ? (
        <>
          <div className="card">
            <div className="form-row">
              <div className="field" style={{ minWidth: 220, flex: 1, margin: 0 }}>
                <label className="field-label">搜索术语</label>
                <input className="input" value={query}
                  onChange={e => { setQuery(e.target.value); setTermPage(1) }} placeholder="canonical 或别名" />
              </div>
              <div className="field" style={{ minWidth: 220, margin: 0 }}>
                <label className="field-label">新增术语</label>
                <div className="row"><input className="input" value={newTerm} onChange={e => setNewTerm(e.target.value)} placeholder="输入英文术语" />
                  <button className="btn btn-sm" onClick={addTerm}><Plus size={13} /></button></div>
              </div>
            </div>
            <div className="row mt-4">
              <button className="btn btn-sm btn-primary" disabled={selected.size === 0} onClick={() => toOntology(null)}>
                <Network size={13} /> 选中进本体（{selected.size}）
              </button>
              <span className="text-sm text-muted">术语库是标准术语集的运行投影（中英主名/别名/缩写/候选），全部以 standard_term_code 绑定；进入本体后可在语义网中呈现</span>
            </div>
          </div>
          <div className="card">
            <div className="card-title"><BookMarked size={14} style={{ verticalAlign: 'middle' }} />
              {tab === 'candidates' ? '待人工确认的抽取候选' : '术语'}（{terms.data?.total ?? 0}）</div>
            {tab === 'candidates' && (
              <p className="text-sm text-muted">抽取生成的候选可人工修订；点击“确认发布”后才成为冻结领域本体，之后用户使用时不可再改。</p>
            )}
            {terms.loading ? <Loading /> : terms.error ? <ErrorBox message={terms.error} onRetry={terms.reload} /> :
              items.length === 0 ? <Empty text={search ? '没有匹配的术语' : '暂无术语'} /> : (
                <>
                  <div style={{ maxHeight: 600, overflow: 'auto' }}>
                    <table className="data-table">
                      <thead><tr><th></th><th>中文主名称</th><th>英文名（详情）</th><th>领域</th><th>状态</th><th>本体归属</th><th>来源</th><th>操作</th></tr></thead>
                      <tbody>{items.map((t: Record<string, unknown>) => {
                        const linked = (t.ontologyNodeIds as number[]) || []
                        const candidate = t.workflowStatus === 'candidate'
                        return (
                          <tr key={String(t.id)}>
                            <td><input type="checkbox" checked={selected.has(Number(t.id))} onChange={e => {
                              const s = new Set(selected); e.target.checked ? s.add(Number(t.id)) : s.delete(Number(t.id)); setSelected(s)
                            }} /></td>
                            <td><b>{String(t.canonical)}</b></td>
                            <td className="text-sm">{String(t.labelEn ?? '—')}</td>
                            <td>{String(t.domain ?? '—')}</td>
                            <td>{candidate ? <span className="badge badge-warn">待确认</span> : <span className="badge badge-ok">已确认</span>}</td>
                            <td>{linked.length > 0 ? <span className="badge badge-info">L1 #{linked[0]} · 冻结</span> : <span className="badge">未归属</span>}</td>
                            <td><button className={`btn btn-sm ${selTerm === Number(t.id) ? 'btn-primary' : ''}`}
                              onClick={() => setSelTerm(selTerm === Number(t.id) ? null : Number(t.id))}>来源</button></td>
                            <td className="row" style={{ gap: 4 }}>
                              {candidate ? (
                                <>
                                  <button className="btn btn-sm" onClick={() => startEdit(t)}><Pencil size={12} /> 修订</button>
                                  <button className="btn btn-sm btn-primary" onClick={() => confirmCandidate(t)}><CheckCircle2 size={12} /> 确认发布</button>
                                </>
                              ) : linked.length > 0 ? <span className="text-xs text-muted"><ShieldCheck size={12} /> 稳定只读</span> : (
                                <button className="btn btn-sm" onClick={() => toOntology(Number(t.id))}><Network size={12} /> 进本体</button>
                              )}
                            </td>
                          </tr>
                        )
                      })}</tbody>
                    </table>
                  </div>
                  <Pagination total={terms.data?.total} page={termPage} limit={termLimit}
                    onPage={setTermPage} onLimit={n => { setTermLimit(n); setTermPage(1) }} />
                </>
              )}
          </div>
          {selTerm != null && (
            <div className="card">
              <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 术语来源 · #{selTerm}</span>
                <button className="btn btn-sm" onClick={() => setSelTerm(null)}>关闭</button></div>
              <SourcePanel kind="term" id={selTerm} />
            </div>
          )}
          {editing && (
            <div className="card">
              <div className="card-title"><Pencil size={14} style={{ verticalAlign: 'middle' }} /> 修订候选 · #{String(editing.id)}</div>
              <div className="form-row">
                <div className="field" style={{ minWidth: 200, margin: 0 }}><label className="field-label">中文主名称</label>
                  <input className="input" value={form.canonical} onChange={e => setForm({ ...form, canonical: e.target.value })} /></div>
                <div className="field" style={{ minWidth: 200, margin: 0 }}><label className="field-label">英文名（详情）</label>
                  <input className="input" value={form.labelEn} onChange={e => setForm({ ...form, labelEn: e.target.value })} /></div>
                <div className="field" style={{ minWidth: 140, margin: 0 }}><label className="field-label">领域</label>
                  <input className="input" value={form.domain} onChange={e => setForm({ ...form, domain: e.target.value })} /></div>
              </div>
              <div className="field mt-4" style={{ margin: 0 }}><label className="field-label">定义</label>
                <input className="input" value={form.definition} onChange={e => setForm({ ...form, definition: e.target.value })} /></div>
              <div className="row mt-4" style={{ gap: 8 }}>
                <button className="btn btn-primary" onClick={saveEdit}>保存修订</button>
                <button className="btn" onClick={() => setEditing(null)}>取消</button>
              </div>
            </div>
          )}
        </>
      ) : (
        <div className="grid" style={{ gridTemplateColumns: selOnto != null ? '1.4fr 1fr' : '1fr' }}>
          <div className="card">
            <div className="card-title"><Layers size={14} style={{ verticalAlign: 'middle' }} /> 本体节点（{nodes.data?.total ?? 0}）</div>
            {nodes.loading ? <Loading /> : nodes.error ? <ErrorBox message={nodes.error} onRetry={nodes.reload} /> :
              (nodes.data?.items || []).length === 0 ? <Empty text="暂无本体节点，可在术语库勾选术语后批量沉淀" /> : (
                <>
                  <div style={{ maxHeight: 620, overflow: 'auto' }}>
                    <table className="data-table">
                      <thead><tr><th>ID</th><th>名称</th><th>英文名</th><th>层级</th><th>数据组</th><th>语义角色</th><th>来源</th></tr></thead>
                      <tbody>{(nodes.data?.items || []).map((n: Record<string, unknown>) => (
                        <tr key={String(n.id)} className={selOnto === Number(n.id) ? 'active' : ''} onClick={() => setSelOnto(Number(n.id))} style={{ cursor: 'pointer' }}>
                          <td className="mono">{String(n.id)}</td>
                          <td>{String(n.label_zh)}</td>
                          <td className="text-sm">{String(n.label_en ?? '—')}</td>
                          <td><span className={`badge ${n.layer === 'L0' ? 'badge-info' : 'badge-ok'}`}>{label('layer', n.layer)}</span></td>
                          <td>{String(n.data_group ?? '—')}</td>
                          <td className="text-sm">{String(n.semantic_role).split(',').map((r: string) => label('semanticRole', r.trim())).join('、') || '—'}</td>
                          <td>{n.source_ref && String(n.source_ref).toLowerCase() !== 'null'
                            ? <span className="badge badge-info" title={String(n.source_ref)}>有引用</span>
                            : <span className="text-xs text-muted">{n.frozen ? '基线' : '—'}</span>}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </div>
                  <Pagination total={nodes.data?.total} page={ontoPage} limit={ontoLimit}
                    onPage={setOntoPage} onLimit={n => { setOntoLimit(n); setOntoPage(1) }} />
                </>
              )}
          </div>
          {selOnto != null && (
            <div className="card">
              <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 本体来源 · #{selOnto}</span>
                <button className="btn btn-sm" onClick={() => setSelOnto(null)}>关闭</button></div>
              <SourcePanel kind="ontology" id={selOnto} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}
