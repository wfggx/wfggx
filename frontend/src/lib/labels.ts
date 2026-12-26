/** 统一枚举中文映射：把后端英文/数字枚举翻译为业务人员可读的中文。 */
export const LABELS: Record<string, Record<string, string>> = {
  // 复核目标类型
  targetType: {
    // 处理抽取候选结果表
    extraction_result: '抽取候选',
    // 处理知识实例
    instance: '知识实例',
    // 处理term_alignment: '术语对齐',
    term_alignment: '术语对齐',
    // 处理冲突检测
    conflict: '冲突裁决',
  },
  // 通用状态
  status: {
    // 处理pending: '待处理', pending_review: '待复核', done: '已处理',
    pending: '待处理', pending_review: '待复核', done: '已处理',
    // 处理草稿
    approved: '已采纳', rejected: '已拒绝', draft: '草稿',
    // 处理open: '开放', closed: '关闭',
    open: '开放', closed: '关闭',
  },
  // 处理复核状态
  reviewStatus: {
    // 处理pending: '待复核', approved: '已采纳', rejected: '已拒绝', done: '已处理',
    pending: '待复核', approved: '已采纳', rejected: '已拒绝', done: '已处理',
  },
  // 抽取通道
  sourceChannel: {
    // 处理规则通道、大模型通道
    llm: 'AI 抽取', rule: '规则抽取', manual: '人工录入',
    // 处理运行术语库
    'term-targeted': '术语定向', cloud: '云端模型', ollama: '本地模型',
  },
  // 实例生命周期
  lifecycleState: {
    // 处理草稿
    draft: '草稿', candidate: '候选', approved: '已批准',
    // 处理published: '已发布', retracted: '已撤回', deprecated: '已废止',
    published: '已发布', retracted: '已撤回', deprecated: '已废止',
  },
  // 密级（0公开/1内部/2秘密/3机密）
  classification: { '0': '公开', '1': '内部', '2': '秘密', '3': '机密' },
  // 本体层级
  layer: { L0: '基础本体', L1: '领域本体', entity: '实体', relation: '关系', term: '术语' },
  // 七要素语义角色（设计文档 S2）
  semanticRole: {
    // 处理'SR-01': '实体', 'SR-02': '任务', 'SR-03': '规则', 'SR-04': '环境',
    'SR-01': '实体', 'SR-02': '任务', 'SR-03': '规则', 'SR-04': '环境',
    // 处理'SR-05': '目标', 'SR-06': '效果', 'SR-07': '关系',
    'SR-05': '目标', 'SR-06': '效果', 'SR-07': '关系',
  },
  // 视图覆盖
  coverage: { data: '严格对应', approx: '近似', derived: '推导', gap: '缺口' },
  // 语言
  language: { zh: '中文', en: '英文', auto: '自动' },
  // M43：DM2 12 类数据组与领域任务（与 L0 本体定义一致）
  dataGroup: {
    Goals: '目标', Capability: '能力', Activities: '活动', Performer: '执行者',  // M43：双语字典口径
    Services: '服务', ResourceFlows: '资源流', InformationAndData: '信息与数据',  // M43：双语字典口径
    Project: '项目', TrainingSkillEducation: '训练技能教育', Rules: '规则',  // M43：双语字典口径
    Measures: '度量', Locations: '位置', Task: '领域任务',  // M43：双语字典口径
    Organization: '组织',  // M44：L1 组织维度
    // M44：L1 单数别名归一到 DM2 权威数据组，消除重复筛选按钮
    Activity: '活动', Rule: '规则', Location: '位置', Measure: '度量', ResourceFlow: '资源流',
  },
  // M44：L1 单数别名 → DM2 权威数据组码
  groupAlias: {
    Activity: 'Activities', Rule: 'Rules', Location: 'Locations',
    Measure: 'Measures', ResourceFlow: 'ResourceFlows',
  },
  // M43：规范强度与极性
  normativeStrength: {
    mandatory: '强制', recommended: '建议', permissive: '允许',  // M43：双语字典口径
    prohibitive: '禁止', unspecified: '未明示',  // M43：双语字典口径
  },
  polarity: { positive: '肯定', negative: '否定', neutral: '中性' },  // M43：双语字典口径
  // M43：工程与规定级关系码中文名（R 码由后端字典动态下发）
  relation: {
    belongs_to: '属于', instance_of: '实例化为', instance_of_task: '归属任务',  // M43：双语字典口径
    subtask_of: '上级任务', maps_to_foundation: '映射到基础本体', realizes: '实现',  // M43：双语字典口径
    CO_OCCUR: '同段共现', stated_in: '出自条令', statement_anchor: '锚定实例',  // M43：双语字典口径
    statement_ontology: '锚定本体', refines: '细化', related: '关联',  // M43：双语字典口径
    co_occur: '同段共现', same_task: '同任务', same_document: '同文档',  // M43：双语字典口径
  },
}

