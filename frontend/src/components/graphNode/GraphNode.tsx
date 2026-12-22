/** 通用图节点组件：立体球体 + 可拖动/选中/编辑。
 *  视图与语义网共用，作为"可移动、可编辑的灵活组件"。
 *  结构约束：主圆必须是第一个 <circle>（E2E 依赖其 cx/点击/boundingBox），
 *  投影与轨道环用 <ellipse>，避免污染 circle 计数。 */
// 模块依赖：import type { ReactNode } from 'react'，供本文件使用
import type { ReactNode } from 'react'

// 模块依赖：导出，供本文件使用
export type NodeVisual = {
  // 处理id: string
  id: string
  // 处理中文字段标签映射
  label: string
  // 处理x: number
  x: number
  // 处理y: number
  y: number
  // 处理r: number
  r: number
  // 处理color: string
  color: string
  // 处理kind?: string
  kind?: string
  // 处理selected?: boolean
  selected?: boolean
  // 处理active?: boolean
  active?: boolean
  // 处理dimmed?: boolean
  dimmed?: boolean
  // 处理manual?: boolean
  manual?: boolean
  // 处理状态
  status?: 'conflicted' | 'approved' | 'warning'
  // 处理labelPos?: 'above' | 'center' | 'right'
  labelPos?: 'above' | 'center' | 'right'
  // 处理showLabel?: boolean
  showLabel?: boolean
  // 处理labelColor?: string
  labelColor?: string
}

// 模块依赖：函数要素、导出、节点，供本文件使用
export default function GraphNode({ node, onDoubleClick }: {
  // 处理节点
  node: NodeVisual
  // 处理onDoubleClick?: (id: string) => void
  onDoubleClick?: (id: string) => void
}) {
  // 处理状态、中文字段标签映射
  const { id, label, x, y, r, color, selected, active, dimmed, manual, status,
    // 处理节点
    labelPos = 'above', showLabel = true, labelColor = 'var(--color-fg-2)' } = node
  // 声明 opacity：保存当前计算或界面状态
  const opacity = dimmed ? 0.24 : 1
  // 密集小节点（实例/术语）过多时球体高光叠加会过曝成白斑，仅较大节点启用完整立体细节
  const rich = r >= 6 || !!selected || !!active
  // 处理let labelEl: ReactNode = null
  let labelEl: ReactNode = null
  // 条件分支：if (showLabel) {，按判定结果选择执行路径
  if (showLabel) {
    // 条件分支：if (labelPos === 'center') {，按判定结果选择执行路径
    if (labelPos === 'center') {
      // 处理数学计算
      labelEl = <text x={x} y={y + 3} textAnchor="middle" fontSize={Math.max(7, r * 0.6)}
        fill="var(--color-accent-on)" pointerEvents="none" fontWeight="600">{label.slice(0, 6)}</text>
    // 处理} else if (labelPos === 'right') {
    } else if (labelPos === 'right') {
      // 处理labelEl = <text x={x + r + 5} y={y + 3} fontSize="10" fill={labe
      labelEl = <text x={x + r + 5} y={y + 3} fontSize="10" fill={labelColor}
        pointerEvents="none">{label}</text>
    // 处理} else {
    } else {
      // 处理labelEl = <text x={x} y={y - r - 6} textAnchor="middle" fontSize
      labelEl = <text x={x} y={y - r - 6} textAnchor="middle" fontSize="10" fill={labelColor}
        pointerEvents="none">{label.length > 14 ? label.slice(0, 14) + '…' : label}</text>
    }
  }
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 g：图谱、节点
    <g data-node-id={id} className={`graph-node${selected ? ' selected' : ''}${active ? ' active' : ''}`}
      onDoubleClick={e => { e.stopPropagation(); onDoubleClick?.(id) }} /* 调用 stopPropagation：执行对应业务步骤 */
      style={{ cursor: 'inherit', opacity }}>
      {/* 界面元素 title：标题、中文字段标签映射 */}
      <title>{label}</title>

      {/* 地面投影：制造悬浮高度感 */}
      <ellipse cx={x} cy={y + r * 0.82} rx={r * 0.92} ry={r * 0.34}
        fill="#000" opacity="0.34" pointerEvents="none" />

      {/* 外发光（选中/活跃）：置于主圆之后，不影响 first circle */}
      {active && <circle cx={x} cy={y} r={r + 7} fill="none"
        stroke="var(--color-signal)" strokeWidth="2.4" opacity="0.9" /* 调用 var：执行对应业务步骤 */
        filter="url(#kg-glow)" pointerEvents="none" />}
      {/* 表达式/配置：｛selected && <circle cx=｛x｝ cy=｛y｝ r=｛r + 4｝ fill="none"，绑定数据与事件 */}
      {selected && <circle cx={x} cy={y} r={r + 4} fill="none"
        stroke="var(--color-fg)" strokeWidth="1.4" opacity="0.85" /* 调用 var：执行对应业务步骤 */
        filter="url(#kg-glow)" pointerEvents="none" />}

      {/* 主圆：第一个 <circle>，语义色为球体基色 */}
      <circle cx={x} cy={y} r={r} fill={color}
        stroke={manual ? 'var(--color-warn)' : 'none'} /* 调用 var：执行对应业务步骤 */
        strokeWidth={manual ? 1.6 : 0} />

      {/* 生命周期状态环：冲突红色脉冲 / 已批准青色 / 待处理琥珀色 */}
      {status && <circle className={`kg-status-ring kg-status-${status}`} cx={x} cy={y}
        r={r + 2.4} fill="none" strokeWidth="1.3" pointerEvents="none" />}

      {/* 球体明暗叠加：左上高光 → 右下暗边，形成立体球感（仅较大节点，避免密集区过曝） */}
      {rich && <circle cx={x} cy={y} r={r} fill="url(#kg-sphere)" pointerEvents="none" />}

      {/* 顶部高光点 */}
      {rich && <ellipse cx={x - r * 0.3} cy={y - r * 0.34} rx={r * 0.3} ry={r * 0.2}
        fill="url(#kg-spec)" pointerEvents="none" />}

      {/* 内环：科技感描边 */}
      {rich && <circle cx={x} cy={y} r={r * 0.66} fill="none" stroke={color}
        strokeWidth="0.7" opacity="0.45" pointerEvents="none" />}

      {/* 轨道环：选中/活跃时的旋转"土星环" */}
      {(selected || active) && (
        // 界面元素 ellipse：承载页面结构与交互控件
        <ellipse className="kg-orbit" cx={x} cy={y} rx={r * 1.55} ry={r * 0.5}
          fill="none" stroke={active ? 'var(--color-signal)' : 'var(--color-accent)'} /* 调用 var：执行对应业务步骤 */
          strokeWidth="1.1" opacity="0.75" pointerEvents="none" /* 设定 strokeWidth：保存当前步骤处理结果 */
          transform={`rotate(-24 ${x} ${y})`} />
      )}
      {/* 表达式/配置：｛labelEl｝，绑定数据与事件 */}
      {labelEl}
    {/* 界面元素 g：承载页面结构与交互控件 */}
    </g>
  )
}
