// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { GitBranch, ListTree, Search, ShieldCheck, RefreshCw，供本文件使用
import { GitBranch, ListTree, Search, ShieldCheck, RefreshCw, CheckCircle2, Orbit, Database } from 'lucide-react'
// 模块依赖：二次确认按钮、防抖输入、异步提交按钮、分页控件、异步数据加载，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, KpiCard, Pagination, useAsync, useDebounced, useToast, AsyncButton, ConfirmButton } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { domainOntologyApi, ontologyGraphApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label } from '@/lib/labels'
// 模块依赖：本体图谱结构画布，供本文件使用
import OntologyGraph from '@/components/OntologyGraph'
// 模块依赖：九维来源面板，供本文件使用
import SourcePanel from '@/components/SourcePanel'

// 定义数据结构 TaskRow：约束前后端字段契约
type TaskRow = {
  // 处理ART 任务码
  task_code: string; parent_code: string | null; level: number;
  // 处理title_zh: string; title_en: string; foundation_group: string | n
  title_zh: string; title_en: string; foundation_group: string | null;
  // 处理source_doc: string | null; source_page: number | null;
  source_doc: string | null; source_page: number | null;
  // 处理instance_count?: number; semanticRoles?: string[];
  instance_count?: number; semanticRoles?: string[];
}
// 定义数据结构 TaskDetail：约束前后端字段契约
type TaskDetail = {
  // 处理任务要素
  task: TaskRow
  // 处理语义角色码
  elements: { semantic_role: string; foundation_group: string; foundationLabel: string; roleLabel: string }[]
  // 处理ART 任务码
  children: { task_code: string; title_zh: string }[]
  // 处理中文字段标签映射
  instances: { id: number; label: string; lifecycle_state: string }[]
}
// 定义数据结构 CheckResult：约束前后端字段契约
type CheckResult = {
  // 处理taskCode: string | null; expectedRoles: string[]; observedRoles:
  taskCode: string | null; expectedRoles: string[]; observedRoles: string[];
  // 处理七要素合规校验、状态
  missingRoles: string[]; coverage: number; conforms: boolean; status: string;
}
// 声明 ROLES：保存当前计算或界面状态
const ROLES = ['SR-01', 'SR-02', 'SR-03', 'SR-04', 'SR-05', 'SR-06', 'SR-07']

