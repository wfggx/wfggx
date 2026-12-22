/** 静态视图的编辑控件：编辑模式切换 + 保存/重置 + 通用节点编辑面板。
 *  与矩阵/序列/时序/状态机/ER 等视图共用，让图形元素成为可编辑灵活组件。 */
// 模块依赖：import { Pencil, Save, RotateCcw } from 'lucide-react'，供本文件使用
import { Pencil, Save, RotateCcw } from 'lucide-react'
// 模块依赖：import NodeEditPanel from './NodeEditPanel'，供本文件使用
import NodeEditPanel from './NodeEditPanel'
// 模块依赖：import type { useViewShapes } from './useViewShapes'，供本文件使用
import type { useViewShapes } from './useViewShapes'

// 定义数据结构 ShapeEditor：约束前后端字段契约
type ShapeEditor = ReturnType<typeof useViewShapes>

// 模块依赖：函数要素、导出、中文字段标签映射，供本文件使用
export function ViewEditToolbar({ S, label = '图形元素' }: { S: ShapeEditor; label?: string }) {
  // 条件分支：if (!S.canEdit) return null，按判定结果选择执行路径
  if (!S.canEdit) return null
  // 声明 edited：保存当前计算或界面状态
  const edited = S.g.nodes.filter(n => S.isEdited(n.id)).length
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
      {/* 界面元素 button：承载页面结构与交互控件 */}
      <button className={`btn btn-sm ${S.editMode ? 'btn-primary' : ''}`}
        onClick={() => S.setEditMode(v => !v)}>
        {/* 界面元素 Pencil：中文字段标签映射 */}
        <Pencil size={13} /> {S.editMode ? '退出编辑' : `编辑${label}`}
      {/* 界面元素 button：承载页面结构与交互控件 */}
      </button>
      {/* 表达式/配置：｛edited > 0 && <span className="badge badge-warn">｛edited｝ 处，绑定数据与事件 */}
      {edited > 0 && <span className="badge badge-warn">{edited} 处已修订</span>}
      {/* 表达式/配置：｛S.editMode && (，绑定数据与事件 */}
      {S.editMode && (
        // 处理<>
        <>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-sm" onClick={S.save}><Save size={13} /> 保存</button>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-sm" onClick={S.reset}><RotateCcw size={13} /> 恢复原始</button>
        {/* 处理</> */}
        </>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 模块依赖：函数要素、导出、标题，供本文件使用
export function ViewEditPanel({ S, title }: { S: ShapeEditor; title?: string }) {
  // 条件分支：if (!S.editMode || !S.canEdit) return null，按判定结果选择执行路径
  if (!S.editMode || !S.canEdit) return null
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 NodeEditPanel：承载页面结构与交互控件
    <NodeEditPanel
      nodes={S.g.nodes.map(n => ({ id: n.id, label: n.label, kind: n.kind, /* 遍历处理：中文字段标签映射，逐项生成或校验结果 */
        manual: !!(n as { manual?: boolean }).manual }))} /* 字段 manual，定义数据结构契约 */
      selected={S.selected} /* 设定 selected：保存当前步骤处理结果 */
      labels={S.g.labels} sizes={S.g.sizes} colors={S.g.colors} /* 设定 labels：保存当前步骤处理结果 */
      viewCode={S.code} labelEns={S.g.labelEns} definitions={S.g.definitions} /* 处理编码 */
      onSetLabelEn={S.g.setLabelEn} onSetDefinition={S.g.setDefinition} /* 设定 onSetLabelEn：保存当前步骤处理结果 */
      onRename={S.g.rename} onResize={S.g.resize} onRecolor={S.g.recolor} /* 设定 onRename：保存当前步骤处理结果 */
      onAddNode={id => { if (id) S.setSelected(id) }} /* 调用 setSelected：执行对应业务步骤 */
      onRemoveNode={id => { S.g.removeNode(id); if (S.selected === id) S.setSelected(null) }} /* 调用 setSelected：执行对应业务步骤 */
      onAddLink={(s, t) => { if (!S.g.addEdge(s, t)) S.toast('关系已存在或端点无效', 'error') }} /* 定义处理逻辑：轻提示，封装可复用行为 */
      onRemoveLink={S.g.removeEdge} /* 设定 onRemoveLink：保存当前步骤处理结果 */
      links={S.g.edges} /* 设定 links：保存当前步骤处理结果 */
      onSave={S.save} onReset={S.reset} saving={S.g.saving} /* 设定 onSave：保存当前步骤处理结果 */
      title={title || '图形元素编辑'} /* 处理标题 */
    />
  )
}
