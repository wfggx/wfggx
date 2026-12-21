/** 统一返回信封（后端所有端点一致） */
export interface Envelope<T> {
  code: number
  data: T
  message: string
}

/** 列表型响应 */
export interface Paged<T> {
  items: T[]
  total?: number
  page?: number
  pageSize?: number
  limit?: number
}

/** 登录 */
export interface LoginData {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface User {
  id: number
  username: string
  role: string
  maxClearance: number
  clearanceLabel: string
}

/** 文档 */
export interface DocumentItem {
  id: number
  title: string
  docNo: string | null
  classification: number
  classificationLabel: string
  fmt: string
  pageCount: number
  versionId?: number | null
  translationCount?: number
  createdAt: string
}

export interface Paragraph {
  id: number
  paraId?: number
  doc_version_id?: number
  page_no?: number
  pageNo?: number
  seq?: number
  paraIndex?: number
  text: string
  charStart?: number
  charEnd?: number
  classification?: number
  [key: string]: unknown
}

export interface DocProfile {
  id?: number
  document_id?: number
  [key: string]: unknown
}

/** 术语对齐 */
export interface AlignmentItem {
  id: number
  paraId?: number
  pageNo?: number
  surface: string
  matchType: string
  targetTermId?: number
  targetCanonical?: string
  targetDefinition?: string
  targetLabelEn?: string
  confidence?: number
  needsReview?: boolean
  decision?: string | null
  [key: string]: unknown
}

/** 抽取 */
export interface ExtractionJob {
  id: number
  document_id: number
  status: string
  createdAt?: string
  [key: string]: unknown
}

export interface ExtractionResult {
  id: number
  job_id?: number
  label?: string
  text?: string
  payload?: { label?: string; text?: string; definition?: string; [key: string]: unknown }
  conforms?: number
  confidence?: number
  sourceChannel?: string
  [key: string]: unknown
}

/** 复核队列 */
export interface ReviewItem {
  id: number
  targetType: string
  targetId: number
  priority: number
  status: string
  classification: number
  createdAt: string
  label?: string | null
  evidenceQuote?: string | null
  pageNo?: number | null
  confidence?: number | null
  conforms?: boolean | null
  evidenceCount?: number
  taskCode?: string | null
  domainCoverage?: number | null
  missingRoles?: string[]
  [key: string]: unknown
}

/** 实例 */
export interface Instance {
  id: number
  label: string
  labelEn?: string | null
  ontologyNodeId: number | null
  layer: string | null
  sourceChannel: string
  confidence: number
  reviewStatus: string
  classification: number
  lifecycleState: string
  [key: string]: unknown
}

/** 视图 */
export interface Viewpoint {
  id: number
  code: string
  nameZh: string
  nameEn: string
}

export interface DoDAFView {
  code: string
  viewpointId: number
  nameZh: string
  definition: string
  questionZh: string
  coverage: string
  coverageLabel: string
  [key: string]: unknown
}

/** 运维 */
export interface Metrics {
  northStar: number
  northStarLabel: string
  scale: Record<string, number>
  quality: Record<string, number>
  [key: string]: unknown
}

export interface AuditItem {
  id: number
  actorName: string
  action: string
  resourceType: string
  resourceId: string
  clearance: number
  ip: string
  createdAt: string
  [key: string]: unknown
}

export interface AcceptanceCheck {
  name: string
  passed: boolean
  detail: string
}

export interface AcceptanceReport {
  goNoGo: 'GO' | 'NO-GO'
  passed: number
  total: number
  checks: AcceptanceCheck[]
}

/** 裁剪包 */
export interface Subset {
  id: number
  name?: string
  scope?: string
  classification: number
  published?: number
  createdAt?: string
  [key: string]: unknown
}
