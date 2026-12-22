// 模块依赖：import { ShieldCheck, CheckCircle2, XCircle, ChevronRight } ，供本文件使用
import { ShieldCheck, CheckCircle2, XCircle, ChevronRight } from 'lucide-react'
// 模块依赖：异步数据加载、页面标题栏、错误提示框、加载占位，供本文件使用
import { PageHead, Loading, ErrorBox, useAsync } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { acceptanceApi } from '@/lib/api'

// 模块依赖：函数要素、导出，供本文件使用
export default function Acceptance() {
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const report = useAsync(() => acceptanceApi.report(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const stages = useAsync(() => acceptanceApi.stages(), [])

  // 声明 err：保存当前计算或界面状态
  const err = report.error || stages.error
  // 定义处理逻辑：页面标题栏、错误提示框、标题，封装可复用行为
  if (err) return <><PageHead title="上线验收" /><ErrorBox message={err} onRetry={() => { report.reload(); stages.reload() }} /></>
  // 条件分支：加载占位，按判定结果选择执行路径
  if (!report.data) return <Loading />

  // 声明 r：保存当前计算或界面状态
  const r = report.data
  // 声明 isGO：保存当前计算或界面状态
  const isGO = r.goNoGo === 'GO'

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="上线验收" desc="Go / No-Go 门禁：种子断言、八段数据、证据追溯、四维完整率、验证数据零残留" />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card" style={{ borderLeft: `4px solid ${isGO ? 'var(--color-success)' : 'var(--color-warn)'}` }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="spread">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="row">
            {/* 表达式/配置：｛isGO ? <CheckCircle2 size=｛28｝ color="var(--color-success)"，绑定数据与事件 */}
            {isGO ? <CheckCircle2 size={28} color="var(--color-success)" /> : <XCircle size={28} color="var(--color-warn)" />}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-3xl)', fontWeight: 590 }}>
                {/* 表达式/配置：｛r.goNoGo｝，绑定数据与事件 */}
                {r.goNoGo}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：总条数 */}
              <div className="text-sm text-muted">通过 {r.passed} / {r.total} 项门禁</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="progress-track" style={{ width: 200 }}>
            {/* 界面元素 div：总条数 */}
            <div className={`progress-fill${isGO ? ' ok' : ''}`} style={{ width: `${(r.passed / r.total) * 100}%` }} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> 门禁明细</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="stack">
          {/* 遍历处理：｛r.checks.map((c, i) => (，逐项生成或校验结果 */}
          {r.checks.map((c, i) => (
            // 界面元素 div：承载页面结构与交互控件
            <div key={i} className="spread" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 10 }}>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row">
                {/* 表达式/配置：｛c.passed ? <CheckCircle2 size=｛16｝ color="var(--color-succe，绑定数据与事件 */}
                {c.passed ? <CheckCircle2 size={16} color="var(--color-success)" /> : <XCircle size={16} color="var(--color-danger)" />}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div>
                  {/* 界面元素 div：名称 */}
                  <div className="text-sm">{c.name}</div>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div className="text-xs text-muted">{c.detail}</div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className={`badge ${c.passed ? 'badge-ok' : 'badge-danger'}`}>{c.passed ? '通过' : '未过'}</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title">八段加工进度</div>
        {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
        {stages.loading ? <Loading /> : stages.error ? <ErrorBox message={stages.error} /> :
          // 处理(stages.data || []).length === 0 ? <div className="empty-hint">暂
          (stages.data || []).length === 0 ? <div className="empty-hint">暂无阶段数据</div> : (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack">
              {/* 定义处理逻辑：｛(stages.data || []).map((s, i) => ｛，封装可复用行为 */}
              {(stages.data || []).map((s, i) => {
                // 声明 obj：保存当前计算或界面状态
                const obj = s as Record<string, unknown>
                // 返回return (，交付给调用方或渲染层
                return (
                  // 界面元素 div：承载页面结构与交互控件
                  <div key={i} className="spread text-sm">
                    {/* 界面元素 span：字符串工具、名称 */}
                    <span className="row"><ChevronRight size={14} className="text-muted" />{String(obj.name || obj.stage || `阶段 ${i + 1}`)}</span>
                    {/* 界面元素 span：字符串工具 */}
                    <span className="mono text-muted">{String(obj.detail ?? obj.count ?? '')}</span>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )
              })}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
