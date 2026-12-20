import type { Envelope } from '@/types/api'

const API_BASE = (import.meta.env.VITE_API_BASE || '/api/v1').replace(/\/$/, '')

/** 结构化 API 错误，携带后端 code 便于 UI 精确映射 */
export interface ApiViolation {
  rule: string
  severity: 'error' | 'warning'
  target_id?: string | null
  message_zh: string
}

export class ApiError extends Error {
  code: number
  status: number
  violations: ApiViolation[]
  constructor(message: string, code: number, status: number, violations: ApiViolation[] = []) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
    this.violations = violations
  }
}

/** 认证失效错误，用于触发全局登出 */
export class UnauthorizedError extends ApiError {
  constructor(message = '登录已失效') {
    super(message, 40100, 401)
    this.name = 'UnauthorizedError'
  }
}

interface TokenPair {
  access_token: string
  refresh_token: string
}

const ACCESS_KEY = 'dkg.access'
const REFRESH_KEY = 'dkg.refresh'

export const tokenStore = {
  get access() { return sessionStorage.getItem(ACCESS_KEY) || '' },
  get refresh() { return sessionStorage.getItem(REFRESH_KEY) || '' },
  set(pair: TokenPair) {
    sessionStorage.setItem(ACCESS_KEY, pair.access_token)
    sessionStorage.setItem(REFRESH_KEY, pair.refresh_token)
  },
  clear() {
    sessionStorage.removeItem(ACCESS_KEY)
    sessionStorage.removeItem(REFRESH_KEY)
  },
  get isAuthed() { return !!this.access },
}

let refreshing: Promise<boolean> | null = null

async function doRefresh(): Promise<boolean> {
  const refresh = tokenStore.refresh
  if (!refresh) return false
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refresh }),
    })
    const env: Envelope<TokenPair> = await res.json()
    if (env.code === 0 && env.data?.access_token) {
      tokenStore.set(env.data)
      return true
    }
  } catch { /* 网络异常视为刷新失败 */ }
  return false
}

/** 防并发刷新：多个 401 共享同一次刷新请求 */
function refreshOnce(): Promise<boolean> {
  if (!refreshing) {
    refreshing = doRefresh().finally(() => { refreshing = null })
  }
  return refreshing
}

/** 把后端错误码/HTTP 状态映射为可读文案 */
function friendlyMessage(env: Envelope<unknown> | null, status: number): string {
  if (env?.message && env.message !== 'ok') return env.message
  const map: Record<number, string> = {
    400: '请求参数有误',
    401: '请先登录',
    403: '权限或密级不足',
    404: '资源不存在',
    409: '操作冲突，请刷新后重试',
    422: '提交内容未通过校验',
    500: '服务暂时不可用',
  }
  return map[status] || `请求失败（${status}）`
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  params?: Record<string, string | number | boolean | undefined>
  headers?: Record<string, string>
  signal?: AbortSignal
  retry?: number
  skipAuth?: boolean
}

/**
 * 类型化请求核心。
 * - 自动附加 Bearer token
 * - 401 自动刷新并重试一次
 * - 5xx / 网络错误有限重试（最多 2 次），4xx 不重试
 */
export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    params,
    signal,
    retry = 2,
    skipAuth = false,
    headers: extraHeaders,
  } = opts

  let url = `${API_BASE}${path}`
  if (params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v))
    })
    const s = qs.toString()
    if (s) url += `?${s}`
  }

  const headers: Record<string, string> = { ...(extraHeaders || {}) }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (!skipAuth && tokenStore.access) headers['Authorization'] = `Bearer ${tokenStore.access}`

  try {
    const res = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    })

    // 401：刷新后重试一次
    if (res.status === 401 && !skipAuth && tokenStore.refresh) {
      const ok = await refreshOnce()
      if (ok) return request<T>(path, { ...opts, retry: retry - 1 })
      tokenStore.clear()
      throw new UnauthorizedError()
    }

    let env: Envelope<T> | null = null
    try { env = await res.json() } catch { /* 非 JSON 响应 */ }

    if (!res.ok || (env && env.code !== 0)) {
      const payloadViolations = (env?.data as { violations?: ApiViolation[] } | null)?.violations || []
      const err = new ApiError(friendlyMessage(env, res.status), env?.code ?? res.status, res.status,
        Array.isArray(payloadViolations) ? payloadViolations : [])
      // 仅 5xx 有限重试
      if (res.status >= 500 && retry > 0) {
        await new Promise(r => setTimeout(r, 300 * (3 - retry)))
        return request<T>(path, { ...opts, retry: retry - 1 })
      }
      throw err
    }

    return (env as Envelope<T>).data
  } catch (e) {
    if (e instanceof ApiError) throw e
    // 网络错误有限重试
    if (retry > 0) {
      await new Promise(r => setTimeout(r, 300 * (3 - retry)))
      return request<T>(path, { ...opts, retry: retry - 1 })
    }
    throw new ApiError('网络连接失败，请检查服务是否已启动', 0, 0)
  }
}

export const api = {
  get: <T>(path: string, params?: RequestOptions['params']) => request<T>(path, { params }),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
  del: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
}

/**
 * multipart 上传（文档导入）。绕过 JSON 序列化，直接构造 FormData。
 * 带 401 刷新重试语义。
 */
export async function upload<T>(path: string, form: FormData, retry = 2): Promise<T> {
  const headers: Record<string, string> = {}
  if (tokenStore.access) headers['Authorization'] = `Bearer ${tokenStore.access}`
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      method: 'POST', headers, body: form,
    })
    if (res.status === 401 && tokenStore.refresh && retry > 0) {
      if (await refreshOnce()) return upload<T>(path, form, retry - 1)
      tokenStore.clear()
      throw new UnauthorizedError()
    }
    let env: Envelope<T> | null = null
    try { env = await res.json() } catch { /* ignore */ }
    if (!res.ok || (env && env.code !== 0)) {
      throw new ApiError(friendlyMessage(env, res.status), env?.code ?? res.status, res.status)
    }
    return (env as Envelope<T>).data
  } catch (e) {
    if (e instanceof ApiError) throw e
    if (retry > 0) return upload<T>(path, form, retry - 1)
    throw new ApiError('网络连接失败', 0, 0)
  }
}

