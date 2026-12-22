// 模块依赖：记忆化回调、副作用钩子、组件状态，供本文件使用
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
// 模块依赖：import { AlertTriangle, Inbox, Loader2 } from 'lucide-react'，供本文件使用
import { AlertTriangle, Inbox, Loader2 } from 'lucide-react'

/** 加载/错误/空态统一渲染 */
export function Loading({ text = '加载中…' }: { text?: string }) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="state-box">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="spinner" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="text-sm text-muted">{text}</div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、错误提示框、导出，供本文件使用
export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="error-box">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ justifyContent: 'space-between' }}>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="row" style={{ gap: 8 }}>
          {/* 界面元素 AlertTriangle：承载页面结构与交互控件 */}
          <AlertTriangle size={16} /> {message}
        {/* 界面元素 span：承载页面结构与交互控件 */}
        </span>
        {/* 表达式/配置：｛onRetry && <button className="btn btn-sm" onClick=｛onRetry｝，绑定数据与事件 */}
        {onRetry && <button className="btn btn-sm" onClick={onRetry}>重试</button>}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、空态占位，供本文件使用
export function Empty({ text = '暂无数据' }: { text?: string }) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="state-box">
      {/* 界面元素 Inbox：承载页面结构与交互控件 */}
      <Inbox size={28} style={{ color: 'var(--color-meta)', margin: '0 auto 12px' }} />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="text-sm text-muted">{text}</div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 功能名称下不展示小字说明；desc 参数保留以兼容既有调用，但不再渲染。
export function PageHead({ title, actions }: { title: string; desc?: string; actions?: ReactNode }) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：页码
    <div className="page-head spread">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div>
        {/* 界面元素 h1：标题、页码 */}
        <h1 className="page-title">{title}</h1>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛actions && <div className="row">｛actions｝</div>｝，绑定数据与事件 */}
      {actions && <div className="row">{actions}</div>}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、指标卡片、导出、中文字段标签映射，供本文件使用
export function KpiCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card stat-card">
      {/* 界面元素 div：中文字段标签映射 */}
      <div className="stat-label">{label}</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="stat-value">{value}</div>
      {/* 表达式/配置：｛hint && <div className="stat-hint">｛hint｝</div>｝，绑定数据与事件 */}
      {hint && <div className="stat-hint">{hint}</div>}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 轻量防抖：搜索输入统一走它，避免每敲一个字就打接口 */
export function useDebounced<T>(value: T, delay = 300): T {
  // 组件状态：状态变化触发界面重绘
  const [debounced, setDebounced] = useState(value)
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 timer：定时器、浏览器窗口对象
    const timer = window.setTimeout(() => setDebounced(value), delay)
    // 返回浏览器窗口对象，交付给调用方或渲染层
    return () => window.clearTimeout(timer)
  // 处理}, [value, delay])
  }, [value, delay])
  // 返回return debounced，交付给调用方或渲染层
  return debounced
}

/** 统一分页控件：业务人员只需要看"第几页/共几条" */
export function Pagination({
  // 处理总条数、分页上限、页码
  total = 0, page = 1, limit = 20, onPage, onLimit,
}: {
  // 处理总条数、分页上限、页码
  total?: number; page?: number; limit?: number;
  // 处理分页上限、页码
  onPage: (page: number) => void; onLimit?: (limit: number) => void;
}) {
  // 声明 pages：总条数、分页上限、数学计算
  const pages = Math.max(1, Math.ceil(total / Math.max(1, limit)))
  // 声明 current：页码、数学计算
  const current = Math.min(Math.max(1, page), pages)
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="pager">
      {/* 界面元素 span：总条数 */}
      <span className="text-sm text-muted">共 {total} 条 · 第 {current}/{pages} 页</span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 6 }}>
        {/* 表达式/配置：｛onLimit && (，绑定数据与事件 */}
        {onLimit && (
          // 界面元素 select：分页上限
          <select className="select" style={{ width: 80 }} value={limit}
            onChange={e => onLimit(Number(e.target.value))}>
            {/* 遍历处理：｛[10, 20, 50, 100].map(n => <option key=｛n｝ value=｛n｝>｛n｝ 条/，逐项生成或校验结果 */}
            {[10, 20, 50, 100].map(n => <option key={n} value={n}>{n} 条/页</option>)}
          {/* 界面元素 select：承载页面结构与交互控件 */}
          </select>
        )}
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className="btn btn-sm" disabled={current <= 1} onClick={() => onPage(current - 1)}>上一页</button>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className="btn btn-sm" disabled={current >= pages} onClick={() => onPage(current + 1)}>下一页</button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** Toast 全局提示 */
interface ToastCtx { show: (msg: string, kind?: 'success' | 'error') => void }
// 声明 ToastContext：保存当前计算或界面状态
const ToastContext = createContext<ToastCtx | null>(null)

