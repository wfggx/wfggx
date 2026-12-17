import { useState } from 'react'
import { Package, Download, Eye } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { subsetsApi } from '@/lib/api'
import type { Subset } from '@/types/api'

export default function Subsets() {
  const toast = useToast()
  const list = useAsync(() => subsetsApi.list(), [])
  const [name, setName] = useState('')
  const [maxClearance, setMaxClearance] = useState(3)
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)

  const filter = { maxClearance, name: name || undefined }

  async function doPreview() {
    setBusy(true)
    try {
      const res = await subsetsApi.preview(filter)
      setPreview(res)
      toast('预览生成完成')
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setBusy(false) }
  }

  async function doCreate() {
    setBusy(true)
    try {
      await subsetsApi.create({ ...filter, publish: false })
      toast('裁剪包已创建')
      list.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setBusy(false) }
  }

  async function doExport(s: Subset) {
    try {
      const res = await subsetsApi.export(s.id, { recipientClearance: maxClearance })
      toast('导出成功')
      const blob = new Blob([JSON.stringify(res, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = `subset-${s.id}.json`; a.click()
      URL.revokeObjectURL(url)
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const items = list.data?.items || []

  return (
    <div className="stack">
      <PageHead title="裁剪包" desc="按密级与标签裁剪知识子集，生成 12 项 manifest 并导出" />

      <div className="grid" style={{ gridTemplateColumns: '1fr 1.3fr' }}>
        <div className="card">
          <div className="card-title"><Package size={14} style={{ verticalAlign: 'middle' }} /> 构建裁剪包</div>
          <div className="field">
            <label className="field-label">名称</label>
            <input className="input" value={name} onChange={e => setName(e.target.value)} placeholder="可选" />
          </div>
          <div className="field">
            <label className="field-label">最大密级（接收方）</label>
            <select className="select" value={maxClearance} onChange={e => setMaxClearance(Number(e.target.value))}>
              <option value={0}>0 公开</option><option value={1}>1 内部</option>
              <option value={2}>2 秘密</option><option value={3}>3 机密</option>
            </select>
          </div>
          <div className="row">
            <button className="btn" onClick={doPreview} disabled={busy}><Eye size={14} /> 预览</button>
            <button className="btn btn-primary" onClick={doCreate} disabled={busy}>创建</button>
          </div>
          {preview && (
            <pre style={{ background: 'var(--color-surface-muted)', padding: 12, borderRadius: 8, overflowX: 'auto', fontSize: 11, marginTop: 16 }}>
              {JSON.stringify(preview, null, 2).slice(0, 1200)}
            </pre>
          )}
        </div>

        <div className="card">
          <div className="card-title">裁剪包列表（{items.length}）</div>
          {list.loading ? <Loading /> : list.error ? <ErrorBox message={list.error} onRetry={list.reload} /> :
            items.length === 0 ? <Empty text="暂无裁剪包" /> : (
              <table className="data-table">
                <thead><tr><th>#</th><th>名称</th><th>密级</th><th>状态</th><th>导出</th></tr></thead>
                <tbody>
                  {items.map(s => (
                    <tr key={s.id}>
                      <td className="mono">{s.id}</td>
                      <td>{s.name || '—'}</td>
                      <td className="mono">{s.classification}</td>
                      <td><span className={`badge ${s.published ? 'badge-ok' : 'badge-warn'}`}>{s.published ? '已发布' : '草稿'}</span></td>
                      <td><button className="btn btn-sm" onClick={() => doExport(s)}><Download size={13} /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
        </div>
      </div>
    </div>
  )
}
