/** 视图投影共享类型与常量。 */
import type { ViewEdits } from '@/lib/api'

export type Projection = {
  viewCode: string; mode: string; kind: string; nameZh: string; definition: string;
  questionZh: string; coverage: string; coverageLabel: string;
  presentation: string; presentationLabel: string; presentationBasis: string;
  isDemo?: boolean;
  display: { entityTypes: string[]; relCodes: string[]; mode: string };
  instanceCount?: number;
  editable?: boolean;
  edits?: ViewEdits;
  taskDimension?: {
    taskCodes: string[]; coveredInstances: number; taskCoverage: number;
    expectedRoles: string[];
    tasks: { code: string; label: string; level: number; expectedRoles: string[] }[];
  };
  data: unknown;
  gapNotice?: { whyGap: string; needSource: string; related: string };
}

export type StatsData = {
  cards: { label: string; value: number }[];
  entityTypeDistribution: { name: string; value: number }[];
  layerDistribution: { name: string; value: number }[];
  relationFrequency: { code: string; count: number }[];
  semanticRoleCoverage: { role: string; count: number }[];
}

export type TableData = { columns: string[]; rows: Record<string, unknown>[] }

export type GraphData = {
  nodes: {
    id: string; label: string; group: string; kind?: string; layer?: string;
    x?: number; y?: number; manual?: boolean;
  }[];
  links: { source: string; target: string; relation: string; manual?: boolean }[];
  layout: string; groups?: { name: string; count: number }[]; edited?: boolean;
}

export type MatrixData = {
  rows: string[]; cols: string[];
  cells: { row: string; col: string; value: string; level: number }[];
  rowLabel: string; colLabel: string;
}

export type SequenceData = {
  lifelines: string[];
  messages: { id: string; from: string; to: string; label: string; order: number; time: string; kind: string }[];
  note?: string;
}

export type TimelineData = {
  lanes: string[];
  items: { lane: string; label: string; start: number; end: number; phase: string }[];
  milestones: { at: number; label: string }[];
  scaleMax: number; note?: string;
}

export type StateData = {
  states: { id: string; label: string; initial?: boolean; final?: boolean }[];
  transitions: { from: string; to: string; event: string }[];
  note?: string;
}

export type ERData = {
  entities: { id: string; label: string; attrs: { name: string; type: string; pk?: boolean }[] }[];
  relations: { from: string; to: string; label: string; cardinality: string }[];
}

export const MODE_LABEL: Record<string, string> = {
  stats: '统计概览', table: '表格', matrix: '矩阵', sequence: '序列图',
  org: '组织结构图', timeline: '时序图', network: '关联关系图', tree: '分解树',
  state: '状态机图', er: '实体关系图', flow: '活动流图',
  radial: '辐射', chain: '关系链', layer: '分层', step: '步骤',
  semantic: '语义网', lineage: '谱系', gap: '缺口',
}

// 52 视图标准形式（与后端 view_presentation.PRESENTATION 一致）
export const PRESENTATION: Record<string, string> = {
  'AV-1': 'stats', 'AV-2': 'table',
  'CV-1': 'network', 'CV-2': 'tree', 'CV-3': 'timeline', 'CV-4': 'network',
  'CV-5': 'matrix', 'CV-6': 'matrix', 'CV-7': 'matrix',
  'DIV-1': 'er', 'DIV-2': 'er', 'DIV-3': 'table',
  'OV-1': 'network', 'OV-2': 'network', 'OV-3': 'matrix', 'OV-4': 'org',
  'OV-5a': 'tree', 'OV-5b': 'flow', 'OV-6a': 'state', 'OV-6b': 'state', 'OV-6c': 'sequence',
  'PV-1': 'org', 'PV-2': 'timeline', 'PV-3': 'matrix',
  'SvcV-1': 'network', 'SvcV-2': 'network', 'SvcV-3a': 'matrix', 'SvcV-3b': 'matrix',
  'SvcV-4': 'flow', 'SvcV-5': 'matrix', 'SvcV-6': 'matrix', 'SvcV-7': 'table',
  'SvcV-8': 'timeline', 'SvcV-9': 'table', 'SvcV-10a': 'state', 'SvcV-10b': 'state', 'SvcV-10c': 'sequence',
  'StdV-1': 'table', 'StdV-2': 'table',
  'SV-1': 'network', 'SV-2': 'network', 'SV-3': 'matrix', 'SV-4': 'flow',
  'SV-5a': 'matrix', 'SV-5b': 'matrix', 'SV-6': 'matrix', 'SV-7': 'table',
  'SV-8': 'timeline', 'SV-9': 'table', 'SV-10a': 'state', 'SV-10b': 'state', 'SV-10c': 'sequence',
}

export const FLOW_MODES = new Set(['chain', 'step', 'layer', 'flow', 'sequence', 'timeline'])
