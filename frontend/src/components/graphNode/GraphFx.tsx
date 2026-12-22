/** 图谱视觉特效 defs：球体明暗渐变、高光、发光滤镜。
 *  语义网与视图 GraphView 两处 SVG 复用，统一 id（同一时刻仅一个图谱页挂载）。
 *  注意：defs 内不使用 <circle>/<line>，避免污染 E2E 对节点圆与边的计数。 */
// 模块依赖：函数要素、导出，供本文件使用
export default function GraphFx() {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 defs：承载页面结构与交互控件
    <defs>
      {/* 球体明暗：左上高光 → 右下暗边，叠加在节点主圆上形成立体球感 */}
      <radialGradient id="kg-sphere" cx="34%" cy="26%" r="74%">
        {/* 界面元素 stop：偏移量 */}
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.28" />
        {/* 界面元素 stop：偏移量 */}
        <stop offset="32%" stopColor="#ffffff" stopOpacity="0.03" />
        {/* 界面元素 stop：偏移量 */}
        <stop offset="66%" stopColor="#000000" stopOpacity="0.10" />
        {/* 界面元素 stop：偏移量 */}
        <stop offset="100%" stopColor="#000000" stopOpacity="0.68" />
      {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
      </radialGradient>
      {/* 顶部高光点 */}
      <radialGradient id="kg-spec" cx="50%" cy="50%" r="50%">
        {/* 界面元素 stop：偏移量 */}
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.42" />
        {/* 界面元素 stop：偏移量 */}
        <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
      {/* 界面元素 radialGradient：承载页面结构与交互控件 */}
      </radialGradient>
      {/* 发光滤镜：用于选中/活跃节点与骨架边 */}
      <filter id="kg-glow" x="-70%" y="-70%" width="240%" height="240%">
        {/* 界面元素 feGaussianBlur：结果 */}
        <feGaussianBlur stdDeviation="2.6" result="b" />
        {/* 界面元素 feMerge：承载页面结构与交互控件 */}
        <feMerge>
          {/* 界面元素 feMergeNode：承载页面结构与交互控件 */}
          <feMergeNode in="b" />
          {/* 界面元素 feMergeNode：承载页面结构与交互控件 */}
          <feMergeNode in="SourceGraphic" />
        {/* 界面元素 feMerge：承载页面结构与交互控件 */}
        </feMerge>
      {/* 界面元素 filter：承载页面结构与交互控件 */}
      </filter>
      {/* 界面元素 filter：承载页面结构与交互控件 */}
      <filter id="kg-glow-strong" x="-100%" y="-100%" width="300%" height="300%">
        {/* 界面元素 feGaussianBlur：结果 */}
        <feGaussianBlur stdDeviation="4" result="b" />
        {/* 界面元素 feMerge：承载页面结构与交互控件 */}
        <feMerge>
          {/* 界面元素 feMergeNode：承载页面结构与交互控件 */}
          <feMergeNode in="b" />
          {/* 界面元素 feMergeNode：承载页面结构与交互控件 */}
          <feMergeNode in="b" />
          {/* 界面元素 feMergeNode：承载页面结构与交互控件 */}
          <feMergeNode in="SourceGraphic" />
        {/* 界面元素 feMerge：承载页面结构与交互控件 */}
        </feMerge>
      {/* 界面元素 filter：承载页面结构与交互控件 */}
      </filter>
    {/* 界面元素 defs：承载页面结构与交互控件 */}
    </defs>
  )
}
