/** DoDAF 标准展示形式的渲染器：统计 / 表格 / 矩阵 / 序列 / 时序 / 状态机 / 实体关系。
 *  图形类视图（矩阵/序列/时序/状态机/ER）的图形元素接入 useViewShapes，可拖动/编辑/增删。 */
// 模块依赖：副作用钩子、组件状态、记忆化计算，供本文件使用
import { useEffect, useMemo, useState } from 'react'
// 模块依赖：import { Grid3x3, Link2, BarChart3, Network, Play, Pause, Da，供本文件使用
import { Grid3x3, Link2, BarChart3, Network, Play, Pause, Database } from 'lucide-react'
// 模块依赖：空态占位，供本文件使用
import { Empty } from '@/components/ui'
// 模块依赖：import { useViewShapes } from '@/components/graphNode/useVie，供本文件使用
import { useViewShapes } from '@/components/graphNode/useViewShapes'
// 模块依赖：import { ViewEditToolbar, ViewEditPanel } from '@/components，供本文件使用
import { ViewEditToolbar, ViewEditPanel } from '@/components/graphNode/ViewEditControls'
// 模块依赖：import NodeDataBinding from '@/components/graphNode/NodeData，供本文件使用
import NodeDataBinding from '@/components/graphNode/NodeDataBinding'
// 模块依赖：import type { BaseNode, BaseEdge } from '@/components/graphN，供本文件使用
import type { BaseNode, BaseEdge } from '@/components/graphNode/useGraphEdits'
// 模块依赖：import type {，供本文件使用
import type {
  // 处理StatsData, TableData, MatrixData, SequenceData, TimelineData, St
  StatsData, TableData, MatrixData, SequenceData, TimelineData, StateData, ERData,
// 处理} from './shared'
} from './shared'

// 定义数据结构 ShapeProps：编码
type ShapeProps = { code?: string; editable?: boolean; reload?: () => void }

