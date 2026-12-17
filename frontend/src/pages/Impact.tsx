import { useState } from 'react'
import { GitBranch, Search } from 'lucide-react'
import { PageHead, useToast } from '@/components/ui'
import { impactApi } from '@/lib/api'

export default function Impact() {
  const toast = useToast()
  const [targetType, setTargetType] = useState('instance')
  const [targetId, setTargetId] = useState('')
  const [depth, setDepth] = useState(2)
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)

  async function analyze() {
    if (!targetId) { toast('请输入目标 ID', 'error'); return }
    setBusy(true)
    try {
      const res = await impactApi.analyze({ targetType, targetId: Number(targetId), depth })
      setResult(res)
      toast('影响分析完成')
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setBusy(false) }
  }

  return (
    <div className="stack">
      <PageHead title="影响分析" desc="沿本体闭包遍历祖先/后代，评估变更的知识影响范围" />
      <div className="card">
        <div className="form-row">
          <div className="field" style={{ minWidth: 140, margin: 0 }}>
            <label className="field-label">目标类型</label>
            <select className="select" value={targetType} onChange={e => setTargetType(e.target.value)}>
              <option value="instance">实例</option>
              <option value="node">本体节点</option>
              <option value="view">视图</option>
            </select>
          </div>
          <div className="field" style={{ minWidth: 140, margin: 0 }}>
            <label className="field-label">目标 ID</label>
            <input className="input" type="number" value={targetId} onChange={e => setTargetId(e.target.value)} placeholder="如 1" />
          </div>
          <div className="field" style={{ minWidth: 120, margin: 0 }}>
            <label className="field-label">深度（1~5）</label>
            <input className="input" type="number" min={1} max={5} value={depth} onChange={e => setDepth(Number(e.target.value))} />
          </div>
          <button className="btn btn-primary" onClick={analyze} disabled={busy}>
            <Search size={14} /> {busy ? '分析中…' : '分析'}
          </button>
        </div>
      </div>

      {result && (
        <div className="card">
          <div className="card-title"><GitBranch size={14} style={{ verticalAlign: 'middle' }} /> 分析结果</div>
          <pre style={{ background: 'var(--color-surface-muted)', padding: 16, borderRadius: 8, overflowX: 'auto', fontSize: 12 }}>
            {JSON.stringify(result, null, 2)}
          </pre>
        </div>
      )}
    </div>
  )
}
