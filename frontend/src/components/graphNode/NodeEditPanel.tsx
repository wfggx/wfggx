/** 通用节点编辑面板：重命名、增删节点、增删关系、大小/颜色调整。
 *  视图与语义网共用，作为"可编辑灵活组件"的控制区。 */
import { useState } from 'react'
import { Pencil, Plus, Trash2, Link2, Save, RotateCcw } from 'lucide-react'
import NodeDataBinding from './NodeDataBinding'

export type EditableNode = {
  id: string
  label: string
  kind?: string
  manual?: boolean
  size?: number
  color?: string
}

export default function NodeEditPanel({ nodes, selected, labels, sizes, colors,
  onRename, onResize, onRecolor, onAddNode, onRemoveNode, onAddLink, onRemoveLink,
  links, onSave, onReset, saving, title = '节点关系编辑',
  viewCode, labelEns, definitions, onSetLabelEn, onSetDefinition }: {
  nodes: EditableNode[]
  selected: string | null
  labels: Record<string, string>
  sizes: Record<string, number>
  colors: Record<string, string>
  onRename: (id: string, label: string) => void
  onResize: (id: string, size: number) => void
  onRecolor: (id: string, color: string) => void
  onAddNode: (label: string) => void
  onRemoveNode: (id: string) => void
  onAddLink: (from: string, to: string) => void
  onRemoveLink: (source: string, target: string) => void
  links: { source: string; target: string; manual?: boolean }[]
  onSave: () => void
  onReset: () => void
  saving: boolean
  title?: string
  viewCode?: string
  labelEns?: Record<string, string>
  definitions?: Record<string, string>
  onSetLabelEn?: (id: string, value: string) => void
  onSetDefinition?: (id: string, value: string) => void
}) {
  const [newLabel, setNewLabel] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const sel = selected && nodes.find(n => n.id === selected)
  const labelOf = (n: EditableNode) => labels[n.id] ?? n.label

  return (
    <div className="card node-edit-panel">
      <div className="card-title"><Pencil size={13} style={{ verticalAlign: 'middle' }} /> {title}（拖动节点可改位置，双击可改名）</div>
      <div className="form-row">
        <div className="field" style={{ minWidth: 170, margin: 0 }}>
          <label className="field-label">新增节点</label>
          <input className="input" value={newLabel} placeholder="输入节点名称"
            onChange={e => setNewLabel(e.target.value)} />
        </div>
        <button className="btn" onClick={() => { onAddNode(newLabel); setNewLabel('') }}>
          <Plus size={13} /> 添加
        </button>
        <div className="field" style={{ minWidth: 130, margin: 0 }}>
          <label className="field-label">关系起点</label>
          <select className="select" value={from} onChange={e => setFrom(e.target.value)}>
            <option value="">选择节点</option>
            {nodes.map(n => <option key={n.id} value={n.id}>{labelOf(n)}</option>)}
          </select>
        </div>
        <div className="field" style={{ minWidth: 130, margin: 0 }}>
          <label className="field-label">关系终点</label>
          <select className="select" value={to} onChange={e => setTo(e.target.value)}>
            <option value="">选择节点</option>
            {nodes.map(n => <option key={n.id} value={n.id}>{labelOf(n)}</option>)}
          </select>
        </div>
        <button className="btn" onClick={() => { onAddLink(from, to); setFrom(''); setTo('') }}>
          <Link2 size={13} /> 添加关系
        </button>
      </div>

      {sel && (
        <div className="form-row mt-4">
          <div className="field" style={{ minWidth: 190, margin: 0 }}>
            <label className="field-label">重命名：{sel.label}</label>
            <input className="input" value={labels[sel.id] ?? sel.label}
              onChange={e => onRename(sel.id, e.target.value)} />
          </div>
          <div className="field" style={{ minWidth: 110, margin: 0 }}>
            <label className="field-label">大小：{Math.round(sizes[sel.id] ?? 8)}</label>
            <input className="input" type="range" min="4" max="24" step="1"
              value={sizes[sel.id] ?? 8} onChange={e => onResize(sel.id, Number(e.target.value))} />
          </div>
          <div className="field" style={{ minWidth: 120, margin: 0 }}>
            <label className="field-label">分组颜色</label>
            <input className="input" type="color" value={/^#[0-9a-fA-F]{6}$/.test(colors[sel.id] || '') ? colors[sel.id] : '#4f8cff'}
              onChange={e => onRecolor(sel.id, e.target.value)} />
          </div>
          <button className="btn btn-danger" onClick={() => onRemoveNode(sel.id)}>
            <Trash2 size={13} /> 删除节点
          </button>
        </div>
      )}

      {sel && viewCode && onSetLabelEn && onSetDefinition && (
        <NodeDataBinding
          viewCode={viewCode}
          nodeId={sel.id}
          labelEn={labelEns?.[sel.id]}
          definition={definitions?.[sel.id]}
          onSetLabelEn={v => onSetLabelEn(sel.id, v)}
          onSetDefinition={v => onSetDefinition(sel.id, v)}
        />
      )}

      {links.filter(l => l.manual).length > 0 && (
        <div className="node-edit-links mt-4">
          <span className="text-xs text-muted">手工关系：</span>
          {links.filter(l => l.manual).map((l, i) => (
            <span key={i} className="badge badge-warn" style={{ marginRight: 6 }}>
              {labelOf(nodes.find(n => n.id === l.source) || { id: l.source, label: l.source })} →{' '}
              {labelOf(nodes.find(n => n.id === l.target) || { id: l.target, label: l.target })}
              <button className="chat-icon-btn" title="删除关系"
                onClick={() => onRemoveLink(l.source, l.target)}>×</button>
            </span>
          ))}
        </div>
      )}

      <div className="row mt-4" style={{ gap: 8 }}>
        <button className="btn btn-primary" onClick={onSave} disabled={saving}>
          <Save size={13} /> {saving ? '保存中…' : '保存修订'}
        </button>
        <button className="btn" onClick={onReset}><RotateCcw size={13} /> 恢复默认</button>
        <span className="text-xs text-muted">已绑定节点改名/英文名/定义将同步回写知识库数据本体；抽取源证据不被覆盖</span>
      </div>
    </div>
  )
}
