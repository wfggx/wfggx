/** 数字图书盒 3D 立体展示：登录页背景的知识书架。
 *  纯 CSS 3D transform，无外部图片依赖；每本书代表平台的一个知识能力域。 */
const BOOKS = [
  { code: '01', title: '术语要素', sub: 'TERM', color: 'var(--color-accent)', h: 148 },
  { code: '02', title: '领域本体', sub: 'ONTO', color: 'var(--color-signal)', h: 168 },
  { code: '03', title: '术语对齐', sub: 'ALIGN', color: '#4ADE80', h: 132 },
  { code: '04', title: '语义网络', sub: 'GRAPH', color: '#A78BFA', h: 180 },
  { code: '05', title: '视图投影', sub: 'DODAF', color: '#F472B6', h: 156 },
  { code: '06', title: '智能问答', sub: 'ASSIST', color: '#22D3EE', h: 142 },
]

export default function BookShelf() {
  return (
    <div className="bookshelf" aria-hidden="true">
      <div className="bookshelf-glow" />
      <div className="bookshelf-scene">
        <div className="bookshelf-row">
          {BOOKS.map((b, i) => (
            <div className="book-slot" key={b.code} style={{ animationDelay: `${i * 0.12}s` }}>
              <div
                className="book-3d"
                style={{
                  height: b.h,
                  ['--book-color' as string]: b.color,
                  transform: `rotateY(-16deg) rotateX(3deg) translateY(${i % 2 ? -6 : 0}px)`,
                }}
              >
                <div className="book-face">
                  <div className="book-code">{b.code}</div>
                  <div className="book-title">{b.title}</div>
                  <div className="book-sub">{b.sub}</div>
                  <div className="book-lines"><i /><i /><i /></div>
                  <div className="book-edge" />
                </div>
                <div className="book-spine" />
                <div className="book-top" />
              </div>
              <div className="book-shadow" />
            </div>
          ))}
        </div>
        <div className="bookshelf-base" />
      </div>
      <div className="bookshelf-caption">
        <span className="mono">DOCTRINE · KNOWLEDGE · ENGINEERING</span>
        <span>条令知识工程 · 数字底座</span>
      </div>
    </div>
  )
}
