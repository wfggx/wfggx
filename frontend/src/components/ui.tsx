import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { AlertTriangle, Inbox, Loader2 } from 'lucide-react'

/** 加载/错误/空态统一渲染 */
export function Loading({ text = '加载中…' }: { text?: string }) {
  return (
    <div className="state-box">
      <div className="spinner" />
      <div className="text-sm text-muted">{text}</div>
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error-box">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span className="row" style={{ gap: 8 }}>
          <AlertTriangle size={16} /> {message}
        </span>
        {onRetry && <button className="btn btn-sm" onClick={onRetry}>重试</button>}
      </div>
    </div>
  )
}

export function Empty({ text = '暂无数据' }: { text?: string }) {
  return (
    <div className="state-box">
      <Inbox size={28} style={{ color: 'var(--color-meta)', margin: '0 auto 12px' }} />
      <div className="text-sm text-muted">{text}</div>
    </div>
  )
}

export function PageHead({ title, desc, actions }: { title: string; desc?: string; actions?: ReactNode }) {
  return (
    <div className="page-head spread">
      <div>
        <h1 className="page-title">{title}</h1>
        {desc && <div className="page-desc">{desc}</div>}
      </div>
      {actions && <div className="row">{actions}</div>}
    </div>
  )
}

export function KpiCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="card stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  )
}

/** 轻量防抖：搜索输入统一走它，避免每敲一个字就打接口 */
export function useDebounced<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return debounced
}

/** 统一分页控件：业务人员只需要看"第几页/共几条" */
export function Pagination({
  total = 0, page = 1, limit = 20, onPage, onLimit,
}: {
  total?: number; page?: number; limit?: number;
  onPage: (page: number) => void; onLimit?: (limit: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / Math.max(1, limit)))
  const current = Math.min(Math.max(1, page), pages)
  return (
    <div className="pager">
      <span className="text-sm text-muted">共 {total} 条 · 第 {current}/{pages} 页</span>
      <div className="row" style={{ gap: 6 }}>
        {onLimit && (
          <select className="select" style={{ width: 80 }} value={limit}
            onChange={e => onLimit(Number(e.target.value))}>
            {[10, 20, 50, 100].map(n => <option key={n} value={n}>{n} 条/页</option>)}
          </select>
        )}
        <button className="btn btn-sm" disabled={current <= 1} onClick={() => onPage(current - 1)}>上一页</button>
        <button className="btn btn-sm" disabled={current >= pages} onClick={() => onPage(current + 1)}>下一页</button>
      </div>
    </div>
  )
}

/** Toast 全局提示 */
interface ToastCtx { show: (msg: string, kind?: 'success' | 'error') => void }
const ToastContext = createContext<ToastCtx | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ msg: string; kind: string } | null>(null)
  const show = useCallback((msg: string, kind: 'success' | 'error' = 'success') => {
    setToast({ msg, kind })
    window.setTimeout(() => setToast(null), 3200)
  }, [])
  return (
    <ToastContext.Provider value={{ show }}>
      {children}
      {toast && <div className={`toast ${toast.kind}`}>{toast.msg}</div>}
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used within ToastProvider')
  return ctx.show
}

/** 通用异步数据加载 hook（useEffect 驱动，支持手动 reload） */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [nonce, setNonce] = useState(0)

  const reload = useCallback(() => setNonce(n => n + 1), [])

  useEffect(() => {
    let alive = true
    setLoading(true); setError('')
    fn().then(d => { if (alive) setData(d) })
      .catch(e => { if (alive) setError(e?.message || '加载失败') })
      .finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
    // fn 每次渲染会变，用 deps + nonce 控制
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])

  return { data, loading, error, reload, setData }
}

export function Spinner({ size = 16 }: { size?: number }) {
  return <Loader2 size={size} className="spin" />
}

/**
 * 异步动作按钮：统一处理 loading、防重复点击、错误提示。
 * 用法：<AsyncButton onClick={async () => {...}}>保存</AsyncButton>
 * onRun 抛出的错误自动 toast，无需每个页面重复 try/catch。
 */
