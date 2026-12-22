import { useEffect, useState } from 'react'
import { ScanSearch, Play, Tags, Database, CheckCircle2, ClipboardCheck, Layers } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast } from '@/components/ui'
import { documentsApi, extractionApi, ontologyGraphApi, termsApi, termExtractionApi } from '@/lib/api'
import ReviewPanel from '@/components/ReviewPanel'
import type { ExtractionResult, DocumentItem, ExtractionJob } from '@/types/api'

export default function Extraction() {
  const toast = useToast()
  const docs = useAsync(() => documentsApi.list(), [])
  const terms = useAsync(() => termsApi.list({ limit: 200 }), [])
  const [stage, setStage] = useState<'extract' | 'review'>('extract')
  const [tab, setTab] = useState<'general' | 'term'>('general')
  const [docId, setDocId] = useState<number | null>(null)
  const [jobId, setJobId] = useState<number | null>(null)
  const [job, setJob] = useState<ExtractionJob | null>(null)
  const [running, setRunning] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [termSel, setTermSel] = useState<Set<string>>(new Set())
  const [termJobId, setTermJobId] = useState<number | null>(null)
  const [resultPage, setResultPage] = useState(1)
  const [scopeType, setScopeType] = useState('')
  const [scopeGroup, setScopeGroup] = useState('')
  const [scopeDomain, setScopeDomain] = useState('')
  const facets = useAsync(() => ontologyGraphApi.facets(), [])
  const RESULT_LIMIT = 50

  const results = useAsync(
    () => jobId && job?.status === 'done'
      ? extractionApi.results(jobId, { page: resultPage, limit: RESULT_LIMIT }) as Promise<{ items: ExtractionResult[]; total: number }>
      : Promise.resolve({ items: [] as ExtractionResult[], total: 0 }),
    [jobId, job?.status, resultPage]
  )
  // 换作业后结果页码归 1
  useEffect(() => { setResultPage(1) }, [jobId])

  // 抽取是异步任务：提交后轮询状态，运行中显示进度，完成后再加载结果
  useEffect(() => {
    if (jobId === null || job?.status === 'done') return
    let alive = true
    const timer = window.setInterval(async () => {
      try {
        const j = await extractionApi.getJob(jobId)
        if (!alive) return
        setJob(j)
        if (j.status === 'done' || j.status === 'failed') window.clearInterval(timer)
      } catch { /* 轮询失败不打断，下轮重试 */ }
    }, 1500)
    return () => { alive = false; window.clearInterval(timer) }
  }, [jobId, job?.status])
  const termResults = useAsync(
    () => termJobId ? termExtractionApi.results(termJobId) : Promise.resolve({ items: [] as Record<string, unknown>[] }),
    [termJobId]
  )

  async function runJob() {
    if (!docId) { toast('请先选择文档', 'error'); return }
    setRunning(true)
    try {
      const detail = await documentsApi.get(docId) as DocumentItem & { versionId?: number }
      if (!detail.versionId) { toast('文档无版本，请先导入并解析', 'error'); return }
      const scope: Record<string, string[]> = {}
      if (scopeType) scope.elementTypes = [scopeType]
      if (scopeGroup) scope.dataGroups = [scopeGroup]
      if (scopeDomain) scope.domains = [scopeDomain]
      const j = await extractionApi.createJob(docId, detail.versionId,
        Object.keys(scope).length ? scope : undefined)
      setJobId(j.id)
      setJob({ ...j, status: j.status || 'running' })
      setSelected(new Set())
      // 抽取为同步任务：返回时已完成，直接展示真实进度而非含糊的"提交中"
      const prog = (j as { progress?: { done?: number; total?: number; conforms?: number } }).progress
      const anchors = (j as { ontologyScope?: { anchorCount?: number } }).ontologyScope?.anchorCount
      if (j.status === 'done' && prog?.done != null) {
        toast(`领域本体锚定抽取完成：${anchors ?? '—'} 个本体锚点，已处理 ${prog.done}/${prog.total ?? '?'} 段，合规 ${prog.conforms ?? 0} 条`)
      } else {
        toast('抽取任务已提交，正在处理…')
      }
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setRunning(false) }
  }

  async function doToTerms(all: boolean) {
    if (jobId === null) return
    try {
      const r = await extractionApi.toTerms(jobId, all ? { all: true } : { resultIds: [...selected] })
      toast(`已批量进入术语：${(r as { adopted?: number }).adopted ?? 0} 条`)
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function doToInstances(all: boolean) {
    if (jobId === null) return
    try {
      const r = await extractionApi.toInstances(jobId, all ? { all: true } : { resultIds: [...selected] })
      toast(`已传入知识实例：${r.promoted ?? 0} 条（已存在 ${r.alreadyPromoted ?? 0}、无证据跳过 ${r.skipped ?? 0}）`, 'success')
      results.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const allTermSurfaces = (terms.data?.items || []).map((t: Record<string, unknown>) => String(t.canonical))

  async function runTermExtraction() {
    if (!docId) { toast('请先选择文档', 'error'); return }
    setRunning(true)
    try {
      const detail = await documentsApi.get(docId) as DocumentItem & { versionId?: number }
      if (!detail.versionId) { toast('文档无版本', 'error'); return }
      const picked = termSel.size > 0 ? [...termSel] : allTermSurfaces.slice(0, 20)
      if (picked.length === 0) { toast('请先维护术语库', 'error'); return }
      const r = await termExtractionApi.create(docId, detail.versionId, picked) as { jobId: number; candidateCount: number }
      setTermJobId(r.jobId)
      toast(`术语抽取完成：${r.candidateCount} 个候选`)
      termResults.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setRunning(false) }
  }

  async function doSaveInstances() {
    if (termJobId === null) return
    try {
      const r = await termExtractionApi.saveInstances(termJobId, { all: true }) as { promoted?: number }
      toast(`已保存进知识实例：${r.promoted ?? 0} 条`)
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const docList = docs.data?.items || []
  const resultList = results.data?.items || []
  const tResults = termResults.data?.items || []

  return (
    <div className="stack">
      <PageHead title="要素加工" desc="依据 L1 领域本体（六类要素 + DM2 关系契约）锚定抽取实例候选，复核后沉淀为知识实例" />

      <div className="tabs">
        <button className={`tab ${stage === 'extract' ? 'active' : ''}`} onClick={() => setStage('extract')}>
          <ScanSearch size={14} /> ① 要素抽取
        </button>
        <button className={`tab ${stage === 'review' ? 'active' : ''}`} onClick={() => setStage('review')}>
          <ClipboardCheck size={14} /> ② 复核裁定
        </button>
      </div>

      {stage === 'review' ? <ReviewPanel /> : (
      <>
      <div className="card">
        <div className="tabs">
          <button className={`tab ${tab === 'general' ? 'active' : ''}`} onClick={() => setTab('general')}>
            <ScanSearch size={14} /> 通用要素抽取（基于领域本体）
          </button>
          <button className={`tab ${tab === 'term' ? 'active' : ''}`} onClick={() => setTab('term')}>
            <Tags size={14} /> 术语定向抽取（辅助补抽）
          </button>
        </div>
        {tab === 'general' && (
          <>
            <div className="card-title mt-4"><Layers size={14} style={{ verticalAlign: 'middle' }} /> 抽取依据 · 领域本体范围（L1 节点 / DM2 关系契约）</div>
            <div className="form-row">
              <div className="field" style={{ minWidth: 140, margin: 0 }}>
                <label className="field-label">本体要素类型</label>
                <select className="select" value={scopeType} onChange={e => setScopeType(e.target.value)}>
                  <option value="">全部六类要素</option>
                  {(facets.data?.elementTypes || []).filter((o: any) => o.value !== 'task').map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                <label className="field-label">DM2 数据组范围</label>
                <select className="select" value={scopeGroup} onChange={e => setScopeGroup(e.target.value)}>
                  <option value="">全部 12 组</option>
                  {(facets.data?.dataGroups || []).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: 180, margin: 0 }}>
                <label className="field-label">领域来源</label>
                <select className="select" value={scopeDomain} onChange={e => setScopeDomain(e.target.value)}>
                  <option value="">内部标准 + DoD 权威</option>
                  {(facets.data?.domains || []).filter((o: any) =>
                    ['internal_standard', 'dod_official'].includes(o.value)).map((o: any) => (
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                </select>
              </div>
              {(job as any)?.ontologyScope?.anchorCount != null && (
                <div className="field" style={{ minWidth: 160, margin: 0 }}>
                  <label className="field-label">本次本体锚点</label>
                  <div className="badge badge-info" style={{ marginTop: 6 }}>
                    {(job as any).ontologyScope.anchorCount} 条 · 依据 {(job as any).ontologyScope.basis || 'domain_ontology'}
                  </div>
                </div>
              )}
            </div>
          </>
        )}
        <div className="form-row mt-4">
          <div className="field" style={{ minWidth: 260, flex: 1, margin: 0 }}>
            <label className="field-label">选择文档</label>
            <select className="select" value={docId ?? ''} onChange={e => { setDocId(Number(e.target.value) || null); setJobId(null); setJob(null); setTermJobId(null) }}>
              <option value="">— 请选择 —</option>
              {docList.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
          </div>
          {tab === 'general'
            ? <button className="btn btn-primary" onClick={runJob} disabled={running || !docId}><Play size={14} /> {running ? '提交中…' : '启动抽取'}</button>
            : <button className="btn btn-primary" onClick={runTermExtraction} disabled={running || !docId}><Tags size={14} /> {running ? '抽取中…' : '术语抽取'}</button>}
        </div>
      </div>

      {tab === 'general' ? (
        <div className="card">
          <div className="card-title">
            <ScanSearch size={14} style={{ verticalAlign: 'middle' }} /> 抽取结果（{results.data?.total ?? resultList.length}）
            <span className="row" style={{ float: 'right', gap: 8 }}>
              <AsyncButton className="btn btn-sm" busyText="处理中…" disabled={jobId === null || selected.size === 0}
                onRun={() => doToInstances(false)} icon={<CheckCircle2 size={13} />}>选中进知识实例（{selected.size}）</AsyncButton>
              <AsyncButton className="btn btn-sm btn-primary" busyText="处理中…" disabled={jobId === null || resultList.length === 0}
                onRun={() => doToInstances(true)} icon={<Database size={13} />}>全部合规候选进知识实例</AsyncButton>
              <AsyncButton className="btn btn-sm" busyText="处理中…" disabled={jobId === null || selected.size === 0}
                onRun={() => doToTerms(false)} icon={<Tags size={13} />}>进术语</AsyncButton>
            </span>
          </div>
          {jobId === null ? <Empty text="选择文档与领域本体范围，点击「启动抽取」生成带本体锚点的实例候选" /> :
            job?.status === 'running' || job?.status === 'queued' ? (
              <div className="state-box">
                <Loading text="正在抽取，请稍候…" />
                {job?.progress != null && (
                  <div className="text-sm text-muted mt-4">
                    已处理 {Number((job.progress as Record<string, unknown>).done ?? 0)} / {Number((job.progress as Record<string, unknown>).total ?? 0)} 段
                  </div>
                )}
              </div>
            ) : job?.status === 'failed' ? (
              <ErrorBox message={job.error ? String(job.error) : '抽取失败'} />
            ) : results.loading ? <Loading /> : results.error ? <ErrorBox message={results.error} onRetry={results.reload} /> :
            resultList.length === 0 ? <Empty text="本次未抽取到候选，可尝试术语定向抽取" /> : (
              <div style={{ maxHeight: 560, overflow: 'auto' }}>
                <table className="data-table">
                  <thead><tr>
                    <th></th><th>#</th><th>要素实例文本</th><th>本体要素</th><th>DM2 组</th><th>本体锚点</th><th>关系码</th><th>领域核对</th><th>置信度</th><th>合规</th>
                  </tr></thead>
                  <tbody>{resultList.map((r, i) => {
                    const p = (r.payload || {}) as Record<string, any>
                    const dc = p.domainCheck as Record<string, any> | undefined
                    return (
                    <tr key={r.id ?? i}>
                      <td><input type="checkbox" checked={selected.has(r.id)} onChange={e => {
                        const s = new Set(selected); e.target.checked ? s.add(r.id) : s.delete(r.id); setSelected(s)
                      }} /></td>
                      <td className="mono text-muted">{i + 1}</td>
                      <td><b>{p.label || r.label || p.text || r.text || '—'}</b> <span className="text-xs text-muted">{p.term || ''}</span></td>
                      <td><span className="badge badge-info">{p.elementType || p.layer || '—'}</span></td>
                      <td className="text-xs">{p.dm2Group || '—'}</td>
                      <td className="mono text-xs">{p.ontology_node_id ? `L1 #${p.ontology_node_id}` : p.standardTermCode || '—'}</td>
                      <td className="mono text-xs">{p.dm2RelationCode || p.relation?.type || '—'}</td>
                      <td className="text-xs">{dc ? (dc.status === 'conforms' ? '覆盖完整' : dc.status === 'partial' ? '部分覆盖' : '未匹配任务') : '—'}</td>
                      <td className="mono">{r.confidence != null ? `${(r.confidence * 100).toFixed(0)}%` : '—'}</td>
                      <td>{r.conforms ? <span className="badge badge-ok">合规</span> : <span className="badge badge-warn">待核</span>}</td>
                    </tr>
                    )
                  })}</tbody>
                </table>
              </div>
            )}
          {(results.data?.total ?? 0) > RESULT_LIMIT && (
            <Pagination total={results.data?.total ?? 0} page={resultPage} limit={RESULT_LIMIT} onPage={setResultPage} />
          )}
        </div>
      ) : (
        <>
          <div className="card">
            <div className="card-title"><Tags size={14} style={{ verticalAlign: 'middle' }} /> 参与抽取的术语（勾选；不选则用术语库前 20）</div>
            {terms.loading ? <Loading /> : allTermSurfaces.length === 0 ? <Empty text="术语库为空，请先在术语对齐中采纳术语" /> : (
              <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
                {allTermSurfaces.map((t, i) => (
                  <button key={i} className={`btn btn-sm ${termSel.has(t) ? 'btn-primary' : ''}`}
                    onClick={() => { const s = new Set(termSel); s.has(t) ? s.delete(t) : s.add(t); setTermSel(s) }}>
                    {t}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="card">
            <div className="card-title">
              <Database size={14} style={{ verticalAlign: 'middle' }} /> 术语抽取候选（{tResults.length}）
              <button className="btn btn-sm btn-primary" style={{ float: 'right' }}
                disabled={termJobId === null || tResults.length === 0} onClick={doSaveInstances}>
                <CheckCircle2 size={13} /> 全部保存进知识实例
              </button>
            </div>
            {termJobId === null ? <Empty text="运行术语抽取后查看候选" /> :
              termResults.loading ? <Loading /> : tResults.length === 0 ? <Empty text="未命中术语" /> : (
                <div style={{ maxHeight: 520, overflow: 'auto' }}>
                  <table className="data-table">
                    <thead><tr><th>#</th><th>术语</th><th>命中标签</th><th>页</th><th>置信度</th><th>证据</th></tr></thead>
                    <tbody>{tResults.map((r, i) => (
                      <tr key={i}>
                        <td className="mono text-muted">{i + 1}</td>
                        <td>{String(r.label ?? '—')}</td>
                        <td className="text-sm">{String(r.term ?? '—')}</td>
                        <td className="mono">{String(r.pageNo ?? '—')}</td>
                        <td className="mono">{r.confidence != null ? `${(Number(r.confidence) * 100).toFixed(0)}%` : '—'}</td>
                        <td><span className="badge badge-info">锚点 {String(r.evidenceCount ?? 0)}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              )}
          </div>
        </>
      )}
      </>
      )}
    </div>
  )
}
