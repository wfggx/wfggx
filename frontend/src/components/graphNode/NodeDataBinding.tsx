/** 节点数据本体绑定区：让视图节点（含矩阵表头）绑定到真实实例/本体/术语，
 *  绑定后改名/英文名/定义等编辑会同步回写知识库数据本体。 */
// 模块依赖：副作用钩子、组件状态，供本文件使用
import { useEffect, useState } from 'react'
// 模块依赖：import { Unlink, Database, Search } from 'lucide-react'，供本文件使用
import { Unlink, Database, Search } from 'lucide-react'
// 模块依赖：后端接口客户端，供本文件使用
import { instancesApi, viewsApi, type NodeBinding } from '@/lib/api'
// 模块依赖：消息提示，供本文件使用
import { useToast } from '@/components/ui'

// 处理const TYPE_LABEL: Record<string, string> = {
const TYPE_LABEL: Record<string, string> = {
  // 处理知识实例、运行术语库
  instance: '实例', ontology: '本体', term: '术语',
}

// 模块依赖：权威定义、函数要素、英文标签、导出，供本文件使用
export default function NodeDataBinding({ viewCode, nodeId, labelEn, definition,
  // 处理onSetLabelEn, onSetDefinition, onBound }: {
  onSetLabelEn, onSetDefinition, onBound }: {
  // 处理viewCode: string
  viewCode: string
  // 处理nodeId: string
  nodeId: string
  // 处理英文标签
  labelEn?: string
  // 处理权威定义
  definition?: string
  // 处理onSetLabelEn: (v: string) => void
  onSetLabelEn: (v: string) => void
  // 处理onSetDefinition: (v: string) => void
  onSetDefinition: (v: string) => void
  // 处理onBound?: () => void
  onBound?: () => void
}) {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：状态变化触发界面重绘
  const [binding, setBinding] = useState<NodeBinding | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [loading, setLoading] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [q, setQ] = useState('')
  // 组件状态：中文字段标签映射，状态变化触发界面重绘
  const [results, setResults] = useState<{ id: number; label: string }[]>([])
  // 组件状态：状态变化触发界面重绘
  const [searching, setSearching] = useState(false)

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 alive：保存当前计算或界面状态
    let alive = true
    // 处理setLoading(true)
    setLoading(true)
    // 定义处理逻辑：viewsApi.bindings(viewCode).then(res => {，封装可复用行为
    viewsApi.bindings(viewCode).then(res => {
      // 条件分支：if (!alive) return，按判定结果选择执行路径
      if (!alive) return
      // 声明 found：保存当前计算或界面状态
      const found = (res.bindings || []).find(b => b.nodeId === nodeId) || null
      // 处理setBinding(found)
      setBinding(found)
    // 定义处理逻辑：}).catch(() => { if (alive) setBinding(null) })，封装可复用行为
    }).catch(() => { if (alive) setBinding(null) })
      // 定义处理逻辑：.finally(() => { if (alive) setLoading(false) })，封装可复用行为
      .finally(() => { if (alive) setLoading(false) })
    // 定义处理逻辑：return () => { alive = false }，封装可复用行为
    return () => { alive = false }
  // 处理}, [viewCode, nodeId])
  }, [viewCode, nodeId])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function search(qv: string) {
    // 处理setQ(qv)
    setQ(qv)
    // 条件分支：if (!qv.trim()) { setResults([]); return }，按判定结果选择执行路径
    if (!qv.trim()) { setResults([]); return }
    // 处理setSearching(true)
    setSearching(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：分页上限
      const res = await instancesApi.list({ q: qv, limit: 8 })
      // 遍历处理：字符串工具、数值工具、数据条目、中文字段标签映射，逐项生成或校验结果
      setResults((res.items || []).map(i => ({ id: Number(i.id), label: String(i.label || i.id) })))
    // 处理} catch { setResults([]) }
    } catch { setResults([]) }
    // 处理finally { setSearching(false) }
    finally { setSearching(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doBind(objectId: number, objectLabel: string) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：知识实例
      const r = await viewsApi.bindNode(viewCode, { nodeId, objectType: 'instance', objectId })
      // 处理setBinding({ ...r, objectLabel })
      setBinding({ ...r, objectLabel })
      // 处理setResults([]); setQ('')
      setResults([]); setQ('')
      // 处理轻提示
      toast('已绑定实例，改名与英文名将同步回写知识库', 'success')
      // 处理onBound?.()
      onBound?.()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doUnbind() {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await viewsApi.unbindNode(viewCode, nodeId)，获取或写入真实数据
      await viewsApi.unbindNode(viewCode, nodeId)
      // 处理setBinding(null)
      setBinding(null)
      // 处理轻提示
      toast('已解除绑定', 'success')
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 intrinsic：保存当前计算或界面状态
  const intrinsic = binding?.source === 'intrinsic'
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：节点
    <div className="node-data-binding" style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)' }}>
      {/* 界面元素 div：标题 */}
      <div className="card-title" style={{ fontSize: 12 }}>
        {/* 界面元素 Database：承载页面结构与交互控件 */}
        <Database size={13} style={{ verticalAlign: 'middle' }} /> 数据本体绑定
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：｛loading ? <span className="text-xs text-muted">读取绑定中…</span，绑定数据与事件 */}
      {loading ? <span className="text-xs text-muted">读取绑定中…</span> : binding ? (
        // 界面元素 div：承载页面结构与交互控件
        <div className="stack" style={{ gap: 6 }}>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="row" style={{ gap: 8, alignItems: 'center' }}>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="badge badge-ok">
              {/* 表达式/配置：｛TYPE_LABEL[binding.objectType] || binding.objectType｝ #｛bin，绑定数据与事件 */}
              {TYPE_LABEL[binding.objectType] || binding.objectType} #{binding.objectId}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            </span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-sm">{binding.objectLabel || nodeId}</span>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="text-xs text-muted">{intrinsic ? '（ID 内建绑定）' : '（已绑定）'}</span>
            {/* 表达式/配置：标题，绑定数据与事件 */}
            {!intrinsic && <button className="btn btn-sm" onClick={doUnbind} title="解除绑定">
              {/* 界面元素 Unlink：承载页面结构与交互控件 */}
              <Unlink size={12} /> 解绑
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">英文名（回写数据本体）</label>
            {/* 界面元素 input：英文标签 */}
            <input className="input" value={labelEn ?? ''} placeholder="填写英文名称"
              onChange={e => onSetLabelEn(e.target.value)} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field" style={{ margin: 0 }}>
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">定义/说明（回写数据本体）</label>
            {/* 界面元素 input：权威定义 */}
            <input className="input" value={definition ?? ''} placeholder="填写定义或说明"
              onChange={e => onSetDefinition(e.target.value)} />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 span：承载页面结构与交互控件 */}
          <span className="text-xs text-muted">中文主名在上方「重命名」修改；保存时以上三项一并回写知识库。</span>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      ) : (
        // 界面元素 div：承载页面结构与交互控件
        <div className="stack" style={{ gap: 6 }}>
          {/* 界面元素 span：承载页面结构与交互控件 */}
          <span className="text-xs text-muted">该节点尚未绑定数据本体，改名只改显示层。请搜索并绑定一个实例：</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="row" style={{ gap: 6 }}>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input className="input" value={q} placeholder="搜索实例名称…"
              onChange={e => search(e.target.value)} style={{ flex: 1 }} />
            {/* 表达式/配置：｛searching && <span className="text-xs text-muted">搜索中…</spa，绑定数据与事件 */}
            {searching && <span className="text-xs text-muted">搜索中…</span>}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：｛results.length > 0 && (，绑定数据与事件 */}
          {results.length > 0 && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack" style={{ gap: 2, maxHeight: 150, overflow: 'auto' }}>
              {/* 遍历处理：｛results.map(r => (，逐项生成或校验结果 */}
              {results.map(r => (
                // 界面元素 button：承载页面结构与交互控件
                <button key={r.id} className="btn btn-sm" style={{ textAlign: 'left' }}
                  onClick={() => doBind(r.id, r.label)}>
                  {/* 界面元素 Search：中文字段标签映射 */}
                  <Search size={12} /> #{r.id} {r.label}
                {/* 界面元素 button：承载页面结构与交互控件 */}
                </button>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
