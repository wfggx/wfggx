/** 视图投影共享类型与常量。 */
import type { ViewEdits } from '@/lib/api'

// 模块依赖：导出，供本文件使用
export type Projection = {
  // 处理权威定义
  viewCode: string; mode: string; kind: string; nameZh: string; definition: string;
  // 处理questionZh: string; coverage: string; coverageLabel: string;
  questionZh: string; coverage: string; coverageLabel: string;
  // 处理presentation: string; presentationLabel: string; presentationBas
  presentation: string; presentationLabel: string; presentationBasis: string;
  // 处理isDemo?: boolean;
  isDemo?: boolean;
  // 真实关系条数、数据来源与空态原因
  relationCount?: number;
  // 当前投影实际展示的实例与关系数，与真实总数并列以明确口径
  displayedInstanceCount?: number;
  displayedRelationCount?: number;
  dataSource?: string;
  emptyReason?: string;
  // 处理display: { entityTypes: string[]; relCodes: string[]; mode: stri
  display: { entityTypes: string[]; relCodes: string[]; mode: string };
  // 处理instanceCount?: number;
  instanceCount?: number;
  // 处理editable?: boolean;
  editable?: boolean;
  // 处理edits?: ViewEdits;
  edits?: ViewEdits;
  // 处理taskDimension?: {
  taskDimension?: {
    // 处理taskCodes: string[]; coveredInstances: number; taskCoverage: num
    taskCodes: string[]; coveredInstances: number; taskCoverage: number;
    // 处理expectedRoles: string[];
    expectedRoles: string[];
    // 处理中文字段标签映射、编码
    tasks: { code: string; label: string; level: number; expectedRoles: string[] }[];
  };
  // 处理data: unknown;
  data: unknown;
  // 处理gapNotice?: { whyGap: string; needSource: string; related: strin
  gapNotice?: { whyGap: string; needSource: string; related: string };
}

// 模块依赖：导出，供本文件使用
export type StatsData = {
  // 处理中文字段标签映射
  cards: { label: string; value: number }[];
  // 处理名称
  entityTypeDistribution: { name: string; value: number }[];
  // 处理名称
  layerDistribution: { name: string; value: number }[];
  // 处理编码
  relationFrequency: { code: string; count: number }[];
  // 处理角色
  semanticRoleCoverage: { role: string; count: number }[];
}

// 模块依赖：导出，供本文件使用
export type TableData = { columns: string[]; rows: Record<string, unknown>[] }

// 模块依赖：导出，供本文件使用
export type GraphData = {
  // 处理nodes: {
  nodes: {
    // 处理本体层级、中文字段标签映射
    id: string; label: string; group: string; kind?: string; layer?: string;
    // 处理x?: number; y?: number; manual?: boolean;
    x?: number; y?: number; manual?: boolean;
  }[];
  // 处理关系
  links: { source: string; target: string; relation: string; manual?: boolean }[];
  // 处理名称
  layout: string; groups?: { name: string; count: number }[]; edited?: boolean;
}

// 模块依赖：导出，供本文件使用
export type MatrixData = {
  // 处理rows: string[]; cols: string[];
  rows: string[]; cols: string[];
  // 处理cells: { row: string; col: string; value: string; level: number 
  cells: { row: string; col: string; value: string; level: number }[];
  // 处理rowLabel: string; colLabel: string;
  rowLabel: string; colLabel: string;
}

// 模块依赖：导出，供本文件使用
export type SequenceData = {
  // 处理lifelines: string[];
  lifelines: string[];
  // 处理排序、中文字段标签映射
  messages: { id: string; from: string; to: string; label: string; order: number; time: string; kind: string }[];
  // 处理note?: string;
  note?: string;
}

// 模块依赖：导出，供本文件使用
export type TimelineData = {
  // 处理lanes: string[];
  lanes: string[];
  // 处理数据条目、中文字段标签映射
  items: { lane: string; label: string; start: number; end: number; phase: string }[];
  // 处理中文字段标签映射
  milestones: { at: number; label: string }[];
  // 处理scaleMax: number; note?: string;
  scaleMax: number; note?: string;
}

