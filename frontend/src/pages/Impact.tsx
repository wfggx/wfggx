// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Search, Eye, Network, GitBranch, Package } from 'lu，供本文件使用
import { Search, Eye, Network, GitBranch, Package } from 'lucide-react'
// 模块依赖：异步提交按钮、异步数据加载、页面标题栏、指标卡片、加载占位，供本文件使用
import { PageHead, KpiCard, Loading, Empty, useAsync, AsyncButton } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { impactApi, instancesApi, graphApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label, instanceDisplay } from '@/lib/labels'
// 模块依赖：import SubsetPanel from '@/components/SubsetPanel'，供本文件使用
import SubsetPanel from '@/components/SubsetPanel'

// 定义数据结构 ImpactResult：约束前后端字段契约
type ImpactResult = {
  // 处理analysisId: number
  analysisId: number
  // 处理affectedInstances: number
  affectedInstances: number
  // 处理affectedViews: string[]
  affectedViews: string[]
  // 处理本体层级、中文字段标签映射、编码
  nodes: { nid: number; d: number; code: string; label: string; layer: string; direction: string }[]
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Impact() {
  // 组件状态：知识实例、组件状态，状态变化触发界面重绘
  const [targetType, setTargetType] = useState('instance')
  // 组件状态：状态变化触发界面重绘
  const [targetId, setTargetId] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [depth, setDepth] = useState(2)
  // 组件状态：结果，状态变化触发界面重绘
  const [result, setResult] = useState<ImpactResult | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [error, setError] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [tab, setTab] = useState<'analysis' | 'delivery'>('analysis')

  // 实例清单供选择（不用手输 ID）
  const instances = useAsync(
    // 处理分页上限
    () => instancesApi.list({ limit: 200 }),
    []
  )
  // M44：影响分析目标下拉统一中英双语口径
  const dict = useAsync(() => graphApi.dictionary(), [])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function analyze() {
    // 条件分支：if (targetId === null) return，按判定结果选择执行路径
    if (targetId === null) return
    // 处理setError(''); setResult(null)
    setError(''); setResult(null)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：保存当前计算或界面状态
      const res = await impactApi.analyze({ targetType, targetId, depth }) as ImpactResult
      // 处理setResult(res)
      setResult(res)
    // 处理} catch (e) { setError((e as Error).message) }
    } catch (e) { setError((e as Error).message) }
  }

  // 声明 nodeList：结果
  const nodeList = result?.nodes || []

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="影响分析与交付" desc="沿本体关联评估变更波及范围，并按密级裁剪生成可对外交付的知识子集" />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, borderBottom: '1px solid var(--color-border)', paddingBottom: 8 }}>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className={`btn btn-sm ${tab === 'analysis' ? 'btn-primary' : ''}`} onClick={() => setTab('analysis')}>
          {/* 界面元素 GitBranch：承载页面结构与交互控件 */}
          <GitBranch size={13} /> 影响分析
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className={`btn btn-sm ${tab === 'delivery' ? 'btn-primary' : ''}`} onClick={() => setTab('delivery')}>
          {/* 界面元素 Package：承载页面结构与交互控件 */}
          <Package size={13} /> 知识包交付
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛tab === 'delivery' ? <SubsetPanel /> : (，绑定数据与事件 */}
      {tab === 'delivery' ? <SubsetPanel /> : (
      // 处理<>
      <>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 160, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">目标类型</label>
            {/* 定义处理逻辑：<select className="select" value=｛targetType｝ onChange=｛e =>，封装可复用行为 */}
            <select className="select" value={targetType} onChange={e => { setTargetType(e.target.value); setTargetId(null); setResult(null) }}>
              {/* 界面元素 option：知识实例 */}
              <option value="instance">知识实例</option>
              {/* 界面元素 option：本体节点表 */}
              <option value="ontology_node">本体节点</option>
              {/* 界面元素 option：视图 */}
              <option value="view">视图</option>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 280, flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">选择目标</label>
            {/* 表达式/配置：知识实例，绑定数据与事件 */}
            {targetType === 'instance' ? (
              // 处理加载占位
              instances.loading ? <Loading text="加载实例…" /> : (
                // 界面元素 select：数值工具
                <select className="select" value={targetId ?? ''} onChange={e => setTargetId(Number(e.target.value) || null)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">— 请选择知识实例 —</option>
                  {/* 遍历处理：数据条目、中文字段标签映射，逐项生成或校验结果 */}
                  {(instances.data?.items || []).map(it => (
                    // 界面元素 option：中文字段标签映射（M44 双语）
                    <option key={it.id} value={it.id}>#{it.id} {instanceDisplay(it.label, it.labelEn, it.domain, dict.data).slice(0, 60)}</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              )
            ) : (
              // 界面元素 input：承载页面结构与交互控件
              <input className="input" type="number" value={targetId ?? ''}
                onChange={e => setTargetId(Number(e.target.value) || null)}
                placeholder={`输入${targetType === 'ontology_node' ? '本体节点' : '视图'}编号`} />
            )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 120, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">关联深度</label>
            {/* 界面元素 select：数值工具 */}
            <select className="select" value={depth} onChange={e => setDepth(Number(e.target.value))}>
              {/* 遍历处理：｛[1, 2, 3, 4, 5].map(d => <option key=｛d｝ value=｛d｝>｛d｝ 层</o，逐项生成或校验结果 */}
              {[1, 2, 3, 4, 5].map(d => <option key={d} value={d}>{d} 层</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 AsyncButton：异步提交按钮 */}
          <AsyncButton className="btn btn-primary" busyText="分析中…" disabled={targetId === null}
            onRun={analyze} icon={<Search size={14} />}>
          分析影响
          {/* 界面元素 AsyncButton：异步提交按钮 */}
          </AsyncButton>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="text-sm text-muted">选择目标后点击分析；本体节点/视图可输入编号。</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛error && <div className="error-box">｛error｝</div>｝，绑定数据与事件 */}
      {error && <div className="error-box">{error}</div>}

      {/* 表达式/配置：结果，绑定数据与事件 */}
      {result && (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="grid grid-kpi">
            {/* 界面元素 KpiCard：指标卡片、结果、中文字段标签映射 */}
            <KpiCard label="波及实例" value={result.affectedInstances} hint="关联闭包内实例总数" />
            {/* 界面元素 KpiCard：指标卡片、结果、中文字段标签映射 */}
            <KpiCard label="波及视图" value={result.affectedViews?.length ?? 0} hint="受影响的 DoDAF 视图" />
            {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
            <KpiCard label="关联节点" value={nodeList.length} hint={`展开 ${depth} 层`} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Eye size={14} style={{ verticalAlign: 'middle' }} /> 受影响的视图</div>
            {/* 表达式/配置：结果，绑定数据与事件 */}
            {result.affectedViews?.length
              // 遍历处理：结果，逐项生成或校验结果
              ? <div className="row" style={{ gap: 8 }}>{result.affectedViews.map(v => <span className="badge badge-info" key={v}>{v}</span>)}</div>
              // 处理空态占位
              : <Empty text="未影响任何标准视图" />}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 关联本体节点（{nodeList.length}）</div>
            {/* 表达式/配置：空态占位，绑定数据与事件 */}
            {nodeList.length === 0 ? <Empty text="无关联节点" /> : (
              // 界面元素 table：承载页面结构与交互控件
              <table className="data-table">
                {/* 界面元素 thead：承载页面结构与交互控件 */}
                <thead><tr><th>代号</th><th>名称</th><th>层级</th><th>距离</th><th>方向</th></tr></thead>
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                <tbody>
                  {/* 遍历处理：｛nodeList.slice(0, 100).map(n => (，逐项生成或校验结果 */}
                  {nodeList.slice(0, 100).map(n => (
                    // 界面元素 tr：承载页面结构与交互控件
                    <tr key={n.nid}>
                      {/* 界面元素 td：编码 */}
                      <td className="code">{n.code}</td>
                      {/* 界面元素 td：中文字段标签映射 */}
                      <td>{n.label}</td>
                      {/* 界面元素 td：本体层级、中文字段标签映射 */}
                      <td>{label('layer', n.layer)}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono">{n.d}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td>{n.direction === 'self' ? '自身' : n.direction === 'related' ? '关联' : n.direction}</td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                  ))}
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                </tbody>
              {/* 界面元素 table：承载页面结构与交互控件 */}
              </table>
            )}
            {/* 表达式/配置：｛nodeList.length > 100 && <div className="text-sm text-muted，绑定数据与事件 */}
            {nodeList.length > 100 && <div className="text-sm text-muted mt-4">仅显示前 100 个节点，共 {nodeList.length} 个。</div>}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 处理</> */}
        </>
      )}
      {/* 处理</> */}
      </>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