export function AsyncButton({
  onRun, children, className = 'btn', busyText = '处理中…', disabled, title, icon,
}: {
  onRun: () => Promise<unknown> | unknown
  children: ReactNode
  className?: string
  busyText?: string
  disabled?: boolean
  title?: string
  icon?: ReactNode
}) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  async function run() {
    if (busy) return
    setBusy(true)
    try {
      await onRun()
    } catch (e) {
      toast((e as Error)?.message || '操作失败', 'error')
    } finally {
      setBusy(false)
    }
  }
  return (
    <button className={className} onClick={run} disabled={busy || disabled} title={title}>
      {busy ? <><Spinner size={14} /> {busyText}</> : <>{icon}{children}</>}
    </button>
  )
}

/** 结构化数据渲染：把任意对象渲染成可读的键值列表，替代裸 JSON.stringify。 */
export function DataView({
  data, maxDepth = 3, emptyText = '暂无数据',
}: {
  data: unknown
  maxDepth?: number
  emptyText?: string
}) {
  if (data === null || data === undefined || data === '' ||
      (Array.isArray(data) && data.length === 0) ||
      (typeof data === 'object' && !Array.isArray(data) && Object.keys(data as object).length === 0)) {
    return <Empty text={emptyText} />
  }
  return <div className="data-view">{renderValue(data, 0, maxDepth)}</div>
}

function renderValue(value: unknown, depth: number, maxDepth: number): ReactNode {
  if (value === null || value === undefined) return <span className="text-muted">—</span>
  if (typeof value === 'boolean') return <span className={`badge ${value ? 'badge-ok' : 'badge-warn'}`}>{value ? '是' : '否'}</span>
  if (typeof value === 'number') return <span className="mono">{value}</span>
  if (typeof value === 'string') {
    const isLong = value.length > 120
    return <span title={value}>{isLong ? value.slice(0, 120) + '…' : value}</span>
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="text-muted">空</span>
    if (depth >= maxDepth) return <span className="text-muted">{value.length} 项</span>
    return (
      <div className="dv-list">
        {value.map((item, i) => (
          <div className="dv-list-item" key={i}>
            <span className="dv-idx mono">{i + 1}</span>
            {typeof item === 'object' && item !== null
              ? <div className="dv-object">{renderValue(item, depth + 1, maxDepth)}</div>
              : renderValue(item, depth + 1, maxDepth)}
          </div>
        ))}
      </div>
    )
  }
  if (typeof value === 'object') {
    if (depth >= maxDepth) return <span className="text-muted">（嵌套对象）</span>
    return (
      <div className="dv-object">
        {Object.entries(value as Record<string, unknown>).map(([k, v]) => (
          <div className="dv-row" key={k}>
            <span className="dv-key">{FIELD_LABEL[k] || k}</span>
            <span className="dv-val">{renderValue(v, depth + 1, maxDepth)}</span>
          </div>
        ))}
      </div>
    )
  }
  return <span>{String(value)}</span>
}

/** 常见字段名中文映射（结构渲染时自动套用） */
const FIELD_LABEL: Record<string, string> = {
  id: '编号', label: '名称', name: '名称', nameZh: '中文名', code: '代号',
  targetType: '目标类型', targetId: '目标编号', status: '状态', priority: '优先级',
  classification: '密级', confidence: '置信度', sourceChannel: '来源通道',
  pageNo: '页码', paraId: '段号', quote: '原文引文', evidenceCount: '证据数',
  labelEn: '英文名', layer: '层级', description: '说明', definition: '定义',
  total: '总数', count: '数量', reason: '原因', message: '说明',
  nodeCount: '节点数', edgeCount: '关系数', score: '评分', passed: '通过',
  detail: '详情', createdAt: '创建时间', updatedAt: '更新时间',
}

/** 轻量确认框：危险操作二次确认 */
export function ConfirmButton({
  onConfirm, children, className = 'btn btn-sm btn-danger', confirmText = '确认执行？',
}: {
  onConfirm: () => Promise<unknown> | unknown
  children: ReactNode
  className?: string
  confirmText?: string
}) {
  const [asking, setAsking] = useState(false)
  return asking ? (
    <span className="row" style={{ gap: 4 }}>
      <span className="text-xs">{confirmText}</span>
      <AsyncButton className="btn btn-sm btn-danger" onRun={async () => { await onConfirm(); setAsking(false) }}>确认</AsyncButton>
      <button className="btn btn-sm" onClick={() => setAsking(false)}>取消</button>
    </span>
  ) : (
    <button className={className} onClick={() => setAsking(true)}>{children}</button>
  )
}
