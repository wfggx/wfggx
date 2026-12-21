import { useState } from 'react'
import { Search, Eye, Network, GitBranch, Package } from 'lucide-react'
import { PageHead, KpiCard, Loading, Empty, useAsync, AsyncButton } from '@/components/ui'
import { impactApi, instancesApi } from '@/lib/api'
import { label } from '@/lib/labels'
import SubsetPanel from '@/components/SubsetPanel'

type ImpactResult = {
  analysisId: number
  affectedInstances: number
  affectedViews: string[]
  nodes: { nid: number; d: number; code: string; label: string; layer: string; direction: string }[]
}

export default function Impact() {
  const [targetType, setTargetType] = useState('instance')
  const [targetId, setTargetId] = useState<number | null>(null)
  const [depth, setDepth] = useState(2)
  const [result, setResult] = useState<ImpactResult | null>(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<'analysis' | 'delivery'>('analysis')

  // 实例清单供选择（不用手输 ID）
  const instances = useAsync(
    () => instancesApi.list({ limit: 200 }),
    []
  )

  async function analyze() {
    if (targetId === null) return
    setError(''); setResult(null)
    try {
      const res = await impactApi.analyze({ targetType, targetId, depth }) as ImpactResult
      setResult(res)
    } catch (e) { setError((e as Error).message) }
  }

  const nodeList = result?.nodes || []

  return (
    <div className="stack">
      <PageHead title="影响分析与交付" desc="沿本体关联评估变更波及范围，并按密级裁剪生成可对外交付的知识子集" />

      <div className="row" style={{ gap: 8, borderBottom: '1px solid var(--color-border)', paddingBottom: 8 }}>
        <button className={`btn btn-sm ${tab === 'analysis' ? 'btn-primary' : ''}`} onClick={() => setTab('analysis')}>
          <GitBranch size={13} /> 影响分析
        </button>
        <button className={`btn btn-sm ${tab === 'delivery' ? 'btn-primary' : ''}`} onClick={() => setTab('delivery')}>
          <Package size={13} /> 知识包交付
        </button>
      </div>

      {tab === 'delivery' ? <SubsetPanel /> : (
      <>
      <div className="card">
        <div className="form-row">
          <div className="field" style={{ minWidth: 160, margin: 0 }}>
            <label className="field-label">目标类型</label>
            <select className="select" value={targetType} onChange={e => { setTargetType(e.target.value); setTargetId(null); setResult(null) }}>
              <option value="instance">知识实例</option>
              <option value="ontology_node">本体节点</option>
              <option value="view">视图</option>
            </select>
          </div>
          <div className="field" style={{ minWidth: 280, flex: 1, margin: 0 }}>
            <label className="field-label">选择目标</label>
            {targetType === 'instance' ? (
              instances.loading ? <Loading text="加载实例…" /> : (
                <select className="select" value={targetId ?? ''} onChange={e => setTargetId(Number(e.target.value) || null)}>
                  <option value="">— 请选择知识实例 —</option>
                  {(instances.data?.items || []).map((it: { id: number; label: string }) => (
                    <option key={it.id} value={it.id}>#{it.id} {it.label?.slice(0, 40)}</option>
                  ))}
                </select>
              )
            ) : (
              <input className="input" type="number" value={targetId ?? ''}
                onChange={e => setTargetId(Number(e.target.value) || null)}
                placeholder={`输入${targetType === 'ontology_node' ? '本体节点' : '视图'}编号`} />
            )}
          </div>
          <div className="field" style={{ minWidth: 120, margin: 0 }}>
            <label className="field-label">关联深度</label>
            <select className="select" value={depth} onChange={e => setDepth(Number(e.target.value))}>
              {[1, 2, 3, 4, 5].map(d => <option key={d} value={d}>{d} 层</option>)}
            </select>
          </div>
          <AsyncButton className="btn btn-primary" busyText="分析中…" disabled={targetId === null}
            onRun={analyze} icon={<Search size={14} />}>
          分析影响
          </AsyncButton>
        </div>
        <div className="text-sm text-muted">选择目标后点击分析；本体节点/视图可输入编号。</div>
      </div>

      {error && <div className="error-box">{error}</div>}

      {result && (
        <>
          <div className="grid grid-kpi">
            <KpiCard label="波及实例" value={result.affectedInstances} hint="关联闭包内实例总数" />
            <KpiCard label="波及视图" value={result.affectedViews?.length ?? 0} hint="受影响的 DoDAF 视图" />
            <KpiCard label="关联节点" value={nodeList.length} hint={`展开 ${depth} 层`} />
          </div>

          <div className="card">
            <div className="card-title"><Eye size={14} style={{ verticalAlign: 'middle' }} /> 受影响的视图</div>
            {result.affectedViews?.length
              ? <div className="row" style={{ gap: 8 }}>{result.affectedViews.map(v => <span className="badge badge-info" key={v}>{v}</span>)}</div>
              : <Empty text="未影响任何标准视图" />}
          </div>

          <div className="card">
            <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 关联本体节点（{nodeList.length}）</div>
            {nodeList.length === 0 ? <Empty text="无关联节点" /> : (
              <table className="data-table">
                <thead><tr><th>代号</th><th>名称</th><th>层级</th><th>距离</th><th>方向</th></tr></thead>
                <tbody>
                  {nodeList.slice(0, 100).map(n => (
                    <tr key={n.nid}>
                      <td className="code">{n.code}</td>
                      <td>{n.label}</td>
                      <td>{label('layer', n.layer)}</td>
                      <td className="mono">{n.d}</td>
                      <td>{n.direction === 'self' ? '自身' : n.direction === 'related' ? '关联' : n.direction}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {nodeList.length > 100 && <div className="text-sm text-muted mt-4">仅显示前 100 个节点，共 {nodeList.length} 个。</div>}
          </div>
        </>
      )}
      </>
      )}
    </div>
  )
}
