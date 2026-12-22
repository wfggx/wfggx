/** 全局校核报告弹窗：视图/矩阵/语义网保存后由 useGraphEdits 派发事件。 */
import { useEffect, useState } from 'react'
// 模块依赖：import { ShieldAlert, X, Crosshair } from 'lucide-react'，供本文件使用
import { ShieldAlert, X, Crosshair } from 'lucide-react'
// 模块依赖：import type { ApiViolation } from '@/lib/http'，供本文件使用
import type { ApiViolation } from '@/lib/http'

// 定义数据结构 Detail：约束前后端字段契约
type Detail = ApiViolation[]

// 模块依赖：函数要素、导出，供本文件使用
export default function ValidationReportHost() {
  // 组件状态：数据条目，状态变化触发界面重绘
  const [items, setItems] = useState<Detail>([])

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 声明 onReport：保存当前计算或界面状态
    const onReport = (e: Event) => {
      // 声明 list：保存当前计算或界面状态
      const list = (e as CustomEvent<Detail>).detail || []
      // 处理数组工具
      setItems(Array.isArray(list) ? list : [])
    }
    // 处理事件监听注册、校核验证、浏览器窗口对象
    window.addEventListener('dkg:validation-report', onReport)
    // 返回校核验证、浏览器窗口对象，交付给调用方或渲染层
    return () => window.removeEventListener('dkg:validation-report', onReport)
  }, [])

  // 条件分支：数据条目，按判定结果选择执行路径
  if (!items.length) return null

  // 声明 errors：数据条目
  const errors = items.filter(v => v.severity === 'error')
  // 声明 warnings：数据条目
  const warnings = items.filter(v => v.severity === 'warning')

  // 定义处理逻辑：函数要素，封装可复用行为
  function locate(target?: string | null) {
    // 条件分支：if (!target) return，按判定结果选择执行路径
    if (!target) return
    // 处理校核验证、浏览器窗口对象
    window.dispatchEvent(new CustomEvent('dkg:validation-locate', { detail: target }))
    // 处理setItems([])
    setItems([])
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="modal-backdrop" onClick={() => setItems([])}>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="modal" style={{ width: 'min(720px, 100%)' }} onClick={e => e.stopPropagation()}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
          {/* 界面元素 div：标题 */}
          <div className="card-title" style={{ fontSize: 16 }}>
            {/* 界面元素 ShieldAlert：承载页面结构与交互控件 */}
            <ShieldAlert size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />
            实例数据校核报告
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 button：标题 */}
          <button className="btn btn-sm" onClick={() => setItems([])} title="关闭"><X size={14} /></button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 p：承载页面结构与交互控件 */}
        <p className="text-sm text-muted" style={{ marginTop: 8 }}>
          {/* 处理错误 ｛errors.length｝ 项（阻断入库） · 警告 ｛warnings.length｝ 项（已保存，需人工确认） */}
          错误 {errors.length} 项（阻断入库） · 警告 {warnings.length} 项（已保存，需人工确认）
        {/* 界面元素 p：承载页面结构与交互控件 */}
        </p>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="stack" style={{ gap: 6, marginTop: 12, maxHeight: '58vh', overflow: 'auto' }}>
          {/* 遍历处理：｛[...errors, ...warnings].map((v, i) => (，逐项生成或校验结果 */}
          {[...errors, ...warnings].map((v, i) => (
            // 界面元素 div：规则通道
            <div key={`${v.rule}-${i}`} className="row"
              style={{ gap: 10, alignItems: 'flex-start', padding: '8px 10px',
                border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)' }}>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span className={`badge ${v.severity === 'error' ? 'badge-danger' : 'badge-warn'}`}>
                {/* 表达式/配置：规则通道，绑定数据与事件 */}
                {v.rule} · {v.severity === 'error' ? '错误' : '警告'}
              {/* 界面元素 span：承载页面结构与交互控件 */}
              </span>
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span style={{ flex: 1, fontSize: 13 }}>{v.message_zh}</span>
              {/* 表达式/配置：关系终点，绑定数据与事件 */}
              {v.target_id && (
                // 界面元素 button：关系终点
                <button className="btn btn-sm" onClick={() => locate(v.target_id)}
                  title={`定位 ${v.target_id}`}>
                  {/* 界面元素 Crosshair：关系终点 */}
                  <Crosshair size={12} /> {v.target_id}
                {/* 界面元素 button：承载页面结构与交互控件 */}
                </button>
              )}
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
