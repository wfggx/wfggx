// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Boxes, FileSearch, Rocket, X, Pencil, Save, Layers3，供本文件使用
import { Boxes, FileSearch, Rocket, X, Pencil, Save, Layers3, Grid3x3, Network, GitMerge, RefreshCw, Database } from 'lucide-react'
// 模块依赖：防抖输入、异步提交按钮、分页控件、异步数据加载、消息提示，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, AsyncButton, Pagination, useAsync, useToast, useDebounced } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { documentsApi, instancesApi, graphApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label, clearanceClass, instanceDisplay } from '@/lib/labels'
// 模块依赖：九维来源面板，供本文件使用
import SourcePanel from '@/components/SourcePanel'
// 模块依赖：import Views from './Views'，供本文件使用
import Views from './Views'
// 模块依赖：import Graph from './Graph'，供本文件使用
import Graph from './Graph'
// 模块依赖：后端接口客户端，供本文件使用
import type { Instance } from '@/types/api'

// 定义数据结构 ViewMode：矩阵、图谱
type ViewMode = 'list' | 'matrix' | 'graph' | 'duplicates'
// 处理中文字段标签映射
const VIEW_MODES: { v: ViewMode; label: string; icon: typeof Boxes }[] = [
  // 表达式/配置：中文字段标签映射，绑定数据与事件
  { v: 'list', label: '实例列表', icon: Boxes },
  // 表达式/配置：矩阵、中文字段标签映射，绑定数据与事件
  { v: 'matrix', label: '视图矩阵', icon: Grid3x3 },
  // 表达式/配置：图谱、中文字段标签映射，绑定数据与事件
  { v: 'graph', label: '语义网', icon: Network },
  // 表达式/配置：中文字段标签映射，绑定数据与事件
  { v: 'duplicates', label: '冲突与重复', icon: GitMerge },
]