// 模块依赖：函数要素、导出，供本文件使用
export function ToastProvider({ children }: { children: ReactNode }) {
  // 组件状态：轻提示，状态变化触发界面重绘
  const [toast, setToast] = useState<{ msg: string; kind: string } | null>(null)
  // 声明 show：记忆化回调
  const show = useCallback((msg: string, kind: 'success' | 'error' = 'success') => {
    // 处理setToast({ msg, kind })
    setToast({ msg, kind })
    // 处理定时器、浏览器窗口对象
    window.setTimeout(() => setToast(null), 3200)
  }, [])
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 ToastContext.Provider：承载页面结构与交互控件
    <ToastContext.Provider value={{ show }}>
      {/* 表达式/配置：｛children｝，绑定数据与事件 */}
      {children}
      {/* 表达式/配置：轻提示，绑定数据与事件 */}
      {toast && <div className={`toast ${toast.kind}`}>{toast.msg}</div>}
    {/* 界面元素 ToastContext.Provider：承载页面结构与交互控件 */}
    </ToastContext.Provider>
  )
}

// 模块依赖：函数要素、消息提示、导出，供本文件使用
export function useToast() {
  // 声明 ctx：保存当前计算或界面状态
  const ctx = useContext(ToastContext)
  // 条件分支：消息提示，按判定结果选择执行路径
  if (!ctx) throw new Error('useToast must be used within ToastProvider')
  // 返回return ctx.show，交付给调用方或渲染层
  return ctx.show
}

/** 通用异步数据加载 hook（useEffect 驱动，支持手动 reload） */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  // 组件状态：状态变化触发界面重绘
  const [data, setData] = useState<T | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [loading, setLoading] = useState(true)
  // 组件状态：状态变化触发界面重绘
  const [error, setError] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [nonce, setNonce] = useState(0)

  // 声明 reload：记忆化回调
  const reload = useCallback(() => setNonce(n => n + 1), [])

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 alive：保存当前计算或界面状态
    let alive = true
    // 处理setLoading(true); setError('')
    setLoading(true); setError('')
    // 定义处理逻辑：fn().then(d => { if (alive) setData(d) })，封装可复用行为
    fn().then(d => { if (alive) setData(d) })
      // 定义处理逻辑：.catch(e => { if (alive) setError(e?.message || '加载失败') })，封装可复用行为
      .catch(e => { if (alive) setError(e?.message || '加载失败') })
      // 定义处理逻辑：.finally(() => { if (alive) setLoading(false) })，封装可复用行为
      .finally(() => { if (alive) setLoading(false) })
    // 定义处理逻辑：return () => { alive = false }，封装可复用行为
    return () => { alive = false }
    // fn 每次渲染会变，用 deps + nonce 控制
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])

  // 返回return { data, loading, error, reload, setData }，交付给调用方或渲染层
  return { data, loading, error, reload, setData }
}

// 模块依赖：函数要素、导出，供本文件使用
export function Spinner({ size = 16 }: { size?: number }) {
  // 返回return <Loader2 size={size} className="spin" />，交付给调用方或渲染层
  return <Loader2 size={size} className="spin" />
}

/**
 * 异步动作按钮：统一处理 loading、防重复点击、错误提示。
 * 用法：<AsyncButton onClick={async () => {...}}>保存</AsyncButton>
 * onRun 抛出的错误自动 toast，无需每个页面重复 try/catch。
 */
