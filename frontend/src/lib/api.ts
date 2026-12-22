import { api, tokenStore, request, upload } from './http'
import type {
  LoginData, User, DocumentItem, Paragraph, DocProfile, AlignmentItem,
  ExtractionJob, ExtractionResult, ReviewItem, Instance, Viewpoint,
  DoDAFView, Metrics, AuditItem, AcceptanceReport, Paged, Subset,
} from '@/types/api'

/** 生成一次性幂等键（UUID v4，浏览器原生） */
function idem(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

/** 认证 */
export const authApi = {
  login: (username: string, password: string) =>
    request<LoginData>('/auth/login', {
      method: 'POST',
      body: { username, password },
      skipAuth: true,
      retry: 0,
    }),
  me: () => api.get<User>('/auth/me'),
  logout: () => tokenStore.clear(),
}

/** 概览 / 健康 */
export const systemApi = {
  health: () => api.get<{ status: string; db: string }>('/health'),
  myStats: () => api.get<Record<string, number>>('/me/stats'),
}

/** 文档导入返回结果含 versionId */
export interface ImportResult extends DocumentItem { versionId: number }

/** 文档 */
export const documentsApi = {
  list: (params?: Record<string, string | number>) =>
    api.get<Paged<DocumentItem>>('/documents', params),
  get: (id: number) => api.get<DocumentItem>(`/documents/${id}`),
  deleteImpact: (id: number) => api.post<Record<string, unknown>>(`/documents/${id}/delete-impact`, {}),
  remove: (id: number) => api.del<Record<string, unknown>>(`/documents/${id}`),
  paragraphs: (id: number, params?: Record<string, string | number>) =>
    api.get<Paged<Paragraph>>(`/documents/${id}/paragraphs`, params),
  importFile: (file: File, title: string, classification: number, docNo?: string) => {
    const form = new FormData()
    form.append('file', file)
    form.append('title', title)
    form.append('classification', String(classification))
    if (docNo) form.append('docNo', docNo)
    return upload<ImportResult>('/documents', form)
  },
  parse: (id: number, versionId: number) =>
    parseForm(`/documents/${id}/structure/parse`, versionId),
  getProfile: (id: number) => api.get<DocProfile>(`/documents/${id}/profile`),
  saveProfile: (id: number, body: DocProfile) => api.put<DocProfile>(`/documents/${id}/profile`, body),
  /** 文档管理属性（读写 document 表自身的管理元数据） */
  getAttributes: (id: number) => api.get<Record<string, unknown>>(`/documents/${id}/attributes`),
  patchAttributes: (id: number, body: Record<string, unknown>) =>
    api.patch<Record<string, unknown>>(`/documents/${id}/attributes`, body),
  relations: (id: number) => api.get<Record<string, unknown>[]>(`/documents/${id}/relations`),
  addRelation: (id: number, body: { targetId: number; relationType: string; note?: string }) =>
    api.post<Record<string, unknown>>(`/documents/${id}/relations`, body),
  deleteRelation: (id: number, relationId: number) =>
    api.del<Record<string, unknown>>(`/documents/${id}/relations/${relationId}`),
}

/** 解析端点是 form-data: version_id */
async function parseForm(path: string, versionId: number): Promise<unknown> {
  const form = new FormData()
  form.append('version_id', String(versionId))
  return upload<unknown>(path, form)
}

/** 译文管理 */
export const translationApi = {
  list: (docId: number, params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>(`/documents/${docId}/translations`, params),
  compare: (docId: number, params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>(`/documents/${docId}/translations/compare`, params),
  generate: (docId: number, body: { versionId?: number; targetLang: string; method?: string; limit?: number }) =>
    request<Paged<Record<string, unknown>>>(`/documents/${docId}/translations/generate`, {
      method: 'POST', body,
    }),
  update: (docId: number, translationId: number, body: Record<string, unknown>) =>
    api.put<Record<string, unknown>>(`/documents/${docId}/translations/${translationId}`, body),
}

/** 术语对齐 */
export const alignmentApi = {
  list: (docId: number, params?: Record<string, string | number>) =>
    api.get<Paged<AlignmentItem>>(`/documents/${docId}/term-alignment`, params),
  analyze: (docId: number) =>
    request<unknown>(`/documents/${docId}/term-alignment/analyze`, { method: 'POST', body: {} }),
  decide: (candidateId: number, decision: string) =>
    api.post<unknown>(`/term-alignment/${candidateId}/decision`, { decision }),
}

/** 要素抽取 */
export const extractionApi = {
  createJob: (documentId: number, versionId: number, ontologyScope?: Record<string, unknown>) =>
    request<ExtractionJob>('/extraction/jobs', {
      method: 'POST',
      body: { documentId, versionId, ...(ontologyScope ? { ontologyScope } : {}) },
      headers: { 'Idempotency-Key': idem() },
    }),
  getJob: (id: number) => api.get<ExtractionJob>(`/extraction/jobs/${id}`),
  results: (id: number, params?: Record<string, string | number>) =>
    api.get<Paged<ExtractionResult>>(`/extraction/jobs/${id}/results`, params),
  /** 依据领域本体抽取的合规候选 → 正式知识实例 */
  toInstances: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    request<Record<string, unknown>>(`/extraction/jobs/${jobId}/to-instances`, {
      method: 'POST', body,
    }),
  /** 抽取结果批量进入术语 */
  toTerms: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    request<Record<string, unknown>>(`/extraction/jobs/${jobId}/to-terms`, {
      method: 'POST', body,
    }),
}

/** 术语库与领域本体 */
export const termsApi = {
  list: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>('/terms', params),
  create: (body: Record<string, unknown>) =>
    api.post<Record<string, unknown>>('/terms', body),
  update: (termId: number, body: Record<string, unknown>) =>
    api.patch<Record<string, unknown>>(`/terms/${termId}`, body),
  confirm: (termId: number) =>
    api.post<Record<string, unknown>>(`/terms/${termId}/confirm`, {}),
  toOntology: (termId: number, body?: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/terms/${termId}/to-ontology`, {
      method: 'POST', body: body || {},
    }),
  batchToOntology: (body: { termIds?: number[]; all?: boolean }) =>
    request<Record<string, unknown>>('/terms/batch-to-ontology', { method: 'POST', body }),
  ontologyNodes: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>('/ontology/nodes', params),
}

/** 内部标准术语集：中英双语 + 六类本体要素 + DM2 关系绑定 */
export const standardTermApi = {
  stats: () => api.get<Record<string, unknown>>('/standard-terminology/stats'),
  list: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>('/standard-terminology/terms', params),
  relations: () => api.get<{ items: Record<string, unknown>; total: number }>('/standard-terminology/relations'),
  rebuild: () => request<Record<string, unknown>>('/standard-terminology/rebuild', { method: 'POST', body: {} }),
}

/** 术语定向抽取（保存进知识实例） */
export const termExtractionApi = {
  create: (documentId: number, versionId: number, terms: string[]) =>
    request<Record<string, unknown>>('/term-extraction/jobs', {
      method: 'POST',
      body: { documentId, versionId, terms },
      headers: { 'Idempotency-Key': idem() },
    }),
  get: (id: number) => api.get<Record<string, unknown>>(`/term-extraction/jobs/${id}`),
  results: (id: number) => api.get<Paged<Record<string, unknown>>>(`/term-extraction/jobs/${id}/results`),
  saveInstances: (jobId: number, body: { resultIds?: number[]; all?: boolean }) =>
    request<Record<string, unknown>>(`/term-extraction/jobs/${jobId}/to-instances`, {
      method: 'POST', body,
    }),
}

/** 冲突 */
export const conflictsApi = {
  list: () => api.get<Paged<Record<string, unknown>>>('/conflicts'),
  decide: (id: number, decision: string) =>
    api.post<unknown>(`/conflicts/${id}/decision`, { decision }),
}

/** 复核队列 */
export const reviewApi = {
  queue: (status?: string, page?: number, limit?: number) =>
    api.get<Paged<ReviewItem>>('/review/queue', { status, page, limit }),
  decide: (targetType: string, targetId: number, decision: string) =>
    api.post<unknown>(`/review/${targetType}/${targetId}/decision`, { decision }),
}

/** 实例 */
export const instancesApi = {
  list: (params?: Record<string, string | number | undefined>) =>
    api.get<Paged<Instance>>('/instances', params),
  get: (id: number) => api.get<Instance>(`/instances/${id}`),
  evidence: (id: number) => api.get<Paged<Record<string, unknown>>>(`/instances/${id}/evidence`),
  patch: (id: number, body: Record<string, unknown>) =>
    api.patch<Instance>(`/instances/${id}`, body),
  upsertLifecycle: (body: Record<string, unknown>) => api.put<unknown>('/lifecycle', body),
  publish: (body: Record<string, unknown>) => api.post<unknown>('/lifecycle/publish', body),
  duplicates: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>('/instances/duplicates', params),
  scanDuplicates: () => api.post<{ scanned: number; newCandidates: number }>('/instances/duplicates/scan', {}),
  decideDuplicate: (id: number, decision: string) =>
    api.post<Record<string, unknown>>(`/instances/duplicates/${id}/decide`, { decision }),
}

/** 多维数据来源（实例 / 本体 / 术语统一来源） */
export const provenanceApi = {
  instance: (id: number) => api.get<ProvenanceData>(`/provenance/instances/${id}`),
  ontology: (id: number) => api.get<ProvenanceData>(`/provenance/ontology/${id}`),
  term: (id: number) => api.get<ProvenanceData>(`/provenance/terms/${id}`),
}

export interface ProvenanceSource {
  dim: string
  kind: string
  ref: string
  label: string
  detail: string
  extra: Record<string, unknown>
}
export interface ProvenanceDimension {
  dim: string
  present: boolean
}
export interface ProvenanceData {
  target: { kind: string; id: number; label: string | null }
  sources: ProvenanceSource[]
  dimensions?: ProvenanceDimension[]
}

/** 视图矩阵 */
export const viewsApi = {
  viewpoints: () => api.get<Viewpoint[]>('/viewpoints'),
  views: (params?: Record<string, string | number>) => api.get<DoDAFView[]>('/views', params),
  facets: () => api.get<{ domains: string[]; types: string[]; links: string[] }>('/view-facets'),
  blueprint: (code: string) => api.get<Record<string, unknown>>(`/views/${code}/blueprint`),
  rows: (code: string) => api.get<Paged<Record<string, unknown>>>(`/views/${code}/rows`),
  /** 严格按 mode 的结构化视图投影 */
  projection: (code: string, params?: Record<string, string | number>) =>
    api.get<Record<string, unknown>>(`/views/${code}/projection`, params),
  edits: (code: string) => api.get<ViewEdits>(`/views/${code}/edits`),
  saveEdits: (code: string, body: ViewEdits) =>
    api.post<ViewEdits>(`/views/${code}/edits`, body),
  resetEdits: (code: string) => api.post<ViewEdits>(`/views/${code}/edits/reset`, {}),
  bindings: (code: string) =>
    api.get<{ bindings: NodeBinding[] }>(`/views/${code}/bindings`),
  bindNode: (code: string, body: { nodeId: string; objectType: string; objectId: number }) =>
    api.post<NodeBinding>(`/views/${code}/bindings`, body),
  unbindNode: (code: string, nodeId: string) =>
    api.del<{ removed: boolean }>(`/views/${code}/bindings/${encodeURIComponent(nodeId)}`),
}

export interface NodeBinding {
  nodeId: string
  objectType: 'instance' | 'ontology' | 'term'
  objectId: number
  objectLabel?: string | null
  source?: 'intrinsic' | 'binding'
}

export interface DataSyncReport {
  nodesWritten: { nodeId?: string; objectType: string; objectId: number; label?: string | null; labelEn?: string | null }[]
  edgesWritten: { source: number; target: number; relation: string; deleted: boolean }[]
  skippedUnbound: string[]
  errors: string[]
}

export interface ViewEdits {
  nodes: { nodeId: string; label?: string; labelEn?: string; definition?: string; kind?: string; group?: string; x: number; y: number; deleted?: boolean; size?: number; color?: string }[]
  edges: { source: string; target: string; relation?: string; deleted?: boolean }[]
  dataSync?: DataSyncReport
}

/** 本体图谱结构（L0 基础本体 / L1 领域本体多维筛选） */
export const ontologyGraphApi = {
  foundation: (params?: Record<string, string | number>) =>
    api.get<Record<string, any>>('/ontology-graph/foundation', params),
  foundationVerify: () => api.get<Record<string, any>>('/ontology-graph/foundation/verify'),
  facets: () => api.get<Record<string, any>>('/ontology-graph/facets'),
  domain: (params?: Record<string, string | number>) =>
    api.get<Record<string, any>>('/ontology-graph/domain', params),
}

/** 任务领域本体（ADRP 1-03 / ART 任务清单） */
export const domainOntologyApi = {
  stats: () => api.get<Record<string, unknown>>('/domain-ontology/stats'),
  tasks: (params?: Record<string, string | number>) =>
    api.get<Paged<Record<string, unknown>>>('/domain-ontology/tasks', params),
  detail: (code: string) =>
    api.get<Record<string, unknown>>(`/domain-ontology/tasks/${encodeURIComponent(code)}`),
  check: (body: { taskCode: string; semanticRoles: string[] }) =>
    api.post<Record<string, unknown>>('/domain-ontology/check', body),
  rebuild: () => api.post<Record<string, unknown>>('/domain-ontology/rebuild', {}),
}

/** 全要素语义网（知识图谱） */
export const graphApi = {
  data: (params?: Record<string, string | number | boolean>) =>
    api.get<Record<string, unknown>>('/graph', params),
  documents: () =>
    api.get<{ items: { documentId: number; documentTitle: string; instanceCount: number }[] }>('/graph/documents'),
  node: (kind: string, id: number) =>
    api.get<Record<string, unknown>>(`/graph/node/${kind}/${id}`),
  subgraph: (nodeKey: string, hops: number, relations: string[]) =>
    api.get<Record<string, unknown>>('/graph/subgraph', {
      nodeKey, hops, relations: relations.join(','),
    }),
  edits: () => api.get<ViewEdits>('/graph/edits'),
  saveEdits: (body: ViewEdits) => api.post<ViewEdits>('/graph/edits', body),
  resetEdits: () => api.post<ViewEdits>('/graph/edits/reset', {}),
}

/** 影响分析 */
export const impactApi = {
  analyze: (body: Record<string, unknown>) => api.post<Record<string, unknown>>('/impact/analyze', body),
}

/** 裁剪包 */
export const subsetsApi = {
  list: () => api.get<Paged<Subset>>('/subsets'),
  create: (body: Record<string, unknown>) => api.post<Subset>('/subsets', body),
  preview: (body: Record<string, unknown>) => api.post<Record<string, unknown>>('/subsets/preview', body),
  export: (id: number, params?: Record<string, string | number>) =>
    api.get<Record<string, unknown>>(`/subsets/${id}/export`, params),
}

/** 运维 */
export const opsApi = {
  metrics: () => api.get<Metrics>('/ops/metrics'),
  audit: (params?: Record<string, string | number>) =>
    api.get<Paged<AuditItem>>('/ops/audit', params),
  backups: () => api.get<Paged<Record<string, unknown>>>('/ops/backups'),
  backup: () => api.post<Record<string, unknown>>('/ops/backup', {}),
  snapshots: () => api.get<Paged<Record<string, unknown>>>('/ops/metrics/snapshots'),
  snapshot: () => api.post<Record<string, unknown>>('/ops/metrics/snapshot', {}),
}

/** 对话助手（M19） */
export interface EvidenceSentence {
  claim: string
  status: 'grounded' | 'partial' | 'ungrounded'
  score: number
  reasons: string[]
  evidence: {
    id: string
    quote: string
    doc?: string | null
    page?: number | string | null
    paragraph?: number | string | null
    label?: string | null
  } | null
}
export interface ChatEvidence {
  fidelity: number
  groundedRatio: number
  factCount: number
  sentences: EvidenceSentence[]
}
export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  intent?: string
  intentLabel?: string
  channel?: string
  toolCalls?: { type: string; title: string; total: number }[]
  citations?: { kind: string; id: number | string; label: string; path: string }[]
  evidence?: ChatEvidence
  fidelity?: number
  createdAt?: string
}
export interface ChatSession {
  id: number
  title: string
  context?: Record<string, unknown>
  updatedAt?: string
  messageCount?: number
  messages?: ChatMessage[]
}
export const chatApi = {
  capabilities: () => api.get<Record<string, unknown>>('/chat/capabilities'),
  listSessions: () => api.get<ChatSession[]>('/chat/sessions'),
  createSession: (title = '新对话') => api.post<ChatSession>('/chat/sessions', { title }),
  getSession: (id: number) => api.get<ChatSession>(`/chat/sessions/${id}`),
  deleteSession: (id: number) => request<Record<string, unknown>>(`/chat/sessions/${id}`, { method: 'DELETE' }),
  ask: (message: string, sessionId: number | null, context: Record<string, unknown>) =>
    api.post<ChatMessage>('/chat/ask', { message, sessionId, context }),
}

/** 验收 */
export const acceptanceApi = {
  report: () => api.get<AcceptanceReport>('/acceptance/report'),
  stages: () => api.get<Record<string, unknown>[]>('/acceptance/stages'),
}