// 模块依赖：函数要素、导出，供本文件使用
export default function Instances() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：状态变化触发界面重绘
  const [viewMode, setViewMode] = useState<ViewMode>('list')
  // 组件状态：查询条件，状态变化触发界面重绘
  const [query, setQuery] = useState('')
  // 防抖处理：防抖输入、查询条件，减少高频输入触发的查询
  const search = useDebounced(query)
  // 组件状态：页码，状态变化触发界面重绘
  const [page, setPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [pageSize, setPageSize] = useState(20)
  // 组件状态：状态变化触发界面重绘
  const [detail, setDetail] = useState<Instance | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [editing, setEditing] = useState(false)
  // 组件状态：文档标识、组件状态，状态变化触发界面重绘
  const [documentId, setDocumentId] = useState<number | ''>('')
  // 组件状态：状态变化触发界面重绘
  const [dupVersion, setDupVersion] = useState(0)
  // 组件状态：领域来源集合、英文标签、中文字段标签映射，状态变化触发界面重绘
  const [editForm, setEditForm] = useState({ label: '', labelEn: '', domains: '', tasks: '', views: '' })
  // 异步加载数据：异步数据加载、分页上限、页码，依赖变化时重新请求后端
  const docs = useAsync(() => documentsApi.list({ page: 1, limit: 100 }), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const instances = useAsync(
    // 处理分页上限、页码
    () => instancesApi.list({ page, limit: pageSize, ...(search ? { q: search } : {}),
      // 处理文档标识
      ...(documentId ? { documentId } : {}) }),
    // 处理文档标识、页码
    [search, page, pageSize, documentId]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const duplicates = useAsync(
    // 处理() => viewMode === 'duplicates'
    () => viewMode === 'duplicates'
      // 处理分页上限、页码
      ? instancesApi.duplicates({ page: 1, limit: 100 })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[viewMode, dupVersion]
    [viewMode, dupVersion]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const fullDetail = useAsync(
    // 处理异步承诺
    () => detail ? instancesApi.get(detail.id) : Promise.resolve(null),
    // 处理[detail?.id]
    [detail?.id]
  )
  // M44：统一双语字典，供实例列表与详情卡中英并列展示
  const dict = useAsync(() => graphApi.dictionary(), [])
  // 异步加载数据：证据锚点、异步数据加载，依赖变化时重新请求后端
  const evidence = useAsync(
    // 处理证据锚点、异步承诺、数据条目
    () => detail ? instancesApi.evidence(detail.id) : Promise.resolve({ items: [] }),
    // 处理[detail?.id]
    [detail?.id]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  async function scanDuplicates() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：保存当前计算或界面状态
      const r = await instancesApi.scanDuplicates()
      // 处理轻提示
      toast(`扫描完成：${r.scanned} 个实例，新增 ${r.newCandidates} 个候选`, 'success')
      // 处理setDupVersion(v => v + 1)
      setDupVersion(v => v + 1)
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function decideDuplicate(id: number, decision: string) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await instancesApi.decideDuplicate(id, decision)，获取或写入真实数据
      await instancesApi.decideDuplicate(id, decision)
      // 处理轻提示
      toast('已处理候选', 'success')
      // 处理setDupVersion(v => v + 1); instances.reload()
      setDupVersion(v => v + 1); instances.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function publish(inst: Instance) {
    // 调用后端接口：知识实例，获取或写入真实数据
    await instancesApi.publish({ targetType: 'instance', targetId: inst.id })
    // 处理中文字段标签映射、轻提示
    toast(`已发布：${inst.label?.slice(0, 30) || '#' + inst.id}`)
    // 处理instances.reload()
    instances.reload()
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function beginEdit() {
    // 声明 d：保存当前计算或界面状态
    const d = (fullDetail.data || {}) as Record<string, unknown>
    // 处理setEditForm({
    setEditForm({
      // 处理字符串工具、中文字段标签映射
      label: String(d.label ?? detail?.label ?? ''),
      // 处理英文标签、字符串工具
      labelEn: String(d.labelEn ?? ''),
      // 处理领域来源集合
      domains: ((d.domains as string[]) || []).join(','),
      // 处理tasks: ((d.tasks as string[]) || []).join(','),
      tasks: ((d.tasks as string[]) || []).join(','),
      // 处理views: ((d.views as string[]) || []).join(','),
      views: ((d.views as string[]) || []).join(','),
    })
    // 处理setEditing(true)
    setEditing(true)
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveEdit() {
    // 条件分支：if (!detail) return，按判定结果选择执行路径
    if (!detail) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 split：保存当前计算或界面状态
      const split = (s: string) => s.split(/[,，]/).map(x => x.trim()).filter(Boolean)
      // 调用后端接口：await instancesApi.patch(detail.id, {，获取或写入真实数据
      await instancesApi.patch(detail.id, {
        // 处理中文字段标签映射
        label: editForm.label,
        // 处理英文标签
        labelEn: editForm.labelEn,
        // 处理领域来源集合
        domains: split(editForm.domains),
        // 处理tasks: split(editForm.tasks),
        tasks: split(editForm.tasks),
        // 处理views: split(editForm.views),
        views: split(editForm.views),
      })
      // 处理轻提示
      toast('实例修订已保存', 'success')
      // 处理setEditing(false); instances.reload(); fullDetail.reload()
      setEditing(false); instances.reload(); fullDetail.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 数据条目：数据条目
  const items = instances.data?.items || []
  // 声明 evidences：证据锚点、数据条目
  const evidences = evidence.data?.items || []

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏 */}
      <PageHead
        title="知识实例"
        desc="同一批数据的多种展示：列表核验证据、视图矩阵看投影、语义网看关联；复用统一的人工修订与校核"
        actions={
          viewMode === 'list' ? (
            <div className="row" style={{ gap: 8 }}>
              <select className="input" style={{ width: 200 }} value={documentId}
                onChange={e => { setDocumentId(e.target.value ? Number(e.target.value) : ''); setPage(1) }}>
                <option value="">全部文档范围</option>
                {(docs.data?.items || []).map((d: { id: number; title: string }) => (
                  <option key={d.id} value={d.id}>{d.title}</option>
                ))}
              </select>
              <input className="input" style={{ width: 200 }} value={query}
                onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="搜索标签…" />
            </div>
          ) : viewMode === 'duplicates' ? (
            <button className="btn btn-sm" onClick={scanDuplicates}><RefreshCw size={13} /> 重新扫描</button>
          ) : undefined
        }
      />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="tabs">
        {/* 遍历处理：｛VIEW_MODES.map(m => (，逐项生成或校验结果 */}
        {VIEW_MODES.map(m => (
          // 界面元素 button：承载页面结构与交互控件
          <button key={m.v} className={`tab ${viewMode === m.v ? 'active' : ''}`} onClick={() => setViewMode(m.v)}>
            {/* 界面元素 m.icon：中文字段标签映射 */}
            <m.icon size={14} /> {m.label}
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
        ))}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛viewMode === 'duplicates' ? (，绑定数据与事件 */}
      {viewMode === 'duplicates' ? (
        // 界面元素 div：承载页面结构与交互控件
        <div className="card">
          {/* 界面元素 div：标题、总条数 */}
          <div className="card-title"><GitMerge size={14} style={{ verticalAlign: 'middle' }} /> 重复与冲突候选（{duplicates.data?.total ?? 0}）</div>
          {/* 界面元素 p：承载页面结构与交互控件 */}
          <p className="text-sm text-muted">同名同本体判为重复，可合并；同名不同本体判为冲突，只能人工裁决后标记已处理。同本体证据重叠≥2 段也列入疑似重复。</p>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {duplicates.loading ? <Loading /> : duplicates.error ? <ErrorBox message={duplicates.error} onRetry={duplicates.reload} /> :
            // 处理数据条目、空态占位
            (duplicates.data?.items || []).length === 0 ? <Empty text="暂无候选，点击右上角“重新扫描”检测全要素重复与冲突" /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div style={{ overflow: 'auto', maxHeight: 620 }}>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                <table className="data-table">
                  {/* 界面元素 thead：承载页面结构与交互控件 */}
                  <thead><tr><th>类型</th><th>主名</th><th>实例 A</th><th>实例 B</th><th>相似度</th><th>证据重叠</th><th>状态</th><th>操作</th></tr></thead>
                  {/* 界面元素 tbody：承载页面结构与交互控件 */}
                  <tbody>
                    {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                    {(duplicates.data?.items || []).map((c: Record<string, unknown>) => (
                      // 界面元素 tr：数值工具
                      <tr key={Number(c.id)}>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td><span className={`badge ${c.type === 'duplicate' ? 'badge-warn' : 'badge-danger'}`}>{c.type === 'duplicate' ? '重复' : '冲突'}</span></td>
                        {/* 界面元素 td：字符串工具、中文字段标签映射 */}
                        <td>{String(c.label || '')}</td>
                        {/* 界面元素 td：字符串工具 */}
                        <td>#{String(c.source_a)} {String(c.label_a || '')}<div className="text-xs text-muted">{String(c.document_a || '未挂文档')}</div></td>
                        {/* 界面元素 td：字符串工具 */}
                        <td>#{String(c.source_b)} {String(c.label_b || '')}<div className="text-xs text-muted">{String(c.document_b || '未挂文档')}</div></td>
                        {/* 界面元素 td：数值工具 */}
                        <td className="mono">{Number(c.similarity || 0).toFixed(2)}</td>
                        {/* 界面元素 td：字符串工具 */}
                        <td className="mono">{String(c.evidence_overlap ?? 0)}</td>
                        {/* 界面元素 td：状态、字符串工具 */}
                        <td>{String(c.status)}</td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td className="row" style={{ gap: 4 }}>
                          {/* 表达式/配置：状态，绑定数据与事件 */}
                          {c.status === 'pending' && c.type === 'duplicate' && (
                            // 界面元素 button：数值工具
                            <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'merge')}>合并</button>
                          )}
                          {/* 表达式/配置：状态，绑定数据与事件 */}
                          {c.status === 'pending' && (
                            // 处理<>
                            <>
                              {/* 界面元素 button：数值工具 */}
                              <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'resolve')}>已裁决</button>
                              {/* 界面元素 button：数值工具 */}
                              <button className="btn btn-sm" onClick={() => decideDuplicate(Number(c.id), 'dismiss')}>忽略</button>
                            {/* 处理</> */}
                            </>
                          )}
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        </td>
                      {/* 界面元素 tr：承载页面结构与交互控件 */}
                      </tr>
                    ))}
                  {/* 界面元素 tbody：承载页面结构与交互控件 */}
                  </tbody>
                {/* 界面元素 table：承载页面结构与交互控件 */}
                </table>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      // 处理) : viewMode !== 'list' ? (
      ) : viewMode !== 'list' ? (
        // 处理矩阵
        viewMode === 'matrix' ? <Views embedded /> : <Graph embedded />
      ) : (
      // 界面元素 div：承载页面结构与交互控件
      <div className="grid" style={{ gridTemplateColumns: detail ? '1.4fr 1fr' : '1fr' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题、总条数 */}
          <div className="card-title"><Boxes size={14} style={{ verticalAlign: 'middle' }} /> 实例（{instances.data?.total ?? 0}）</div>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {instances.loading ? <Loading /> : instances.error ? <ErrorBox message={instances.error} onRetry={instances.reload} /> :
            // 处理数据条目、空态占位
            items.length === 0 ? <Empty text={search ? '没有匹配的实例' : '暂无实例，可先在要素抽取或复核队列中沉淀'} /> : (
              // 处理<>
              <>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div style={{ maxHeight: 620, overflow: 'auto' }}>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  <table className="data-table">
                    {/* 界面元素 thead：承载页面结构与交互控件 */}
                    <thead><tr><th>标签</th><th>来源文档</th><th>层级</th><th>来源</th><th>置信度</th><th>生命周期</th><th>操作</th></tr></thead>
                    {/* 界面元素 tbody：承载页面结构与交互控件 */}
                    <tbody>
                      {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                      {items.map(inst => (
                        // 界面元素 tr：承载页面结构与交互控件
                        <tr key={inst.id} className={detail?.id === inst.id ? 'active' : ''}>
                          {/* 界面元素 td：中文字段标签映射 */}
                          <td><a onClick={() => setDetail(inst)} style={{ cursor: 'pointer' }}>{instanceDisplay(inst.label, inst.labelEn, inst.domain, dict.data)}</a></td>
                          {/* 界面元素 td：字符串工具 */}
                          <td>{inst.documentTitle ? String(inst.documentTitle) : '—'}</td>
                          {/* 界面元素 td：本体层级、中文字段标签映射 */}
                          <td>{label('layer', inst.layer)}</td>
                          {/* 界面元素 td：中文字段标签映射 */}
                          <td><span className="badge badge-info">{label('sourceChannel', inst.sourceChannel)}</span></td>
                          {/* 界面元素 td：置信度 */}
                          <td className="mono">{inst.confidence != null ? `${(inst.confidence * 100).toFixed(0)}%` : '—'}</td>
                          {/* 界面元素 td：中文字段标签映射 */}
                          <td><span className={`badge ${inst.lifecycleState === 'approved' || inst.lifecycleState === 'published' ? 'badge-ok' : 'badge-warn'}`}>{label('lifecycleState', inst.lifecycleState)}</span></td>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          <td className="row" style={{ gap: 4 }}>
                            {/* 定义处理逻辑：<button className="btn btn-sm" onClick=｛() => ｛ setDetail(in，封装可复用行为 */}
                            <button className="btn btn-sm" onClick={() => { setDetail(inst); setEditing(false) }}><Pencil size={12} /> 修订</button>
                            {/* 界面元素 AsyncButton：异步提交按钮 */}
                            <AsyncButton className="btn btn-sm" busyText="发布中…"
                              disabled={inst.lifecycleState === 'published' || inst.lifecycleState === 'approved'}
                              onRun={() => publish(inst)} icon={<Rocket size={13} />}>发布</AsyncButton>
                          {/* 界面元素 td：承载页面结构与交互控件 */}
                          </td>
                        {/* 界面元素 tr：承载页面结构与交互控件 */}
                        </tr>
                      ))}
                    {/* 界面元素 tbody：承载页面结构与交互控件 */}
                    </tbody>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  </table>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
                {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                <Pagination total={instances.data?.total} page={page} limit={pageSize}
                  onPage={setPage} onLimit={n => { setPageSize(n); setPage(1) }} />
              {/* 处理</> */}
              </>
            )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 表达式/配置：｛detail && (，绑定数据与事件 */}
        {detail && (
          // 界面元素 div：承载页面结构与交互控件
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title spread">
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span><FileSearch size={14} style={{ verticalAlign: 'middle' }} /> 证据链 · #{detail.id}</span>
              {/* 界面元素 button：标题 */}
              <button className="btn btn-sm" onClick={() => setDetail(null)} title="关闭"><X size={13} /></button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="stack">
              {/* 界面元素 div：中文字段标签映射 */}
              <div className="spread text-sm"><span className="text-muted">中文主名称</span><span>{instanceDisplay(detail.label, detail.labelEn, detail.domain, dict.data)}</span></div>
              {/* 界面元素 div：英文标签 */}
              <div className="spread text-sm"><span className="text-muted">英文名（详情）</span><span>{detail.labelEn || fullDetail.data?.labelEn || '—'}</span></div>
              {/* 界面元素 div：复核状态、中文字段标签映射 */}
              <div className="spread text-sm"><span className="text-muted">复核状态</span><span className="badge">{label('reviewStatus', detail.reviewStatus)}</span></div>
              {/* 界面元素 div：密级、中文字段标签映射 */}
              <div className="spread text-sm"><span className="text-muted">密级</span><span className={`badge ${clearanceClass(detail.classification)}`}>{label('classification', detail.classification)}</span></div>
              {/* 表达式/配置：｛!editing && (，绑定数据与事件 */}
              {!editing && (
                // 界面元素 div：承载页面结构与交互控件
                <div className="row mt-4"><button className="btn btn-sm btn-primary" onClick={beginEdit}><Pencil size={12} /> 人工修订归属</button></div>
              )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 表达式/配置：｛editing && (，绑定数据与事件 */}
            {editing && (
              // 界面元素 div：承载页面结构与交互控件
              <div className="card mt-4">
                {/* 界面元素 div：标题 */}
                <div className="card-title"><Layers3 size={13} style={{ verticalAlign: 'middle' }} /> 人工修订</div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="stack">
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field" style={{ margin: 0 }}><label className="field-label">中文主名称</label>
                    {/* 界面元素 input：中文字段标签映射 */}
                    <input className="input" value={editForm.label} onChange={e => setEditForm({ ...editForm, label: e.target.value })} /></div>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field" style={{ margin: 0 }}><label className="field-label">英文名（详情）</label>
                    {/* 界面元素 input：英文标签 */}
                    <input className="input" value={editForm.labelEn} onChange={e => setEditForm({ ...editForm, labelEn: e.target.value })} /></div>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field" style={{ margin: 0 }}><label className="field-label">领域（逗号分隔）</label>
                    {/* 界面元素 input：领域来源集合 */}
                    <input className="input" value={editForm.domains} onChange={e => setEditForm({ ...editForm, domains: e.target.value })} /></div>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field" style={{ margin: 0 }}><label className="field-label">任务码（逗号分隔）</label>
                    {/* 界面元素 input：承载页面结构与交互控件 */}
                    <input className="input" value={editForm.tasks} onChange={e => setEditForm({ ...editForm, tasks: e.target.value })} /></div>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field" style={{ margin: 0 }}><label className="field-label">视图代号（逗号分隔）</label>
                    {/* 界面元素 input：承载页面结构与交互控件 */}
                    <input className="input" value={editForm.views} onChange={e => setEditForm({ ...editForm, views: e.target.value })} /></div>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div className="row" style={{ gap: 8 }}>
                    {/* 界面元素 button：承载页面结构与交互控件 */}
                    <button className="btn btn-sm btn-primary" onClick={saveEdit}><Save size={12} /> 保存修订</button>
                    {/* 界面元素 button：承载页面结构与交互控件 */}
                    <button className="btn btn-sm" onClick={() => setEditing(false)}>取消</button>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
            {/* 界面元素 div：标题 */}
            <div className="card-title mt-4"><Database size={14} style={{ verticalAlign: 'middle' }} /> 多维数据来源</div>
            {/* 界面元素 SourcePanel：九维来源面板、知识实例 */}
            <SourcePanel kind="instance" id={detail.id} />

            {/* 界面元素 div：标题 */}
            <div className="card-title mt-4">证据锚点（{evidences.length}）</div>
            {/* 表达式/配置：证据锚点、错误提示框、加载占位，绑定数据与事件 */}
            {evidence.loading ? <Loading /> : evidence.error ? <ErrorBox message={evidence.error} onRetry={evidence.reload} /> :
              // 处理空态占位
              evidences.length === 0 ? <Empty text="暂无证据锚点" /> : (
                // 界面元素 div：承载页面结构与交互控件
                <div className="stack">
                  {/* 遍历处理：｛evidences.map((e, i) => (，逐项生成或校验结果 */}
                  {evidences.map((e, i) => (
                    // 界面元素 div：证据锚点
                    <div className="evidence-item" key={i}>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      <div className="spread text-xs text-muted">
                        {/* 界面元素 span：字符起始偏移、字符结束偏移、字符串工具 */}
                        <span>第 {String(e.pageNo ?? e.page_no ?? '—')} 页 · 字符 {String(e.charStart ?? e.char_start ?? '—')}–{String(e.charEnd ?? e.char_end ?? '—')}</span>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                      {/* 界面元素 div：字符串工具 */}
                      <div className="text-sm" style={{ marginTop: 4 }}>“{String(e.quote ?? '—')}”</div>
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
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
