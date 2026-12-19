/** 通用图节点组件：可拖动、可选中、可编辑标签、可定制大小/颜色。
 *  视图与语义网共用，作为"可移动、可编辑的灵活组件"。 */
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
  labelPos?: 'above' | 'center' | 'right'
  showLabel?: boolean
  labelColor?: string
}

export default function GraphNode({ node, onDoubleClick }: {
  node: NodeVisual
  onDoubleClick?: (id: string) => void
}) {
  const { id, label, x, y, r, color, selected, active, dimmed, manual,
    labelPos = 'above', showLabel = true, labelColor = 'var(--color-fg-2)' } = node
  const opacity = dimmed ? 0.28 : 0.9
  let labelEl: ReactNode = null
  if (showLabel) {
    if (labelPos === 'center') {
      labelEl = <text x={x} y={y + 3} textAnchor="middle" fontSize={Math.max(7, r * 0.7)}
        fill="var(--color-accent-on)" pointerEvents="none">{label.slice(0, 6)}</text>
    } else if (labelPos === 'right') {
      labelEl = <text x={x + r + 5} y={y + 3} fontSize="10" fill={labelColor}
        pointerEvents="none">{label}</text>
    } else {
      labelEl = <text x={x} y={y - r - 5} textAnchor="middle" fontSize="10" fill={labelColor}
        pointerEvents="none">{label.length > 14 ? label.slice(0, 14) + '…' : label}</text>
    }
  }
  return (
    <g data-node-id={id} className={`graph-node${selected ? ' selected' : ''}`}
      onDoubleClick={e => { e.stopPropagation(); onDoubleClick?.(id) }}
      style={{ cursor: 'inherit' }}>
      <title>{label}</title>
      {active && <circle cx={x} cy={y} r={r + 6} fill="none"
        stroke="var(--color-signal)" strokeWidth="2.5" opacity="0.9" />}
      {selected && <circle cx={x} cy={y} r={r + 4} fill="none"
        stroke="var(--color-fg)" strokeWidth="1.5" opacity="0.85" />}
      <circle cx={x} cy={y} r={r} fill={color} opacity={opacity}
        stroke={manual ? 'var(--color-warn)' : 'none'}
        strokeWidth={manual ? 1.5 : 0} />
      {labelEl}
    </g>
  )
}
