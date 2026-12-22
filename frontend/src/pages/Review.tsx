// 模块依赖：页面标题栏，供本文件使用
import { PageHead } from '@/components/ui'
// 模块依赖：import ReviewPanel from '@/components/ReviewPanel'，供本文件使用
import ReviewPanel from '@/components/ReviewPanel'

/** 复核队列独立入口（兼容旧链接）；主入口已整合进"要素加工"工作台。 */
export default function Review() {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏 */}
      <PageHead
        title="复核队列" /* 处理标题 */
        desc="逐条核对 AI 抽取的候选与原文证据，采纳后自动沉淀为正式知识实例" /* 设定 desc：保存当前步骤处理结果 */
      />
      {/* 界面元素 ReviewPanel：承载页面结构与交互控件 */}
      <ReviewPanel />
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
