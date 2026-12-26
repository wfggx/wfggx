// 模块依赖：import { Activity, CheckCircle2, XCircle, ArrowRight, Clipbo，供本文件使用
import { Activity, CheckCircle2, XCircle, ArrowRight, ClipboardCheck, FileText, ScanSearch } from 'lucide-react'
// 模块依赖：路由，供本文件使用
import { Link } from 'react-router-dom'
// 模块依赖：异步数据加载、页面标题栏、错误提示框、指标卡片、加载占位，供本文件使用
import { PageHead, KpiCard, Loading, ErrorBox, useAsync } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { opsApi, acceptanceApi, systemApi, reviewApi } from '@/lib/api'

/** 单个区块失败只降级该区块，不再整页白屏（原实现任一接口失败整页不可用）。 */
function Section({ data, children, label }: {
  // 处理data: { loading: boolean; error: string; reload: () => void } | 
  data: { loading: boolean; error: string; reload: () => void } | null
  // 处理children: React.ReactNode
  children: React.ReactNode
  // 处理中文字段标签映射
  label: string
}) {
  // 条件分支：加载占位、中文字段标签映射，按判定结果选择执行路径
  if (data?.loading) return <div className="card"><Loading text={`加载${label}…`} /></div>
  // 条件分支：错误提示框、中文字段标签映射，按判定结果选择执行路径
  if (data?.error) return <div className="card"><ErrorBox message={`${label}加载失败`} onRetry={data.reload} /></div>
  // 返回return <>{children}</>，交付给调用方或渲染层
  return <>{children}</>
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Dashboard() {
  // 异步加载数据：异步数据加载、运行指标，依赖变化时重新请求后端
  const metrics = useAsync(() => opsApi.metrics(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const report = useAsync(() => acceptanceApi.report(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const stages = useAsync(() => acceptanceApi.stages(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const health = useAsync(() => systemApi.health(), [])
  // 异步加载数据：异步数据加载、复核，依赖变化时重新请求后端
  const review = useAsync(() => reviewApi.queue('pending', 1, 1), [])

  // 声明 m：运行指标
  const m = metrics.data
  // 声明 r：保存当前计算或界面状态
  const r = report.data
  // 声明 scale：保存当前计算或界面状态
  const scale = m?.scale || {}
  // 声明 quality：保存当前计算或界面状态
  const quality = m?.quality || {}
  // 声明 isGO：保存当前计算或界面状态
  const isGO = r?.goNoGo === 'GO'
  // 声明 pendingCount：复核、总条数
  const pendingCount = review.data?.total ?? 0

  // M43：入口质量指标统一中文名，禁止英文键直接暴露给用户
  const QUALITY_LABEL: Record<string, string> = {
    evidenceAnchorRate: '证据锚定率', gatePassRate: '门禁通过率', dimensionCompleteRate: '维度完整率',
  }

  // 声明 actions：保存当前计算或界面状态
  const actions = [
    // 表达式/配置：中文字段标签映射，绑定数据与事件
    { to: '/documents', icon: FileText, label: '导入条令文档', hint: '第一步：导入条令原文', show: (scale.documents ?? 0) === 0 },
    // 表达式/配置：复核、中文字段标签映射，绑定数据与事件
    { to: '/review', icon: ClipboardCheck, label: `复核候选（${pendingCount} 条待处理）`, hint: '采纳后沉淀为知识实例', show: pendingCount > 0 },
    // 表达式/配置：要素抽取、中文字段标签映射，绑定数据与事件
    { to: '/extraction', icon: ScanSearch, label: '启动要素抽取', hint: '从文档段落抽取候选', show: pendingCount === 0 },
  // 处理].filter(a => a.show)
  ].filter(a => a.show)

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏 */}
      <PageHead
        title="概览工作台"
        desc={`系统状态：${health.data?.status === 'healthy' ? '运行正常' : health.data?.status || '检测中'} · 数据库：${health.data?.db || '—'}`}
        actions={r ? <span className={`badge ${isGO ? 'badge-ok' : 'badge-warn'}`}>
          {isGO ? <CheckCircle2 size={12} /> : <XCircle size={12} />} 上线验收 {isGO ? '通过' : '未通过'} {r.passed}/{r.total}
        </span> : null}
      />

      {/* 下一步行动：业务人员进来就知道该做什么 */}
      {actions.length > 0 && (
        // 界面元素 div：动作要素
        <div className="card action-card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">下一步建议</div>
          {/* 界面元素 div：动作要素 */}
          <div className="action-list">
            {/* 遍历处理：｛actions.map(a => (，逐项生成或校验结果 */}
            {actions.map(a => (
              // 界面元素 Link：动作要素、中文字段标签映射
              <Link to={a.to} className="action-item" key={a.label}>
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span className="row" style={{ gap: 10 }}>
                  {/* 界面元素 a.icon：承载页面结构与交互控件 */}
                  <a.icon size={16} />
                  {/* 界面元素 span：中文字段标签映射 */}
                  <span><b>{a.label}</b><span className="text-sm text-muted" style={{ display: 'block' }}>{a.hint}</span></span>
                {/* 界面元素 span：承载页面结构与交互控件 */}
                </span>
                {/* 界面元素 ArrowRight：承载页面结构与交互控件 */}
                <ArrowRight size={15} />
              {/* 界面元素 Link：承载页面结构与交互控件 */}
              </Link>
            ))}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid grid-kpi">
        {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
        <KpiCard label={m?.northStarLabel || '北极星指标'} value={m?.northStar ?? '—'} hint="可追溯已发布知识条数" />
        {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
        <KpiCard label="文档" value={scale.documents ?? 0} hint={`段落 ${scale.paragraphs ?? 0}`} />
        {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
        <KpiCard label="知识实例" value={scale.instances ?? 0} hint={`已发布 ${scale.publishedInstances ?? 0}`} />
        {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
        <KpiCard label="关系" value={scale.relations ?? 0} hint="语义关联" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* M43：入口即中英双语口径，用户无需先了解英文术语即可进入关系图 */}
      <div className="card">
        <div className="card-title">中英双语口径 · Bilingual View</div>
        <div className="stack text-sm">
          <div className="text-muted">中文优先、英文原文并列：分区与关系（R01~R37）100% 中英对照；条令规定与证据逐字保留英文原文，可追溯；暂无权威中文译名的实例按「中文数据组 · 英文原文」展示，可在译名复核补充。</div>
          <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
            <Link to="/statements" className="btn btn-sm">条令规定（Statements）</Link>
            <Link to="/graph" className="btn btn-sm">语义网（Semantic Graph）</Link>
            <Link to="/terms" className="btn btn-sm">译名复核（Term Review）</Link>
          </div>
        </div>
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid grid-2">
        {/* 界面元素 Section：运行指标、中文字段标签映射 */}
        <Section data={metrics} label="数据质量">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title">数据质量</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="stack">
              {/* 遍历处理：对象工具，逐项生成或校验结果 */}
              {Object.entries(quality).map(([k, v]) => (
                // 界面元素 div：承载页面结构与交互控件
                <div key={k} className="spread">
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className="text-sm text-muted">{QUALITY_LABEL[k] || k}</span>
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className="mono">{typeof v === 'number' ? (v <= 1 ? `${(v * 100).toFixed(1)}%` : v) : v}</span>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              ))}
              {/* 表达式/配置：对象工具，绑定数据与事件 */}
              {Object.keys(quality).length === 0 && <div className="empty-hint">暂无质量指标</div>}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 Section：承载页面结构与交互控件 */}
        </Section>

        {/* 界面元素 Section：中文字段标签映射 */}
        <Section data={report} label="上线门禁">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="card">
            {/* 界面元素 div：标题 */}
            <div className="card-title">上线门禁</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="stack">
              {/* 遍历处理：｛(r?.checks || []).map((c) => (，逐项生成或校验结果 */}
              {(r?.checks || []).map((c) => (
                // 界面元素 div：名称
                <div key={c.name} className="spread">
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className="text-sm">
                    {/* 表达式/配置：名称，绑定数据与事件 */}
                    {c.passed ? <CheckCircle2 size={14} color="var(--color-success)" /> : <XCircle size={14} color="var(--color-danger)" />} {c.name}
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  </span>
                  {/* 界面元素 span：承载页面结构与交互控件 */}
                  <span className={`badge ${c.passed ? 'badge-ok' : 'badge-danger'}`}>{c.passed ? '通过' : '未过'}</span>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 Section：承载页面结构与交互控件 */}
        </Section>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 Section：中文字段标签映射 */}
      <Section data={stages} label="八段进度">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title"><Activity size={14} style={{ verticalAlign: 'middle' }} /> 八段加工进度</div>
          {/* 表达式/配置：｛(stages.data || []).length === 0 ? <div className="empty-hi，绑定数据与事件 */}
          {(stages.data || []).length === 0 ? <div className="empty-hint">暂无阶段数据</div> : (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack">
              {/* 定义处理逻辑：｛(stages.data || []).map((s, i) => ｛，封装可复用行为 */}
              {(stages.data || []).map((s, i) => {
                // 声明 obj：保存当前计算或界面状态
                const obj = s as Record<string, unknown>
                // 声明 名称：字符串工具、名称
                const name = String(obj.name || obj.stage || `阶段 ${i + 1}`)
                // 声明 passed：保存当前计算或界面状态
                const passed = Boolean(obj.passed)
                // 返回return (，交付给调用方或渲染层
                return (
                  // 界面元素 div：承载页面结构与交互控件
                  <div key={i} className="spread text-sm">
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="row" style={{ gap: 8 }}>
                      {/* 表达式/配置：｛passed ? <CheckCircle2 size=｛13｝ color="var(--color-success，绑定数据与事件 */}
                      {passed ? <CheckCircle2 size={13} color="var(--color-success)" /> : <span className="text-muted">○</span>}
                      {/* 表达式/配置：名称，绑定数据与事件 */}
                      {name}
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    </span>
                    {/* 界面元素 span：字符串工具 */}
                    <span className="text-muted">{String(obj.detail ?? obj.count ?? (passed ? '已完成' : '待完成'))}</span>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )
              })}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 Section：承载页面结构与交互控件 */}
      </Section>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
