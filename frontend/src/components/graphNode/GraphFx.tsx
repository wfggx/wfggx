/** 图谱视觉特效 defs：球体明暗渐变、高光、发光滤镜。
 *  语义网与视图 GraphView 两处 SVG 复用，统一 id（同一时刻仅一个图谱页挂载）。
 *  注意：defs 内不使用 <circle>/<line>，避免污染 E2E 对节点圆与边的计数。 */
export default function GraphFx() {
  return (
    <defs>
      {/* 球体明暗：左上高光 → 右下暗边，叠加在节点主圆上形成立体球感 */}
      <radialGradient id="kg-sphere" cx="34%" cy="26%" r="74%">
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.28" />
        <stop offset="32%" stopColor="#ffffff" stopOpacity="0.03" />
        <stop offset="66%" stopColor="#000000" stopOpacity="0.10" />
        <stop offset="100%" stopColor="#000000" stopOpacity="0.68" />
      </radialGradient>
      {/* 顶部高光点 */}
      <radialGradient id="kg-spec" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stopColor="#ffffff" stopOpacity="0.42" />
        <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
      </radialGradient>
      {/* 发光滤镜：用于选中/活跃节点与骨架边 */}
      <filter id="kg-glow" x="-70%" y="-70%" width="240%" height="240%">
        <feGaussianBlur stdDeviation="2.6" result="b" />
        <feMerge>
          <feMergeNode in="b" />
          <feMergeNode in="SourceGraphic" />
        </feMerge>
      </filter>
      <filter id="kg-glow-strong" x="-100%" y="-100%" width="300%" height="300%">
        <feGaussianBlur stdDeviation="4" result="b" />
        <feMerge>
          <feMergeNode in="b" />
          <feMergeNode in="b" />
          <feMergeNode in="SourceGraphic" />
        </feMerge>
      </filter>
    </defs>
  )
}
