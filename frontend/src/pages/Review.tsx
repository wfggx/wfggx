import { PageHead } from '@/components/ui'
import ReviewPanel from '@/components/ReviewPanel'

/** 复核队列独立入口（兼容旧链接）；主入口已整合进"要素加工"工作台。 */
export default function Review() {
  return (
    <div className="stack">
      <PageHead
        title="复核队列"
        desc="逐条核对 AI 抽取的候选与原文证据，采纳后自动沉淀为正式知识实例"
      />
      <ReviewPanel />
    </div>
  )
}
