/** 通用图节点组件：立体球体 + 可拖动/选中/编辑。
 *  视图与语义网共用，作为"可移动、可编辑的灵活组件"。
 *  结构约束：主圆必须是第一个 <circle>（E2E 依赖其 cx/点击/boundingBox），
 *  投影与轨道环用 <ellipse>，避免污染 circle 计数。 */
import type { ReactNode } from 'react'

export type NodeVisual = {
  id: string
  label: string
  x: number
  y: number
  r: number
  color: string
  kind?: string
  selected?: boolean
  active?: boolean
  dimmed?: boolean
  manual?: boolean
  status?: 'conflicted' | 'approved' | 'warning'
  labelPos?: 'above' | 'center' | 'right'
  showLabel?: boolean
  labelColor?: string
}

export default function GraphNode({ node, onDoubleClick }: {
  node: NodeVisual
  onDoubleClick?: (id: string) => void
}) {
  const { id, label, x, y, r, color, selected, active, dimmed, manual, status,
    labelPos = 'above', showLabel = true, labelColor = 'var(--color-fg-2)' } = node
  const opacity = dimmed ? 0.24 : 1
  // 密集小节点（实例/术语）过多时球体高光叠加会过曝成白斑，仅较大节点启用完整立体细节
  const rich = r >= 6 || !!selected || !!active
  let labelEl: ReactNode = null
  if (showLabel) {
    if (labelPos === 'center') {
      labelEl = <text x={x} y={y + 3} textAnchor="middle" fontSize={Math.max(7, r * 0.6)}
        fill="var(--color-accent-on)" pointerEvents="none" fontWeight="600">{label.slice(0, 6)}</text>
    } else if (labelPos === 'right') {
      labelEl = <text x={x + r + 5} y={y + 3} fontSize="10" fill={labelColor}
        pointerEvents="none">{label}</text>
    } else {
      labelEl = <text x={x} y={y - r - 6} textAnchor="middle" fontSize="10" fill={labelColor}
        pointerEvents="none">{label.length > 14 ? label.slice(0, 14) + '…' : label}</text>
    }
  }
  return (
    <g data-node-id={id} className={`graph-node${selected ? ' selected' : ''}${active ? ' active' : ''}`}
      onDoubleClick={e => { e.stopPropagation(); onDoubleClick?.(id) }}
      style={{ cursor: 'inherit', opacity }}>
      <title>{label}</title>

      {/* 地面投影：制造悬浮高度感 */}
      <ellipse cx={x} cy={y + r * 0.82} rx={r * 0.92} ry={r * 0.34}
        fill="#000" opacity="0.34" pointerEvents="none" />

      {/* 外发光（选中/活跃）：置于主圆之后，不影响 first circle */}
      {active && <circle cx={x} cy={y} r={r + 7} fill="none"
        stroke="var(--color-signal)" strokeWidth="2.4" opacity="0.9"
        filter="url(#kg-glow)" pointerEvents="none" />}
      {selected && <circle cx={x} cy={y} r={r + 4} fill="none"
        stroke="var(--color-fg)" strokeWidth="1.4" opacity="0.85"
        filter="url(#kg-glow)" pointerEvents="none" />}

      {/* 主圆：第一个 <circle>，语义色为球体基色 */}
      <circle cx={x} cy={y} r={r} fill={color}
        stroke={manual ? 'var(--color-warn)' : 'none'}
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
        <ellipse className="kg-orbit" cx={x} cy={y} rx={r * 1.55} ry={r * 0.5}
          fill="none" stroke={active ? 'var(--color-signal)' : 'var(--color-accent)'}
          strokeWidth="1.1" opacity="0.75" pointerEvents="none"
          transform={`rotate(-24 ${x} ${y})`} />
      )}
      {labelEl}
    </g>
  )
}
