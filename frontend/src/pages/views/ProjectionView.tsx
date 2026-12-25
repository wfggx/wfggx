/** 投影分发器：按 presentation 选择展现形式；含任务维度卡与缺口卡。 */
import { AlertCircle, Network } from 'lucide-react'
// 模块依赖：空态占位，供本文件使用
import { Empty } from '@/components/ui'
// 模块依赖：中文字段标签映射，供本文件使用
import { label } from '@/lib/labels'
// 模块依赖：import { MODE_LABEL, type Projection, type GraphData, type S，供本文件使用
import { MODE_LABEL, type Projection, type GraphData, type StatsData, type TableData,
  // 定义数据结构 MatrixData：约束前后端字段契约
  type MatrixData, type SequenceData, type TimelineData, type StateData, type ERData } from './shared'
// 模块依赖：轻量视图集，供本文件使用
import { StatsView, TableView, MatrixView, SequenceView, TimelineView, StateView, ERView } from './SimpleViews'
// 模块依赖：图谱视图，供本文件使用
import { GraphView } from './GraphView'

// 模块依赖：投影视图、函数要素、导出、编码，供本文件使用
export function ProjectionView({ p, code, reload }: {
  // 处理编码
  p: Projection; code: string; reload: () => void
}) {
  // 声明 pres：保存当前计算或界面状态
  const pres = p.presentation || 'network'
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：权威定义 */}
      <div className="text-sm text-muted">{p.definition}</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        {/* 界面元素 span：标题 */}
        <span className="badge badge-info" title={p.presentationBasis}>标准形式：{MODE_LABEL[pres] || p.presentationLabel || pres}</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="badge">{p.coverageLabel}</span>
        {/* 真实数据来源标识与关系条数，不再出现演示数据 */}
        {p.dataSource === 'real' && <span className="badge badge-ok">真实数据</span>}
        {p.instanceCount != null && <span className="badge badge-info">真实实例 {p.instanceCount}</span>}
        {p.relationCount != null && <span className="badge badge-info">真实关系 {p.relationCount}</span>}
        {/* 展示密度与真实总数并列，避免把投影限流误读为数据缺失 */}
        {p.displayedInstanceCount != null && p.displayedInstanceCount < (p.instanceCount || 0) &&
          <span className="badge badge-warn" title="可按领域/类型/链路筛选以查看指定范围的完整实例">当前展示 {p.displayedInstanceCount} 实例</span>}
        {p.displayedRelationCount != null && p.displayedRelationCount < (p.relationCount || 0) &&
          <span className="badge badge-warn" title="按 DM2 关系码轮转展示，保证每类真实关系都可见">当前展示 {p.displayedRelationCount} 关系</span>}
        {/* 表达式/配置：｛(p.data as GraphData | null)?.edited && <span className="ba，绑定数据与事件 */}
        {(p.data as GraphData | null)?.edited && <span className="badge badge-warn">已人工修订</span>}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛p.presentationBasis && <div className="text-xs text-muted">，绑定数据与事件 */}
      {p.presentationBasis && <div className="text-xs text-muted">依据：{p.presentationBasis}</div>}
      {/* 表达式/配置：｛p.taskDimension && <TaskDimensionCard dim=｛p.taskDimension｝，绑定数据与事件 */}
      {p.taskDimension && <TaskDimensionCard dim={p.taskDimension} />}
      {/* 表达式/配置：｛p.data != null && (，绑定数据与事件 */}
      {p.data != null && (
        // 处理<>
        <>
          {/* 表达式/配置：｛pres === 'stats' && <StatsView data=｛p.data as StatsData｝ /，绑定数据与事件 */}
          {pres === 'stats' && <StatsView data={p.data as StatsData} />}
          {/* 表达式/配置：｛pres === 'table' && <TableView data=｛p.data as TableData｝ /，绑定数据与事件 */}
          {pres === 'table' && <TableView data={p.data as TableData} />}
          {/* 表达式/配置：矩阵、编码，绑定数据与事件 */}
          {pres === 'matrix' && <MatrixView data={p.data as MatrixData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {/* 表达式/配置：编码，绑定数据与事件 */}
          {pres === 'sequence' && <SequenceView data={p.data as SequenceData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {/* 表达式/配置：编码，绑定数据与事件 */}
          {pres === 'timeline' && <TimelineView data={p.data as TimelineData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {/* 表达式/配置：编码，绑定数据与事件 */}
          {pres === 'state' && <StateView data={p.data as StateData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {/* 表达式/配置：编码，绑定数据与事件 */}
          {pres === 'er' && <ERView data={p.data as ERData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {/* 表达式/配置：｛(pres === 'network' || pres === 'org' || pres === 'tree' ||，绑定数据与事件 */}
          {(pres === 'network' || pres === 'org' || pres === 'tree' || pres === 'flow') && (
            // 界面元素 GraphView：图谱视图、编码
            <GraphView data={p.data as GraphData} code={code} mode={pres}
              editable={p.editable && !p.isDemo} edits={p.edits} reload={reload} />
          )}
        {/* 处理</> */}
        </>
      )}
      {/* 无真实数据时明确说明原因，绝不展示伪造演示数据 */}
      {p.data == null && <Empty text={p.emptyReason || '该视图暂无真实投影数据'} />}
      {/* 表达式/配置：｛p.coverage === 'gap' && <GapCard gap=｛p.gapNotice｝ />｝，绑定数据与事件 */}
      {p.coverage === 'gap' && <GapCard gap={p.gapNotice} />}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 52 视图统一展示任务维度：ART 任务覆盖与期望七要素 */
function TaskDimensionCard({ dim }: {
  // 处理dim: NonNullable<Projection['taskDimension']>
  dim: NonNullable<Projection['taskDimension']>
}) {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Network size={13} style={{ verticalAlign: 'middle' }} /> 任务领域维度</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 12 }}>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="badge badge-info">任务覆盖 {(dim.taskCoverage * 100).toFixed(0)}%</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="text-sm text-muted">已挂接 {dim.coveredInstances} 个实例 · {dim.taskCodes.length} 个 ART 任务</span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="progress-track mt-4">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="progress-fill" style={{ width: `${dim.taskCoverage * 100}%` }} />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛dim.tasks.length > 0 && (，绑定数据与事件 */}
      {dim.tasks.length > 0 && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="row mt-4" style={{ flexWrap: 'wrap', gap: 6 }}>
          {/* 遍历处理：｛dim.tasks.slice(0, 12).map(t => (，逐项生成或校验结果 */}
          {dim.tasks.slice(0, 12).map(t => (
            // 界面元素 span：标题、中文字段标签映射、编码
            <span key={t.code} className="badge" title={t.label}>ART {t.code} · L{t.level}</span>
          ))}
          {/* 表达式/配置：｛dim.tasks.length > 12 && <span className="text-xs text-mute，绑定数据与事件 */}
          {dim.tasks.length > 12 && <span className="text-xs text-muted">另 {dim.tasks.length - 12} 个</span>}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
      {/* 表达式/配置：｛dim.expectedRoles.length > 0 && (，绑定数据与事件 */}
      {dim.expectedRoles.length > 0 && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="text-sm mt-4 text-muted">
          {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
          期望七要素：{dim.expectedRoles.map(r => label('semanticRole', r)).join('、')}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 定义处理逻辑：函数要素，封装可复用行为
function GapCard({ gap }: { gap?: { whyGap: string; needSource: string; related: string } }) {
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!gap) return <Empty text="该视图为数据缺口视图" />
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="error-box"><AlertCircle size={16} /> 数据缺口说明（gap 三件套）</div>
      {/* 界面元素 div：标题 */}
      <div className="card"><div className="card-title">无数据原因</div><div className="text-sm">{gap.whyGap || '—'}</div></div>
      {/* 界面元素 div：标题 */}
      <div className="card"><div className="card-title">需补数据源</div><div className="text-sm">{gap.needSource || '—'}</div></div>
      {/* 界面元素 div：标题 */}
      <div className="card"><div className="card-title">关联视图</div><div className="text-sm mono">{gap.related || '—'}</div></div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