/** 按分类取中文标签；未命中时原样返回（保留未知枚举的可诊断性）。 */
export function label(category: string, value: unknown): string {
  // 条件分支：if (value === null || value === undefined || value === '') r，按判定结果选择执行路径
  if (value === null || value === undefined || value === '') return '—'
  // 声明 map：保存当前计算或界面状态
  const map = LABELS[category]
  // 声明 key：字符串工具
  const key = String(value)
  // 返回return map?.[key] ?? key，交付给调用方或渲染层
  return map?.[key] ?? key
}

/** M43：数据组中英并列显示，优先采用后端权威字典。 */
export function dataGroupDisplay(code: unknown, dict?: Record<string, { zh: string; en: string }>): string {
  const raw = String(code || '')  // M43：双语字典口径
  if (!raw) return '未分组'  // M43：双语字典口径
  const key = LABELS.groupAlias[raw] || raw  // M44：归一 L1 单数别名
  const item = dict?.[key]  // M43：双语字典口径
  const zh = item?.zh || LABELS.dataGroup[key] || ''  // M43：双语字典口径
  return zh ? `${zh}（${item?.en || key}）` : raw  // M43：双语字典口径
}

/** M44：实例/下拉标签统一中英口径：权威中文（English）→ 中文数据组 · English 原文。 */
export function instanceDisplay(label: unknown, labelEn: unknown, group: unknown,
  dict?: { instanceZh?: Record<string, string>; dataGroups?: Record<string, { zh: string; en: string }> } | null): string {
  const zh = String(label || '').trim()  // 中文主名（可能已权威回填）
  const en = String(labelEn || '').trim() || (!/[\u3400-\u9fff]/.test(zh) ? zh : '')  // 英文原文
  let key = en.toLowerCase().replace(/\s+/g, ' ')  // 归一词典 key（与后端 _norm 对齐）
  if (key.length > 5 && key.endsWith('ies')) key = key.slice(0, -3) + 'y'
  else if (key.length > 5 && key.endsWith('es')) key = key.slice(0, -2)
  else if (key.length > 5 && key.endsWith('s') && !key.endsWith('ss')) key = key.slice(0, -1)
  const canon = dict?.instanceZh?.[key] || dict?.instanceZh?.[en]  // 权威英→中译名
  const groupZh = dataGroupDisplay(group, dict?.dataGroups).split('（')[0]  // 中文结构组
  if (canon) return en && !canon.toLowerCase().includes(key) ? `${canon}（${en}）` : canon  // 权威译名并列
  if (/[\u3400-\u9fff]/.test(zh)) return en && zh !== en ? `${zh}（${en}）` : zh  // 已有中文主名
  return groupZh && groupZh !== '未分组' && en ? `${groupZh} · ${en}` : (en || zh || '未命名')  // 兜底不臆造
}

/** M43：关系码中英并列显示，R01~R37 由后端关系契约下发中文名。 */
export function relationDisplay(code: unknown, dict?: Record<string, { zh: string; en: string }>): string {
  const key = String(code || '')  // M43：双语字典口径
  if (!key) return '关系'  // M43：双语字典口径
  const item = dict?.[key]  // M43：双语字典口径
  const zh = item?.zh || LABELS.relation[key] || ''  // M43：双语字典口径
  return zh ? `${zh}（${item?.en || key}）` : key  // M43：双语字典口径
}

/** M43：结构枚举中英并列显示（层级、强度、极性等）。 */
export function enumDisplay(category: string, code: unknown): string {
  const key = String(code || '')  // M43：双语字典口径
  if (!key) return '—'  // M43：双语字典口径
  const zh = LABELS[category]?.[key]  // M43：双语字典口径
  return zh ? `${zh}（${key}）` : key  // M43：双语字典口径
}

/** 密级 → 徽章样式类 */
export function clearanceClass(value: number): string {
  // 返回return value >= 3 ? 'badge-danger' : value === 2 ? 'badge-wa，交付给调用方或渲染层
  return value >= 3 ? 'badge-danger' : value === 2 ? 'badge-warn' : 'badge-info'
}
