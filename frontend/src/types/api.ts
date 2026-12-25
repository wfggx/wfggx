/** 统一返回信封（后端所有端点一致） */
export interface Envelope<T> {
  // 处理编码
  code: number
  // 处理data: T
  data: T
  // 处理message: string
  message: string
}

/** 列表型响应 */
export interface Paged<T> {
  // 处理数据条目
  items: T[]
  // 处理总条数
  total?: number
  // 处理页码
  page?: number
  // 处理pageSize?: number
  pageSize?: number
  // 处理分页上限
  limit?: number
}

/** 登录 */
export interface LoginData {
  // 处理access_token: string
  access_token: string
  // 处理refresh_token: string
  refresh_token: string
  // 处理token_type: string
  token_type: string
  // 处理expires_in: number
  expires_in: number
  // 处理user: User
  user: User
}

// 模块依赖：导出，供本文件使用
export interface User {
  // 处理id: number
  id: number
  // 处理username: string
  username: string
  // 处理角色
  role: string
  // 处理maxClearance: number
  maxClearance: number
  // 处理clearanceLabel: string
  clearanceLabel: string
}

/** 文档 */
export interface DocumentItem {
  // 处理id: number
  id: number
  // 处理标题
  title: string
  // 处理docNo: string | null
  docNo: string | null
  // 处理密级
  classification: number
  // 处理classificationLabel: string
  classificationLabel: string
  // 处理fmt: string
  fmt: string
  // 处理pageCount: number
  pageCount: number
  // 处理版本标识
  versionId?: number | null
  // 最新版本画像状态（confirmed/draft/superseded/缺失）
  profileStatus?: string | null
  // 处理translationCount?: number
  translationCount?: number
  // 处理createdAt: string
  createdAt: string
}

// 模块依赖：导出，供本文件使用
export interface Paragraph {
  // 处理id: number
  id: number
  // 处理paraId?: number
  paraId?: number
  // 处理doc_version_id?: number
  doc_version_id?: number
  // 处理page_no?: number
  page_no?: number
  // 处理pageNo?: number
  pageNo?: number
  // 处理seq?: number
  seq?: number
  // 处理paraIndex?: number
  paraIndex?: number
  // 处理text: string
  text: string
  // 处理charStart?: number
  charStart?: number
  // 处理charEnd?: number
  charEnd?: number
  // 处理密级
  classification?: number
  // 处理[key: string]: unknown
  [key: string]: unknown
}

