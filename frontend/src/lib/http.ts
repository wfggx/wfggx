// 模块依赖：后端接口客户端，供本文件使用
import type { Envelope } from '@/types/api'

// 声明 API_BASE：后端接口客户端
const API_BASE = (import.meta.env.VITE_API_BASE || '/api/v1').replace(/\/$/, '')

/** 结构化 API 错误，携带后端 code 便于 UI 精确映射 */
export interface ApiViolation {
  // 处理规则通道
  rule: string
  // 处理severity: 'error' | 'warning'
  severity: 'error' | 'warning'
  // 处理关系终点
  target_id?: string | null
  // 处理message_zh: string
  message_zh: string
}

// 模块依赖：导出，供本文件使用
export class ApiError extends Error {
  // 处理编码
  code: number
  // 处理状态
  status: number
  // 处理校核违规项
  violations: ApiViolation[]
  // 处理校核违规项、状态、编码
  constructor(message: string, code: number, status: number, violations: ApiViolation[] = []) {
    // 处理super(message)
    super(message)
    // 处理名称
    this.name = 'ApiError'
    // 处理编码
    this.code = code
    // 处理状态
    this.status = status
    // 处理校核违规项
    this.violations = violations
  }
}

/** 认证失效错误，用于触发全局登出 */
export class UnauthorizedError extends ApiError {
  // 处理constructor(message = '登录已失效') {
  constructor(message = '登录已失效') {
    // 处理super(message, 40100, 401)
    super(message, 40100, 401)
    // 处理名称
    this.name = 'UnauthorizedError'
  }
}

// 定义数据结构 TokenPair：约束前后端字段契约
interface TokenPair {
  // 处理access_token: string
  access_token: string
  // 处理refresh_token: string
  refresh_token: string
}

// 声明 ACCESS_KEY：保存当前计算或界面状态
const ACCESS_KEY = 'dkg.access'
// 声明 REFRESH_KEY：保存当前计算或界面状态
const REFRESH_KEY = 'dkg.refresh'

// 模块依赖：导出，供本文件使用
export const tokenStore = {
  // 处理会话存储
  get access() { return sessionStorage.getItem(ACCESS_KEY) || '' },
  // 处理会话存储
  get refresh() { return sessionStorage.getItem(REFRESH_KEY) || '' },
  // 处理set(pair: TokenPair) {
  set(pair: TokenPair) {
    // 处理会话存储
    sessionStorage.setItem(ACCESS_KEY, pair.access_token)
    // 处理会话存储
    sessionStorage.setItem(REFRESH_KEY, pair.refresh_token)
  },
  // 处理clear() {
  clear() {
    // 处理会话存储
    sessionStorage.removeItem(ACCESS_KEY)
    // 处理会话存储
    sessionStorage.removeItem(REFRESH_KEY)
  },
  // 处理get isAuthed() { return !!this.access },
  get isAuthed() { return !!this.access },
}

// 处理异步承诺
let refreshing: Promise<boolean> | null = null

// 定义处理逻辑：函数要素、异步承诺，封装可复用行为
async function doRefresh(): Promise<boolean> {
  // 声明 refresh：保存当前计算或界面状态
  const refresh = tokenStore.refresh
  // 条件分支：if (!refresh) return false，按判定结果选择执行路径
  if (!refresh) return false
  // 异常保护：try {，避免界面崩溃
  try {
    // 声明 res：保存当前计算或界面状态
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      // 处理method: 'POST',
      method: 'POST',
      // 处理请求头
      headers: { 'Content-Type': 'application/json' },
      // 处理请求体、JSON 编解码
      body: JSON.stringify({ refresh_token: refresh }),
    })
    // 处理const env: Envelope<TokenPair> = await res.json()
    const env: Envelope<TokenPair> = await res.json()
    // 条件分支：编码，按判定结果选择执行路径
    if (env.code === 0 && env.data?.access_token) {
      // 处理tokenStore.set(env.data)
      tokenStore.set(env.data)
      // 返回return true，交付给调用方或渲染层
      return true
    }
  } catch { /* 网络异常视为刷新失败 */ }
  // 返回return false，交付给调用方或渲染层
  return false
}

/** 防并发刷新：多个 401 共享同一次刷新请求 */
function refreshOnce(): Promise<boolean> {
  // 条件分支：if (!refreshing) {，按判定结果选择执行路径
  if (!refreshing) {
    // 定义处理逻辑：refreshing = doRefresh().finally(() => { refreshing = null }，封装可复用行为
    refreshing = doRefresh().finally(() => { refreshing = null })
  }
  // 返回return refreshing，交付给调用方或渲染层
  return refreshing
}

