/** 投影分发器：按 presentation 选择展现形式；含任务维度卡与缺口卡。 */
import { AlertCircle, Network } from 'lucide-react'
import { Empty } from '@/components/ui'
import { label } from '@/lib/labels'
import { MODE_LABEL, type Projection, type GraphData, type StatsData, type TableData,
  type MatrixData, type SequenceData, type TimelineData, type StateData, type ERData } from './shared'
import { StatsView, TableView, MatrixView, SequenceView, TimelineView, StateView, ERView } from './SimpleViews'
import { GraphView } from './GraphView'

export function ProjectionView({ p, code, reload }: {
  p: Projection; code: string; reload: () => void
}) {
  const pres = p.presentation || 'network'
  return (
    <div className="stack">
      <div className="text-sm text-muted">{p.definition}</div>
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <span className="badge badge-info" title={p.presentationBasis}>标准形式：{MODE_LABEL[pres] || p.presentationLabel || pres}</span>
        <span className="badge">{p.coverageLabel}</span>
        {p.isDemo && <span className="badge badge-warn">演示数据</span>}
        {p.instanceCount != null && <span className="badge badge-ok">投影实例 {p.instanceCount}</span>}
        {(p.data as GraphData | null)?.edited && <span className="badge badge-warn">已人工修订</span>}
      </div>
      {p.presentationBasis && <div className="text-xs text-muted">依据：{p.presentationBasis}</div>}
      {p.taskDimension && <TaskDimensionCard dim={p.taskDimension} />}
      {p.data != null && (
        <>
          {pres === 'stats' && <StatsView data={p.data as StatsData} />}
          {pres === 'table' && <TableView data={p.data as TableData} />}
          {pres === 'matrix' && <MatrixView data={p.data as MatrixData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {pres === 'sequence' && <SequenceView data={p.data as SequenceData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {pres === 'timeline' && <TimelineView data={p.data as TimelineData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {pres === 'state' && <StateView data={p.data as StateData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {pres === 'er' && <ERView data={p.data as ERData} code={code} editable={p.editable && !p.isDemo} reload={reload} />}
          {(pres === 'network' || pres === 'org' || pres === 'tree' || pres === 'flow') && (
            <GraphView data={p.data as GraphData} code={code} mode={pres}
              editable={p.editable && !p.isDemo} edits={p.edits} reload={reload} />
          )}
        </>
      )}
      {p.coverage === 'gap' && <GapCard gap={p.gapNotice} />}
    </div>
  )
}

/** 52 视图统一展示任务维度：ART 任务覆盖与期望七要素 */
function TaskDimensionCard({ dim }: {
  dim: NonNullable<Projection['taskDimension']>
}) {
  return (
    <div className="card">
      <div className="card-title"><Network size={13} style={{ verticalAlign: 'middle' }} /> 任务领域维度</div>
      <div className="row" style={{ gap: 12 }}>
        <span className="badge badge-info">任务覆盖 {(dim.taskCoverage * 100).toFixed(0)}%</span>
        <span className="text-sm text-muted">已挂接 {dim.coveredInstances} 个实例 · {dim.taskCodes.length} 个 ART 任务</span>
      </div>
      <div className="progress-track mt-4">
        <div className="progress-fill" style={{ width: `${dim.taskCoverage * 100}%` }} />
      </div>
      {dim.tasks.length > 0 && (
        <div className="row mt-4" style={{ flexWrap: 'wrap', gap: 6 }}>
          {dim.tasks.slice(0, 12).map(t => (
            <span key={t.code} className="badge" title={t.label}>ART {t.code} · L{t.level}</span>
          ))}
          {dim.tasks.length > 12 && <span className="text-xs text-muted">另 {dim.tasks.length - 12} 个</span>}
        </div>
      )}
      {dim.expectedRoles.length > 0 && (
        <div className="text-sm mt-4 text-muted">
          期望七要素：{dim.expectedRoles.map(r => label('semanticRole', r)).join('、')}
        </div>
      )}
    </div>
  )
}

function GapCard({ gap }: { gap?: { whyGap: string; needSource: string; related: string } }) {
  if (!gap) return <Empty text="该视图为数据缺口视图" />
  return (
    <div className="stack">
      <div className="error-box"><AlertCircle size={16} /> 数据缺口说明（gap 三件套）</div>
      <div className="card"><div className="card-title">无数据原因</div><div className="text-sm">{gap.whyGap || '—'}</div></div>
      <div className="card"><div className="card-title">需补数据源</div><div className="text-sm">{gap.needSource || '—'}</div></div>
      <div className="card"><div className="card-title">关联视图</div><div className="text-sm mono">{gap.related || '—'}</div></div>
    </div>
  )
}
