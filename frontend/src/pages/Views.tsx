/** 视图矩阵页面：8 视角 / 52 视图的筛选与投影展示。渲染器见 ./views/。 */
import { useState } from 'react'
import { Table2, Grid3x3, Filter } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync } from '@/components/ui'
import { viewsApi } from '@/lib/api'
import type { Viewpoint, DoDAFView } from '@/types/api'
import { MODE_LABEL, PRESENTATION, type Projection } from './views/shared'
import { ProjectionView } from './views/ProjectionView'

export default function Views({ embedded = false }: { embedded?: boolean }) {
  const viewpoints = useAsync(() => viewsApi.viewpoints(), [])
  const views = useAsync(() => viewsApi.views(), [])
  const [vp, setVp] = useState<number | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [cov, setCov] = useState<string | null>(null)
  const [domain, setDomain] = useState('')
  const [dataType, setDataType] = useState('')
  const [link, setLink] = useState('')
  const facets = useAsync(() => viewsApi.facets(), [])

  const proj = useAsync(
    () => selected ? viewsApi.projection(selected, {
      ...(domain ? { domain } : {}),
      ...(dataType ? { type: dataType } : {}),
      ...(link ? { link } : {}),
    }) as Promise<Projection> : Promise.resolve(null),
    [selected, domain, dataType, link]
  )

  if (viewpoints.error || views.error) return embedded ? <ErrorBox message={viewpoints.error || views.error} /> : <><PageHead title="视图矩阵" /><ErrorBox message={viewpoints.error || views.error} /></>
  if (!viewpoints.data || !views.data) return <Loading />

  const vpList: Viewpoint[] = viewpoints.data
  const viewList: DoDAFView[] = views.data
  const filtered = viewList.filter(v =>
    (vp === null || v.viewpointId === vp) && (cov === null || v.coverage === cov)
  )

  return (
    <div className="stack">
      {!embedded && <PageHead title="视图矩阵" desc={`8 视角 / ${viewList.length} 个 DoDAF 视图 · 严格按 52 视图要素与展现形式投影`} />}

      <div className="card">
        <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 视角与覆盖筛选</div>
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          <button className={`btn btn-sm ${vp === null ? 'btn-primary' : ''}`} onClick={() => setVp(null)}>全部视角</button>
          {vpList.map(v => (
            <button key={v.id} className={`btn btn-sm ${vp === v.id ? 'btn-primary' : ''}`} onClick={() => setVp(v.id)}>
              {v.code} · {v.nameZh}
            </button>
          ))}
        </div>
        <div className="row mt-4" style={{ gap: 8 }}>
          <span className="text-sm text-muted">覆盖：</span>
          {[['data', '严格对应'], ['approx', '近似'], ['derived', '推导'], ['gap', '缺口']].map(([c, l]) => (
            <button key={c} className={`btn btn-sm ${cov === c ? 'btn-primary' : ''}`}
              onClick={() => setCov(cov === c ? null : c)}>{l}</button>
          ))}
        </div>
        <div className="card-title mt-4"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 按领域 / 类型 / 链路选择展示数据</div>
        <div className="form-row">
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            <label className="field-label">领域</label>
            <select className="select" value={domain} onChange={e => setDomain(e.target.value)}>
              <option value="">全部领域</option>
              {(facets.data?.domains || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            <label className="field-label">类型</label>
            <select className="select" value={dataType} onChange={e => setDataType(e.target.value)}>
              <option value="">全部类型</option>
              {(facets.data?.types || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <div className="field" style={{ minWidth: 180, flex: 1, margin: 0 }}>
            <label className="field-label">链路</label>
            <select className="select" value={link} onChange={e => setLink(e.target.value)}>
              <option value="">全部链路</option>
              {(facets.data?.links || []).map(x => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <button className="btn" onClick={() => { setDomain(''); setDataType(''); setLink('') }}>清除筛选</button>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: selected ? '0.85fr 1.4fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><Table2 size={14} style={{ verticalAlign: 'middle' }} /> 视图（{filtered.length}）</div>
          <div style={{ maxHeight: 720, overflow: 'auto' }}>
            <table className="data-table">
              <thead><tr><th>代号</th><th>名称</th><th>形态</th><th>覆盖</th></tr></thead>
              <tbody>
                {filtered.map(v => {
                  const pres = PRESENTATION[v.code] || 'network'
                  return (
                    <tr key={v.code} className={selected === v.code ? 'active' : ''}
                      onClick={() => setSelected(v.code)} style={{ cursor: 'pointer' }}>
                      <td className="code">{v.code}</td>
                      <td>{v.nameZh}</td>
                      <td><span className="badge badge-info">{MODE_LABEL[pres] || pres}</span></td>
                      <td><span className={`badge ${v.coverage === 'gap' ? 'badge-warn' : 'badge-info'}`}>{v.coverageLabel}</span></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>

        {selected && (
          <div className="card">
            <div className="card-title">{selected} · {proj.data?.nameZh || '加载中'}</div>
            {proj.loading ? <Loading /> : proj.error ? <ErrorBox message={proj.error} onRetry={proj.reload} /> :
              !proj.data ? <Empty text="无投影数据" /> :
                <ProjectionView key={selected} p={proj.data} code={selected} reload={proj.reload} />}
          </div>
        )}
      </div>
    </div>
  )
}