// 模块依赖：异步提交按钮、函数要素、导出，供本文件使用
export function AsyncButton({
  // 处理标题
  onRun, children, className = 'btn', busyText = '处理中…', disabled, title, icon,
}: {
  // 处理异步承诺
  onRun: () => Promise<unknown> | unknown
  // 处理children: ReactNode
  children: ReactNode
  // 处理className?: string
  className?: string
  // 处理busyText?: string
  busyText?: string
  // 处理disabled?: boolean
  disabled?: boolean
  // 处理标题
  title?: string
  // 处理icon?: ReactNode
  icon?: ReactNode
}) {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：状态变化触发界面重绘
  const [busy, setBusy] = useState(false)
  // 定义处理逻辑：函数要素，封装可复用行为
  async function run() {
    // 条件分支：if (busy) return，按判定结果选择执行路径
    if (busy) return
    // 处理setBusy(true)
    setBusy(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await onRun()，获取或写入真实数据
      await onRun()
    // 处理} catch (e) {
    } catch (e) {
      // 处理轻提示
      toast((e as Error)?.message || '操作失败', 'error')
    // 处理} finally {
    } finally {
      // 处理setBusy(false)
      setBusy(false)
    }
  }
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 button：标题
    <button className={className} onClick={run} disabled={busy || disabled} title={title}>
      {/* 表达式/配置：｛busy ? <><Spinner size=｛14｝ /> ｛busyText｝</> : <>｛icon｝｛chi，绑定数据与事件 */}
      {busy ? <><Spinner size={14} /> {busyText}</> : <>{icon}{children}</>}
    {/* 界面元素 button：承载页面结构与交互控件 */}
    </button>
  )
}

/** 结构化数据渲染：把任意对象渲染成可读的键值列表，替代裸 JSON.stringify。 */
export function DataView({
  // 处理data, maxDepth = 3, emptyText = '暂无数据',
  data, maxDepth = 3, emptyText = '暂无数据',
}: {
  // 处理data: unknown
  data: unknown
  // 处理maxDepth?: number
  maxDepth?: number
  // 处理emptyText?: string
  emptyText?: string
}) {
  // 条件分支：if (data === null || data === undefined || data === '' ||，按判定结果选择执行路径
  if (data === null || data === undefined || data === '' ||
      // 处理数组工具
      (Array.isArray(data) && data.length === 0) ||
      // 处理对象工具、数组工具
      (typeof data === 'object' && !Array.isArray(data) && Object.keys(data as object).length === 0)) {
    // 返回空态占位，交付给调用方或渲染层
    return <Empty text={emptyText} />
  }
  // 返回视图，交付给调用方或渲染层
  return <div className="data-view">{renderValue(data, 0, maxDepth)}</div>
}

// 定义处理逻辑：函数要素，封装可复用行为
function renderValue(value: unknown, depth: number, maxDepth: number): ReactNode {
  // 条件分支：if (value === null || value === undefined) return <span clas，按判定结果选择执行路径
  if (value === null || value === undefined) return <span className="text-muted">—</span>
  // 条件分支：if (typeof value === 'boolean') return <span className={`bad，按判定结果选择执行路径
  if (typeof value === 'boolean') return <span className={`badge ${value ? 'badge-ok' : 'badge-warn'}`}>{value ? '是' : '否'}</span>
  // 条件分支：if (typeof value === 'number') return <span className="mono"，按判定结果选择执行路径
  if (typeof value === 'number') return <span className="mono">{value}</span>
  // 条件分支：if (typeof value === 'string') {，按判定结果选择执行路径
  if (typeof value === 'string') {
    // 声明 isLong：保存当前计算或界面状态
    const isLong = value.length > 120
    // 返回标题，交付给调用方或渲染层
    return <span title={value}>{isLong ? value.slice(0, 120) + '…' : value}</span>
  }
  // 条件分支：数组工具，按判定结果选择执行路径
  if (Array.isArray(value)) {
    // 条件分支：if (value.length === 0) return <span className="text-muted">，按判定结果选择执行路径
    if (value.length === 0) return <span className="text-muted">空</span>
    // 条件分支：if (depth >= maxDepth) return <span className="text-muted">{，按判定结果选择执行路径
    if (depth >= maxDepth) return <span className="text-muted">{value.length} 项</span>
    // 返回return (，交付给调用方或渲染层
    return (
      // 界面元素 div：承载页面结构与交互控件
      <div className="dv-list">
        {/* 遍历处理：｛value.map((item, i) => (，逐项生成或校验结果 */}
        {value.map((item, i) => (
          // 界面元素 div：承载页面结构与交互控件
          <div className="dv-list-item" key={i}>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="dv-idx mono">{i + 1}</span>
            {/* 表达式/配置：｛typeof item === 'object' && item !== null，绑定数据与事件 */}
            {typeof item === 'object' && item !== null
              // 处理? <div className="dv-object">{renderValue(item, depth + 1, maxDe
              ? <div className="dv-object">{renderValue(item, depth + 1, maxDepth)}</div>
              // 处理: renderValue(item, depth + 1, maxDepth)}
              : renderValue(item, depth + 1, maxDepth)}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        ))}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    )
  }
  // 条件分支：if (typeof value === 'object') {，按判定结果选择执行路径
  if (typeof value === 'object') {
    // 条件分支：if (depth >= maxDepth) return <span className="text-muted">（，按判定结果选择执行路径
    if (depth >= maxDepth) return <span className="text-muted">（嵌套对象）</span>
    // 返回return (，交付给调用方或渲染层
    return (
      // 界面元素 div：承载页面结构与交互控件
      <div className="dv-object">
        {/* 遍历处理：对象工具，逐项生成或校验结果 */}
        {Object.entries(value as Record<string, unknown>).map(([k, v]) => (
          // 界面元素 div：承载页面结构与交互控件
          <div className="dv-row" key={k}>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="dv-key">{FIELD_LABEL[k] || k}</span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="dv-val">{renderValue(v, depth + 1, maxDepth)}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        ))}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    )
  }
  // 返回字符串工具，交付给调用方或渲染层
  return <span>{String(value)}</span>
}

