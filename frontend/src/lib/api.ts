import { api, tokenStore, request, upload } from './http'
import type {
  LoginData, User, DocumentItem, Paragraph, DocProfile, AlignmentItem,
  ExtractionJob, ExtractionResult, ReviewItem, Instance, Viewpoint,
  DoDAFView, Metrics, AuditItem, AcceptanceReport, Paged, Subset,
} from '@/types/api'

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
  list: () => api.get<Paged<DocumentItem>>('/documents'),
  get: (id: number) => api.get<DocumentItem>(`/documents/${id}`),
  paragraphs: (id: number) => api.get<Paged<Paragraph>>(`/documents/${id}/paragraphs`),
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
}

/** 解析端点是 form-data: version_id */
async function parseForm(path: string, versionId: number): Promise<unknown> {
  const form = new FormData()
  form.append('version_id', String(versionId))
  return upload<unknown>(path, form)
}

/** 术语对齐 */
export const alignmentApi = {
  list: (docId: number) => api.get<Paged<AlignmentItem>>(`/documents/${docId}/term-alignment`),
  analyze: (docId: number) =>
    request<unknown>(`/documents/${docId}/term-alignment/analyze`, { method: 'POST', body: {} }),
  decide: (candidateId: number, decision: string) =>
    api.post<unknown>(`/term-alignment/${candidateId}/decision`, { decision }),
}

/** 要素抽取 */
export const extractionApi = {
  createJob: (documentId: number, versionId: number) =>
    api.post<ExtractionJob>('/extraction/jobs', { documentId, versionId }),
  getJob: (id: number) => api.get<ExtractionJob>(`/extraction/jobs/${id}`),
  results: (id: number) => api.get<Paged<ExtractionResult>>(`/extraction/jobs/${id}/results`),
}

/** 冲突 */
export const conflictsApi = {
  list: () => api.get<Paged<Record<string, unknown>>>('/conflicts'),
  decide: (id: number, decision: string) =>
    api.post<unknown>(`/conflicts/${id}/decision`, { decision }),
}

/** 复核队列 */
export const reviewApi = {
  queue: (status?: string) => api.get<Paged<ReviewItem>>('/review/queue', { status }),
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
}

/** 视图矩阵 */
export const viewsApi = {
  viewpoints: () => api.get<Viewpoint[]>('/viewpoints'),
  views: () => api.get<DoDAFView[]>('/views'),
  blueprint: (code: string) => api.get<Record<string, unknown>>(`/views/${code}/blueprint`),
  rows: (code: string) => api.get<Paged<Record<string, unknown>>>(`/views/${code}/rows`),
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

/** 验收 */
export const acceptanceApi = {
  report: () => api.get<AcceptanceReport>('/acceptance/report'),
  stages: () => api.get<Record<string, unknown>[]>('/acceptance/stages'),
}
