/** 登录页立体书：一本 3D 书自动翻开，封面掀开后露出内页目录（6 个知识能力域），
 *  内页逐条高亮翻阅。纯 CSS 3D transform，无外部图片依赖。 */
// 声明 PAGES：保存当前计算或界面状态
const PAGES = [
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '01', title: '术语要素', sub: 'TERM MINING', color: 'var(--color-accent)' },
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '02', title: '领域本体', sub: 'ONTOLOGY', color: 'var(--color-signal)' },
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '03', title: '术语对齐', sub: 'ALIGNMENT', color: '#4ADE80' },
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '04', title: '语义网络', sub: 'KNOWLEDGE GRAPH', color: '#A78BFA' },
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '05', title: '视图投影', sub: 'DoDAF VIEWS', color: '#F472B6' },
  // 表达式/配置：标题、编码，绑定数据与事件
  { code: '06', title: '智能问答', sub: 'AI ASSISTANT', color: '#22D3EE' },
]

// 模块依赖：函数要素、导出，供本文件使用
export default function BookShelf() {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="bookshelf" aria-hidden="true">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="bookshelf-glow" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="openbook-scene">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="openbook">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="ob-spine" />
          {/* 界面元素 div：页码 */}
          <div className="ob-page ob-page-left">
            {/* 界面元素 div：页码 */}
            <div className="ob-page-inner">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-eyebrow mono">DOCTRINE · KNOWLEDGE · ENGINEERING</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-logo">条令知识工程</div>
              {/* 界面元素 div：规则通道 */}
              <div className="ob-rule" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-vol mono">VOL. 01 / 动态本体底座</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-quote">以条令为经，以本体为纬，织就知识之网</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-left-foot mono">KNOWLEDGE ENGINEERING PLATFORM</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：页码 */}
          <div className="ob-page ob-page-right">
            {/* 界面元素 div：页码 */}
            <div className="ob-page-inner">
              {/* 界面元素 div：标题 */}
              <div className="ob-toc-title">目 录 · CONTENTS</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-toc">
                {/* 遍历处理：｛PAGES.map((p, i) => (，逐项生成或校验结果 */}
                {PAGES.map((p, i) => (
                  // 界面元素 div：编码
                  <div className="ob-toc-row" key={p.code} style={{ ['--row-delay' as string]: `${i * 0.9}s`, ['--row-color' as string]: p.color }}>
                    {/* 界面元素 span：编码 */}
                    <span className="ob-toc-code mono">{p.code}</span>
                    {/* 界面元素 span：标题、名称 */}
                    <span className="ob-toc-name">{p.title}</span>
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="ob-toc-dots" />
                    {/* 界面元素 span：承载页面结构与交互控件 */}
                    <span className="ob-toc-sub mono">{p.sub}</span>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                ))}
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-right-foot mono">06 CHAPTERS · 01 KNOWLEDGE BASE</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="ob-cover">
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="ob-cover-front">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-cover-emblem">◈</div>
              {/* 界面元素 div：标题 */}
              <div className="ob-cover-title">条令知识工程</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-cover-sub mono">KNOWLEDGE ENGINEERING</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-cover-line" />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="ob-cover-foot mono">动态本体底座 · v2.0</div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="ob-cover-back" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="openbook-shadow" />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="bookshelf-caption">
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="mono">DOCTRINE · KNOWLEDGE · ENGINEERING</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span>条令知识工程 · 数字底座</span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
