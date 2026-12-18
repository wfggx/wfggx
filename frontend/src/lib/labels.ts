/** 统一枚举中文映射：把后端英文/数字枚举翻译为业务人员可读的中文。 */
export const LABELS: Record<string, Record<string, string>> = {
  // 复核目标类型
  targetType: {
    extraction_result: '抽取候选',
    instance: '知识实例',
    term_alignment: '术语对齐',
    conflict: '冲突裁决',
  },
  // 通用状态
  status: {
    pending: '待处理', pending_review: '待复核', done: '已处理',
    approved: '已采纳', rejected: '已拒绝', draft: '草稿',
    open: '开放', closed: '关闭',
  },
  reviewStatus: {
    pending: '待复核', approved: '已采纳', rejected: '已拒绝', done: '已处理',
  },
  // 抽取通道
  sourceChannel: {
    llm: 'AI 抽取', rule: '规则抽取', manual: '人工录入',
    'term-targeted': '术语定向', cloud: '云端模型', ollama: '本地模型',
  },
  // 实例生命周期
  lifecycleState: {
    draft: '草稿', candidate: '候选', approved: '已批准',
    published: '已发布', retracted: '已撤回', deprecated: '已废止',
  },
  // 密级（0公开/1内部/2秘密/3机密）
  classification: { '0': '公开', '1': '内部', '2': '秘密', '3': '机密' },
  // 本体层级
  layer: { L0: '基础本体', L1: '领域本体', entity: '实体', relation: '关系', term: '术语' },
  // 七要素语义角色（设计文档 S2）
  semanticRole: {
    'SR-01': '实体', 'SR-02': '任务', 'SR-03': '规则', 'SR-04': '环境',
    'SR-05': '目标', 'SR-06': '效果', 'SR-07': '关系',
  },
  // 视图覆盖
  coverage: { data: '严格对应', approx: '近似', derived: '推导', gap: '缺口' },
  // 语言
  language: { zh: '中文', en: '英文', auto: '自动' },
}

/** 按分类取中文标签；未命中时原样返回（保留未知枚举的可诊断性）。 */
export function label(category: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  const map = LABELS[category]
  const key = String(value)
  return map?.[key] ?? key
}

/** 密级 → 徽章样式类 */
export function clearanceClass(value: number): string {
  return value >= 3 ? 'badge-danger' : value === 2 ? 'badge-warn' : 'badge-info'
}