/** 把后端错误码/HTTP 状态映射为可读文案 */
function friendlyMessage(env: Envelope<unknown> | null, status: number): string {
  // 条件分支：if (env?.message && env.message !== 'ok') return env.message，按判定结果选择执行路径
  if (env?.message && env.message !== 'ok') return env.message
  // 处理const map: Record<number, string> = {
  const map: Record<number, string> = {
    // 处理400: '请求参数有误',
    400: '请求参数有误',
    // 处理401: '请先登录',
    401: '请先登录',
    // 处理403: '权限或密级不足',
    403: '权限或密级不足',
    // 处理404: '资源不存在',
    404: '资源不存在',
    // 处理409: '操作冲突，请刷新后重试',
    409: '操作冲突，请刷新后重试',
    // 处理422: '提交内容未通过校验',
    422: '提交内容未通过校验',
    // 处理500: '服务暂时不可用',
    500: '服务暂时不可用',
  }
  // 返回状态，交付给调用方或渲染层
  return map[status] || `请求失败（${status}）`
}

// 定义数据结构 RequestOptions：约束前后端字段契约
interface RequestOptions {
  // 处理method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  // 处理请求体
  body?: unknown
  // 处理请求参数
  params?: Record<string, string | number | boolean | undefined>
  // 处理请求头
  headers?: Record<string, string>
  // 处理signal?: AbortSignal
  signal?: AbortSignal
  // 处理retry?: number
  retry?: number
  // 处理skipAuth?: boolean
  skipAuth?: boolean
}

/**
 * 类型化请求核心。
 * - 自动附加 Bearer token
 * - 401 自动刷新并重试一次
 * - 5xx / 网络错误有限重试（最多 2 次），4xx 不重试
 */
// 模块依赖：函数要素、HTTP 请求封装、异步承诺、导出，供本文件使用
export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  // 处理const {
  const {
    // 处理method = 'GET',
    method = 'GET',
    // 处理请求体
    body,
    // 处理请求参数
    params,
    // 处理signal,
    signal,
    // 处理retry = 2,
    retry = 2,
    // 处理skipAuth = false,
    skipAuth = false,
    // 处理请求头
    headers: extraHeaders,
  // 处理} = opts
  } = opts

  // 声明 url：保存当前计算或界面状态
  let url = `${API_BASE}${path}`
  // 条件分支：请求参数，按判定结果选择执行路径
  if (params) {
    // 声明 qs：保存当前计算或界面状态
    const qs = new URLSearchParams()
    // 定义处理逻辑：请求参数、对象工具，封装可复用行为
    Object.entries(params).forEach(([k, v]) => {
      // 条件分支：字符串工具，按判定结果选择执行路径
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v))
    })
    // 声明 s：保存当前计算或界面状态
    const s = qs.toString()
    // 条件分支：if (s) url += `?${s}`，按判定结果选择执行路径
    if (s) url += `?${s}`
  }

  // 处理请求头
  const headers: Record<string, string> = { ...(extraHeaders || {}) }
  // 条件分支：请求头、请求体，按判定结果选择执行路径
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  // 条件分支：请求头，按判定结果选择执行路径
  if (!skipAuth && tokenStore.access) headers['Authorization'] = `Bearer ${tokenStore.access}`

  // 异常保护：try {，避免界面崩溃
  try {
    // 声明 res：保存当前计算或界面状态
    const res = await fetch(url, {
      // 处理method,
      method,
      // 处理请求头
      headers,
      // 处理请求体、JSON 编解码
      body: body !== undefined ? JSON.stringify(body) : undefined,
      // 处理signal,
      signal,
    })

    // 401：刷新后重试一次
    if (res.status === 401 && !skipAuth && tokenStore.refresh) {
      // 声明 ok：保存当前计算或界面状态
      const ok = await refreshOnce()
      // 条件分支：HTTP 请求封装，按判定结果选择执行路径
      if (ok) return request<T>(path, { ...opts, retry: retry - 1 })
      // 处理tokenStore.clear()
      tokenStore.clear()
      // 抛出异常：throw new UnauthorizedError()，明确告知失败原因
      throw new UnauthorizedError()
    }

    // 处理let env: Envelope<T> | null = null
    let env: Envelope<T> | null = null
    try { env = await res.json() } catch { /* 非 JSON 响应 */ }

    // 条件分支：编码，按判定结果选择执行路径
    if (!res.ok || (env && env.code !== 0)) {
      // 声明 payloadViolations：校核违规项
      const payloadViolations = (env?.data as { violations?: ApiViolation[] } | null)?.violations || []
      // 声明 err：状态、编码
      const err = new ApiError(friendlyMessage(env, res.status), env?.code ?? res.status, res.status,
        // 处理数组工具
        Array.isArray(payloadViolations) ? payloadViolations : [])
      // 仅 5xx 有限重试
      if (res.status >= 500 && retry > 0) {
        // 调用后端接口：定时器、异步承诺，获取或写入真实数据
        await new Promise(r => setTimeout(r, 300 * (3 - retry)))
        // 返回HTTP 请求封装，交付给调用方或渲染层
        return request<T>(path, { ...opts, retry: retry - 1 })
      }
      // 抛出异常：throw err，明确告知失败原因
      throw err
    }

    // 返回return (env as Envelope<T>).data，交付给调用方或渲染层
    return (env as Envelope<T>).data
  // 处理} catch (e) {
  } catch (e) {
    // 条件分支：if (e instanceof ApiError) throw e，按判定结果选择执行路径
    if (e instanceof ApiError) throw e
    // 网络错误有限重试
    if (retry > 0) {
      // 调用后端接口：定时器、异步承诺，获取或写入真实数据
      await new Promise(r => setTimeout(r, 300 * (3 - retry)))
      // 返回HTTP 请求封装，交付给调用方或渲染层
      return request<T>(path, { ...opts, retry: retry - 1 })
    }
    // 抛出异常：throw new ApiError('网络连接失败，请检查服务是否已启动', 0, 0)，明确告知失败原因
    throw new ApiError('网络连接失败，请检查服务是否已启动', 0, 0)
  }
}

