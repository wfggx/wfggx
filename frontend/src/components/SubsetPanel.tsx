/** 知识包交付面板：原裁剪包功能，按密级裁剪知识子集并导出 manifest。
 *  作为影响分析页的"知识包交付"标签复用。 */
import { useState } from 'react'
import { Package, Download, Eye } from 'lucide-react'
import { Loading, ErrorBox, Empty, DataView, AsyncButton, useAsync, useToast } from '@/components/ui'
import { subsetsApi } from '@/lib/api'
import { label } from '@/lib/labels'
import type { Subset } from '@/types/api'

export default function SubsetPanel() {
  const toast = useToast()
  const list = useAsync(() => subsetsApi.list(), [])
  const [name, setName] = useState('')
  const [maxClearance, setMaxClearance] = useState(3)
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null)

  const filter = { maxClearance, name: name || undefined }

  async function doPreview() {
    const res = await subsetsApi.preview(filter)
    setPreview(res)
  }

  async function doCreate() {
    await subsetsApi.create({ ...filter, publish: false })
    toast('知识包已创建')
    list.reload()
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
      <div className="text-sm text-muted">
        按接收方密级裁剪一份知识子集（本体→实例→证据闭包），生成 12 项 manifest 供对外交付，导出时按密级二次裁剪并写审计。
      </div>
      <div className="grid" style={{ gridTemplateColumns: '1fr 1.3fr' }}>
        <div className="card">
          <div className="card-title"><Package size={14} style={{ verticalAlign: 'middle' }} /> 构建知识包</div>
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
            <AsyncButton className="btn" busyText="预览中…" onRun={doPreview} icon={<Eye size={14} />}>预览范围</AsyncButton>
            <AsyncButton className="btn btn-primary" busyText="创建中…" onRun={doCreate}>创建知识包</AsyncButton>
          </div>
          {preview && (
            <div style={{ marginTop: 16 }}>
              <div className="card-title">预览结果</div>
              <DataView data={preview} />
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-title">知识包列表（{items.length}）</div>
          {list.loading ? <Loading /> : list.error ? <ErrorBox message={list.error} onRetry={list.reload} /> :
            items.length === 0 ? <Empty text="暂无知识包" /> : (
              <table className="data-table">
                <thead><tr><th>#</th><th>名称</th><th>密级</th><th>状态</th><th>导出</th></tr></thead>
                <tbody>
                  {items.map(s => (
                    <tr key={s.id}>
                      <td className="mono">{s.id}</td>
                      <td>{s.name || '—'}</td>
                      <td><span className="badge badge-info">{label('classification', s.classification)}</span></td>
                      <td><span className={`badge ${s.published ? 'badge-ok' : 'badge-warn'}`}>{s.published ? '已发布' : '草稿'}</span></td>
                      <td><AsyncButton className="btn btn-sm" busyText="导出中…" onRun={() => doExport(s)} icon={<Download size={13} />}>导出</AsyncButton></td>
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
