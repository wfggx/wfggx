import { useState } from 'react'
import { Table2, Grid3x3 } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync } from '@/components/ui'
import { viewsApi } from '@/lib/api'
import type { Viewpoint, DoDAFView } from '@/types/api'

export default function Views() {
  const viewpoints = useAsync(() => viewsApi.viewpoints(), [])
  const views = useAsync(() => viewsApi.views(), [])
  const [vp, setVp] = useState<number | null>(null)
  const [selected, setSelected] = useState<string | null>(null)

  const rows = useAsync(
    () => selected ? viewsApi.rows(selected) : Promise.resolve({ items: [] }),
    [selected]
  )

  if (viewpoints.error || views.error) return <><PageHead title="视图矩阵" /><ErrorBox message={viewpoints.error || views.error} /></>
  if (!viewpoints.data || !views.data) return <Loading />

  const vpList: Viewpoint[] = viewpoints.data
  const viewList: DoDAFView[] = views.data
  const filtered = vp === null ? viewList : viewList.filter(v => v.viewpointId === vp)
  const items = rows.data?.items || []

  return (
    <div className="stack">
      <PageHead title="视图矩阵" desc={`8 视角 / ${viewList.length} 个 DoDAF 视图，按四维归属投影知识`} />

      <div className="card">
        <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 视角筛选</div>
        <div className="row">
          <button className={`btn btn-sm ${vp === null ? 'btn-primary' : ''}`} onClick={() => setVp(null)}>全部</button>
          {vpList.map(v => (
            <button key={v.id} className={`btn btn-sm ${vp === v.id ? 'btn-primary' : ''}`} onClick={() => setVp(v.id)}>
              {v.code} · {v.nameZh}
            </button>
          ))}
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: selected ? '1fr 1fr' : '1fr' }}>
        <div className="card">
          <div className="card-title"><Table2 size={14} style={{ verticalAlign: 'middle' }} /> 视图（{filtered.length}）</div>
          <table className="data-table">
            <thead><tr><th>代号</th><th>名称</th><th>覆盖</th><th>操作</th></tr></thead>
            <tbody>
              {filtered.map(v => (
                <tr key={v.code} className={selected === v.code ? 'active' : ''}>
                  <td className="code">{v.code}</td>
                  <td>{v.nameZh}</td>
                  <td><span className="badge badge-info">{v.coverageLabel}</span></td>
                  <td><button className="btn btn-sm" onClick={() => setSelected(v.code)}>查看行</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selected && (
          <div className="card">
            <div className="card-title">视图行 · {selected}</div>
            {rows.loading ? <Loading /> : rows.error ? <ErrorBox message={rows.error} onRetry={rows.reload} /> :
              items.length === 0 ? <Empty text="该视图暂无投影数据" /> : (
                <div className="stack">
                  {items.slice(0, 30).map((r, i) => (
                    <div key={i} className="text-sm" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 6 }}>
                      {JSON.stringify(r).slice(0, 180)}
                    </div>
                  ))}
                </div>
              )}
          </div>
        )}
      </div>
    </div>
  )
}