// 模块依赖：导出、后端接口客户端，供本文件使用
export const api = {
  // 处理HTTP 请求封装、请求参数
  get: <T>(path: string, params?: RequestOptions['params']) => request<T>(path, { params }),
  // 处理HTTP 请求封装、请求体
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  // 处理HTTP 请求封装、请求体
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  // 处理HTTP 请求封装、请求体
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
  // 处理HTTP 请求封装
  del: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
}

/**
 * multipart 上传（文档导入）。绕过 JSON 序列化，直接构造 FormData。
 * 带 401 刷新重试语义。
 */
// 模块依赖：函数要素、异步承诺、导出，供本文件使用
export async function upload<T>(path: string, form: FormData, retry = 2): Promise<T> {
  // 处理请求头
  const headers: Record<string, string> = {}
  // 条件分支：请求头，按判定结果选择执行路径
  if (tokenStore.access) headers['Authorization'] = `Bearer ${tokenStore.access}`
  // 异常保护：try {，避免界面崩溃
  try {
    // 声明 res：保存当前计算或界面状态
    const res = await fetch(`${API_BASE}${path}`, {
      // 处理请求头、请求体
      method: 'POST', headers, body: form,
    })
    // 条件分支：状态，按判定结果选择执行路径
    if (res.status === 401 && tokenStore.refresh && retry > 0) {
      // 条件分支：if (await refreshOnce()) return upload<T>(path, form, retry ，按判定结果选择执行路径
      if (await refreshOnce()) return upload<T>(path, form, retry - 1)
      // 处理tokenStore.clear()
      tokenStore.clear()
      // 抛出异常：throw new UnauthorizedError()，明确告知失败原因
      throw new UnauthorizedError()
    }
    // 处理let env: Envelope<T> | null = null
    let env: Envelope<T> | null = null
    try { env = await res.json() } catch { /* ignore */ }
    // 条件分支：编码，按判定结果选择执行路径
    if (!res.ok || (env && env.code !== 0)) {
      // 抛出异常：状态、编码，明确告知失败原因
      throw new ApiError(friendlyMessage(env, res.status), env?.code ?? res.status, res.status)
    }
    // 返回return (env as Envelope<T>).data，交付给调用方或渲染层
    return (env as Envelope<T>).data
  // 处理} catch (e) {
  } catch (e) {
    // 条件分支：if (e instanceof ApiError) throw e，按判定结果选择执行路径
    if (e instanceof ApiError) throw e
    // 条件分支：if (retry > 0) return upload<T>(path, form, retry - 1)，按判定结果选择执行路径
    if (retry > 0) return upload<T>(path, form, retry - 1)
    // 抛出异常：throw new ApiError('网络连接失败', 0, 0)，明确告知失败原因
    throw new ApiError('网络连接失败', 0, 0)
  }
}

