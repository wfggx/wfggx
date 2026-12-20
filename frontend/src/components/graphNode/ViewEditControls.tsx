/** 静态视图的编辑控件：编辑模式切换 + 保存/重置 + 通用节点编辑面板。
 *  与矩阵/序列/时序/状态机/ER 等视图共用，让图形元素成为可编辑灵活组件。 */
import { Pencil, Save, RotateCcw } from 'lucide-react'
import NodeEditPanel from './NodeEditPanel'
import type { useViewShapes } from './useViewShapes'

type ShapeEditor = ReturnType<typeof useViewShapes>

export function ViewEditToolbar({ S, label = '图形元素' }: { S: ShapeEditor; label?: string }) {
  if (!S.canEdit) return null
  const edited = S.g.nodes.filter(n => S.isEdited(n.id)).length
  return (
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
      <button className={`btn btn-sm ${S.editMode ? 'btn-primary' : ''}`}
        onClick={() => S.setEditMode(v => !v)}>
        <Pencil size={13} /> {S.editMode ? '退出编辑' : `编辑${label}`}
      </button>
      {edited > 0 && <span className="badge badge-warn">{edited} 处已修订</span>}
      {S.editMode && (
        <>
          <button className="btn btn-sm" onClick={S.save}><Save size={13} /> 保存</button>
          <button className="btn btn-sm" onClick={S.reset}><RotateCcw size={13} /> 恢复原始</button>
        </>
      )}
    </div>
  )
}

export function ViewEditPanel({ S, title }: { S: ShapeEditor; title?: string }) {
  if (!S.editMode || !S.canEdit) return null
  return (
    <NodeEditPanel
      nodes={S.g.nodes.map(n => ({ id: n.id, label: n.label, kind: n.kind,
        manual: !!(n as { manual?: boolean }).manual }))}
      selected={S.selected}
      labels={S.g.labels} sizes={S.g.sizes} colors={S.g.colors}
      viewCode={S.code} labelEns={S.g.labelEns} definitions={S.g.definitions}
      onSetLabelEn={S.g.setLabelEn} onSetDefinition={S.g.setDefinition}
      onRename={S.g.rename} onResize={S.g.resize} onRecolor={S.g.recolor}
      onAddNode={id => { if (id) S.setSelected(id) }}
      onRemoveNode={id => { S.g.removeNode(id); if (S.selected === id) S.setSelected(null) }}
      onAddLink={(s, t) => { if (!S.g.addEdge(s, t)) S.toast('关系已存在或端点无效', 'error') }}
      onRemoveLink={S.g.removeEdge}
      links={S.g.edges}
      onSave={S.save} onReset={S.reset} saving={S.g.saving}
      title={title || '图形元素编辑'}
    />
  )
}