/** 常见字段名中文映射（结构渲染时自动套用） */
const FIELD_LABEL: Record<string, string> = {
  // 处理中文字段标签映射、编码、名称
  id: '编号', label: '名称', name: '名称', nameZh: '中文名', code: '代号',
  // 处理状态
  targetType: '目标类型', targetId: '目标编号', status: '状态', priority: '优先级',
  // 处理密级、置信度
  classification: '密级', confidence: '置信度', sourceChannel: '来源通道',
  // 处理pageNo: '页码', paraId: '段号', quote: '原文引文', evidenceCount: '证据数',
  pageNo: '页码', paraId: '段号', quote: '原文引文', evidenceCount: '证据数',
  // 处理权威定义、英文标签、本体层级
  labelEn: '英文名', layer: '层级', description: '说明', definition: '定义',
  // 处理总条数
  total: '总数', count: '数量', reason: '原因', message: '说明',
  // 处理nodeCount: '节点数', edgeCount: '关系数', score: '评分', passed: '通过',
  nodeCount: '节点数', edgeCount: '关系数', score: '评分', passed: '通过',
  // 处理detail: '详情', createdAt: '创建时间', updatedAt: '更新时间',
  detail: '详情', createdAt: '创建时间', updatedAt: '更新时间',
}

/** 轻量确认框：危险操作二次确认 */
export function ConfirmButton({
  // 处理onConfirm, children, className = 'btn btn-sm btn-danger', confir
  onConfirm, children, className = 'btn btn-sm btn-danger', confirmText = '确认执行？',
}: {
  // 处理异步承诺
  onConfirm: () => Promise<unknown> | unknown
  // 处理children: ReactNode
  children: ReactNode
  // 处理className?: string
  className?: string
  // 处理confirmText?: string
  confirmText?: string
}) {
  // 组件状态：状态变化触发界面重绘
  const [asking, setAsking] = useState(false)
  // 返回return asking ? (，交付给调用方或渲染层
  return asking ? (
    // 界面元素 span：承载页面结构与交互控件
    <span className="row" style={{ gap: 4 }}>
      {/* 界面元素 span：承载页面结构与交互控件 */}
      <span className="text-xs">{confirmText}</span>
      {/* 定义处理逻辑：异步提交按钮，封装可复用行为 */}
      <AsyncButton className="btn btn-sm btn-danger" onRun={async () => { await onConfirm(); setAsking(false) }}>确认</AsyncButton>
      {/* 界面元素 button：承载页面结构与交互控件 */}
      <button className="btn btn-sm" onClick={() => setAsking(false)}>取消</button>
    {/* 界面元素 span：承载页面结构与交互控件 */}
    </span>
  ) : (
    // 界面元素 button：承载页面结构与交互控件
    <button className={className} onClick={() => setAsking(true)}>{children}</button>
  )
}
