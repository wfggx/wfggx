/** 视图矩阵页面：8 视角 / 52 视图的筛选与投影展示。渲染器见 ./views/。 */
import { useState } from 'react'
// 模块依赖：import { Table2, Grid3x3, Filter } from 'lucide-react'，供本文件使用
import { Table2, Grid3x3, Filter } from 'lucide-react'
// 模块依赖：异步数据加载、页面标题栏、错误提示框、加载占位、空态占位，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, useAsync } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { viewsApi } from '@/lib/api'
// M44：领域筛选统一中英双语口径
import { dataGroupDisplay } from '@/lib/labels'
// 模块依赖：后端接口客户端，供本文件使用
import type { Viewpoint, DoDAFView } from '@/types/api'
// 模块依赖：import { MODE_LABEL, PRESENTATION, type Projection } from '.，供本文件使用
import { MODE_LABEL, PRESENTATION, type Projection } from './views/shared'
// 模块依赖：投影视图，供本文件使用
import { ProjectionView } from './views/ProjectionView'

// 模块依赖：函数要素、导出，供本文件使用
export default function Views({ embedded = false }: { embedded?: boolean }) {
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const viewpoints = useAsync(() => viewsApi.viewpoints(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const views = useAsync(() => viewsApi.views(), [])
  // 组件状态：状态变化触发界面重绘
  const [vp, setVp] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<string | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [cov, setCov] = useState<string | null>(null)
  // 组件状态：领域来源，状态变化触发界面重绘
  const [domain, setDomain] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [dataType, setDataType] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [link, setLink] = useState('')
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const facets = useAsync(() => viewsApi.facets(), [])

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const proj = useAsync(
    // 处理() => selected ? viewsApi.projection(selected, {
    () => selected ? viewsApi.projection(selected, {
      // 处理领域来源
      ...(domain ? { domain } : {}),
      // 处理...(dataType ? { type: dataType } : {}),
      ...(dataType ? { type: dataType } : {}),
      // 处理...(link ? { link } : {}),
      ...(link ? { link } : {}),
    // 处理异步承诺
    }) as Promise<Projection> : Promise.resolve(null),
    // 处理领域来源
    [selected, domain, dataType, link]
  )

  // 条件分支：页面标题栏、错误提示框、标题，按判定结果选择执行路径
  if (viewpoints.error || views.error) return embedded ? <ErrorBox message={viewpoints.error || views.error} /> : <><PageHead title="视图矩阵" /><ErrorBox message={viewpoints.error || views.error} /></>
  // 条件分支：加载占位，按判定结果选择执行路径
  if (!viewpoints.data || !views.data) return <Loading />

  // 处理const vpList: Viewpoint[] = viewpoints.data
  const vpList: Viewpoint[] = viewpoints.data
  // 处理const viewList: DoDAFView[] = views.data
  const viewList: DoDAFView[] = views.data
  // 声明 filtered：保存当前计算或界面状态
  const filtered = viewList.filter(v =>
    // 处理(vp === null || v.viewpointId === vp) && (cov === null || v.cove
    (vp === null || v.viewpointId === vp) && (cov === null || v.coverage === cov)
  )

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 表达式/配置：页面标题栏、标题，绑定数据与事件 */}
      {!embedded && <PageHead title="视图矩阵" desc={`8 视角 / ${viewList.length} 个 DoDAF 视图 · 严格按 52 视图要素与展现形式投影`} />}

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 视角与覆盖筛选</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className={`btn btn-sm ${vp === null ? 'btn-primary' : ''}`} onClick={() => setVp(null)}>全部视角</button>
          {/* 遍历处理：｛vpList.map(v => (，逐项生成或校验结果 */}
          {vpList.map(v => (
            // 界面元素 button：承载页面结构与交互控件
            <button key={v.id} className={`btn btn-sm ${vp === v.id ? 'btn-primary' : ''}`} onClick={() => setVp(v.id)}>
              {/* 表达式/配置：编码，绑定数据与事件 */}
              {v.code} · {v.nameZh}
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="row mt-4" style={{ gap: 8 }}>
          {/* 界面元素 span：承载页面结构与交互控件 */}
          <span className="text-sm text-muted">覆盖：</span>
          {/* 遍历处理：｛[['data', '严格对应'], ['approx', '近似'], ['derived', '推导'], ['g，逐项生成或校验结果 */}
          {[['data', '严格对应'], ['approx', '近似'], ['derived', '推导'], ['gap', '缺口']].map(([c, l]) => (
            // 界面元素 button：承载页面结构与交互控件
            <button key={c} className={`btn btn-sm ${cov === c ? 'btn-primary' : ''}`}
              onClick={() => setCov(cov === c ? null : c)}>{l}</button>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：标题 */}
        <div className="card-title mt-4"><Filter size={14} style={{ verticalAlign: 'middle' }} /> 按领域 / 类型 / 链路选择展示数据</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">领域</label>
            {/* 界面元素 select：领域来源 */}
            <select className="select" value={domain} onChange={e => setDomain(e.target.value)}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部领域</option>
              {/* 遍历处理：领域来源集合，逐项生成或校验结果 */}
              {(facets.data?.domains || []).map(x => <option key={x} value={x}>{dataGroupDisplay(x)}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 150, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">类型</label>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            <select className="select" value={dataType} onChange={e => setDataType(e.target.value)}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部类型</option>
              {/* 遍历处理：｛(facets.data?.types || []).map(x => <option key=｛x｝ value=｛，逐项生成或校验结果 */}
              {(facets.data?.types || []).map(x => <option key={x} value={x}>{x}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 180, flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">链路</label>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            <select className="select" value={link} onChange={e => setLink(e.target.value)}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value="">全部链路</option>
              {/* 遍历处理：｛(facets.data?.links || []).map(x => <option key=｛x｝ value=｛，逐项生成或校验结果 */}
              {(facets.data?.links || []).map(x => <option key={x} value={x}>{x}</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 定义处理逻辑：<button className="btn" onClick=｛() => ｛ setDomain(''); setD，封装可复用行为 */}
          <button className="btn" onClick={() => { setDomain(''); setDataType(''); setLink('') }}>清除筛选</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: selected ? '0.85fr 1.4fr' : '1fr' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title"><Table2 size={14} style={{ verticalAlign: 'middle' }} /> 视图（{filtered.length}）</div>
          {/* 数据覆盖概览：区分有真实数据、客观缺口与待补映射，避免把 0 误读为系统故障 */}
          <div className="text-sm text-muted" style={{ marginBottom: 8 }}>
            有真实数据 {filtered.filter(v => (v.instanceCount || 0) > 0).length} · 客观数据缺口 {filtered.filter(v => v.coverage === 'gap').length} · 无匹配关系 {filtered.filter(v => v.coverage !== 'gap' && !(v.instanceCount || 0)).length}
            <span style={{ marginLeft: 8 }}>AV-1 按全库统计口径</span>
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div style={{ maxHeight: 720, overflow: 'auto' }}>
            {/* 界面元素 table：承载页面结构与交互控件 */}
            <table className="data-table">
              {/* 界面元素 thead：承载页面结构与交互控件 */}
              <thead><tr><th>代号</th><th>名称</th><th>形态</th><th>覆盖</th><th>真实数据</th></tr></thead>
              {/* 界面元素 tbody：承载页面结构与交互控件 */}
              <tbody>
                {/* 定义处理逻辑：｛filtered.map(v => ｛，封装可复用行为 */}
                {filtered.map(v => {
                  // 声明 pres：编码
                  const pres = PRESENTATION[v.code] || 'network'
                  // 返回return (，交付给调用方或渲染层
                  return (
                    // 界面元素 tr：编码
                    <tr key={v.code} className={selected === v.code ? 'active' : ''}
                      onClick={() => setSelected(v.code)} style={{ cursor: 'pointer' }}
                      title={v.instanceCount ? (v.code === 'AV-1' ? '全库真实统计口径' : `${v.instanceCount} 实例 / ${v.relationCount} 关系`) : String(v.whyGap || '当前真实库中无映射实例或可追溯关系')}>
                      {/* 界面元素 td：编码 */}
                      <td className="code">{v.code}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td>{v.nameZh}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td><span className="badge badge-info">{MODE_LABEL[pres] || pres}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td><span className={`badge ${v.coverage === 'gap' ? 'badge-warn' : 'badge-info'}`}>{v.coverageLabel}</span></td>
                      {/* 真实实例与真实关系计数，直观看到 52 视图数据反馈 */}
                      <td className="mono text-sm">{v.instanceCount || 0} / {v.relationCount || 0}</td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                  )
                })}
              {/* 界面元素 tbody：承载页面结构与交互控件 */}
              </tbody>
            {/* 界面元素 table：承载页面结构与交互控件 */}
            </table>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 表达式/配置：｛selected && (，绑定数据与事件 */}
        {selected && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title">{selected} · {proj.data?.nameZh || '加载中'}</div>
            {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
            {proj.loading ? <Loading /> : proj.error ? <ErrorBox message={proj.error} onRetry={proj.reload} /> :
              // 处理空态占位
              !proj.data ? <Empty text="无投影数据" /> :
                // 界面元素 ProjectionView：投影视图、编码
                <ProjectionView key={selected} p={proj.data} code={selected} reload={proj.reload} />}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