// 模块依赖：导出，供本文件使用
export interface DocProfile {
  // 处理id?: number
  id?: number
  // 处理文档归属
  document_id?: number
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 术语对齐 */
export interface AlignmentItem {
  // 处理id: number
  id: number
  // 处理paraId?: number
  paraId?: number
  // 处理pageNo?: number
  pageNo?: number
  // 处理surface: string
  surface: string
  // 处理matchType: string
  matchType: string
  // 处理targetTermId?: number
  targetTermId?: number
  // 处理targetCanonical?: string
  targetCanonical?: string
  // 处理targetDefinition?: string
  targetDefinition?: string
  // 处理targetLabelEn?: string
  targetLabelEn?: string
  // 处理置信度
  confidence?: number
  // 处理needsReview?: boolean
  needsReview?: boolean
  // 处理decision?: string | null
  decision?: string | null
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 抽取 */
export interface ExtractionJob {
  // 处理id: number
  id: number
  // 处理文档归属
  document_id: number
  // 处理状态
  status: string
  // 处理createdAt?: string
  createdAt?: string
  // 处理[key: string]: unknown
  [key: string]: unknown
}

// 模块依赖：导出，供本文件使用
export interface ExtractionResult {
  // 处理id: number
  id: number
  // 处理job_id?: number
  job_id?: number
  // 处理中文字段标签映射
  label?: string
  // 处理text?: string
  text?: string
  // 处理权威定义、结构化载荷、中文字段标签映射
  payload?: { label?: string; text?: string; definition?: string; [key: string]: unknown }
  // 处理七要素合规校验
  conforms?: number
  // 处理置信度
  confidence?: number
  // 处理sourceChannel?: string
  sourceChannel?: string
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 复核队列 */
export interface ReviewItem {
  // 处理id: number
  id: number
  // 处理targetType: string
  targetType: string
  // 处理targetId: number
  targetId: number
  // 处理priority: number
  priority: number
  // 处理状态
  status: string
  // 处理密级
  classification: number
  // 处理createdAt: string
  createdAt: string
  // 处理中文字段标签映射
  label?: string | null
  // 处理evidenceQuote?: string | null
  evidenceQuote?: string | null
  // 处理pageNo?: number | null
  pageNo?: number | null
  // 处理置信度
  confidence?: number | null
  // 处理七要素合规校验
  conforms?: boolean | null
  // 处理evidenceCount?: number
  evidenceCount?: number
  // 处理taskCode?: string | null
  taskCode?: string | null
  // 处理domainCoverage?: number | null
  domainCoverage?: number | null
  // 处理missingRoles?: string[]
  missingRoles?: string[]
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 实例 */
export interface Instance {
  // 处理id: number
  id: number
  // 处理中文字段标签映射
  label: string
  // 处理英文标签
  labelEn?: string | null
  // 处理ontologyNodeId: number | null
  ontologyNodeId: number | null
  // 处理本体层级
  layer: string | null
  // 处理sourceChannel: string
  sourceChannel: string
  // 处理置信度
  confidence: number
  // 处理复核状态
  reviewStatus: string
  // 处理密级
  classification: number
  // 处理lifecycleState: string
  lifecycleState: string
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 视图 */
export interface Viewpoint {
  // 处理id: number
  id: number
  // 处理编码
  code: string
  // 处理nameZh: string
  nameZh: string
  // 处理nameEn: string
  nameEn: string
}

// 模块依赖：导出，供本文件使用
export interface DoDAFView {
  // 处理编码
  code: string
  // 处理viewpointId: number
  viewpointId: number
  // 处理nameZh: string
  nameZh: string
  // 处理权威定义
  definition: string
  // 处理questionZh: string
  questionZh: string
  // 处理coverage: string
  coverage: string
  // 处理coverageLabel: string
  coverageLabel: string
  // 真实实例数与真实关系数
  instanceCount?: number
  relationCount?: number
  // 处理[key: string]: unknown
  [key: string]: unknown
}

/** 运维 */
export interface Metrics {
  // 处理northStar: number
  northStar: number
  // 处理northStarLabel: string
  northStarLabel: string
  // 处理scale: Record<string, number>
  scale: Record<string, number>
  // 处理quality: Record<string, number>
  quality: Record<string, number>
  // 处理[key: string]: unknown
  [key: string]: unknown
}

// 模块依赖：导出，供本文件使用
export interface AuditItem {
  // 处理id: number
  id: number
  // 处理actorName: string
  actorName: string
  // 处理动作要素
  action: string
  // 处理resourceType: string
  resourceType: string
  // 处理resourceId: string
  resourceId: string
  // 处理密级权限
  clearance: number
  // 处理ip: string
  ip: string
  // 处理createdAt: string
  createdAt: string
  // 处理[key: string]: unknown
  [key: string]: unknown
}

// 模块依赖：导出，供本文件使用
export interface AcceptanceCheck {
  // 处理名称
  name: string
  // 处理passed: boolean
  passed: boolean
  // 处理detail: string
  detail: string
}

// 模块依赖：导出，供本文件使用
export interface AcceptanceReport {
  // 处理goNoGo: 'GO' | 'NO-GO'
  goNoGo: 'GO' | 'NO-GO'
  // 处理passed: number
  passed: number
  // 处理总条数
  total: number
  // 处理checks: AcceptanceCheck[]
  checks: AcceptanceCheck[]
}

/** 裁剪包 */
export interface Subset {
  // 处理id: number
  id: number
  // 处理名称
  name?: string
  // 处理scope?: string
  scope?: string
  // 处理密级
  classification: number
  // 处理published?: number
  published?: number
  // 处理createdAt?: string
  createdAt?: string
  // 处理[key: string]: unknown
  [key: string]: unknown
}
