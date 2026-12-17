import { useRef, useState } from 'react'
import { Upload, FileText, RefreshCw } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { documentsApi } from '@/lib/api'
import type { DocumentItem, Paragraph } from '@/types/api'

const CLASSIFICATIONS = [
  { v: 0, label: '公开' }, { v: 1, label: '内部' },
  { v: 2, label: '秘密' }, { v: 3, label: '机密' },
]

export default function Documents() {
  const toast = useToast()
  const list = useAsync(() => documentsApi.list(), [])
  const [selected, setSelected] = useState<number | null>(null)
  const [title, setTitle] = useState('')
  const [classification, setClassification] = useState(1)
  const [file, setFile] = useState<File | null>(null)
  const [importing, setImporting] = useState(false)
  const [parsing, setParsing] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const paras = useAsync(
    () => selected ? documentsApi.paragraphs(selected) : Promise.resolve({ items: [] as Paragraph[] }),
    [selected]
  )

  async function doImport() {
    if (!file) { toast('请选择文件', 'error'); return }
    setImporting(true)
    try {
      const res = await documentsApi.importFile(file, title || file.name, classification)
      toast(`导入成功，版本 #${res.versionId}`)
      setTitle(''); setFile(null)
      if (fileRef.current) fileRef.current.value = ''
      list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setImporting(false) }
  }

  async function doParse(doc: DocumentItem) {
    setParsing(true)
    try {
      // 从详情/列表推断最新版本：优先用解析端点需要的 versionId（这里用文档详情接口返回的字段或默认 1）
      const detail = await documentsApi.get(doc.id) as DocumentItem & { versionId?: number }
      const vid = detail.versionId || 1
      await documentsApi.parse(doc.id, vid)
      toast('解析完成')
      list.reload()
      if (selected === doc.id) paras.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setParsing(false) }
  }

  if (list.error) return <><PageHead title="文档管理" /><ErrorBox message={list.error} onRetry={list.reload} /></>

  const docs = list.data?.items || []

  return (
    <div className="stack">
      <PageHead title="文档管理" desc="导入条令原文、解析分段，作为知识加工链的起点" />

      <div className="grid" style={{ gridTemplateColumns: 'minmax(320px, 1fr) minmax(320px, 1.2fr)' }}>
        <div className="card">
          <div className="card-title"><Upload size={14} style={{ verticalAlign: 'middle' }} /> 导入文档</div>
          <div className="field">
            <label className="field-label">标题</label>
            <input className="input" value={title} onChange={e => setTitle(e.target.value)} placeholder="留空则使用文件名" />
          </div>
          <div className="field">
            <label className="field-label">密级</label>
            <select className="select" value={classification} onChange={e => setClassification(Number(e.target.value))}>
              {CLASSIFICATIONS.map(c => <option key={c.v} value={c.v}>{c.label}（{c.v}）</option>)}
            </select>
          </div>
          <div className="field">
            <label className="field-label">文件（TXT / PDF / DOCX）</label>
            <input ref={fileRef} className="input" type="file" accept=".txt,.pdf,.docx,.doc"
              onChange={e => setFile(e.target.files?.[0] || null)} />
          </div>
          <button className="btn btn-primary" onClick={doImport} disabled={importing}>
            {importing ? '导入中…' : '导入'}
          </button>
        </div>

        <div className="card">
          <div className="card-title"><FileText size={14} style={{ verticalAlign: 'middle' }} /> 文档列表（{docs.length}）</div>
          {list.loading ? <Loading /> : docs.length === 0 ? <Empty text="尚无文档，请先导入" /> : (
            <table className="data-table">
              <thead><tr><th>标题</th><th>密级</th><th>格式</th><th>页数</th><th>操作</th></tr></thead>
              <tbody>
                {docs.map(d => (
                  <tr key={d.id} className={selected === d.id ? 'active' : ''} onClick={() => setSelected(d.id)} style={{ cursor: 'pointer' }}>
                    <td>{d.title}</td>
                    <td><span className="badge badge-info">{d.classificationLabel}</span></td>
                    <td className="mono">{d.fmt}</td>
                    <td className="num mono">{d.pageCount}</td>
                    <td>
                      <button className="btn btn-sm" disabled={parsing} onClick={e => { e.stopPropagation(); doParse(d) }}>
                        <RefreshCw size={13} /> 解析
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {selected !== null && (
        <div className="card">
          <div className="card-title">段落浏览 · 文档 #{selected}</div>
          {paras.loading ? <Loading /> : paras.error ? <ErrorBox message={paras.error} onRetry={paras.reload} /> :
            (paras.data?.items || []).length === 0 ? <Empty text="暂无段落，请先解析文档" /> : (
              <div className="stack">
                {(paras.data?.items || []).map((p: Paragraph) => (
                  <div key={p.id} className="spread text-sm" style={{ alignItems: 'flex-start', borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 8 }}>
                    <span className="code" style={{ color: 'var(--color-meta)', whiteSpace: 'nowrap', marginRight: 12 }}>P{p.page_no}·{p.seq}</span>
                    <span style={{ flex: 1 }}>{p.text}</span>
                  </div>
                ))}
              </div>
            )}
        </div>
      )}
    </div>
  )
}