// 模块依赖：导出，供本文件使用
export type StateData = {
  // 处理中文字段标签映射
  states: { id: string; label: string; initial?: boolean; final?: boolean }[];
  // 处理transitions: { from: string; to: string; event: string }[];
  transitions: { from: string; to: string; event: string }[];
  // 处理note?: string;
  note?: string;
}

// 模块依赖：导出，供本文件使用
export type ERData = {
  // 处理中文字段标签映射、名称
  entities: { id: string; label: string; attrs: { name: string; type: string; pk?: boolean }[] }[];
  // 处理中文字段标签映射
  relations: { from: string; to: string; label: string; cardinality: string }[];
}

// 模块依赖：导出，供本文件使用
export const MODE_LABEL: Record<string, string> = {
  // 处理矩阵
  stats: '统计概览', table: '表格', matrix: '矩阵', sequence: '序列图',
  // 处理org: '组织结构图', timeline: '时序图', network: '关联关系图', tree: '分解树',
  org: '组织结构图', timeline: '时序图', network: '关联关系图', tree: '分解树',
  // 处理state: '状态机图', er: '实体关系图', flow: '活动流图',
  state: '状态机图', er: '实体关系图', flow: '活动流图',
  // 处理本体层级
  radial: '辐射', chain: '关系链', layer: '分层', step: '步骤',
  // 处理semantic: '语义网', lineage: '谱系', gap: '缺口',
  semantic: '语义网', lineage: '谱系', gap: '缺口',
}

// 52 视图标准形式（与后端 view_presentation.PRESENTATION 一致）
export const PRESENTATION: Record<string, string> = {
  // 处理'AV-1': 'stats', 'AV-2': 'table',
  'AV-1': 'stats', 'AV-2': 'table',
  // 处理'CV-1': 'network', 'CV-2': 'tree', 'CV-3': 'timeline', 'CV-4': '
  'CV-1': 'network', 'CV-2': 'tree', 'CV-3': 'timeline', 'CV-4': 'network',
  // 处理矩阵
  'CV-5': 'matrix', 'CV-6': 'matrix', 'CV-7': 'matrix',
  // 处理'DIV-1': 'er', 'DIV-2': 'er', 'DIV-3': 'table',
  'DIV-1': 'er', 'DIV-2': 'er', 'DIV-3': 'table',
  // 处理矩阵
  'OV-1': 'network', 'OV-2': 'network', 'OV-3': 'matrix', 'OV-4': 'org',
  // 处理'OV-5a': 'tree', 'OV-5b': 'flow', 'OV-6a': 'state', 'OV-6b': 'st
  'OV-5a': 'tree', 'OV-5b': 'flow', 'OV-6a': 'state', 'OV-6b': 'state', 'OV-6c': 'sequence',
  // 处理矩阵
  'PV-1': 'org', 'PV-2': 'timeline', 'PV-3': 'matrix',
  // 处理矩阵
  'SvcV-1': 'network', 'SvcV-2': 'network', 'SvcV-3a': 'matrix', 'SvcV-3b': 'matrix',
  // 处理矩阵
  'SvcV-4': 'flow', 'SvcV-5': 'matrix', 'SvcV-6': 'matrix', 'SvcV-7': 'table',
  // 处理'SvcV-8': 'timeline', 'SvcV-9': 'table', 'SvcV-10a': 'state', 'S
  'SvcV-8': 'timeline', 'SvcV-9': 'table', 'SvcV-10a': 'state', 'SvcV-10b': 'state', 'SvcV-10c': 'sequence',
  // 处理'StdV-1': 'table', 'StdV-2': 'table',
  'StdV-1': 'table', 'StdV-2': 'table',
  // 处理矩阵
  'SV-1': 'network', 'SV-2': 'network', 'SV-3': 'matrix', 'SV-4': 'flow',
  // 处理矩阵
  'SV-5a': 'matrix', 'SV-5b': 'matrix', 'SV-6': 'matrix', 'SV-7': 'table',
  // 处理'SV-8': 'timeline', 'SV-9': 'table', 'SV-10a': 'state', 'SV-10b'
  'SV-8': 'timeline', 'SV-9': 'table', 'SV-10a': 'state', 'SV-10b': 'state', 'SV-10c': 'sequence',
}

// 模块依赖：导出、本体层级，供本文件使用
export const FLOW_MODES = new Set(['chain', 'step', 'layer', 'flow', 'sequence', 'timeline'])
