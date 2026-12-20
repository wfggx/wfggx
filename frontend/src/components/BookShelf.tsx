/** 登录页立体书：一本 3D 书自动翻开，封面掀开后露出内页目录（6 个知识能力域），
 *  内页逐条高亮翻阅。纯 CSS 3D transform，无外部图片依赖。 */
const PAGES = [
  { code: '01', title: '术语要素', sub: 'TERM MINING', color: 'var(--color-accent)' },
  { code: '02', title: '领域本体', sub: 'ONTOLOGY', color: 'var(--color-signal)' },
  { code: '03', title: '术语对齐', sub: 'ALIGNMENT', color: '#4ADE80' },
  { code: '04', title: '语义网络', sub: 'KNOWLEDGE GRAPH', color: '#A78BFA' },
  { code: '05', title: '视图投影', sub: 'DoDAF VIEWS', color: '#F472B6' },
  { code: '06', title: '智能问答', sub: 'AI ASSISTANT', color: '#22D3EE' },
]

export default function BookShelf() {
  return (
    <div className="bookshelf" aria-hidden="true">
      <div className="bookshelf-glow" />
      <div className="openbook-scene">
        <div className="openbook">
          <div className="ob-spine" />
          <div className="ob-page ob-page-left">
            <div className="ob-page-inner">
              <div className="ob-eyebrow mono">DOCTRINE · KNOWLEDGE · ENGINEERING</div>
              <div className="ob-logo">条令知识工程</div>
              <div className="ob-rule" />
              <div className="ob-vol mono">VOL. 01 / 动态本体底座</div>
              <div className="ob-quote">以条令为经，以本体为纬，织就知识之网</div>
              <div className="ob-left-foot mono">KNOWLEDGE ENGINEERING PLATFORM</div>
            </div>
          </div>
          <div className="ob-page ob-page-right">
            <div className="ob-page-inner">
              <div className="ob-toc-title">目 录 · CONTENTS</div>
              <div className="ob-toc">
                {PAGES.map((p, i) => (
                  <div className="ob-toc-row" key={p.code} style={{ ['--row-delay' as string]: `${i * 0.9}s`, ['--row-color' as string]: p.color }}>
                    <span className="ob-toc-code mono">{p.code}</span>
                    <span className="ob-toc-name">{p.title}</span>
                    <span className="ob-toc-dots" />
                    <span className="ob-toc-sub mono">{p.sub}</span>
                  </div>
                ))}
              </div>
              <div className="ob-right-foot mono">06 CHAPTERS · 01 KNOWLEDGE BASE</div>
            </div>
          </div>
          <div className="ob-cover">
            <div className="ob-cover-front">
              <div className="ob-cover-emblem">◈</div>
              <div className="ob-cover-title">条令知识工程</div>
              <div className="ob-cover-sub mono">KNOWLEDGE ENGINEERING</div>
              <div className="ob-cover-line" />
              <div className="ob-cover-foot mono">动态本体底座 · v2.0</div>
            </div>
            <div className="ob-cover-back" />
          </div>
        </div>
        <div className="openbook-shadow" />
      </div>
      <div className="bookshelf-caption">
        <span className="mono">DOCTRINE · KNOWLEDGE · ENGINEERING</span>
        <span>条令知识工程 · 数字底座</span>
      </div>
    </div>
  )
}
