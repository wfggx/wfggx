/** 通用节点编辑面板：重命名、增删节点、增删关系、大小/颜色调整。
 *  视图与语义网共用，作为"可编辑灵活组件"的控制区。 */
// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Pencil, Plus, Trash2, Link2, Save, RotateCcw } from，供本文件使用
import { Pencil, Plus, Trash2, Link2, Save, RotateCcw } from 'lucide-react'
// 模块依赖：import NodeDataBinding from './NodeDataBinding'，供本文件使用
import NodeDataBinding from './NodeDataBinding'

// 模块依赖：导出，供本文件使用
export type EditableNode = {
  // 处理id: string
  id: string
  // 处理中文字段标签映射
  label: string
  // 处理kind?: string
  kind?: string
  // 处理manual?: boolean
  manual?: boolean
  // 处理size?: number
  size?: number
  // 处理color?: string
  color?: string
}

// 模块依赖：函数要素、导出，供本文件使用
export default function NodeEditPanel({ nodes, selected, labels, sizes, colors,
  // 处理onRename, onResize, onRecolor, onAddNode, onRemoveNode, onAddLin
  onRename, onResize, onRecolor, onAddNode, onRemoveNode, onAddLink, onRemoveLink,
  // 处理标题
  links, onSave, onReset, saving, title = '节点关系编辑',
  // 处理viewCode, labelEns, definitions, onSetLabelEn, onSetDefinition }
  viewCode, labelEns, definitions, onSetLabelEn, onSetDefinition }: {
  // 处理nodes: EditableNode[]
  nodes: EditableNode[]
  // 处理selected: string | null
  selected: string | null
  // 处理labels: Record<string, string>
  labels: Record<string, string>
  // 处理sizes: Record<string, number>
  sizes: Record<string, number>
  // 处理colors: Record<string, string>
  colors: Record<string, string>
  // 处理中文字段标签映射
  onRename: (id: string, label: string) => void
  // 处理onResize: (id: string, size: number) => void
  onResize: (id: string, size: number) => void
  // 处理onRecolor: (id: string, color: string) => void
  onRecolor: (id: string, color: string) => void
  // 处理中文字段标签映射
  onAddNode: (label: string) => void
  // 处理onRemoveNode: (id: string) => void
  onRemoveNode: (id: string) => void
  // 处理onAddLink: (from: string, to: string) => void
  onAddLink: (from: string, to: string) => void
  // 处理onRemoveLink: (source: string, target: string) => void
  onRemoveLink: (source: string, target: string) => void
  // 处理links: { source: string; target: string; manual?: boolean }[]
  links: { source: string; target: string; manual?: boolean }[]
  // 处理onSave: () => void
  onSave: () => void
  // 处理onReset: () => void
  onReset: () => void
  // 处理saving: boolean
  saving: boolean
  // 处理标题
  title?: string
  // 处理viewCode?: string
  viewCode?: string
  // 处理labelEns?: Record<string, string>
  labelEns?: Record<string, string>
  // 处理definitions?: Record<string, string>
  definitions?: Record<string, string>
  // 处理onSetLabelEn?: (id: string, value: string) => void
  onSetLabelEn?: (id: string, value: string) => void
  // 处理onSetDefinition?: (id: string, value: string) => void
  onSetDefinition?: (id: string, value: string) => void
}) {
  // 组件状态：状态变化触发界面重绘
  const [newLabel, setNewLabel] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [from, setFrom] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [to, setTo] = useState('')
  // 声明 sel：保存当前计算或界面状态
  const sel = selected && nodes.find(n => n.id === selected)
  // 声明 labelOf：中文字段标签映射
  const labelOf = (n: EditableNode) => labels[n.id] ?? n.label

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：节点
    <div className="card node-edit-panel">
      {/* 界面元素 div：标题 */}
      <div className="card-title"><Pencil size={13} style={{ verticalAlign: 'middle' }} /> {title}（拖动节点可改位置，双击可改名）</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="form-row">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="field" style={{ minWidth: 170, margin: 0 }}>
          {/* 界面元素 label：中文字段标签映射 */}
          <label className="field-label">新增节点</label>
          {/* 界面元素 input：承载页面结构与交互控件 */}
          <input className="input" value={newLabel} placeholder="输入节点名称"
            onChange={e => setNewLabel(e.target.value)} />
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 定义处理逻辑：<button className="btn" onClick=｛() => ｛ onAddNode(newLabel)，封装可复用行为 */}
        <button className="btn" onClick={() => { onAddNode(newLabel); setNewLabel('') }}>
          {/* 界面元素 Plus：承载页面结构与交互控件 */}
          <Plus size={13} /> 添加
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="field" style={{ minWidth: 130, margin: 0 }}>
          {/* 界面元素 label：中文字段标签映射 */}
          <label className="field-label">关系起点</label>
          {/* 界面元素 select：承载页面结构与交互控件 */}
          <select className="select" value={from} onChange={e => setFrom(e.target.value)}>
            {/* 界面元素 option：承载页面结构与交互控件 */}
            <option value="">选择节点</option>
            {/* 遍历处理：｛nodes.map(n => <option key=｛n.id｝ value=｛n.id｝>｛labelOf(n)｝，逐项生成或校验结果 */}
            {nodes.map(n => <option key={n.id} value={n.id}>{labelOf(n)}</option>)}
          {/* 界面元素 select：承载页面结构与交互控件 */}
          </select>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="field" style={{ minWidth: 130, margin: 0 }}>
          {/* 界面元素 label：中文字段标签映射 */}
          <label className="field-label">关系终点</label>
          {/* 界面元素 select：承载页面结构与交互控件 */}
          <select className="select" value={to} onChange={e => setTo(e.target.value)}>
            {/* 界面元素 option：承载页面结构与交互控件 */}
            <option value="">选择节点</option>
            {/* 遍历处理：｛nodes.map(n => <option key=｛n.id｝ value=｛n.id｝>｛labelOf(n)｝，逐项生成或校验结果 */}
            {nodes.map(n => <option key={n.id} value={n.id}>{labelOf(n)}</option>)}
          {/* 界面元素 select：承载页面结构与交互控件 */}
          </select>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 定义处理逻辑：<button className="btn" onClick=｛() => ｛ onAddLink(from, to)，封装可复用行为 */}
        <button className="btn" onClick={() => { onAddLink(from, to); setFrom(''); setTo('') }}>
          {/* 界面元素 Link2：承载页面结构与交互控件 */}
          <Link2 size={13} /> 添加关系
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛sel && (，绑定数据与事件 */}
      {sel && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="form-row mt-4">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 190, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">重命名：{sel.label}</label>
            {/* 界面元素 input：中文字段标签映射 */}
            <input className="input" value={labels[sel.id] ?? sel.label}
              onChange={e => onRename(sel.id, e.target.value)} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 110, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射、数学计算 */}
            <label className="field-label">大小：{Math.round(sizes[sel.id] ?? 8)}</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" type="range" min="4" max="24" step="1"
              value={sizes[sel.id] ?? 8} onChange={e => onResize(sel.id, Number(e.target.value))} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ minWidth: 120, margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">分组颜色</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" type="color" value={/^#[0-9a-fA-F]{6}$/.test(colors[sel.id] || '') ? colors[sel.id] : '#4f8cff'}
              onChange={e => onRecolor(sel.id, e.target.value)} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-danger" onClick={() => onRemoveNode(sel.id)}>
            {/* 界面元素 Trash2：承载页面结构与交互控件 */}
            <Trash2 size={13} /> 删除节点
          {/* 界面元素 button：承载页面结构与交互控件 */}
          </button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 表达式/配置：｛sel && viewCode && onSetLabelEn && onSetDefinition && (，绑定数据与事件 */}
      {sel && viewCode && onSetLabelEn && onSetDefinition && (
        // 界面元素 NodeDataBinding：承载页面结构与交互控件
        <NodeDataBinding
          viewCode={viewCode}
          nodeId={sel.id}
          labelEn={labelEns?.[sel.id]}
          definition={definitions?.[sel.id]}
          onSetLabelEn={v => onSetLabelEn(sel.id, v)}
          onSetDefinition={v => onSetDefinition(sel.id, v)}
        />
      )}

      {/* 表达式/配置：｛links.filter(l => l.manual).length > 0 && (，绑定数据与事件 */}
      {links.filter(l => l.manual).length > 0 && (
        // 界面元素 div：节点
        <div className="node-edit-links mt-4">
          {/* 界面元素 span：承载页面结构与交互控件 */}
          <span className="text-xs text-muted">手工关系：</span>
          {/* 遍历处理：｛links.filter(l => l.manual).map((l, i) => (，逐项生成或校验结果 */}
          {links.filter(l => l.manual).map((l, i) => (
            // 界面元素 span：承载页面结构与交互控件
            <span key={i} className="badge badge-warn" style={{ marginRight: 6 }}>
              {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
              {labelOf(nodes.find(n => n.id === l.source) || { id: l.source, label: l.source })} →{' '}
              {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
              {labelOf(nodes.find(n => n.id === l.target) || { id: l.target, label: l.target })}
              {/* 界面元素 button：标题 */}
              <button className="chat-icon-btn" title="删除关系"
                onClick={() => onRemoveLink(l.source, l.target)}>×</button>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            </span>
          ))}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row mt-4" style={{ gap: 8 }}>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className="btn btn-primary" onClick={onSave} disabled={saving}>
          {/* 界面元素 Save：承载页面结构与交互控件 */}
          <Save size={13} /> {saving ? '保存中…' : '保存修订'}
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
        {/* 界面元素 button：承载页面结构与交互控件 */}
        <button className="btn" onClick={onReset}><RotateCcw size={13} /> 恢复默认</button>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="text-xs text-muted">已绑定节点改名/英文名/定义将同步回写知识库数据本体；抽取源证据不被覆盖</span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
