/** 节点数据本体绑定区：让视图节点（含矩阵表头）绑定到真实实例/本体/术语，
 *  绑定后改名/英文名/定义等编辑会同步回写知识库数据本体。 */
import { useEffect, useState } from 'react'
import { Unlink, Database, Search } from 'lucide-react'
import { instancesApi, viewsApi, type NodeBinding } from '@/lib/api'
import { useToast } from '@/components/ui'

const TYPE_LABEL: Record<string, string> = {
  instance: '实例', ontology: '本体', term: '术语',
}

export default function NodeDataBinding({ viewCode, nodeId, labelEn, definition,
  onSetLabelEn, onSetDefinition, onBound }: {
  viewCode: string
  nodeId: string
  labelEn?: string
  definition?: string
  onSetLabelEn: (v: string) => void
  onSetDefinition: (v: string) => void
  onBound?: () => void
}) {
  const toast = useToast()
  const [binding, setBinding] = useState<NodeBinding | null>(null)
  const [loading, setLoading] = useState(false)
  const [q, setQ] = useState('')
  const [results, setResults] = useState<{ id: number; label: string }[]>([])
  const [searching, setSearching] = useState(false)

  useEffect(() => {
    let alive = true
    setLoading(true)
    viewsApi.bindings(viewCode).then(res => {
      if (!alive) return
      const found = (res.bindings || []).find(b => b.nodeId === nodeId) || null
      setBinding(found)
    }).catch(() => { if (alive) setBinding(null) })
      .finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
  }, [viewCode, nodeId])

  async function search(qv: string) {
    setQ(qv)
    if (!qv.trim()) { setResults([]); return }
    setSearching(true)
    try {
      const res = await instancesApi.list({ q: qv, limit: 8 })
      setResults((res.items || []).map(i => ({ id: Number(i.id), label: String(i.label || i.id) })))
    } catch { setResults([]) }
    finally { setSearching(false) }
  }

  async function doBind(objectId: number, objectLabel: string) {
    try {
      const r = await viewsApi.bindNode(viewCode, { nodeId, objectType: 'instance', objectId })
      setBinding({ ...r, objectLabel })
      setResults([]); setQ('')
      toast('已绑定实例，改名与英文名将同步回写知识库', 'success')
      onBound?.()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function doUnbind() {
    try {
      await viewsApi.unbindNode(viewCode, nodeId)
      setBinding(null)
      toast('已解除绑定', 'success')
    } catch (e) { toast((e as Error).message, 'error') }
  }

  const intrinsic = binding?.source === 'intrinsic'
  return (
    <div className="node-data-binding" style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)' }}>
      <div className="card-title" style={{ fontSize: 12 }}>
        <Database size={13} style={{ verticalAlign: 'middle' }} /> 数据本体绑定
      </div>
      {loading ? <span className="text-xs text-muted">读取绑定中…</span> : binding ? (
        <div className="stack" style={{ gap: 6 }}>
          <div className="row" style={{ gap: 8, alignItems: 'center' }}>
            <span className="badge badge-ok">
              {TYPE_LABEL[binding.objectType] || binding.objectType} #{binding.objectId}
            </span>
            <span className="text-sm">{binding.objectLabel || nodeId}</span>
            <span className="text-xs text-muted">{intrinsic ? '（ID 内建绑定）' : '（已绑定）'}</span>
            {!intrinsic && <button className="btn btn-sm" onClick={doUnbind} title="解除绑定">
              <Unlink size={12} /> 解绑
            </button>}
          </div>
          <div className="field" style={{ margin: 0 }}>
            <label className="field-label">英文名（回写数据本体）</label>
            <input className="input" value={labelEn ?? ''} placeholder="填写英文名称"
              onChange={e => onSetLabelEn(e.target.value)} />
          </div>
          <div className="field" style={{ margin: 0 }}>
            <label className="field-label">定义/说明（回写数据本体）</label>
            <input className="input" value={definition ?? ''} placeholder="填写定义或说明"
              onChange={e => onSetDefinition(e.target.value)} />
          </div>
          <span className="text-xs text-muted">中文主名在上方「重命名」修改；保存时以上三项一并回写知识库。</span>
        </div>
      ) : (
        <div className="stack" style={{ gap: 6 }}>
          <span className="text-xs text-muted">该节点尚未绑定数据本体，改名只改显示层。请搜索并绑定一个实例：</span>
          <div className="row" style={{ gap: 6 }}>
            <input className="input" value={q} placeholder="搜索实例名称…"
              onChange={e => search(e.target.value)} style={{ flex: 1 }} />
            {searching && <span className="text-xs text-muted">搜索中…</span>}
          </div>
          {results.length > 0 && (
            <div className="stack" style={{ gap: 2, maxHeight: 150, overflow: 'auto' }}>
              {results.map(r => (
                <button key={r.id} className="btn btn-sm" style={{ textAlign: 'left' }}
                  onClick={() => doBind(r.id, r.label)}>
                  <Search size={12} /> #{r.id} {r.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