// 模块依赖：函数要素、导出，供本文件使用
export function StatsView({ data }: { data: StatsData }) {
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.cards) return <Empty text="暂无统计数据" />
  // 声明 max：数学计算
  const max = Math.max(1, ...data.entityTypeDistribution.map(x => x.value))
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: `repeat(${data.cards.length}, 1fr)` }}>
        {/* 遍历处理：｛data.cards.map((c, i) => <div key=｛i｝ className="card stat-，逐项生成或校验结果 */}
        {data.cards.map((c, i) => <div key={i} className="card stat-card">
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="stat-label">{c.label}</div><div className="stat-value">{c.value}</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>)}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：标题 */}
        <div className="card-title"><BarChart3 size={14} style={{ verticalAlign: 'middle' }} /> 实体类型分布</div>
        {/* 表达式/配置：空态占位，绑定数据与事件 */}
        {data.entityTypeDistribution.length === 0 ? <Empty text="无分布数据" /> :
          // 遍历处理：data.entityTypeDistribution.map(x => (，逐项生成或校验结果
          data.entityTypeDistribution.map(x => (
            // 界面元素 div：名称
            <div key={x.name} className="spread text-sm" style={{ marginBottom: 6 }}>
              {/* 界面元素 span：名称 */}
              <span style={{ width: 110 }}>{x.name}</span>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="progress-track" style={{ flex: 1, margin: '0 10px' }}>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="progress-fill" style={{ width: `${(x.value / max) * 100}%` }} />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className="mono">{x.value}</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          ))}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid grid-2">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">关系类型频次</div>
          {/* 遍历处理：｛data.relationFrequency?.slice(0, 8).map(r => (，逐项生成或校验结果 */}
          {data.relationFrequency?.slice(0, 8).map(r => (
            // 界面元素 div：编码
            <div key={r.code} className="spread text-sm" style={{ padding: '3px 0' }}>
              {/* 界面元素 span：编码 */}
              <span className="mono">{r.code}</span><span>{r.count}</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">七要素覆盖</div>
          {/* 遍历处理：｛data.semanticRoleCoverage?.map(r => (，逐项生成或校验结果 */}
          {data.semanticRoleCoverage?.map(r => (
            // 界面元素 div：角色
            <div key={r.role} className="spread text-sm" style={{ padding: '3px 0' }}>
              {/* 界面元素 span：角色 */}
              <span className="mono">{r.role}</span><span>{r.count}</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出，供本文件使用
export function TableView({ data }: { data: TableData }) {
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.rows) return <Empty text="暂无表格数据" />
  // 条件分支：空态占位，按判定结果选择执行路径
  if (data.rows.length === 0) return <Empty text="该视图暂无投影实例" />
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div style={{ overflow: 'auto', maxHeight: 560 }}>
      {/* 界面元素 table：承载页面结构与交互控件 */}
      <table className="data-table">
        {/* 遍历处理：<thead><tr>｛data.columns.map(c => <th key=｛c｝>｛c｝</th>)｝</tr，逐项生成或校验结果 */}
        <thead><tr>{data.columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
        {/* 遍历处理：<tbody>｛data.rows.map((r, i) => (，逐项生成或校验结果 */}
        <tbody>{data.rows.map((r, i) => (
          // 遍历处理：<tr key={i}>{data.columns.map(c => <td key={c} className={c ，逐项生成或校验结果
          <tr key={i}>{data.columns.map(c => <td key={c} className={c === 'id' ? 'mono' : ''}>
            {/* 表达式/配置：字符串工具，绑定数据与事件 */}
            {r[c] === null || r[c] === undefined ? '—' : String(r[c])}</td>)}</tr>
        // 处理))}</tbody>
        ))}</tbody>
      {/* 界面元素 table：承载页面结构与交互控件 */}
      </table>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、编码，供本文件使用
export function MatrixView({ data, code = '', editable, reload }: { data: MatrixData } & ShapeProps) {
  // 声明 cellBg：保存当前计算或界面状态
  const cellBg = ['var(--color-signal)', 'var(--color-data-primary)', 'var(--color-surface-muted)', 'var(--color-border)']
  // 声明 cellFg：保存当前计算或界面状态
  const cellFg = ['var(--color-accent-on)', 'var(--color-accent-on)', 'var(--color-fg)', 'var(--color-fg-2)']
  // 声明 rows：保存当前计算或界面状态
  const rows = data?.rows || [], cols = data?.cols || [], cells = data?.cells || []
  // 矩阵单元格 + 行/列表头都作为可编辑节点：
  // - 单元格 label=值, size=级别(0-3)，点击切换级别、双击改值
  // - 行头 row:<r> / 列头 col:<c> 双击改名（仅显示层覆盖，单元格数据关联仍用原始 r/c）
  const elements = useMemo<BaseNode[]>(() => [
    // 遍历处理：中文字段标签映射，逐项生成或校验结果
    ...rows.map(r => ({ id: `row:${r}`, label: r, kind: 'rowhead', x: 0, y: 0 })),
    // 遍历处理：中文字段标签映射，逐项生成或校验结果
    ...cols.map(c => ({ id: `col:${c}`, label: c, kind: 'colhead', x: 0, y: 0 })),
    // 遍历处理：...cells.map(c => ({，逐项生成或校验结果
    ...cells.map(c => ({
      // 处理中文字段标签映射
      id: `cell:${c.row}::${c.col}`, label: c.value, kind: 'cell', x: 0, y: 0,
    })),
  // 处理], [rows, cols, cells])
  ], [rows, cols, cells])
  // 声明 S：标题、编码
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W: 100, H: 100, title: '矩阵单元格与表头' })
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 onLocate：保存当前计算或界面状态
    const onLocate = (e: Event) => {
      // 声明 id：保存当前计算或界面状态
      const id = (e as CustomEvent<string>).detail
      // 条件分支：if (id && elements.some(n => n.id === id)) S.setSelected(id)，按判定结果选择执行路径
      if (id && elements.some(n => n.id === id)) S.setSelected(id)
    }
    // 处理事件监听注册、校核验证、浏览器窗口对象
    window.addEventListener('dkg:validation-locate', onLocate)
    // 返回校核验证、浏览器窗口对象，交付给调用方或渲染层
    return () => window.removeEventListener('dkg:validation-locate', onLocate)
  // 处理}, [elements])
  }, [elements])
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.rows || !data.cols) return <Empty text="暂无矩阵数据" />

  // 声明 cellId：保存当前计算或界面状态
  const cellId = (r: string, c: string) => `cell:${r}::${c}`
  // 声明 editedCount：保存当前计算或界面状态
  const editedCount = elements.filter(n => S.isEdited(n.id)).length
  // 表头/单元格选中：打开内联编辑面板（含数据本体绑定），不再用 prompt
  const selectElement = (id: string) => { if (editable) S.setSelected(id) }
  // 声明 selNode：保存当前计算或界面状态
  const selNode = S.selected ? elements.find(n => n.id === S.selected) : null
  // 声明 selIsHeader：保存当前计算或界面状态
  const selIsHeader = !!selNode && (selNode.kind === 'rowhead' || selNode.kind === 'colhead')
  // 声明 boundCount：保存当前计算或界面状态
  const boundCount = elements.filter(n => (n.kind === 'rowhead' || n.kind === 'colhead')).length

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Grid3x3 size={14} style={{ verticalAlign: 'middle' }} /> 矩阵视图（{rows.length}×{cols.length}）</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="text-xs text-muted">{editable ? '点击行/列表头编辑并绑定实例 · 点击单元格切换级别 · 双击编辑值' : '矩阵展示'}</span>
        {/* 表达式/配置：｛editedCount > 0 && <span className="badge badge-warn">｛edit，绑定数据与事件 */}
        {editedCount > 0 && <span className="badge badge-warn">{editedCount} 处已修订</span>}
        {/* 表达式/配置：｛editable && (，绑定数据与事件 */}
        {editable && (
          // 处理<>
          <>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className="btn btn-sm" onClick={S.save}><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/></svg> 保存</button>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className="btn btn-sm" onClick={S.reset}>恢复原始</button>
          {/* 处理</> */}
          </>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div style={{ overflow: 'auto', maxHeight: 560 }}>
        {/* 界面元素 table：承载页面结构与交互控件 */}
        <table className="data-table" style={{ borderCollapse: 'collapse' }}>
          {/* 界面元素 thead：承载页面结构与交互控件 */}
          <thead><tr>
            {/* 界面元素 th：承载页面结构与交互控件 */}
            <th style={{ position: 'sticky', left: 0, background: 'var(--color-surface)', zIndex: 1 }}>{data.rowLabel}＼{data.colLabel}</th>
            {/* 遍历处理：｛cols.map(c => <th key=｛c｝，逐项生成或校验结果 */}
            {cols.map(c => <th key={c}
              className={`${editable ? 'matrix-header-editable' : ''} ${S.selected === `col:${c}` ? 'matrix-header-selected' : ''}`}
              title={editable ? '点击编辑列头并可绑定实例' : undefined}
              onClick={() => selectElement(`col:${c}`)}
              style={{ textAlign: 'center', cursor: editable ? 'pointer' : 'default' }}>
              {/* 表达式/配置：｛S.lab(`col:$｛c｝`, c)｝，绑定数据与事件 */}
              {S.lab(`col:${c}`, c)}
            {/* 界面元素 th：承载页面结构与交互控件 */}
            </th>)}
          {/* 界面元素 tr：承载页面结构与交互控件 */}
          </tr></thead>
          {/* 遍历处理：<tbody>｛rows.map(r => (，逐项生成或校验结果 */}
          <tbody>{rows.map(r => (
            // 界面元素 tr：承载页面结构与交互控件
            <tr key={r}>
              {/* 界面元素 td：承载页面结构与交互控件 */}
              <td style={{ position: 'sticky', left: 0, background: 'var(--color-surface)', zIndex: 1, fontWeight: 600,
                cursor: editable ? 'pointer' : 'default' }}
                className={`${editable ? 'matrix-header-editable' : ''} ${S.selected === `row:${r}` ? 'matrix-header-selected' : ''}`}
                title={editable ? '点击编辑行头并可绑定实例' : undefined}
                onClick={() => selectElement(`row:${r}`)}>
                {/* 表达式/配置：｛S.lab(`row:$｛r｝`, r)｝，绑定数据与事件 */}
                {S.lab(`row:${r}`, r)}
              {/* 界面元素 td：承载页面结构与交互控件 */}
              </td>
              {/* 定义处理逻辑：｛cols.map(c => ｛，封装可复用行为 */}
              {cols.map(c => {
                // 声明 cell：保存当前计算或界面状态
                const cell = cells.find(x => x.row === r && x.col === c)
                // 条件分支：if (!cell) return <td key={c} style={{ textAlign: 'center', ，按判定结果选择执行路径
                if (!cell) return <td key={c} style={{ textAlign: 'center', minWidth: 72 }}>—</td>
                // 声明 id：保存当前计算或界面状态
                const id = cellId(r, c)
                // 声明 lv：保存当前计算或界面状态
                const lv = S.sz(id, cell.level ?? 3)
                // 声明 value：保存当前计算或界面状态
                const value = S.lab(id, cell.value)
                // 返回return (，交付给调用方或渲染层
                return (
                  // 界面元素 td：承载页面结构与交互控件
                  <td key={c}
                    className={editable ? 'matrix-cell-editable' : ''}
                    title={editable ? '点击切换级别，双击编辑值' : undefined}
                    onClick={() => {
                      if (!editable) return
                      S.setSelected(id)
                      S.g.resize(id, (lv + 1) % 4)
                    }}
                    onDoubleClick={() => {
                      if (!editable) return
                      const next = window.prompt('编辑单元格值', value)
                      if (next != null) S.g.rename(id, next.trim() || '—')
                    }}
                    style={{ textAlign: 'center', background: cellBg[lv], color: cellFg[lv],
                      minWidth: 72, fontSize: 12, cursor: editable ? 'pointer' : 'default' }}>
                    {/* 表达式/配置：｛value｝，绑定数据与事件 */}
                    {value}
                  {/* 界面元素 td：承载页面结构与交互控件 */}
                  </td>
                )
              })}
            {/* 界面元素 tr：承载页面结构与交互控件 */}
            </tr>
          // 处理))}</tbody>
          ))}</tbody>
        {/* 界面元素 table：承载页面结构与交互控件 */}
        </table>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row mt-4" style={{ gap: 10, flexWrap: 'wrap' }}>
        {/* 遍历处理：｛['强支撑', '支撑', '一般', '弱'].map((v, i) => (，逐项生成或校验结果 */}
        {['强支撑', '支撑', '一般', '弱'].map((v, i) => (
          // 界面元素 span：承载页面结构与交互控件
          <span key={v} className="row" style={{ gap: 4 }}>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span style={{ width: 12, height: 12, display: 'inline-block', borderRadius: 2, background: cellBg[i] }} />
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-xs text-muted">{v}</span>
          {/* 界面元素 span：承载页面结构与交互控件 */}
          </span>
        ))}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛editable && selNode && (，绑定数据与事件 */}
      {editable && selNode && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="card mt-4" style={{ borderColor: 'var(--color-accent)' }}>
          {/* 界面元素 div：标题 */}
          <div className="card-title spread">
            {/* 界面元素 span：中文字段标签映射 */}
            <span><Database size={14} style={{ verticalAlign: 'middle' }} /> 编辑{selIsHeader ? (selNode.kind === 'rowhead' ? '行表头' : '列表头') : '单元格'}：{S.lab(selNode.id, selNode.label)}</span>
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button className="btn btn-sm" onClick={() => S.setSelected(null)}>关闭</button>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ maxWidth: 420 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">显示名称（保存后生效）</label>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row">
              {/* 界面元素 input：中文字段标签映射 */}
              <input className="input" value={S.lab(selNode.id, selNode.label)}
                onChange={e => S.g.rename(selNode.id, e.target.value)} />
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：｛selIsHeader && (，绑定数据与事件 */}
          {selIsHeader && (
            // 界面元素 NodeDataBinding：承载页面结构与交互控件
            <NodeDataBinding
              viewCode={code}
              nodeId={selNode.id}
              labelEn={S.g.labelEns[selNode.id]}
              definition={S.g.definitions[selNode.id]}
              onSetLabelEn={v => S.g.setLabelEn(selNode.id, v)}
              onSetDefinition={v => S.g.setDefinition(selNode.id, v)}
            />
          )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="text-xs text-muted" style={{ marginTop: 8 }}>
            {/* 表达式/配置：｛selIsHeader，绑定数据与事件 */}
            {selIsHeader
              // 处理? '绑定到实例后，改名称/英文名/定义将同步回写知识库；未绑定则仅改显示层。共 ' + boundCount + ' 个表头可
              ? '绑定到实例后，改名称/英文名/定义将同步回写知识库；未绑定则仅改显示层。共 ' + boundCount + ' 个表头可绑定。'
              // 处理: '单元格点击切换支撑级别，双击可改值。'}
              : '单元格点击切换支撑级别，双击可改值。'}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、编码，供本文件使用
export function SequenceView({ data, code = '', editable, reload }: { data: SequenceData } & ShapeProps) {
  // 组件状态：状态变化触发界面重绘
  const [playing, setPlaying] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [started, setStarted] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [step, setStep] = useState(0)
  // 声明 lanes：保存当前计算或界面状态
  const lanes = data?.lifelines || []
  // 声明 messages：保存当前计算或界面状态
  const messages = data?.messages || []
  // 声明 W：数学计算
  const W = 640, headH = 46, rowH = 42, laneW = W / Math.max(1, lanes.length)
  // 声明 H：保存当前计算或界面状态
  const H = headH + messages.length * rowH + 24
  // 生命线作为可拖动节点（x 可调），消息标签作为可编辑节点（label 可改）
  const elements = useMemo<BaseNode[]>(() => [
    // 遍历处理：中文字段标签映射，逐项生成或校验结果
    ...lanes.map((l, i) => ({ id: `lane:${l}`, label: l, kind: 'lifeline', x: i * laneW + laneW / 2, y: 21 })),
    // 遍历处理：中文字段标签映射，逐项生成或校验结果
    ...messages.map(m => ({ id: `msg:${m.id}`, label: m.label, kind: 'message', x: 0, y: 0 })),
  // 处理], [lanes, messages, laneW])
  ], [lanes, messages, laneW])
  // 声明 S：标题、编码
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W, H, title: '序列元素' })
  // 声明 maxStep：保存当前计算或界面状态
  const maxStep = messages.length
  // 声明 shown：保存当前计算或界面状态
  const shown = started ? (step % (maxStep + 1)) : maxStep
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 条件分支：if (!playing) return，按判定结果选择执行路径
    if (!playing) return
    // 声明 t：浏览器窗口对象
    const t = window.setInterval(() => setStep(s => (s + 1) % (maxStep + 1)), 1100)
    // 返回浏览器窗口对象，交付给调用方或渲染层
    return () => window.clearInterval(t)
  // 处理}, [playing, maxStep])
  }, [playing, maxStep])
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.lifelines || !data.messages) return <Empty text="暂无序列图数据" />

  // 声明 xOf：名称
  const xOf = (name: string) => {
    // 声明 p：名称
    const p = S.g.positions[`lane:${name}`]
    // 返回名称，交付给调用方或渲染层
    return p ? p.x : lanes.indexOf(name) * laneW + laneW / 2
  }
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Link2 size={14} style={{ verticalAlign: 'middle' }} /> 序列图 / 事件追踪（{messages.length} 条消息）</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        {/* 定义处理逻辑：<button className="btn btn-sm" onClick=｛() => ｛ setStarted(t，封装可复用行为 */}
        <button className="btn btn-sm" onClick={() => { setStarted(true); setPlaying(v => !v) }}>
          {/* 表达式/配置：｛playing ? <Pause size=｛13｝ /> : <Play size=｛13｝ />｝｛playing，绑定数据与事件 */}
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停' : '播放流转'}
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 定义处理逻辑：｛!playing && <button className="btn btn-sm" onClick=｛() => ｛，封装可复用行为 */}
        {!playing && <button className="btn btn-sm" onClick={() => { setStarted(true); setStep(s => (s + 1) % (maxStep + 1)) }}>下一步</button>}
        {/* 定义处理逻辑：｛started && <button className="btn btn-sm" onClick=｛() => ｛ ，封装可复用行为 */}
        {started && <button className="btn btn-sm" onClick={() => { setStarted(false); setPlaying(false); setStep(0) }}>显示全部</button>}
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="badge badge-ok">步骤 {shown}/{maxStep}</span>
        {/* 表达式/配置：｛data.note && <span className="text-xs text-muted">｛data.not，绑定数据与事件 */}
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
        {/* 界面元素 ViewEditToolbar：中文字段标签映射 */}
        <ViewEditToolbar S={S} label="序列元素" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div style={{ overflow: 'auto' }}>
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {/* 定义处理逻辑：｛lanes.map((l) => ｛，封装可复用行为 */}
          {lanes.map((l) => {
            // 声明 p：保存当前计算或界面状态
            const p = S.g.positions[`lane:${l}`] || { x: lanes.indexOf(l) * laneW + laneW / 2, y: 21 }
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={l}>
                {/* 界面元素 rect：承载页面结构与交互控件 */}
                <rect x={p.x - laneW / 2 + 4} y={6} width={laneW - 8} height={30} rx={4}
                  fill={S.col(`lane:${l}`, 'var(--color-data-primary)')} {...S.nodeId(`lane:${l}`)}
                  onDoubleClick={() => {
                    if (!S.editMode) return
                    S.setSelected(`lane:${l}`)
                    const next = window.prompt('重命名生命线', S.lab(`lane:${l}`, l))
                    if (next != null && next.trim()) S.g.rename(`lane:${l}`, next.trim())
                  }} />
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={p.x} y={25} textAnchor="middle" fontSize="10" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(`lane:${l}`, l).slice(0, 8)}</text>
                {/* 界面元素 line：承载页面结构与交互控件 */}
                <line x1={p.x} y1={36} x2={p.x} y2={H - 8}
                  stroke="var(--color-border-strong)" strokeDasharray="4 4" opacity={0.7} />
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
          {/* 定义处理逻辑：｛messages.slice(0, shown).map((m, i) => ｛，封装可复用行为 */}
          {messages.slice(0, shown).map((m, i) => {
            // 声明 y：保存当前计算或界面状态
            const y = headH + i * rowH
            // 声明 x1：保存当前计算或界面状态
            const x1 = xOf(m.from), x2 = xOf(m.to)
            // 声明 left：数学计算
            const left = Math.min(x1, x2)
            // 声明 dir：保存当前计算或界面状态
            const dir = x2 >= x1 ? 1 : -1
            // 声明 midId：保存当前计算或界面状态
            const midId = `msg:${m.id}`
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={m.id}>
                {/* 界面元素 line：承载页面结构与交互控件 */}
                <line x1={x1} y1={y} x2={x2} y2={y} stroke="var(--color-signal)" strokeWidth={1.8}
                  strokeDasharray={m.kind === 'dashed' ? '5 3' : undefined} />
                {/* 界面元素 polygon：承载页面结构与交互控件 */}
                <polygon points={`${x2},${y} ${x2 - dir * 8},${y - 4} ${x2 - dir * 8},${y + 4}`}
                  fill="var(--color-signal)" />
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={(x1 + x2) / 2} y={y - 7} textAnchor="middle" fontSize="9" fill="var(--color-fg)"
                  {...S.nodeId(midId)} onDoubleClick={() => {
                    if (!S.editMode) return
                    S.setSelected(midId)
                    const next = window.prompt('编辑消息', S.lab(midId, m.label))
                    if (next != null) S.g.rename(midId, next.trim())
                  }}>{S.lab(midId, m.label)}</text>
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={left + 2} y={y + 12} fontSize="8" fill="var(--color-fg-2)" pointerEvents="none">{m.time}</text>
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        </svg>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：标题，绑定数据与事件 */}
      {S.editMode && <ViewEditPanel S={S} title="序列元素编辑" />}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、编码，供本文件使用
export function TimelineView({ data, code = '', editable, reload }: { data: TimelineData } & ShapeProps) {
  // 声明 W：保存当前计算或界面状态
  const W = 680, labelW = 96, rowH = 40, headH = 30, top = 44
  // 声明 scaleW：保存当前计算或界面状态
  const scaleW = W - labelW - 16
  // 声明 lanes：数据条目
  const lanes = data?.lanes || [], items = data?.items || [], milestones = data?.milestones || []
  // 声明 scaleMax：保存当前计算或界面状态
  const scaleMax = data?.scaleMax || 10
  // 声明 H：保存当前计算或界面状态
  const H = top + lanes.length * rowH + 40
  // 声明 xOf：保存当前计算或界面状态
  const xOf = (t: number) => labelW + (t / scaleMax) * scaleW
  // 声明 colors：保存当前计算或界面状态
  const colors = ['var(--color-data-primary)', 'var(--color-signal)', 'var(--color-accent)', 'var(--color-data-secondary)']
  // 阶段条目作为可拖动节点：x=条中心，双击改标签；里程碑也可拖动
  const elements = useMemo<BaseNode[]>(() => [
    // 定义处理逻辑：数据条目，封装可复用行为
    ...items.map((it, i) => {
      // 声明 li：数学计算
      const li = Math.max(0, lanes.indexOf(it.lane))
      // 返回中文字段标签映射，交付给调用方或渲染层
      return { id: `item:${i}:${it.lane}:${it.start}`, label: it.label, kind: 'item',
        // 处理x: xOf((it.start + it.end) / 2), y: top + li * rowH + rowH / 2 -
        x: xOf((it.start + it.end) / 2), y: top + li * rowH + rowH / 2 - 4 }
    }),
    // 遍历处理：中文字段标签映射，逐项生成或校验结果
    ...milestones.map((m, i) => ({ id: `mile:${i}:${m.at}`, label: m.label, kind: 'milestone', x: xOf(m.at), y: H - 12 })),
  // 处理数据条目
  ], [items, milestones, lanes, scaleMax])
  // 声明 S：标题、编码
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations: [], W, H, title: '时序元素' })
  // 条件分支：数据条目、空态占位，按判定结果选择执行路径
  if (!data?.lanes || !data.items) return <Empty text="暂无时序图数据" />

  // 用拖动后的中心 x 反算条目起点（保持时长）
  const itemX = (it: typeof items[number], i: number) => {
    // 声明 id：保存当前计算或界面状态
    const id = `item:${i}:${it.lane}:${it.start}`
    // 声明 p：保存当前计算或界面状态
    const p = S.g.positions[id]
    // 声明 center：保存当前计算或界面状态
    const center = p ? p.x : xOf((it.start + it.end) / 2)
    // 返回数学计算，交付给调用方或渲染层
    return center - Math.max(10, xOf(it.end) - xOf(it.start)) / 2
  }
  // 声明 mileX：保存当前计算或界面状态
  const mileX = (m: typeof milestones[number], i: number) => {
    // 声明 id：保存当前计算或界面状态
    const id = `mile:${i}:${m.at}`
    // 返回return S.g.positions[id]?.x ?? xOf(m.at)，交付给调用方或渲染层
    return S.g.positions[id]?.x ?? xOf(m.at)
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><BarChart3 size={14} style={{ verticalAlign: 'middle' }} /> 时序图 / 阶段进度（{lanes.length} 条泳道）</div>
      {/* 表达式/配置：｛data.note && <div className="text-xs text-muted mb-4">｛data，绑定数据与事件 */}
      {data.note && <div className="text-xs text-muted mb-4">{data.note}</div>}
      {/* 界面元素 div：中文字段标签映射 */}
      <div className="row" style={{ gap: 8, marginBottom: 8 }}><ViewEditToolbar S={S} label="时序元素" /></div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div style={{ overflow: 'auto' }}>
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {/* 表达式/配置：数组工具，绑定数据与事件 */}
          {Array.from({ length: scaleMax + 1 }, (_, t) => (
            // 界面元素 g：承载页面结构与交互控件
            <g key={t}>
              {/* 界面元素 line：承载页面结构与交互控件 */}
              <line x1={xOf(t)} y1={headH} x2={xOf(t)} y2={H - 30} stroke="var(--color-border)" opacity={0.5} />
              {/* 界面元素 text：承载页面结构与交互控件 */}
              <text x={xOf(t)} y={headH - 6} textAnchor="middle" fontSize="9" fill="var(--color-fg-2)">T+{t}</text>
            {/* 界面元素 g：承载页面结构与交互控件 */}
            </g>
          ))}
          {/* 定义处理逻辑：｛lanes.map((lane, li) => ｛，封装可复用行为 */}
          {lanes.map((lane, li) => {
            // 声明 y：保存当前计算或界面状态
            const y = top + li * rowH
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={lane}>
                {/* 界面元素 rect：承载页面结构与交互控件 */}
                <rect x={2} y={y} width={labelW - 8} height={rowH - 8} rx={3} fill="var(--color-surface)" />
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={8} y={y + 18} fontSize="10" fill="var(--color-fg)">{lane}</text>
                {/* 界面元素 line：承载页面结构与交互控件 */}
                <line x1={labelW} y1={y + rowH / 2 - 4} x2={W - 12} y2={y + rowH / 2 - 4}
                  stroke="var(--color-border)" opacity={0.4} />
                {/* 定义处理逻辑：数据条目，封装可复用行为 */}
                {items.filter(it => it.lane === lane).map((it, k) => {
                  // 声明 rawIndex：数据条目
                  const rawIndex = items.indexOf(it)
                  // 声明 id：保存当前计算或界面状态
                  const id = `item:${rawIndex}:${it.lane}:${it.start}`
                  // 声明 x0：保存当前计算或界面状态
                  const x0 = itemX(it, rawIndex)
                  // 声明 w：数学计算
                  const w = Math.max(10, xOf(it.end) - xOf(it.start))
                  // 返回return (，交付给调用方或渲染层
                  return (
                    // 定义处理逻辑：<g key={k} {...S.nodeId(id)} onDoubleClick={() => {，封装可复用行为
                    <g key={k} {...S.nodeId(id)} onDoubleClick={() => {
                      if (!S.editMode) return
                      S.setSelected(id)
                      const next = window.prompt('编辑阶段名称', S.lab(id, it.label))
                      if (next != null) S.g.rename(id, next.trim())
                    }}>
                      {/* 界面元素 rect：承载页面结构与交互控件 */}
                      <rect x={x0} y={y + 2} width={w} height={rowH - 12} rx={4}
                        fill={S.col(id, colors[li % colors.length])}
                        opacity={0.88} stroke={S.selected === id ? 'var(--color-signal)' : 'none'} strokeWidth={2} />
                      {/* 界面元素 text：中文字段标签映射 */}
                      <text x={x0 + 4} y={y + 16} fontSize="8" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(id, it.label).slice(0, 12)}</text>
                    {/* 界面元素 g：承载页面结构与交互控件 */}
                    </g>
                  )
                })}
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
          {/* 定义处理逻辑：｛milestones.map((m, i) => ｛，封装可复用行为 */}
          {milestones.map((m, i) => {
            // 声明 mx：保存当前计算或界面状态
            const mx = mileX(m, i)
            // 声明 id：保存当前计算或界面状态
            const id = `mile:${i}:${m.at}`
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={i} {...S.nodeId(id)}>
                {/* 界面元素 line：承载页面结构与交互控件 */}
                <line x1={mx} y1={headH} x2={mx} y2={H - 26}
                  stroke="var(--color-signal)" strokeWidth={1.6} strokeDasharray="3 3" />
                {/* 界面元素 polygon：承载页面结构与交互控件 */}
                <polygon points={`${mx},${headH} ${mx - 5},${headH - 8} ${mx + 5},${headH - 8}`}
                  fill="var(--color-signal)" />
                {/* 界面元素 text：中文字段标签映射 */}
                <text x={mx + 6} y={H - 10} fontSize="9" fill="var(--color-signal)" pointerEvents="none">{S.lab(id, m.label)}</text>
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        </svg>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：标题，绑定数据与事件 */}
      {S.editMode && <ViewEditPanel S={S} title="时序元素编辑" />}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、编码，供本文件使用
export function StateView({ data, code = '', editable, reload }: { data: StateData } & ShapeProps) {
  // 组件状态：状态变化触发界面重绘
  const [playing, setPlaying] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [step, setStep] = useState(0)
  // 声明 W：保存当前计算或界面状态
  const W = 640, H = 300
  // 声明 states：保存当前计算或界面状态
  const states = data?.states || []
  // 声明 trs：保存当前计算或界面状态
  const trs = data?.transitions || []
  // 声明 elements：记忆化计算
  const elements = useMemo<BaseNode[]>(() => states.map((s, i) => {
    // 声明 a：数学计算
    const a = (i / Math.max(1, states.length)) * Math.PI * 2 - Math.PI / 2
    // 返回中文字段标签映射，交付给调用方或渲染层
    return { id: `s:${s.id}`, label: s.label, kind: s.initial ? 'initial' : s.final ? 'final' : 'state',
      // 处理数学计算
      x: W / 2 + Math.cos(a) * 210, y: H / 2 + Math.sin(a) * 110 }
  // 处理}), [states])
  }), [states])
  // 声明 relations：记忆化计算
  const relations = useMemo<BaseEdge[]>(() => trs.map(t => ({
    // 处理关系
    source: `s:${t.from}`, target: `s:${t.to}`, relation: t.event, type: 'transition',
  // 处理})), [trs])
  })), [trs])
  // 声明 S：标题、编码
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations, W, H, title: '状态节点' })
  // 声明 activeTo：保存当前计算或界面状态
  const activeTo = playing || step > 0 ? trs[(step - 1 + trs.length) % trs.length]?.to : null
  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 条件分支：if (!playing) return，按判定结果选择执行路径
    if (!playing) return
    // 声明 t：浏览器窗口对象
    const t = window.setInterval(() => setStep(s => (s + 1) % (trs.length + 1)), 1100)
    // 返回浏览器窗口对象，交付给调用方或渲染层
    return () => window.clearInterval(t)
  // 处理}, [playing, trs.length])
  }, [playing, trs.length])
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.states || !data.transitions) return <Empty text="暂无状态机数据" />

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 状态机图（{states.length} 状态 / {trs.length} 转换）</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className="btn btn-sm" onClick={() => setPlaying(v => !v)}>
          {/* 表达式/配置：｛playing ? <Pause size=｛13｝ /> : <Play size=｛13｝ />｝｛playing，绑定数据与事件 */}
          {playing ? <Pause size={13} /> : <Play size={13} />}{playing ? '暂停流转' : '播放流转'}
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 表达式/配置：｛!playing && <button className="btn btn-sm" onClick=｛() => s，绑定数据与事件 */}
        {!playing && <button className="btn btn-sm" onClick={() => setStep(s => (s + 1) % (trs.length + 1))}>触发事件</button>}
        {/* 表达式/配置：｛data.note && <span className="text-xs text-muted">｛data.not，绑定数据与事件 */}
        {data.note && <span className="text-xs text-muted">{data.note}</span>}
        {/* 界面元素 ViewEditToolbar：中文字段标签映射 */}
        <ViewEditToolbar S={S} label="状态节点" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 svg：承载页面结构与交互控件 */}
      <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
        {/* 定义处理逻辑：｛S.g.edges.map((l, i) => ｛，封装可复用行为 */}
        {S.g.edges.map((l, i) => {
          // 声明 s：保存当前计算或界面状态
          const s = S.g.positions[l.source], e = S.g.positions[l.target]
          // 条件分支：if (!s || !e) return null，按判定结果选择执行路径
          if (!s || !e) return null
          // 声明 active：保存当前计算或界面状态
          const active = activeTo === l.target.replace(/^s:/, '')
          // 声明 mx：保存当前计算或界面状态
          const mx = (s.x + e.x) / 2, my = (s.y + e.y) / 2
          // 返回return (，交付给调用方或渲染层
          return (
            // 界面元素 g：承载页面结构与交互控件
            <g key={i}>
              {/* 界面元素 line：承载页面结构与交互控件 */}
              <line x1={s.x} y1={s.y} x2={e.x} y2={e.y}
                stroke={active ? 'var(--color-signal)' : l.manual ? 'var(--color-accent)' : 'var(--color-border-strong)'}
                strokeWidth={active ? 2.6 : 1.3} opacity={active ? 1 : 0.55}
                strokeDasharray={l.manual ? '4 3' : undefined} />
              {/* 界面元素 text：承载页面结构与交互控件 */}
              <text x={mx} y={my - 4} textAnchor="middle" fontSize="8"
                fill={active ? 'var(--color-signal)' : 'var(--color-fg-2)'}>{l.relation}</text>
            {/* 界面元素 g：承载页面结构与交互控件 */}
            </g>
          )
        })}
        {/* 定义处理逻辑：｛S.g.nodes.map(n => ｛，封装可复用行为 */}
        {S.g.nodes.map(n => {
          // 声明 p：保存当前计算或界面状态
          const p = S.g.positions[n.id] || { x: W / 2, y: H / 2 }
          // 声明 sid：保存当前计算或界面状态
          const sid = n.id.replace(/^s:/, '')
          // 声明 src：保存当前计算或界面状态
          const src = states.find(s => s.id === sid)
          // 声明 active：保存当前计算或界面状态
          const active = activeTo === sid
          // 声明 fill：保存当前计算或界面状态
          const fill = active ? 'var(--color-signal)' : S.col(n.id, 'var(--color-data-primary)')
          // 返回return (，交付给调用方或渲染层
          return (
            // 定义处理逻辑：<g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {，封装可复用行为
            <g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {
              if (!S.editMode) return
              S.setSelected(n.id)
              const next = window.prompt('重命名状态', S.lab(n.id, n.label))
              if (next != null && next.trim()) S.g.rename(n.id, next.trim())
            }}>
              {/* 界面元素 circle：承载页面结构与交互控件 */}
              <circle cx={p.x} cy={p.y} r={S.sz(n.id, 21)} fill={fill}
                stroke={src?.initial ? 'var(--color-accent)' : src?.final ? 'var(--color-fg)' : S.selected === n.id ? 'var(--color-signal)' : 'none'}
                strokeWidth={src?.initial || src?.final || S.selected === n.id ? 2.5 : 0}
                opacity={0.96} />
              {/* 界面元素 text：中文字段标签映射 */}
              <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="10" fill="var(--color-accent-on)" pointerEvents="none">{S.lab(n.id, n.label).slice(0, 7)}</text>
            {/* 界面元素 g：承载页面结构与交互控件 */}
            </g>
          )
        })}
      {/* 界面元素 svg：承载页面结构与交互控件 */}
      </svg>
      {/* 表达式/配置：标题，绑定数据与事件 */}
      {S.editMode && <ViewEditPanel S={S} title="状态节点编辑" />}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、编码，供本文件使用
export function ERView({ data, code = '', editable, reload }: { data: ERData } & ShapeProps) {
  // 声明 W：保存当前计算或界面状态
  const W = 680, H = 380
  // 声明 entities：保存当前计算或界面状态
  const entities = data?.entities || []
  // 声明 rels：保存当前计算或界面状态
  const rels = data?.relations || []
  // 声明 elements：记忆化计算
  const elements = useMemo<BaseNode[]>(() => entities.map((e, i) => ({
    // 处理实体要素、中文字段标签映射
    id: `e:${e.id}`, label: e.label, kind: 'entity',
    // 处理数学计算
    x: 150 + (i % 3) * 220, y: 90 + Math.floor(i / 3) * 190,
  // 处理})), [entities])
  })), [entities])
  // 声明 relations：记忆化计算
  const relations = useMemo<BaseEdge[]>(() => rels.map(r => ({
    // 处理关系、中文字段标签映射
    source: `e:${r.from}`, target: `e:${r.to}`, relation: `${r.label} ${r.cardinality}`, type: 'relation',
  // 处理})), [rels])
  })), [rels])
  // 声明 S：标题、编码
  const S = useViewShapes({ code, enabled: !!editable, reload, elements, relations, W, H, title: '实体节点' })
  // 条件分支：空态占位，按判定结果选择执行路径
  if (!data?.entities || !data.relations) return <Empty text="暂无实体关系图数据" />

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="card">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Network size={14} style={{ verticalAlign: 'middle' }} /> 实体关系图（{entities.length} 实体 / {rels.length} 关系）</div>
      {/* 界面元素 div：中文字段标签映射 */}
      <div className="row" style={{ gap: 8, marginBottom: 8 }}><ViewEditToolbar S={S} label="实体节点" /></div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div style={{ overflow: 'auto' }}>
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        <svg viewBox={`0 0 ${W} ${H}`} {...S.svgProps()} style={{ width: '100%', background: 'var(--color-surface-muted)', borderRadius: 'var(--radius-md)', touchAction: 'none', cursor: S.editMode ? (S.nodeDrag.draggingId ? 'grabbing' : 'grab') : 'default' }}>
          {/* 定义处理逻辑：｛S.g.edges.map((l, i) => ｛，封装可复用行为 */}
          {S.g.edges.map((l, i) => {
            // 声明 s：保存当前计算或界面状态
            const s = S.g.positions[l.source], e = S.g.positions[l.target]
            // 条件分支：if (!s || !e) return null，按判定结果选择执行路径
            if (!s || !e) return null
            // 返回return (，交付给调用方或渲染层
            return (
              // 界面元素 g：承载页面结构与交互控件
              <g key={i}>
                {/* 界面元素 line：承载页面结构与交互控件 */}
                <line x1={s.x} y1={s.y} x2={e.x} y2={e.y}
                  stroke={l.manual ? 'var(--color-accent)' : 'var(--color-signal)'} strokeWidth={1.6} opacity={0.8}
                  strokeDasharray={l.manual ? '4 3' : undefined} />
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={(s.x + e.x) / 2} y={(s.y + e.y) / 2 - 4} textAnchor="middle" fontSize="8"
                  fill="var(--color-signal)">{l.relation}</text>
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
          {/* 定义处理逻辑：｛S.g.nodes.map(n => ｛，封装可复用行为 */}
          {S.g.nodes.map(n => {
            // 声明 p：保存当前计算或界面状态
            const p = S.g.positions[n.id] || { x: W / 2, y: H / 2 }
            // 声明 eid：保存当前计算或界面状态
            const eid = n.id.replace(/^e:/, '')
            // 声明 src：保存当前计算或界面状态
            const src = entities.find(e => e.id === eid)
            // 声明 h：保存当前计算或界面状态
            const h = 26 + (src?.attrs.length || 0) * 16
            // 声明 x0：保存当前计算或界面状态
            const x0 = p.x - 60, y0 = p.y - h / 2
            // 返回return (，交付给调用方或渲染层
            return (
              // 定义处理逻辑：<g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {，封装可复用行为
              <g key={n.id} {...S.nodeId(n.id)} onDoubleClick={() => {
                if (!S.editMode) return
                S.setSelected(n.id)
                const next = window.prompt('重命名实体', S.lab(n.id, n.label))
                if (next != null && next.trim()) S.g.rename(n.id, next.trim())
              }}>
                {/* 界面元素 rect：承载页面结构与交互控件 */}
                <rect x={x0} y={y0} width={120} height={h} rx={4}
                  fill={S.col(n.id, 'var(--color-surface)')} stroke={S.selected === n.id ? 'var(--color-signal)' : 'var(--color-data-primary)'} strokeWidth={S.selected === n.id ? 2.5 : 1.5} />
                {/* 界面元素 rect：承载页面结构与交互控件 */}
                <rect x={x0} y={y0} width={120} height={24} rx={4} fill="var(--color-data-primary)" />
                {/* 界面元素 text：承载页面结构与交互控件 */}
                <text x={p.x} y={y0 + 16} textAnchor="middle" fontSize="10" fontWeight={600}
                  fill="var(--color-accent-on)" pointerEvents="none">{S.lab(n.id, n.label).slice(0, 9)}</text>
                {/* 遍历处理：｛(src?.attrs || []).map((a, k) => (，逐项生成或校验结果 */}
                {(src?.attrs || []).map((a, k) => (
                  // 界面元素 text：承载页面结构与交互控件
                  <text key={k} x={x0 + 8} y={y0 + 40 + k * 16} fontSize="9" pointerEvents="none"
                    fill={a.pk ? 'var(--color-signal)' : 'var(--color-fg)'}>
                    {/* 表达式/配置：名称，绑定数据与事件 */}
                    {a.pk ? '◆ ' : '· '}{a.name} : {a.type}
                  {/* 界面元素 text：承载页面结构与交互控件 */}
                  </text>
                ))}
              {/* 界面元素 g：承载页面结构与交互控件 */}
              </g>
            )
          })}
        {/* 界面元素 svg：承载页面结构与交互控件 */}
        </svg>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：标题，绑定数据与事件 */}
      {S.editMode && <ViewEditPanel S={S} title="实体关系编辑" />}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
