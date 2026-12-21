import { useState } from 'react'
import { Database, FileText, Layers, Tag, GitBranch, Sparkles, UserRound, BookOpen, ChevronDown } from 'lucide-react'
import { provenanceApi, type ProvenanceData, type ProvenanceSource } from '@/lib/api'
import { useAsync } from '@/components/ui'

type Kind = 'instance' | 'ontology' | 'term'

const KIND_ICON: Record<string, typeof Database> = {
  document: FileText, version: FileText, channel: Sparkles, provider: Sparkles,
  evidence: BookOpen, ontology: Layers, audit: UserRound, term: Tag,
  alignment: GitBranch, source_ref: Database,
}
const KIND_COLOR: Record<string, string> = {
  document: 'var(--color-accent)', version: 'var(--color-accent)',
  channel: 'var(--color-signal)', provider: 'var(--color-signal)',
  evidence: 'var(--color-success)', ontology: 'var(--color-info)',
  audit: 'var(--color-warn)', term: 'var(--color-info)',
  alignment: 'var(--color-accent)', source_ref: 'var(--color-muted)',
}

function SourceRow({ s }: { s: ProvenanceSource }) {
  const [open, setOpen] = useState(false)
  const Icon = KIND_ICON[s.kind] || Database
  const color = KIND_COLOR[s.kind] || 'var(--color-muted)'
  const hasExtra = Object.keys(s.extra || {}).length > 0
  return (
    <div className="src-row">
      <button className="src-row-head" onClick={() => hasExtra && setOpen(o => !o)} disabled={!hasExtra}>
        <Icon size={13} style={{ color, flexShrink: 0 }} />
        <span className="src-dim" style={{ color }}>{s.dim}</span>
        <span className="src-ref mono">{s.ref}</span>
        {hasExtra && <ChevronDown size={12} className={open ? 'src-chev open' : 'src-chev'} />}
      </button>
      <div className="src-body">
        <div className="src-label">{s.label}</div>
        {s.detail && <div className="src-detail">{s.detail}</div>}
      </div>
      {open && hasExtra && (
        <pre className="src-extra">{JSON.stringify(s.extra, null, 2)}</pre>
      )}
    </div>
  )
}

/** 一件知识对象的多维来源。kind + id 即可复用。 */
export default function SourcePanel({ kind, id, compact = false }: {
  kind: Kind; id: number | null; compact?: boolean
}) {
  const data = useAsync<ProvenanceData | null>(
    () => id != null
      ? (kind === 'instance' ? provenanceApi.instance(id)
        : kind === 'ontology' ? provenanceApi.ontology(id) : provenanceApi.term(id))
      : Promise.resolve(null),
    [kind, id]
  )

  if (id == null) return <div className="src-empty">选择一条记录查看来源</div>
  if (data.loading) return <div className="src-empty">加载来源…</div>
  if (data.error) return <div className="src-empty" style={{ color: 'var(--color-danger)' }}>
    {data.error} <button className="btn btn-sm" onClick={() => data.reload()}>重试</button>
  </div>
  const sources = data.data?.sources || []
  const dimensions = data.data?.dimensions || []
  if (sources.length === 0) return <div className="src-empty">暂无来源信息</div>

  // 按维度分组，保留首次出现顺序
  const groups: { dim: string; items: ProvenanceSource[] }[] = []
  for (const s of sources) {
    let g = groups.find(x => x.dim === s.dim)
    if (!g) { g = { dim: s.dim, items: [] }; groups.push(g) }
    g.items.push(s)
  }
  const covered = dimensions.filter(d => d.present).length

  return (
    <div className={compact ? 'src-panel src-compact' : 'src-panel'}>
      {dimensions.length > 0 && (
        <div className="src-dim-map" title="统一九维来源契约：有值高亮，无值显式标注">
          <span className="src-dim-map-title">来源维度 {covered}/{dimensions.length}</span>
          <div className="src-dim-chips">
            {dimensions.map(d => (
              <span key={d.dim} className={`src-dim-chip ${d.present ? 'on' : 'off'}`}>
                {d.present ? '✓' : '—'} {d.dim}
              </span>
            ))}
          </div>
        </div>
      )}
      {groups.map(g => (
        <div className="src-group" key={g.dim}>
          <div className="src-group-title">
            {g.dim} <span className="src-count">{g.items.length}</span>
          </div>
          <div className="src-items">
            {g.items.map((s, i) => <SourceRow key={`${s.kind}-${s.ref}-${i}`} s={s} />)}
          </div>
        </div>
      ))}
    </div>
  )
}
