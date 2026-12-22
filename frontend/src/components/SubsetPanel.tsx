/** 知识包交付面板：原裁剪包功能，按密级裁剪知识子集并导出 manifest。
 *  作为影响分析页的"知识包交付"标签复用。 */
// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Package, Download, Eye } from 'lucide-react'，供本文件使用
import { Package, Download, Eye } from 'lucide-react'
// 模块依赖：异步提交按钮、异步数据加载、消息提示、错误提示框、加载占位，供本文件使用
import { Loading, ErrorBox, Empty, DataView, AsyncButton, useAsync, useToast } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { subsetsApi } from '@/lib/api'
// 模块依赖：中文字段标签映射，供本文件使用
import { label } from '@/lib/labels'
// 模块依赖：后端接口客户端，供本文件使用
import type { Subset } from '@/types/api'

// 模块依赖：函数要素、导出，供本文件使用
export default function SubsetPanel() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const list = useAsync(() => subsetsApi.list(), [])
  // 组件状态：名称，状态变化触发界面重绘
  const [name, setName] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [maxClearance, setMaxClearance] = useState(3)
  // 组件状态：状态变化触发界面重绘
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null)

  // 声明 filter：名称
  const filter = { maxClearance, name: name || undefined }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doPreview() {
    // 声明 res：保存当前计算或界面状态
    const res = await subsetsApi.preview(filter)
    // 处理setPreview(res)
    setPreview(res)
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doCreate() {
    // 调用后端接口：await subsetsApi.create({ ...filter, publish: false })，获取或写入真实数据
    await subsetsApi.create({ ...filter, publish: false })
    // 处理轻提示
    toast('知识包已创建')
    // 处理list.reload()
    list.reload()
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doExport(s: Subset) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：导出
      const res = await subsetsApi.export(s.id, { recipientClearance: maxClearance })
      // 处理轻提示
      toast('导出成功')
      // 声明 blob：JSON 编解码
      const blob = new Blob([JSON.stringify(res, null, 2)], { type: 'application/json' })
      // 声明 url：保存当前计算或界面状态
      const url = URL.createObjectURL(blob)
      // 声明 a：浏览器文档对象
      const a = document.createElement('a')
      // 处理视图子集
      a.href = url; a.download = `subset-${s.id}.json`; a.click()
      // 处理URL.revokeObjectURL(url)
      URL.revokeObjectURL(url)
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 声明 数据条目：数据条目
  const items = list.data?.items || []

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="text-sm text-muted">
        按接收方密级裁剪一份知识子集（本体→实例→证据闭包），生成 12 项 manifest 供对外交付，导出时按密级二次裁剪并写审计。
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: '1fr 1.3fr' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title"><Package size={14} style={{ verticalAlign: 'middle' }} /> 构建知识包</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field">
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">名称</label>
            {/* 界面元素 input：名称 */}
            <input className="input" value={name} onChange={e => setName(e.target.value)} placeholder="可选" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="field">
            {/* 界面元素 label：中文字段标签映射 */}
            <label className="field-label">最大密级（接收方）</label>
            {/* 界面元素 select：数值工具 */}
            <select className="select" value={maxClearance} onChange={e => setMaxClearance(Number(e.target.value))}>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value={0}>0 公开</option><option value={1}>1 内部</option>
              {/* 界面元素 option：承载页面结构与交互控件 */}
              <option value={2}>2 秘密</option><option value={3}>3 机密</option>
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="row">
            {/* 界面元素 AsyncButton：异步提交按钮 */}
            <AsyncButton className="btn" busyText="预览中…" onRun={doPreview} icon={<Eye size={14} />}>预览范围</AsyncButton>
            {/* 界面元素 AsyncButton：异步提交按钮 */}
            <AsyncButton className="btn btn-primary" busyText="创建中…" onRun={doCreate}>创建知识包</AsyncButton>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：｛preview && (，绑定数据与事件 */}
          {preview && (
            // 界面元素 div：承载页面结构与交互控件
            <div style={{ marginTop: 16 }}>
              {/* 界面元素 div：标题 */}
              <div className="card-title">预览结果</div>
              {/* 界面元素 DataView：承载页面结构与交互控件 */}
              <DataView data={preview} />
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题、数据条目 */}
          <div className="card-title">知识包列表（{items.length}）</div>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {list.loading ? <Loading /> : list.error ? <ErrorBox message={list.error} onRetry={list.reload} /> :
            // 处理数据条目、空态占位
            items.length === 0 ? <Empty text="暂无知识包" /> : (
              // 界面元素 table：承载页面结构与交互控件
              <table className="data-table">
                {/* 界面元素 thead：承载页面结构与交互控件 */}
                <thead><tr><th>#</th><th>名称</th><th>密级</th><th>状态</th><th>导出</th></tr></thead>
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                <tbody>
                  {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                  {items.map(s => (
                    // 界面元素 tr：承载页面结构与交互控件
                    <tr key={s.id}>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono">{s.id}</td>
                      {/* 界面元素 td：名称 */}
                      <td>{s.name || '—'}</td>
                      {/* 界面元素 td：密级、中文字段标签映射 */}
                      <td><span className="badge badge-info">{label('classification', s.classification)}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td><span className={`badge ${s.published ? 'badge-ok' : 'badge-warn'}`}>{s.published ? '已发布' : '草稿'}</span></td>
                      {/* 界面元素 td：异步提交按钮 */}
                      <td><AsyncButton className="btn btn-sm" busyText="导出中…" onRun={() => doExport(s)} icon={<Download size={13} />}>导出</AsyncButton></td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                  ))}
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                </tbody>
              {/* 界面元素 table：承载页面结构与交互控件 */}
              </table>
            )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
