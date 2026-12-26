// 模块依赖：HTTP 请求封装、后端接口客户端，供本文件使用
import { api, tokenStore, request, upload } from './http'
// 模块依赖：import type {，供本文件使用
import type {
  // 处理LoginData, User, DocumentItem, Paragraph, DocProfile, AlignmentI
  LoginData, User, DocumentItem, Paragraph, DocProfile, AlignmentItem,
  // 处理ExtractionJob, ExtractionResult, ReviewItem, Instance, Viewpoint
  ExtractionJob, ExtractionResult, ReviewItem, Instance, Viewpoint,
  // 处理DoDAFView, Metrics, AuditItem, AcceptanceReport, Paged, Subset,
  DoDAFView, Metrics, AuditItem, AcceptanceReport, Paged, Subset,
// 处理后端接口客户端
} from '@/types/api'

/** 生成一次性幂等键（UUID v4，浏览器原生） */
function idem(): string {
  // 返回return typeof crypto !== 'undefined' && 'randomUUID' in cryp，交付给调用方或渲染层
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    // 处理? crypto.randomUUID()
    ? crypto.randomUUID()
    // 处理数学计算、日期时间
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

/** 认证 */
export const authApi = {
  // 处理login: (username: string, password: string) =>
  login: (username: string, password: string) =>
    // 处理HTTP 请求封装
    request<LoginData>('/auth/login', {
      // 处理method: 'POST',
      method: 'POST',
      // 处理请求体
      body: { username, password },
      // 处理skipAuth: true,
      skipAuth: true,
      // 处理retry: 0,
      retry: 0,
    }),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  me: () => api.get<User>('/auth/me'),
  // 处理logout: () => tokenStore.clear(),
  logout: () => tokenStore.clear(),
}

/** 概览 / 健康 */
export const systemApi = {
  // 调用后端接口：状态、后端接口客户端，获取或写入真实数据
  health: () => api.get<{ status: string; db: string }>('/health'),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  myStats: () => api.get<Record<string, number>>('/me/stats'),
}

/** 文档导入返回结果含 versionId */
export interface ImportResult extends DocumentItem {
  // 版本标识
  versionId: number
  // 上传即抽画像的摘要与字段级证据
  profile?: Record<string, unknown>
  // 上传即全链路加工的统计摘要
  pipeline?: Record<string, unknown>
}

/** 文档 */
export const documentsApi = {
  // 处理请求参数
  list: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<DocumentItem>>('/documents', params),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  get: (id: number) => api.get<DocumentItem>(`/documents/${id}`),
  // 调用后端接口：影响分析、后端接口客户端，获取或写入真实数据
  deleteImpact: (id: number) => api.post<Record<string, unknown>>(`/documents/${id}/delete-impact`, {}),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  remove: (id: number) => api.del<Record<string, unknown>>(`/documents/${id}`),
  // 处理请求参数
  paragraphs: (id: number, params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Paragraph>>(`/documents/${id}/paragraphs`, params),
  // 定义处理逻辑：密级、标题，封装可复用行为
  importFile: (file: File, title: string, classification: number, docNo?: string, autoConfirmProfile = true, autoPipeline = true, translateFirst = false) => {
    // 声明 form：保存当前计算或界面状态
    const form = new FormData()
    // 处理form.append('file', file)
    form.append('file', file)
    // 处理标题
    form.append('title', title)
    // 处理密级、字符串工具
    form.append('classification', String(classification))
    // 上传后自动确认达标画像的策略开关
    form.append('auto_confirm_profile', String(autoConfirmProfile))
    // 上传后自动执行全链路加工（解析/对齐/抽取/实例/关系）
    form.append('auto_pipeline', String(autoPipeline))
    // 是否先用真实翻译模型译成中文再做对齐与抽取
    form.append('translate_first', String(translateFirst))
    // 条件分支：if (docNo) form.append('docNo', docNo)，按判定结果选择执行路径
    if (docNo) form.append('docNo', docNo)
    // 返回return upload<ImportResult>('/documents', form)，交付给调用方或渲染层
    return upload<ImportResult>('/documents', form)
  },
  // 一键全链路加工：对已导入文档补做或重做解析→对齐→抽取→实例→关系
  runPipeline: (id: number, versionId?: number) =>
    api.post<Record<string, unknown>>(`/documents/${id}/pipeline/run`, versionId ? { versionId } : {}),
  // 存量文档重抽画像并回填管理属性
  extractProfile: (id: number, confirm = true) =>
    api.post<Record<string, unknown>>(`/documents/${id}/profile/extract`, { confirm }),
  // 处理版本标识
  parse: (id: number, versionId: number) =>
    // 处理版本标识
    parseForm(`/documents/${id}/structure/parse`, versionId),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  getProfile: (id: number) => api.get<DocProfile>(`/documents/${id}/profile`),
  // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
  saveProfile: (id: number, body: DocProfile) => api.put<DocProfile>(`/documents/${id}/profile`, body),
  /** 文档管理属性（读写 document 表自身的管理元数据） */
  getAttributes: (id: number) => api.get<Record<string, unknown>>(`/documents/${id}/attributes`),
  // 处理请求体
  patchAttributes: (id: number, body: Record<string, unknown>) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.patch<Record<string, unknown>>(`/documents/${id}/attributes`, body),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  relations: (id: number) => api.get<Record<string, unknown>[]>(`/documents/${id}/relations`),
  // 处理请求体
  addRelation: (id: number, body: { targetId: number; relationType: string; note?: string }) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.post<Record<string, unknown>>(`/documents/${id}/relations`, body),
  // 处理deleteRelation: (id: number, relationId: number) =>
  deleteRelation: (id: number, relationId: number) =>
    // 调用后端接口：后端接口客户端，获取或写入真实数据
    api.del<Record<string, unknown>>(`/documents/${id}/relations/${relationId}`),
}

/** 解析端点是 form-data: version_id */
async function parseForm(path: string, versionId: number): Promise<unknown> {
  // 声明 form：保存当前计算或界面状态
  const form = new FormData()
  // 处理版本归属、版本标识、字符串工具
  form.append('version_id', String(versionId))
  // 返回return upload<unknown>(path, form)，交付给调用方或渲染层
  return upload<unknown>(path, form)
}

/** 译文管理 */
export const translationApi = {
  // 处理请求参数
  list: (docId: number, params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>(`/documents/${docId}/translations`, params),
  // 处理请求参数
  compare: (docId: number, params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>(`/documents/${docId}/translations/compare`, params),
  // 处理版本标识、分页上限、请求体
  generate: (docId: number, body: { versionId?: number; targetLang: string; method?: string; limit?: number }) =>
    // 处理HTTP 请求封装
    request<Paged<Record<string, unknown>>>(`/documents/${docId}/translations/generate`, {
      // 处理请求体
      method: 'POST', body,
    }),
  // 处理请求体
  update: (docId: number, translationId: number, body: Record<string, unknown>) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.put<Record<string, unknown>>(`/documents/${docId}/translations/${translationId}`, body),
}

/** 术语对齐 */
export const alignmentApi = {
  // 处理请求参数
  list: (docId: number, params?: Record<string, string | number>) =>
    // 调用后端接口：术语对齐、请求参数、运行术语库、后端接口客户端，获取或写入真实数据
    api.get<Paged<AlignmentItem>>(`/documents/${docId}/term-alignment`, params),
  // 处理analyze: (docId: number) =>
  analyze: (docId: number) =>
    // 处理术语对齐、HTTP 请求封装、运行术语库、请求体
    request<unknown>(`/documents/${docId}/term-alignment/analyze`, { method: 'POST', body: {} }),
  // 处理decide: (candidateId: number, decision: string) =>
  decide: (candidateId: number, decision: string) =>
    // 调用后端接口：术语对齐、运行术语库、后端接口客户端，获取或写入真实数据
    api.post<unknown>(`/term-alignment/${candidateId}/decision`, { decision }),
}

/** 要素抽取 */
export const extractionApi = {
  // 处理领域本体抽取范围、文档标识、版本标识
  createJob: (documentId: number, versionId: number, ontologyScope?: Record<string, unknown>) =>
    // 处理要素抽取、HTTP 请求封装
    request<ExtractionJob>('/extraction/jobs', {
      // 处理method: 'POST',
      method: 'POST',
      // 处理领域本体抽取范围、文档标识、版本标识、请求体
      body: { documentId, versionId, ...(ontologyScope ? { ontologyScope } : {}) },
      // 处理请求头
      headers: { 'Idempotency-Key': idem() },
    }),
  // 调用后端接口：要素抽取、后端接口客户端，获取或写入真实数据
  getJob: (id: number) => api.get<ExtractionJob>(`/extraction/jobs/${id}`),
  // 处理请求参数
  results: (id: number, params?: Record<string, string | number>) =>
    // 调用后端接口：要素抽取、请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<ExtractionResult>>(`/extraction/jobs/${id}/results`, params),
  /** 依据领域本体抽取的合规候选 → 正式知识实例 */
  toInstances: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    // 处理要素抽取、HTTP 请求封装、任务标识
    request<Record<string, unknown>>(`/extraction/jobs/${jobId}/to-instances`, {
      // 处理请求体
      method: 'POST', body,
    }),
  /** 抽取结果批量进入术语 */
  toTerms: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    // 处理要素抽取、HTTP 请求封装、任务标识
    request<Record<string, unknown>>(`/extraction/jobs/${jobId}/to-terms`, {
      // 处理请求体
      method: 'POST', body,
    }),
}

/** 术语库与领域本体 */
export const termsApi = {
  // 处理请求参数
  list: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>('/terms', params),
  // 处理请求体
  create: (body: Record<string, unknown>) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.post<Record<string, unknown>>('/terms', body),
  // 处理请求体
  update: (termId: number, body: Record<string, unknown>) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.patch<Record<string, unknown>>(`/terms/${termId}`, body),
  // 处理confirm: (termId: number) =>
  confirm: (termId: number) =>
    // 调用后端接口：后端接口客户端，获取或写入真实数据
    api.post<Record<string, unknown>>(`/terms/${termId}/confirm`, {}),
  // 处理请求体
  toOntology: (termId: number, body?: Record<string, unknown>) =>
    // 处理HTTP 请求封装
    request<Record<string, unknown>>(`/terms/${termId}/to-ontology`, {
      // 处理请求体
      method: 'POST', body: body || {},
    }),
  // 处理请求体
  batchToOntology: (body: { termIds?: number[]; all?: boolean }) =>
    // 处理HTTP 请求封装、请求体
    request<Record<string, unknown>>('/terms/batch-to-ontology', { method: 'POST', body }),
  // 处理请求参数
  ontologyNodes: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>('/ontology/nodes', params),
}

/** 内部标准术语集：中英双语 + 六类本体要素 + DM2 关系绑定 */
export const standardTermApi = {
  // 调用后端接口：标准、后端接口客户端，获取或写入真实数据
  stats: () => api.get<Record<string, unknown>>('/standard-terminology/stats'),
  // 处理请求参数
  list: (params?: Record<string, string | number>) =>
    // 调用后端接口：标准、请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>('/standard-terminology/terms', params),
  // 调用后端接口：标准、数据条目、总条数、后端接口客户端，获取或写入真实数据
  relations: () => api.get<{ items: Record<string, unknown>; total: number }>('/standard-terminology/relations'),
  // 处理标准、HTTP 请求封装、请求体
  rebuild: () => request<Record<string, unknown>>('/standard-terminology/rebuild', { method: 'POST', body: {} }),
  // 查询中文候选译名复核队列
  translationCandidates: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>> & { counts: Record<string, number> }>('/standard-terminology/translation-candidates', params),
  // 调用真实翻译模型批量生成候选译名（仅入 draft 队列）
  generateTranslations: (limit = 50) =>
    request<Record<string, unknown>>(`/standard-terminology/translation-candidates/generate?limit=${limit}`, { method: 'POST', body: {} }),
  // 人工批准或拒绝候选译名
  decideTranslation: (id: number, decision: 'approved' | 'rejected') =>
    request<Record<string, unknown>>(`/standard-terminology/translation-candidates/${id}/decide?decision=${decision}`, { method: 'POST', body: {} }),
}

/** 术语定向抽取（保存进知识实例） */
export const termExtractionApi = {
  // 处理文档标识、版本标识
  create: (documentId: number, versionId: number, terms: string[]) =>
    // 处理要素抽取、HTTP 请求封装、运行术语库
    request<Record<string, unknown>>('/term-extraction/jobs', {
      // 处理method: 'POST',
      method: 'POST',
      // 处理文档标识、版本标识、请求体
      body: { documentId, versionId, terms },
      // 处理请求头
      headers: { 'Idempotency-Key': idem() },
    }),
  // 调用后端接口：要素抽取、运行术语库、后端接口客户端，获取或写入真实数据
  get: (id: number) => api.get<Record<string, unknown>>(`/term-extraction/jobs/${id}`),
  // 调用后端接口：要素抽取、运行术语库、后端接口客户端，获取或写入真实数据
  results: (id: number) => api.get<Paged<Record<string, unknown>>>(`/term-extraction/jobs/${id}/results`),
  // 处理任务标识、请求体
  saveInstances: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    // 处理要素抽取、HTTP 请求封装、任务标识、运行术语库
    request<Record<string, unknown>>(`/term-extraction/jobs/${jobId}/to-instances`, {
      // 处理请求体
      method: 'POST', body,
    }),
}

/** 冲突 */
export const conflictsApi = {
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  list: () => api.get<Paged<Record<string, unknown>>>('/conflicts'),
  // 处理decide: (id: number, decision: string) =>
  decide: (id: number, decision: string) =>
    // 调用后端接口：后端接口客户端，获取或写入真实数据
    api.post<unknown>(`/conflicts/${id}/decision`, { decision }),
}

/** 复核队列 */
export const reviewApi = {
  // 处理状态、分页上限、页码
  queue: (status?: string, page?: number, limit?: number) =>
    // 调用后端接口：复核、状态、分页上限、页码、后端接口客户端，获取或写入真实数据
    api.get<Paged<ReviewItem>>('/review/queue', { status, page, limit }),
  // 处理decide: (targetType: string, targetId: number, decision: string)
  decide: (targetType: string, targetId: number, decision: string) =>
    // 调用后端接口：复核、后端接口客户端，获取或写入真实数据
    api.post<unknown>(`/review/${targetType}/${targetId}/decision`, { decision }),
}

/** 实例 */
export const instancesApi = {
  // 处理请求参数
  list: (params?: Record<string, string | number | undefined>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Instance>>('/instances', params),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  get: (id: number) => api.get<Instance>(`/instances/${id}`),
  // 调用后端接口：证据锚点、后端接口客户端，获取或写入真实数据
  evidence: (id: number) => api.get<Paged<Record<string, unknown>>>(`/instances/${id}/evidence`),
  // 处理请求体
  patch: (id: number, body: Record<string, unknown>) =>
    // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
    api.patch<Instance>(`/instances/${id}`, body),
  // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
  upsertLifecycle: (body: Record<string, unknown>) => api.put<unknown>('/lifecycle', body),
  // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
  publish: (body: Record<string, unknown>) => api.post<unknown>('/lifecycle/publish', body),
  // 处理请求参数
  duplicates: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>('/instances/duplicates', params),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  scanDuplicates: () => api.post<{ scanned: number; newCandidates: number }>('/instances/duplicates/scan', {}),
  // 处理decideDuplicate: (id: number, decision: string) =>
  decideDuplicate: (id: number, decision: string) =>
    // 调用后端接口：后端接口客户端，获取或写入真实数据
    api.post<Record<string, unknown>>(`/instances/duplicates/${id}/decide`, { decision }),
}

/** 多维数据来源（实例 / 本体 / 术语统一来源） */
export const provenanceApi = {
  // 调用后端接口：九维来源契约、知识实例、后端接口客户端，获取或写入真实数据
  instance: (id: number) => api.get<ProvenanceData>(`/provenance/instances/${id}`),
  // 调用后端接口：九维来源契约、后端接口客户端，获取或写入真实数据
  ontology: (id: number) => api.get<ProvenanceData>(`/provenance/ontology/${id}`),
  // 调用后端接口：九维来源契约、运行术语库、后端接口客户端，获取或写入真实数据
  term: (id: number) => api.get<ProvenanceData>(`/provenance/terms/${id}`),
}

// 模块依赖：导出，供本文件使用
export interface ProvenanceSource {
  // 处理dim: string
  dim: string
  // 处理kind: string
  kind: string
  // 处理ref: string
  ref: string
  // 处理中文字段标签映射
  label: string
  // 处理detail: string
  detail: string
  // 处理extra: Record<string, unknown>
  extra: Record<string, unknown>
}
// 模块依赖：导出，供本文件使用
export interface ProvenanceDimension {
  // 处理dim: string
  dim: string
  // 处理present: boolean
  present: boolean
}
// 模块依赖：导出，供本文件使用
export interface ProvenanceData {
  // 处理中文字段标签映射
  target: { kind: string; id: number; label: string | null }
  // 处理sources: ProvenanceSource[]
  sources: ProvenanceSource[]
  // 处理dimensions?: ProvenanceDimension[]
  dimensions?: ProvenanceDimension[]
}

/** 视图矩阵 */
export const viewsApi = {
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  viewpoints: () => api.get<Viewpoint[]>('/viewpoints'),
  // 调用后端接口：请求参数、后端接口客户端，获取或写入真实数据
  views: (params?: Record<string, string | number>) => api.get<DoDAFView[]>('/views', params),
  // 调用后端接口：领域来源集合、视图、后端接口客户端，获取或写入真实数据
  facets: () => api.get<{ domains: string[]; types: string[]; links: string[] }>('/view-facets'),
  // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
  blueprint: (code: string) => api.get<Record<string, unknown>>(`/views/${code}/blueprint`),
  // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
  rows: (code: string) => api.get<Paged<Record<string, unknown>>>(`/views/${code}/rows`),
  /** 严格按 mode 的结构化视图投影 */
  projection: (code: string, params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、编码、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>(`/views/${code}/projection`, params),
  // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
  edits: (code: string) => api.get<ViewEdits>(`/views/${code}/edits`),
  // 处理编码、请求体
  saveEdits: (code: string, body: ViewEdits) =>
    // 调用后端接口：编码、请求体、后端接口客户端，获取或写入真实数据
    api.post<ViewEdits>(`/views/${code}/edits`, body),
  // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
  resetEdits: (code: string) => api.post<ViewEdits>(`/views/${code}/edits/reset`, {}),
  // 处理编码
  bindings: (code: string) =>
    // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
    api.get<{ bindings: NodeBinding[] }>(`/views/${code}/bindings`),
  // 处理编码、请求体
  bindNode: (code: string, body: { nodeId: string; objectType: string; objectId: number }) =>
    // 调用后端接口：编码、请求体、后端接口客户端，获取或写入真实数据
    api.post<NodeBinding>(`/views/${code}/bindings`, body),
  // 处理编码
  unbindNode: (code: string, nodeId: string) =>
    // 调用后端接口：编码、后端接口客户端，获取或写入真实数据
    api.del<{ removed: boolean }>(`/views/${code}/bindings/${encodeURIComponent(nodeId)}`),
}

// 模块依赖：导出，供本文件使用
export interface NodeBinding {
  // 处理nodeId: string
  nodeId: string
  // 处理知识实例、运行术语库
  objectType: 'instance' | 'ontology' | 'term'
  // 处理objectId: number
  objectId: number
  // 处理objectLabel?: string | null
  objectLabel?: string | null
  // 处理source?: 'intrinsic' | 'binding'
  source?: 'intrinsic' | 'binding'
}

// 模块依赖：导出，供本文件使用
export interface DataSyncReport {
  // 处理英文标签、中文字段标签映射
  nodesWritten: { nodeId?: string; objectType: string; objectId: number; label?: string | null; labelEn?: string | null }[]
  // 处理关系
  edgesWritten: { source: number; target: number; relation: string; deleted: boolean }[]
  // 处理skippedUnbound: string[]
  skippedUnbound: string[]
  // 处理errors: string[]
  errors: string[]
}

// 模块依赖：导出，供本文件使用
export interface ViewEdits {
  // 处理权威定义、英文标签、中文字段标签映射
  nodes: { nodeId: string; label?: string; labelEn?: string; definition?: string; kind?: string; group?: string; x: number; y: number; deleted?: boolean; size?: number; color?: string }[]
  // 处理关系
  edges: { source: string; target: string; relation?: string; deleted?: boolean }[]
  // 处理dataSync?: DataSyncReport
  dataSync?: DataSyncReport
}

/** 本体图谱结构（L0 基础本体 / L1 领域本体多维筛选） */
export const ontologyGraphApi = {
  // 处理请求参数
  foundation: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、图谱、后端接口客户端，获取或写入真实数据
    api.get<Record<string, any>>('/ontology-graph/foundation', params),
  // 调用后端接口：图谱、后端接口客户端，获取或写入真实数据
  foundationVerify: () => api.get<Record<string, any>>('/ontology-graph/foundation/verify'),
  // 调用后端接口：图谱、后端接口客户端，获取或写入真实数据
  facets: () => api.get<Record<string, any>>('/ontology-graph/facets'),
  // 处理请求参数、领域来源
  domain: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、领域来源、图谱、后端接口客户端，获取或写入真实数据
    api.get<Record<string, any>>('/ontology-graph/domain', params),
}

/** 任务领域本体（ADRP 1-03 / ART 任务清单） */
export const domainOntologyApi = {
  // 调用后端接口：领域来源、后端接口客户端，获取或写入真实数据
  stats: () => api.get<Record<string, unknown>>('/domain-ontology/stats'),
  // 处理请求参数
  tasks: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、领域来源、后端接口客户端，获取或写入真实数据
    api.get<Paged<Record<string, unknown>>>('/domain-ontology/tasks', params),
  // 处理编码
  detail: (code: string) =>
    // 调用后端接口：领域来源、编码、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>(`/domain-ontology/tasks/${encodeURIComponent(code)}`),
  // 处理请求体
  check: (body: { taskCode: string; semanticRoles: string[] }) =>
    // 调用后端接口：领域来源、请求体、后端接口客户端，获取或写入真实数据
    api.post<Record<string, unknown>>('/domain-ontology/check', body),
  // 调用后端接口：领域来源、后端接口客户端，获取或写入真实数据
  rebuild: () => api.post<Record<string, unknown>>('/domain-ontology/rebuild', {}),
}

/** 全要素语义网（知识图谱） */
export const graphApi = {
  // M44：统一中英双语字典（含权威内容译名），供非图谱页面共用
  dictionary: () => api.get<{ instanceZh?: Record<string, string> }>('/graph/dictionary'),
  // 处理请求参数
  data: (params?: Record<string, string | number | boolean>) =>
    // 调用后端接口：请求参数、图谱、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>('/graph', params),
  // 处理documents: () =>
  documents: () =>
    // 调用后端接口：文档标识、数据条目、图谱、后端接口客户端，获取或写入真实数据
    api.get<{ items: { documentId: number; documentTitle: string; instanceCount: number }[] }>('/graph/documents'),
  // 处理节点
  node: (kind: string, id: number) =>
    // 调用后端接口：图谱、节点、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>(`/graph/node/${kind}/${id}`),
  // 处理subgraph: (nodeKey: string, hops: number, relations: string[]) =
  subgraph: (nodeKey: string, hops: number, relations: string[]) =>
    // 调用后端接口：图谱、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>('/graph/subgraph', {
      // 处理nodeKey, hops, relations: relations.join(','),
      nodeKey, hops, relations: relations.join(','),
    }),
  // 调用后端接口：图谱、后端接口客户端，获取或写入真实数据
  edits: () => api.get<ViewEdits>('/graph/edits'),
  // 调用后端接口：图谱、请求体、后端接口客户端，获取或写入真实数据
  saveEdits: (body: ViewEdits) => api.post<ViewEdits>('/graph/edits', body),
  // 调用后端接口：图谱、后端接口客户端，获取或写入真实数据
  resetEdits: () => api.post<ViewEdits>('/graph/edits/reset', {}),
}

/** 影响分析 */
export const impactApi = {
  // 调用后端接口：影响分析、请求体、后端接口客户端，获取或写入真实数据
  analyze: (body: Record<string, unknown>) => api.post<Record<string, unknown>>('/impact/analyze', body),
}

/** 裁剪包 */
export const subsetsApi = {
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  list: () => api.get<Paged<Subset>>('/subsets'),
  // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
  create: (body: Record<string, unknown>) => api.post<Subset>('/subsets', body),
  // 调用后端接口：请求体、后端接口客户端，获取或写入真实数据
  preview: (body: Record<string, unknown>) => api.post<Record<string, unknown>>('/subsets/preview', body),
  // 处理请求参数、导出
  export: (id: number, params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、导出、后端接口客户端，获取或写入真实数据
    api.get<Record<string, unknown>>(`/subsets/${id}/export`, params),
}

/** 运维 */
export const opsApi = {
  // 调用后端接口：运行指标、后端接口客户端，获取或写入真实数据
  metrics: () => api.get<Metrics>('/ops/metrics'),
  // 处理请求参数、审计
  audit: (params?: Record<string, string | number>) =>
    // 调用后端接口：请求参数、审计、运行指标、后端接口客户端，获取或写入真实数据
    api.get<Paged<AuditItem>>('/ops/audit', params),
  // 调用后端接口：运行指标、后端接口客户端，获取或写入真实数据
  backups: () => api.get<Paged<Record<string, unknown>>>('/ops/backups'),
  // 调用后端接口：备份、运行指标、后端接口客户端，获取或写入真实数据
  backup: () => api.post<Record<string, unknown>>('/ops/backup', {}),
  // 调用后端接口：运行指标、后端接口客户端，获取或写入真实数据
  snapshots: () => api.get<Paged<Record<string, unknown>>>('/ops/metrics/snapshots'),
  // 调用后端接口：运行指标、后端接口客户端，获取或写入真实数据
  snapshot: () => api.post<Record<string, unknown>>('/ops/metrics/snapshot', {}),
  // M42：读取真实知识模型健康诊断指标
  knowledgeHealth: () => api.get<Record<string, any>>('/ops/knowledge-health'),
  // M42：按真实证据一键重算锚点、关系、视图与规定条目关系
  rebuildKnowledgeModel: () => api.post<Record<string, unknown>>('/ops/knowledge-model/rebuild', {}),
}

/** 对话助手（M19） */
export interface EvidenceSentence {
  // 处理claim: string
  claim: string
  // 处理状态
  status: 'grounded' | 'partial' | 'ungrounded'
  // 处理score: number
  score: number
  // 处理reasons: string[]
  reasons: string[]
  // 处理证据锚点
  evidence: {
    // 处理id: string
    id: string
    // 处理quote: string
    quote: string
    // 处理doc?: string | null
    doc?: string | null
    // 处理页码
    page?: number | string | null
    // 处理paragraph?: number | string | null
    paragraph?: number | string | null
    // 处理中文字段标签映射
    label?: string | null
  // 处理} | null
  } | null
}
// 模块依赖：导出，供本文件使用
export interface ChatEvidence {
  // 处理fidelity: number
  fidelity: number
  // 处理groundedRatio: number
  groundedRatio: number
  // 处理factCount: number
  factCount: number
  // 处理sentences: EvidenceSentence[]
  sentences: EvidenceSentence[]
}
// 模块依赖：导出，供本文件使用
export interface ChatMessage {
  // 处理id: number
  id: number
  // 处理角色
  role: 'user' | 'assistant'
  // 处理content: string
  content: string
  // 处理intent?: string
  intent?: string
  // 处理intentLabel?: string
  intentLabel?: string
  // 处理channel?: string
  channel?: string
  // 处理标题、总条数
  toolCalls?: { type: string; title: string; total: number }[]
  // 处理中文字段标签映射
  citations?: { kind: string; id: number | string; label: string; path: string }[]
  // 处理证据锚点
  evidence?: ChatEvidence
  // 处理fidelity?: number
  fidelity?: number
  // 处理createdAt?: string
  createdAt?: string
}
// 模块依赖：导出，供本文件使用
export interface ChatSession {
  // 处理id: number
  id: number
  // 处理标题
  title: string
  // 处理context?: Record<string, unknown>
  context?: Record<string, unknown>
  // 处理updatedAt?: string
  updatedAt?: string
  // 处理messageCount?: number
  messageCount?: number
  // 处理messages?: ChatMessage[]
  messages?: ChatMessage[]
}
// 模块依赖：导出，供本文件使用
export const chatApi = {
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  capabilities: () => api.get<Record<string, unknown>>('/chat/capabilities'),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  listSessions: () => api.get<ChatSession[]>('/chat/sessions'),
  // 调用后端接口：标题、后端接口客户端，获取或写入真实数据
  createSession: (title = '新对话') => api.post<ChatSession>('/chat/sessions', { title }),
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  getSession: (id: number) => api.get<ChatSession>(`/chat/sessions/${id}`),
  // 处理HTTP 请求封装
  deleteSession: (id: number) => request<Record<string, unknown>>(`/chat/sessions/${id}`, { method: 'DELETE' }),
  // 处理ask: (message: string, sessionId: number | null, context: Record
  ask: (message: string, sessionId: number | null, context: Record<string, unknown>) =>
    // 调用后端接口：后端接口客户端，获取或写入真实数据
    api.post<ChatMessage>('/chat/ask', { message, sessionId, context }),
}

/** M41：条令知识条目（规定级知识：五槽 + 原文证据 + 实例挂接） */
export interface StatementSlot {
  label: string
  value: string
  charStart: number
  charEnd: number | null
  instanceIds: number[]
}
export interface StatementItem {
  id: number
  documentId: number
  versionId: number
  statementText: string
  subject: string | null
  task: string | null
  rule: string | null
  condition: string | null
  effect: string | null
  normativeStrength: string | null
  polarity: string | null
  basis: string | null
  timing: string | null
  location: string | null
  target: string | null
  means: string | null
  exceptions: string | null
  measure: string | null
  command: string | null
  slots: Record<string, StatementSlot>
  extended: Record<string, StatementSlot>
  evidence: { paragraphId: number; pageNo: number; endParagraphId: number; endPageNo: number; quote: string }[]
  instanceIds: number[]
  ontologyNodeIds: number[]
  docNo: string | null
  documentTitle: string | null
  pageNo: number | null
  paragraphId: number | null
  grade: 'A' | 'B' | 'C'
  confidence: number
  status: string
  sourceChannel: string
  createdAt: string
  updatedAt: string
}
export interface StatementQueryResult {
  total: number
  page: number
  limit: number
  gradeSummary: Record<string, number>
  items: StatementItem[]
}
export const statementsApi = {
  stats: () => api.get<Record<string, unknown>>('/statements/stats'),
  query: (params: Record<string, string | number | undefined>) => api.get<StatementQueryResult>('/statements', params),
  ask: (question: string, limit = 12) =>
    api.post<{ parsed: Record<string, string | null>; total: number; items: StatementItem[]; relaxed: boolean }>(
      '/statements/query', { question, limit }),
  get: (id: number) => api.get<StatementItem>(`/statements/${id}`),
  patch: (id: number, body: Record<string, string | null>) =>
    api.patch<StatementItem>(`/statements/${id}`, body),
  build: (documentId?: number) => api.post<Record<string, unknown>>('/statements/build', { documentId }),
}

/** 验收 */
export const acceptanceApi = {
  // 调用后端接口：上线验收、后端接口客户端，获取或写入真实数据
  report: () => api.get<AcceptanceReport>('/acceptance/report'),
  // 调用后端接口：上线验收、后端接口客户端，获取或写入真实数据
  stages: () => api.get<Record<string, unknown>[]>('/acceptance/stages'),
}
