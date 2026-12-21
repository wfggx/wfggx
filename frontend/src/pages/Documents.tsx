import { useEffect, useRef, useState } from 'react'
import { Upload, FileText, RefreshCw, Settings2, Languages, Check, Trash2, GitBranch, BookOpen } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, Pagination, useAsync, useToast, useDebounced } from '@/components/ui'
import { documentsApi, translationApi } from '@/lib/api'
import type { DocumentItem } from '@/types/api'

const CLASSIFICATIONS = [
  { v: 0, label: '公开' }, { v: 1, label: '内部' },
  { v: 2, label: '秘密' }, { v: 3, label: '机密' },
]

type DocPanel = 'paragraphs' | 'attributes' | 'translation' | 'compare' | 'relations'

const CHANNEL_LABEL: Record<string, string> = {
  cloud: '云端模型', ollama: 'Ollama 本地', rule: '规则兜底',
}

const RELATION_LABEL: Record<string, string> = {
  hierarchy: '分级（父→子）', reference: '关联引用', supersedes: '替代',
  derived: '派生', impact: '影响', conflict: '冲突',
}

export default function Documents() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const search = useDebounced(query)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const list = useAsync(
    () => documentsApi.list({ page, limit: pageSize, ...(search ? { q: search } : {}) }),
    [page, pageSize, search]
  )
  const [selected, setSelected] = useState<number | null>(null)
  const [panel, setPanel] = useState<DocPanel>('paragraphs')
  // 面板内长列表独立分页（真实库单文档段落可达数千）
  const [paraPage, setParaPage] = useState(1)
  const [transPage, setTransPage] = useState(1)
  const [cmpPage, setCmpPage] = useState(1)
  const PANEL_LIMIT = 50
  // 切换文档或面板时页码归 1（避免停在第 N 页却无数据的空列表）
  useEffect(() => { setParaPage(1); setTransPage(1); setCmpPage(1) }, [selected, panel])
  const [title, setTitle] = useState('')
  const [classification, setClassification] = useState(1)
  const [file, setFile] = useState<File | null>(null)
  const [importing, setImporting] = useState(false)
  const [parsing, setParsing] = useState(false)
  const [transMethod, setTransMethod] = useState<'auto' | 'rule'>('auto')
  const [generating, setGenerating] = useState(false)
  const [genInfo, setGenInfo] = useState<Record<string, unknown> | null>(null)
  const [relationTarget, setRelationTarget] = useState<number | ''>('')
  const [relationType, setRelationType] = useState('reference')
  const [relationNote, setRelationNote] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<DocumentItem | null>(null)
  const [deleteImpact, setDeleteImpact] = useState<Record<string, unknown> | null>(null)
  const [deleting, setDeleting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const paras = useAsync(
    () => selected !== null && panel === 'paragraphs'
      ? documentsApi.paragraphs(selected, { page: paraPage, limit: PANEL_LIMIT }) as Promise<{ items: Record<string, unknown>[]; total: number }>
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [selected, panel, paraPage]
  )
  const attrs = useAsync(
    () => selected !== null && panel === 'attributes'
      ? documentsApi.getAttributes(selected) : Promise.resolve(null),
    [selected, panel]
  )
  const translations = useAsync(
    () => selected !== null && panel === 'translation'
      ? translationApi.list(selected, { page: transPage, limit: PANEL_LIMIT })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [selected, panel, transPage]
  )
  const compare = useAsync(
    () => selected !== null && panel === 'compare'
      ? translationApi.compare(selected, { targetLang: 'zh', page: cmpPage, limit: PANEL_LIMIT })
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    [selected, panel, cmpPage]
  )
  const relations = useAsync(
    () => selected !== null && panel === 'relations'
      ? documentsApi.relations(selected) : Promise.resolve([] as Record<string, unknown>[]),
    [selected, panel]
  )

  async function saveRelation() {
    if (selected === null) return
    if (!relationTarget) { toast('请选择目标文档', 'error'); return }
    try {
      await documentsApi.addRelation(selected, {
        targetId: Number(relationTarget), relationType, note: relationNote || undefined,
      })
      toast('文档关系已保存', 'success')
      setRelationTarget(''); setRelationNote('')
      relations.reload(); list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function removeRelation(relationId: number) {
    if (selected === null) return
    try {
      await documentsApi.deleteRelation(selected, relationId)
      toast('关系已删除', 'success')
      relations.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function doImport() {
    if (!file) { toast('请选择文件', 'error'); return }
    setImporting(true)
    try {
      const res = await documentsApi.importFile(file, title || file.name, classification)
      toast(`导入成功，版本 #${res.versionId}`)
      setTitle(''); setFile(null)
      if (fileRef.current) fileRef.current.value = ''
      setQuery(''); setPage(1)
      list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setImporting(false) }
  }

  async function doParse(doc: DocumentItem) {
    setParsing(true)
    try {
      const detail = await documentsApi.get(doc.id) as DocumentItem & { versionId?: number }
      if (!detail.versionId) throw new Error('文档无版本，无法解析')
      const parseResult = await documentsApi.parse(doc.id, detail.versionId) as { warnings?: string[]; paragraphCount?: number } | undefined
      const warnings = parseResult?.warnings || []
      if (warnings.length) {
        // 后端为保护证据锚点跳过重解析，必须把告警透传给用户，避免误以为已刷新
        toast(warnings.join('；'), 'error')
      } else {
        toast(`解析完成${parseResult?.paragraphCount != null ? ` · ${parseResult.paragraphCount} 段` : ''}`)
      }
      list.reload()
      if (selected === doc.id) paras.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setParsing(false) }
  }

  async function askDelete(doc: DocumentItem) {
    setDeleteTarget(doc); setDeleteImpact(null)
    try {
      const r = await documentsApi.deleteImpact(doc.id) as Record<string, unknown>
      setDeleteImpact(r)
    } catch (e) { toast((e as Error).message, 'error'); setDeleteTarget(null) }
  }

  async function doDelete() {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await documentsApi.remove(deleteTarget.id)
      toast(`已删除文档「${deleteTarget.title}」`)
      if (selected === deleteTarget.id) setSelected(null)
      setDeleteTarget(null); setDeleteImpact(null)
      list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setDeleting(false) }
  }

  async function saveAttr(key: string, value: unknown) {
    if (selected === null) return
    try {
      await documentsApi.patchAttributes(selected, { [key]: value })
      toast('管理属性已保存')
      attrs.reload(); list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function genTranslation() {
    if (selected === null) return
    setGenerating(true)
    try {
      const r = await translationApi.generate(selected, {
        targetLang: 'zh', method: transMethod, limit: 300,
      }) as unknown as Record<string, unknown>
      setGenInfo(r)
      const breakdown = r.channelBreakdown as Record<string, number> | undefined
      const parts = breakdown
        ? Object.entries(breakdown).map(([k, v]) => `${CHANNEL_LABEL[k] || k} ${v}段`).join('，')
        : ''
      const degraded = Array.isArray(r.degradedFrom) && r.degradedFrom.length
        ? ` · 部分段落降级：${(r.degradedFrom as string[][]).map(x => x.join('→')).join('；')}`
        : ''
      toast(`已生成 ${r.generated ?? 0} 段译文${parts ? `（${parts}）` : ''}${degraded}`, 'success')
      translations.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setGenerating(false) }
  }

  async function saveTranslation(tid: number, text: string) {
    if (selected === null) return
    try {
      await translationApi.update(selected, tid, { translatedText: text, status: 'approved' })
      toast('译文已保存并批准')
      translations.reload()
      compare.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  if (list.error) return <><PageHead title="文档管理" /><ErrorBox message={list.error} onRetry={list.reload} /></>
  const docs = list.data?.items || []
  const a = attrs.data as Record<string, unknown> | null

  return (
    <div className="stack">
      <PageHead title="文档管理" desc="导入条令原文、解析分段、管理文档属性，并在文档内完成文本翻译与译文管理" />

      <div className="grid" style={{ gridTemplateColumns: 'minmax(300px, 0.9fr) minmax(320px, 1.1fr)' }}>
        <div className="card">
          <div className="card-title"><Upload size={14} style={{ verticalAlign: 'middle' }} /> 导入文档</div>
          <div className="field"><label className="field-label">标题</label>
            <input className="input" value={title} onChange={e => setTitle(e.target.value)} placeholder="留空则使用文件名" /></div>
          <div className="field"><label className="field-label">密级</label>
            <select className="select" value={classification} onChange={e => setClassification(Number(e.target.value))}>
              {CLASSIFICATIONS.map(c => <option key={c.v} value={c.v}>{c.label}（{c.v}）</option>)}
            </select></div>
          <div className="field"><label className="field-label">文件（TXT / PDF / Word / Excel）</label>
            <input ref={fileRef} className="input" type="file" accept=".txt,.pdf,.docx,.xlsx"
              onChange={e => setFile(e.target.files?.[0] || null)} />
            <div className="text-xs text-muted" style={{ marginTop: 4 }}>
              支持 .txt / .pdf / .docx / .xlsx；旧版 .doc / .xls 请先另存为新格式；PDF 按真实页、Word 按分页符、Excel 按工作表抽取
            </div></div>
          <button className="btn btn-primary" onClick={doImport} disabled={importing}>{importing ? '导入中…' : '导入'}</button>
        </div>

        <div className="card">
          <div className="card-title spread">
            <span><FileText size={14} style={{ verticalAlign: 'middle' }} /> 文档列表（{list.data?.total ?? 0}）</span>
            <input className="input" style={{ width: 180 }} value={query}
              onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="搜索标题/文号…" />
          </div>
          {list.loading ? <Loading /> : list.error ? <ErrorBox message={list.error} onRetry={list.reload} /> :
            docs.length === 0 ? <Empty text={search ? '没有匹配的文档' : '尚无文档，请先导入'} /> : (
              <>
                <div style={{ maxHeight: 420, overflow: 'auto' }}>
                  <table className="data-table">
                    <thead><tr><th>标题</th><th>文号</th><th>密级</th><th>页数</th><th>译文</th><th>操作</th></tr></thead>
                    <tbody>{docs.map(d => (
                      <tr key={d.id} className={selected === d.id ? 'active' : ''}>
                        <td><a onClick={() => { setSelected(d.id); setPanel('paragraphs') }} style={{ cursor: 'pointer' }}>{d.title}</a></td>
                        <td className="mono">{d.docNo || '—'}</td>
                        <td><span className="badge badge-info">{d.classificationLabel}</span></td>
                        <td className="num mono">{d.pageCount}</td>
                        <td><a onClick={() => { setSelected(d.id); setPanel('compare') }} style={{ cursor: 'pointer' }}
                          title={Number(d.translationCount) > 0 ? '查看逐段对照' : '尚未生成译文'}>
                          {Number(d.translationCount) > 0
                            ? <span className="badge badge-ok" style={{ whiteSpace: 'nowrap' }}><Languages size={11} /> {d.translationCount} 段</span>
                            : <span className="badge" style={{ opacity: 0.55 }}>—</span>}
                        </a></td>
                        <td><span className="row" style={{ gap: 6 }}>
                          <button className="btn btn-sm" disabled={parsing} onClick={() => doParse(d)}><RefreshCw size={13} /> 解析</button>
                          <button className="btn btn-sm btn-danger" title="删除文档" onClick={() => askDelete(d)}><Trash2 size={13} /></button>
                        </span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
                <Pagination total={list.data?.total} page={page} limit={pageSize}
                  onPage={setPage} onLimit={n => { setPageSize(n); setPage(1) }} />
              </>
            )}
        </div>
      </div>

      {selected !== null && (
        <div className="card">
          <div className="card-title">
            文档 #{selected} · {docs.find(d => d.id === selected)?.title}
            <span className="row" style={{ float: 'right', gap: 8 }}>
              <button className={`btn btn-sm ${panel === 'paragraphs' ? 'btn-primary' : ''}`} onClick={() => setPanel('paragraphs')}>段落浏览</button>
              <button className={`btn btn-sm ${panel === 'attributes' ? 'btn-primary' : ''}`} onClick={() => setPanel('attributes')}><Settings2 size={13} /> 管理属性</button>
              <button className={`btn btn-sm ${panel === 'translation' ? 'btn-primary' : ''}`} onClick={() => setPanel('translation')}><Languages size={13} /> 译文管理</button>
              <button className={`btn btn-sm ${panel === 'compare' ? 'btn-primary' : ''}`} onClick={() => setPanel('compare')}><BookOpen size={13} /> 逐段对照</button>
              <button className={`btn btn-sm ${panel === 'relations' ? 'btn-primary' : ''}`} onClick={() => setPanel('relations')}><GitBranch size={13} /> 文档关系</button>
            </span>
          </div>

          {panel === 'paragraphs' && (
            paras.loading ? <Loading /> : paras.error ? <ErrorBox message={paras.error} onRetry={paras.reload} /> :
              (paras.data?.items || []).length === 0 ? <Empty text="暂无段落，请先解析文档" /> : (
                <div style={{ maxHeight: 520, overflow: 'auto' }}>
                  {(paras.data?.items || []).map((p, i) => (
                    <div key={i} className="spread text-sm" style={{ alignItems: 'flex-start', borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 8 }}>
                      <span className="code" style={{ color: 'var(--color-meta)', whiteSpace: 'nowrap', marginRight: 12 }}>
                        P{String(p.pageNo ?? '—')}·{String(p.paraIndex ?? '')}</span>
                      <span style={{ flex: 1 }}>{String(p.text ?? '')}</span>
                    </div>
                  ))}
                </div>
              )
          )}
          {panel === 'paragraphs' && (paras.data?.total ?? 0) > PANEL_LIMIT && (
            <Pagination total={paras.data?.total ?? 0} page={paraPage} limit={PANEL_LIMIT} onPage={setParaPage} />
          )}

          {panel === 'attributes' && (
            attrs.loading ? <Loading /> : !a ? <Empty text="无属性数据" /> : (
              <div className="grid grid-2">
                {[
                  ['标题', 'title'], ['文号(docNo)', 'docNo'], ['修订号', 'revisionNo'],
                  ['发布机构', 'issuingOrg'], ['生效日期', 'effectiveFrom'], ['失效日期', 'effectiveTo'],
                ].map(([label, key]) => (
                  <div className="field" key={key}>
                    <label className="field-label">{label}</label>
                    <div className="row">
                      <input className="input" defaultValue={String(a[key] ?? '')} id={`attr-${key}`} />
                      <button className="btn btn-sm" onClick={() => saveAttr(key, (document.getElementById(`attr-${key}`) as HTMLInputElement).value)}>保存</button>
                    </div>
                  </div>
                ))}
                <div className="field"><label className="field-label">密级</label>
                  <select className="select" value={a.classification as number}
                    onChange={e => saveAttr('classification', Number(e.target.value))}>
                    {CLASSIFICATIONS.map(c => <option key={c.v} value={c.v}>{c.label}</option>)}
                  </select></div>
                <div className="field"><label className="field-label">语言</label>
                  <select className="select" value={String(a.language || 'auto')}
                    onChange={e => saveAttr('language', e.target.value)}>
                    <option value="auto">自动</option><option value="en">英文</option><option value="zh">中文</option>
                  </select></div>
              </div>
            )
          )}

          {panel === 'compare' && (
            <div className="stack">
              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                <span className="text-sm text-muted">
                  以原文段落为骨架逐段对齐译文（含未生成译文的段落），可在右侧直接校对并批准。
                </span>
                <button className="btn btn-sm" style={{ marginLeft: 'auto' }}
                  onClick={() => setPanel('translation')}><Languages size={13} /> 去生成译文</button>
              </div>
              {compare.loading ? <Loading /> : compare.error ? <ErrorBox message={compare.error} onRetry={compare.reload} /> :
                (compare.data?.items || []).length === 0 ? <Empty text="暂无段落，请先解析文档" /> : (
                  <div className="cmp-table">
                    <div className="cmp-head">
                      <div>原文段落 <small>SOURCE</small></div>
                      <div>中文译文 <small>TARGET · zh</small></div>
                    </div>
                    <div className="cmp-body">
                      {(compare.data?.items || []).map((s, i) => (
                        <CompareRow key={i} seg={s} onSave={saveTranslation} />
                      ))}
                    </div>
                  </div>
                )}
            </div>
          )}
          {panel === 'compare' && (compare.data?.total ?? 0) > PANEL_LIMIT && (
            <Pagination total={compare.data?.total ?? 0} page={cmpPage} limit={PANEL_LIMIT} onPage={setCmpPage} />
          )}

          {panel === 'relations' && (
            <div className="stack">
              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                <select className="select" value={relationTarget}
                  onChange={e => setRelationTarget(e.target.value ? Number(e.target.value) : '')}>
                  <option value="">选择目标文档…</option>
                  {docs.filter(d => d.id !== selected).map(d => (
                    <option key={d.id} value={d.id}>{d.title}</option>
                  ))}
                </select>
                <select className="select" value={relationType}
                  onChange={e => setRelationType(e.target.value)}>
                  {Object.entries(RELATION_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
                <input className="input" style={{ flex: 1 }} value={relationNote}
                  onChange={e => setRelationNote(e.target.value)} placeholder="关系说明（可选）" />
                <button className="btn btn-primary" onClick={saveRelation}>新增关系</button>
              </div>
              <p className="text-sm text-muted">关系密级取两端最高值；分级关系（父→子）只允许每个子文档有一个父级。删除文档时会自动清理其全部关系并计入影响评估。</p>
              {relations.loading ? <Loading /> : relations.error ? <ErrorBox message={relations.error} onRetry={relations.reload} /> :
                (relations.data || []).length === 0 ? <Empty text="暂无文档关系，可在上方新增分级/关联/影响关系" /> : (
                  <div style={{ overflow: 'auto', maxHeight: 420 }}>
                    <table className="data-table">
                      <thead><tr><th>方向</th><th>类型</th><th>另一方文档</th><th>说明</th><th>密级</th><th>操作</th></tr></thead>
                      <tbody>{(relations.data || []).map(r => {
                        const outgoing = Number(r.source_id) === selected
                        const other = outgoing ? String(r.target_title || '') : String(r.source_title || '')
                        const clr = Math.max(Number(r.source_classification || 0), Number(r.target_classification || 0))
                        return (
                          <tr key={Number(r.id)}>
                            <td>{outgoing ? '出站 →' : '入站 ←'}</td>
                            <td><span className="badge badge-info">{RELATION_LABEL[String(r.relation_type)] || String(r.relation_type)}</span></td>
                            <td>{other}</td>
                            <td>{String(r.note || '—')}</td>
                            <td>{clr}</td>
                            <td><button className="btn btn-sm btn-danger" onClick={() => removeRelation(Number(r.id))}>删除</button></td>
                          </tr>
                        )
                      })}</tbody>
                    </table>
                  </div>
                )}
            </div>
          )}

          {panel === 'translation' && (
            <div className="stack">
              <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
                <select className="select" value={transMethod}
                  onChange={e => setTransMethod(e.target.value as 'auto' | 'rule')}
                  title="自动模式走 AI 三级降级链；强制规则模式离线可审计">
                  <option value="auto">AI 三级降级（云端→Ollama→规则）</option>
                  <option value="rule">强制规则通道（离线兜底）</option>
                </select>
                <button className="btn btn-primary" onClick={genTranslation} disabled={generating}>
                  <Languages size={14} /> {generating ? '生成中…' : '生成中文译文'}
                </button>
                <span className="text-sm text-muted">译文按段落锚点并存，不改写原文；生成后可逐段校对批准</span>
              </div>
              {genInfo && (
                <div className="text-sm text-muted" style={{ paddingLeft: 2 }}>
                  本次生成：主通道 <b>{CHANNEL_LABEL[String(genInfo.channel)] || String(genInfo.channel)}</b>
                  {genInfo.model ? ` · 模型 ${String(genInfo.model)}` : ''}
                  {genInfo.avgConfidence !== undefined ? ` · 平均置信度 ${String(genInfo.avgConfidence)}` : ''}
                  {Array.isArray(genInfo.degradedFrom) && genInfo.degradedFrom.length > 0
                    ? ` · 降级轨迹 ${(genInfo.degradedFrom as string[][]).map(x => x.join('→')).join('；')}` : ''}
                </div>
              )}
              {translations.loading ? <Loading /> : (translations.data?.items || []).length === 0 ?
                <Empty text="暂无译文，点击上方按钮生成" /> : (
                  <div style={{ maxHeight: 520, overflow: 'auto' }}>
                    {(translations.data?.items || []).map((t, i) => (
                      <TransRow key={i} t={t} onSave={saveTranslation} />
                    ))}
                  </div>
                )}
              {(translations.data?.total ?? 0) > PANEL_LIMIT && (
                <Pagination total={translations.data?.total ?? 0} page={transPage} limit={PANEL_LIMIT} onPage={setTransPage} />
              )}
            </div>
          )}
        </div>
      )}

      {deleteTarget && (
        <div className="modal-backdrop" onClick={() => setDeleteTarget(null)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="card-title"><Trash2 size={14} style={{ verticalAlign: 'middle', color: 'var(--color-danger)' }} /> 删除文档</div>
            <p className="text-sm">确定删除文档「{deleteTarget.title}」吗？此操作将从文档列表隐藏，可追溯审计。</p>
            {deleteImpact ? (
              <div className="text-sm text-muted" style={{ marginTop: 8 }}>
                影响评估：{String(deleteImpact.versions ?? '—')} 个版本 · {String(deleteImpact.paragraphs ?? '—')} 段落 ·
                <b style={{ color: 'var(--color-warn)' }}> {String(deleteImpact.instances ?? '—')} 个知识实例</b> · {String(deleteImpact.evidence ?? '—')} 条证据 ·
                <b style={{ color: 'var(--color-warn)' }}> {String(deleteImpact.relatedDocs ?? '—')} 条文档关系</b>。
                <div style={{ marginTop: 6 }}>已沉淀的知识实例与证据将<b>保留</b>，仅文档本体被软删除。</div>
              </div>
            ) : <div className="text-sm text-muted">正在评估影响…</div>}
            <div className="row" style={{ justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button className="btn btn-sm" onClick={() => setDeleteTarget(null)}>取消</button>
              <button className="btn btn-sm btn-danger" disabled={deleting || !deleteImpact} onClick={doDelete}>
                {deleting ? '删除中…' : '确认删除'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function TransRow({ t, onSave }: { t: Record<string, unknown>; onSave: (id: number, text: string) => void }) {
  const [text, setText] = useState(String(t.translatedText ?? ''))
  const status = String(t.status ?? 'draft')
  const channel = String(t.channel ?? t.method ?? 'rule')
  const degraded = Array.isArray(t.degradedFrom) ? (t.degradedFrom as string[]) : []
  const conf = typeof t.confidence === 'number' ? t.confidence : null
  return (
    <div className="stack" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 10, marginBottom: 10 }}>
      <div className="spread text-sm">
        <span className="code">段{String(t.paraId ?? '—')} · {CHANNEL_LABEL[channel] || channel}{conf !== null ? ` · 置信 ${conf}` : ''}</span>
        <span className="row" style={{ gap: 8 }}>
          <span className={`badge ${channel === 'rule' ? 'badge-warn' : 'badge-info'}`}>{CHANNEL_LABEL[channel] || channel}</span>
          <span className={`badge ${status === 'approved' ? 'badge-ok' : 'badge-warn'}`}>{status}</span>
        </span>
      </div>
      {degraded.length > 0 && (
        <div className="text-xs text-muted">降级轨迹：{degraded.join(' → ')}（最终落到{CHANNEL_LABEL[channel] || channel}）</div>
      )}
      <div className="text-sm text-muted">{String(t.sourceText ?? '')}</div>
      <div className="row">
        <textarea className="textarea" value={text} onChange={e => setText(e.target.value)} rows={2} style={{ flex: 1 }} />
        <button className="btn btn-sm" disabled={status === 'approved'} onClick={() => onSave(Number(t.id), text)}>
          <Check size={13} /> 保存并批准
        </button>
      </div>
    </div>
  )
}

/** 逐段对照行：左原文、右译文，逐段可校对批准 */
function CompareRow({ seg, onSave }: { seg: Record<string, unknown>; onSave: (id: number, text: string) => void }) {
  const tid = seg.translationId != null ? Number(seg.translationId) : null
  const status = String(seg.status ?? 'missing')
  const [text, setText] = useState(String(seg.translatedText ?? ''))
  const conf = typeof seg.confidence === 'number' ? seg.confidence : null
  return (
    <div className="cmp-row">
      <div className="cmp-src">
        <div className="cmp-meta">
          <span className="code">P{String(seg.pageNo ?? '—')}·{String(seg.paraIndex ?? '')}</span>
          <span className="text-xs text-muted">{String(seg.sourceText ?? '').length} 字</span>
        </div>
        <div className="cmp-text">{String(seg.sourceText ?? '')}</div>
      </div>
      <div className="cmp-tgt">
        <div className="cmp-meta">
          {tid !== null ? (
            <>
              <span className={`badge ${status === 'approved' ? 'badge-ok' : 'badge-warn'}`}>{status}</span>
              <span className="text-xs text-muted">{CHANNEL_LABEL[String(seg.channel)] || String(seg.channel)}{conf !== null ? ` · 置信 ${conf}` : ''}</span>
            </>
          ) : <span className="badge badge-warn">未生成</span>}
        </div>
        {tid !== null ? (
          <>
            <textarea className="textarea" value={text} onChange={e => setText(e.target.value)} rows={3} />
            <button className="btn btn-sm" disabled={status === 'approved'}
              onClick={() => onSave(tid, text)}><Check size={13} /> 保存并批准</button>
          </>
        ) : (
          <div className="cmp-text text-muted">尚未生成译文，请到「译文管理」生成后逐段对照。</div>
        )}
      </div>
    </div>
  )
}