// 模块依赖：函数要素、导出，供本文件使用
export default function TaskOntology() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：状态变化触发界面重绘
  const [search, setSearch] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [level, setLevel] = useState('')
  // 组件状态：页码，状态变化触发界面重绘
  const [page, setPage] = useState(1)
  // 组件状态：分页上限，状态变化触发界面重绘
  const [limit, setLimit] = useState(20)
  // 防抖处理：防抖输入，减少高频输入触发的查询
  const debouncedSearch = useDebounced(search, 300)
  // 组件状态：状态变化触发界面重绘
  const [selectedCode, setSelectedCode] = useState<string | null>(null)

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const stats = useAsync(() => domainOntologyApi.stats(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const tasks = useAsync(
    // 处理() => domainOntologyApi.tasks({
    () => domainOntologyApi.tasks({
      // 处理...(debouncedSearch ? { search: debouncedSearch } : {}),
      ...(debouncedSearch ? { search: debouncedSearch } : {}),
      // 处理数值工具
      ...(level ? { level: Number(level) } : {}),
      // 处理分页上限、页码
      page, limit,
    }),
    // 处理分页上限、页码
    [debouncedSearch, level, page, limit]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const detail = useAsync(
    // 处理异步承诺
    () => selectedCode ? domainOntologyApi.detail(selectedCode) as Promise<TaskDetail> : Promise.resolve(null),
    // 处理[selectedCode]
    [selectedCode]
  )

  // 组件状态：状态变化触发界面重绘
  const [checkCode, setCheckCode] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [checkRoles, setCheckRoles] = useState<string[]>([])
  // 组件状态：状态变化触发界面重绘
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [checkError, setCheckError] = useState('')

  // 领域本体图谱结构：按类型 / 范围 / 领域 / 层级 / 关系码组合筛选
  const [tab, setTab] = useState<'graph' | 'tasks'>('graph')
  // 组件状态：状态变化触发界面重绘
  const [gType, setGType] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gGroup, setGGroup] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gDomain, setGDomain] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gLayer, setGLayer] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gRel, setGRel] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gSearch, setGSearch] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [gLimit, setGLimit] = useState(180)
  // 组件状态：状态变化触发界面重绘
  const [gSelOnto, setGSelOnto] = useState<number | null>(null)
  // 防抖处理：防抖输入，减少高频输入触发的查询
  const gQuery = useDebounced(gSearch, 300)
  // 异步加载数据：异步数据加载、异步承诺、图谱，依赖变化时重新请求后端
  const facets = useAsync(() => tab === 'graph' ? ontologyGraphApi.facets() : Promise.resolve({} as Record<string, any>), [tab])
  // 异步加载数据：异步数据加载、图谱，依赖变化时重新请求后端
  const graph = useAsync(
    // 处理领域来源、图谱
    () => tab === 'graph' ? ontologyGraphApi.domain({
      // 处理本体要素类型
      ...(gType ? { elementType: gType } : {}),
      // 处理DM2 数据组
      ...(gGroup ? { dataGroup: gGroup } : {}),
      // 处理领域来源
      ...(gDomain ? { domain: gDomain } : {}),
      // 处理本体层级
      ...(gLayer ? { layer: gLayer } : {}),
      // 处理关系码
      ...(gRel ? { relationCode: gRel } : {}),
      // 处理...(gQuery ? { search: gQuery } : {}),
      ...(gQuery ? { search: gQuery } : {}),
      // 处理分页上限
      limit: gLimit,
    // 处理异步承诺
    }) : Promise.resolve(null as Record<string, any> | null),
    // 处理[tab, gType, gGroup, gDomain, gLayer, gRel, gQuery, gLimit]
    [tab, gType, gGroup, gDomain, gLayer, gRel, gQuery, gLimit]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  function pick(t: TaskRow) {
    // 处理ART 任务码
    setSelectedCode(t.task_code)
    // 处理ART 任务码
    setCheckCode(t.task_code)
    // 处理setCheckRoles((t.semanticRoles || []).filter(r => ROLES.includes
    setCheckRoles((t.semanticRoles || []).filter(r => ROLES.includes(r)))
    // 处理setCheckResult(null); setCheckError('')
    setCheckResult(null); setCheckError('')
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  function toggleRole(r: string) {
    // 处理setCheckRoles(prev => prev.includes(r) ? prev.filter(x => x !== 
    setCheckRoles(prev => prev.includes(r) ? prev.filter(x => x !== r) : [...prev, r])
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function runCheck() {
    // 处理setCheckError(''); setCheckResult(null)
    setCheckError(''); setCheckResult(null)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：保存当前计算或界面状态
      const res = await domainOntologyApi.check({ taskCode: checkCode, semanticRoles: checkRoles }) as CheckResult
      // 处理setCheckResult(res)
      setCheckResult(res)
      // 处理七要素合规校验、轻提示
      toast(res.conforms ? '七要素覆盖完整' : '存在未覆盖要素，请补充抽取', res.conforms ? 'success' : 'error')
    // 处理} catch (e) {
    } catch (e) {
      // 处理setCheckError((e as Error).message || '核对失败')
      setCheckError((e as Error).message || '核对失败')
    }
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function rebuild() {
    // 声明 res：保存当前计算或界面状态
    const res = await domainOntologyApi.rebuild() as Record<string, unknown>
    // 处理轻提示
    toast(`任务本体已重建：${res.tasks ?? 0} 个任务`, 'success')
    // 处理stats.reload(); tasks.reload()
    stats.reload(); tasks.reload()
  }

  // 声明 s：保存当前计算或界面状态
  const s = (stats.data || {}) as Record<string, unknown>
  // 声明 levels：保存当前计算或界面状态
  const levels = (s.levels || {}) as Record<string, number>
  // 声明 edges：保存当前计算或界面状态
  const edges = (s.edges || {}) as Record<string, number>
  // 声明 rows：数据条目
  const rows = (tasks.data?.items || []) as TaskRow[]
  // 声明 d：保存当前计算或界面状态
  const d = detail.data

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏 */}
      <PageHead
        title="领域本体"
        desc="L1 领域本体图谱结构（按类型、范围、领域多维查看）与 ADRP 1-03 ART 任务清单"
        actions={
          <ConfirmButton className="btn btn-sm" confirmText="重建会重算任务节点与映射，继续？" onConfirm={rebuild}>
            <RefreshCw size={13} /> 重建任务本体
          </ConfirmButton>
        }
      />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="tabs">
        {/* 界面元素 button：图谱 */}
        <button className={`tab ${tab === 'graph' ? 'active' : ''}`} onClick={() => setTab('graph')}>
          {/* 界面元素 Orbit：承载页面结构与交互控件 */}
          <Orbit size={14} /> 领域本体图谱结构
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className={`tab ${tab === 'tasks' ? 'active' : ''}`} onClick={() => setTab('tasks')}>
          {/* 界面元素 ListTree：承载页面结构与交互控件 */}
          <ListTree size={14} /> ART 任务清单与核对
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：图谱，绑定数据与事件 */}
      {tab === 'graph' ? (
        // 处理<>
        <>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))' }}>
            {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
            <KpiCard label="L1 领域本体节点" value={Number(facets.data?.totalL1 || 0)} hint="挂载 L0 基础本体" />
            {/* 界面元素 KpiCard：指标卡片、数值工具、图谱、中文字段标签映射 */}
            <KpiCard label="当前命中" value={Number(graph.data?.stats?.matchedNodes || 0)} hint="按组合条件筛选" />
            {/* 界面元素 KpiCard：指标卡片、数值工具、图谱、中文字段标签映射 */}
            <KpiCard label="画布节点" value={Number(graph.data?.stats?.visibleNodes || 0)} hint={graph.data?.truncated ? `上限 ${gLimit}` : '完整呈现'} />
            {/* 界面元素 KpiCard：指标卡片、数值工具、图谱、中文字段标签映射 */}
            <KpiCard label="画布关系边" value={Number(graph.data?.stats?.visibleEdges || 0)} hint="真实本体语义边" />
            {/* 界面元素 KpiCard：领域来源集合、指标卡片、中文字段标签映射 */}
            <KpiCard label="内部标准 / DoD" value={`${facets.data?.domains?.find((d: any) => d.value === 'internal_standard')?.count ?? 0} / ${facets.data?.domains?.find((d: any) => d.value === 'dod_official')?.count ?? 0}`} hint="权威来源构成" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 多维筛选（类型 × 范围 × 领域）</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="form-row">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 140, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">本体要素类型</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={gType} onChange={e => setGType(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部类型</option>
                  {/* 遍历处理：本体要素类型集合，逐项生成或校验结果 */}
                  {(facets.data?.elementTypes || []).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">DM2 数据组范围</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={gGroup} onChange={e => setGGroup(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部 12 组</option>
                  {/* 遍历处理：DM2 数据组范围集合，逐项生成或校验结果 */}
                  {(facets.data?.dataGroups || []).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 170, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">领域来源</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={gDomain} onChange={e => setGDomain(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部领域</option>
                  {/* 遍历处理：领域来源集合，逐项生成或校验结果 */}
                  {(facets.data?.domains || []).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="form-row mt-4">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 130, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">层级</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={gLayer} onChange={e => setGLayer(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">L0 + L1</option>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="L1">仅 L1 领域本体</option>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="L0">仅 L0 基础本体</option>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 160, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">DM2 关系码</label>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={gRel} onChange={e => setGRel(e.target.value)}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">全部关系</option>
                  {/* 遍历处理：DM2 关系码集合，逐项生成或校验结果 */}
                  {(facets.data?.relationCodes || []).map((o: any) => (
                    // 界面元素 option：中文字段标签映射
                    <option key={o.value} value={o.value}>{o.label}（{o.count}）</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ flex: 1, minWidth: 160, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">名称 / 编码检索</label>
                {/* 界面元素 input：承载页面结构与交互控件 */}
                <input className="input" value={gSearch} onChange={e => setGSearch(e.target.value)} placeholder="如：火力 / fire / R08" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="field" style={{ minWidth: 110, margin: 0 }}>
                {/* 界面元素 label：中文字段标签映射 */}
                <label className="field-label">画布上限</label>
                {/* 界面元素 select：数值工具 */}
                <select className="select" value={gLimit} onChange={e => setGLimit(Number(e.target.value))}>
                  {/* 遍历处理：｛[80, 180, 360, 800].map(n => <option key=｛n｝ value=｛n｝>｛n｝ ，逐项生成或校验结果 */}
                  {[80, 180, 360, 800].map(n => <option key={n} value={n}>{n} 节点</option>)}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title spread">
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span><Orbit size={14} style={{ verticalAlign: 'middle' }} /> 领域本体图谱结构</span>
              {/* 界面元素 button：图谱 */}
              <button className="btn btn-sm" onClick={graph.reload}><RefreshCw size={13} /> 刷新</button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：错误提示框、加载占位、图谱，绑定数据与事件 */}
            {graph.loading ? <Loading /> : graph.error ? <ErrorBox message={graph.error} onRetry={graph.reload} /> : graph.data ? (
              // 界面元素 OntologyGraph：本体图谱结构画布、领域来源、图谱
              <OntologyGraph mode="domain" nodes={graph.data.nodes} edges={graph.data.edges} relationFilter={gRel || null} />
            // 处理空态占位
            ) : <Empty />}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="grid" style={{ gridTemplateColumns: gSelOnto != null ? '1.4fr 1fr' : '1fr' }}>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="card">
              {/* 界面元素 div：标题、图谱 */}
              <div className="card-title">当前画布本体节点（{graph.data?.nodes?.length ?? 0}）</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div style={{ maxHeight: 380, overflow: 'auto' }}>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                <table className="data-table">
                  {/* 界面元素 thead：承载页面结构与交互控件 */}
                  <thead><tr><th>名称</th><th>类型</th><th>DM2 组</th><th>领域来源</th><th>关系码</th><th>来源</th></tr></thead>
                  {/* 遍历处理：图谱，逐项生成或校验结果 */}
                  <tbody>{(graph.data?.nodes || []).slice(0, 80).map((n: any) => (
                    // 界面元素 tr：承载页面结构与交互控件
                    <tr key={n.id} className={gSelOnto === n.id ? 'selected' : ''}
                      onClick={() => setGSelOnto(gSelOnto === n.id ? null : n.id)} style={{ cursor: 'pointer' }}>
                      {/* 界面元素 td：中文标签、英文标签 */}
                      <td><b>{n.labelZh}</b> <span className="text-xs text-muted">{n.labelEn || ''}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td><span className="badge badge-info">{n.elementTypeZh}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td>{n.groupZh}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td>{n.domainZh}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono text-xs">{n.dm2RelationCode || '—'}</td>
                      {/* 界面元素 td：来源引用 */}
                      <td>{n.sourceRef ? <span className="badge badge-ok">有依据</span> : '—'}</td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                  // 处理))}</tbody>
                  ))}</tbody>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                </table>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：｛gSelOnto != null && (，绑定数据与事件 */}
            {gSelOnto != null && (
              // 界面元素 div：承载页面结构与交互控件
              <div className="card">
                {/* 界面元素 div：标题 */}
                <div className="card-title spread"><span><Database size={14} style={{ verticalAlign: 'middle' }} /> 领域本体节点来源 · #{gSelOnto}</span>
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  <button className="btn btn-sm" onClick={() => setGSelOnto(null)}>关闭</button></div>
                {/* 界面元素 SourcePanel：九维来源面板 */}
                <SourcePanel kind="ontology" id={gSelOnto} />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 处理</> */}
        </>
      ) : (
        // 处理<>
        <>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(140px,1fr))' }}>
        {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
        <KpiCard label="ART 任务" value={Number(s.tasks || 0)} hint="领域本体节点" />
        {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
        <KpiCard label="任务层级边" value={Number(edges.TASK_SUBTASK || 0)} hint="上下级任务分解" />
        {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
        <KpiCard label="基础本体映射" value={Number(edges.TASK_FOUNDATION || 0)} hint="任务→DM2 数据组" />
        {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
        <KpiCard label="已挂接实例" value={Number(s.coveredInstances || 0)} hint="任务维回填" />
        {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
        <KpiCard label="L1/L2/L3" value={`${levels['1'] || 0}/${levels['2'] || 0}/${levels['3'] || 0}`} hint="任务层级分布" />
        {/* 界面元素 KpiCard：指标卡片、数值工具、中文字段标签映射 */}
        <KpiCard label="平均覆盖率" value={`${((Number(s.avgCoverage || 0)) * 100).toFixed(0)}%`} hint={`${s.checks || 0} 次核对`} />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: selectedCode ? '1.15fr 1fr' : '1fr' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题、总条数 */}
          <div className="card-title"><ListTree size={14} style={{ verticalAlign: 'middle' }} /> 任务清单（{tasks.data?.total || 0}）</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="form-row">
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="field" style={{ flex: 1, margin: 0 }}>
              {/* 界面元素 label：中文字段标签映射 */}
              <label className="field-label">搜索任务</label>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row" style={{ gap: 6 }}>
                {/* 界面元素 Search：承载页面结构与交互控件 */}
                <Search size={14} />
                {/* 界面元素 input：承载页面结构与交互控件 */}
                <input className="input" style={{ flex: 1 }} value={search}
                  onChange={e => { setSearch(e.target.value); setPage(1) }}
                  placeholder="任务码或中英文名称" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="field" style={{ minWidth: 110, margin: 0 }}>
              {/* 界面元素 label：中文字段标签映射 */}
              <label className="field-label">层级</label>
              {/* 定义处理逻辑：<select className="select" value=｛level｝ onChange=｛e => ｛ se，封装可复用行为 */}
              <select className="select" value={level} onChange={e => { setLevel(e.target.value); setPage(1) }}>
                {/* 界面元素 option：承载页面结构与交互控件 */}
                <option value="">全部</option>
                {/* 遍历处理：｛[1, 2, 3, 4, 5].map(n => <option key=｛n｝ value=｛n｝>L｛n｝</op，逐项生成或校验结果 */}
                {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>L{n}</option>)}
              {/* 界面元素 select：承载页面结构与交互控件 */}
              </select>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {stats.loading ? <Loading /> : stats.error ? <ErrorBox message={stats.error} onRetry={stats.reload} /> :
            // 处理错误提示框、加载占位
            tasks.loading ? <Loading /> : tasks.error ? <ErrorBox message={tasks.error} onRetry={tasks.reload} /> :
              // 处理空态占位
              rows.length === 0 ? <Empty text="没有匹配的任务" /> : (
                // 处理<>
                <>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  <table className="data-table mt-4">
                    {/* 界面元素 thead：承载页面结构与交互控件 */}
                    <thead><tr><th>任务码</th><th>任务名称</th><th>层级</th><th>实例</th></tr></thead>
                    {/* 界面元素 tbody：承载页面结构与交互控件 */}
                    <tbody>
                      {/* 遍历处理：｛rows.map(t => (，逐项生成或校验结果 */}
                      {rows.map(t => (
                        // 界面元素 tr：ART 任务码
                        <tr key={t.task_code} className={selectedCode === t.task_code ? 'selected' : ''}
                          onClick={() => pick(t as TaskRow)} style={{ cursor: 'pointer' }}>
                          {/* 界面元素 td：ART 任务码 */}
                          <td className="mono">ART {t.task_code}</td>
                          {/* 界面元素 td：字符串工具 */}
                          <td>{String(t.title_zh || t.title_en || '').slice(0, 52)}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td>L{t.level}</td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td>{t.instance_count ?? '—'}</td>
                        {/* 界面元素 tr：承载页面结构与交互控件 */}
                        </tr>
                      ))}
                    {/* 界面元素 tbody：承载页面结构与交互控件 */}
                    </tbody>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  </table>
                  {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                  <Pagination total={tasks.data?.total || 0} page={page} limit={limit}
                    onPage={setPage} onLimit={n => { setLimit(n); setPage(1) }} />
                {/* 处理</> */}
                </>
              )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 表达式/配置：｛selectedCode && (，绑定数据与事件 */}
        {selectedCode && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title"><GitBranch size={14} style={{ verticalAlign: 'middle' }} /> 任务详情 · ART {selectedCode}</div>
            {/* 表达式/配置：错误提示框、加载占位、空态占位，绑定数据与事件 */}
            {detail.loading ? <Loading text="加载任务详情…" /> : detail.error ? <ErrorBox message={detail.error} onRetry={detail.reload} /> : !d ? <Empty /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div className="stack text-sm">
                {/* 界面元素 div：任务要素 */}
                <div style={{ fontWeight: 600, lineHeight: 1.5 }}>{d.task.title_zh}</div>
                {/* 界面元素 div：任务要素 */}
                <div className="spread"><span className="text-muted">英文名</span><span>{d.task.title_en}</span></div>
                {/* 界面元素 div：任务要素 */}
                <div className="spread"><span className="text-muted">上级任务</span><span className="mono">{d.task.parent_code || '—'}</span></div>
                {/* 界面元素 div：任务要素 */}
                <div className="spread"><span className="text-muted">基础本体组</span><span>{d.task.foundation_group || '—'}</span></div>
                {/* 界面元素 div：任务要素 */}
                <div className="spread"><span className="text-muted">来源</span><span>{d.task.source_doc || '—'} P{d.task.source_page ?? '—'}</span></div>

                {/* 界面元素 div：标题 */}
                <div className="card-title mt-4"><ShieldCheck size={13} style={{ verticalAlign: 'middle' }} /> 期望七要素（{d.elements.length}）</div>
                {/* 表达式/配置：｛d.elements.length ? (，绑定数据与事件 */}
                {d.elements.length ? (
                  // 界面元素 table：承载页面结构与交互控件
                  <table className="data-table">
                    {/* 界面元素 thead：承载页面结构与交互控件 */}
                    <thead><tr><th>要素</th><th>基础本体数据组</th></tr></thead>
                    {/* 遍历处理：<tbody>｛d.elements.map(e => (，逐项生成或校验结果 */}
                    <tbody>{d.elements.map(e => (
                      // 界面元素 tr：语义角色码
                      <tr key={e.semantic_role}>
                        {/* 界面元素 td：语义角色码、中文字段标签映射 */}
                        <td>{e.roleLabel || label('semanticRole', e.semantic_role)}</td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td>{e.foundationLabel || e.foundation_group}</td>
                      {/* 界面元素 tr：承载页面结构与交互控件 */}
                      </tr>
                    // 处理))}</tbody>
                    ))}</tbody>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  </table>
                // 处理空态占位
                ) : <Empty text="暂无七要素定义" />}

                {/* 界面元素 div：标题 */}
                <div className="card-title mt-4">下级任务（{d.children.length}）</div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="row" style={{ flexWrap: 'wrap', gap: 6 }}>
                  {/* 遍历处理：｛d.children.length === 0 ? <span className="text-muted">无</s，逐项生成或校验结果 */}
                  {d.children.length === 0 ? <span className="text-muted">无</span> : d.children.map(c => (
                    // 界面元素 button：ART 任务码
                    <button key={c.task_code} className="btn btn-sm" onClick={() => pick({
                      task_code: c.task_code, title_zh: c.title_zh, level: 0, parent_code: null,
                      title_en: '', foundation_group: null, source_doc: null, source_page: null,
                    })}>{c.task_code}</button>
                  ))}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>

                {/* 界面元素 div：标题 */}
                <div className="card-title mt-4">挂接实例（{d.instances.length}）</div>
                {/* 遍历处理：｛d.instances.length === 0 ? <span className="text-muted">暂无实，逐项生成或校验结果 */}
                {d.instances.length === 0 ? <span className="text-muted">暂无实例</span> : d.instances.slice(0, 8).map(i => (
                  // 界面元素 div：承载页面结构与交互控件
                  <div key={i.id} className="spread" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 4 }}>
                    {/* 界面元素 span：字符串工具、中文字段标签映射 */}
                    <span>#{i.id} {String(i.label).slice(0, 40)}</span>
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="badge">{i.lifecycle_state}</span>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                ))}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><CheckCircle2 size={14} style={{ verticalAlign: 'middle' }} /> 抽取候选七要素覆盖核对</div>
        {/* 界面元素 p：承载页面结构与交互控件 */}
        <p className="text-sm text-muted">输入本段命中的 ART 任务码，勾选抽取到的七要素，核对是否覆盖领域本体期望。</p>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="form-row">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 180, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">任务码</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" value={checkCode} onChange={e => setCheckCode(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && runCheck()} placeholder="如 1.1.1" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ flex: 1, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">抽取到的七要素</label>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
              {/* 遍历处理：｛ROLES.map(r => (，逐项生成或校验结果 */}
              {ROLES.map(r => (
                // 界面元素 label：中文字段标签映射
                <label key={r} className="text-sm" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  {/* 界面元素 input：承载页面结构与交互控件 */}
                  <input type="checkbox" checked={checkRoles.includes(r)} onChange={() => toggleRole(r)} />
                  {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
                  {label('semanticRole', r)}
                {/* 界面元素 label：中文字段标签映射 */}
                </label>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 AsyncButton：异步提交按钮 */}
          <AsyncButton className="btn btn-primary" onRun={runCheck}>核对覆盖</AsyncButton>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 表达式/配置：错误提示框，绑定数据与事件 */}
        {checkError && <ErrorBox message={checkError} />}
        {/* 表达式/配置：｛checkResult && (，绑定数据与事件 */}
        {checkResult && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="mt-4">
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row" style={{ gap: 12 }}>
              {/* 界面元素 span：七要素合规校验 */}
              <span className={`badge ${checkResult.conforms ? 'badge-ok' : 'badge-warn'}`}>
                {/* 表达式/配置：七要素合规校验，绑定数据与事件 */}
                {checkResult.conforms ? '覆盖完整' : '覆盖不足'}
              {/* 界面元素 span：承载页面结构与交互控件 */}
              </span>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className="text-sm">覆盖率 <b>{(checkResult.coverage * 100).toFixed(0)}%</b></span>
              {/* 界面元素 span：状态 */}
              <span className="text-sm text-muted">状态 {checkResult.status}</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="mt-4 text-sm">
              {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
              <div><span className="text-muted">期望要素：</span>{checkResult.expectedRoles.map(r => label('semanticRole', r)).join('、') || '—'}</div>
              {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
              <div><span className="text-muted">实际要素：</span>{checkResult.observedRoles.map(r => label('semanticRole', r)).join('、') || '—'}</div>
              {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
              <div><span className="text-muted">缺失要素：</span>{checkResult.missingRoles.map(r => label('semanticRole', r)).join('、') || '无'}</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
        {/* 处理</> */}
        </>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
