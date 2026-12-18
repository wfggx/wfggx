import { useState } from 'react'
import { BookMarked, Network, Plus, Layers } from 'lucide-react'
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast } from '@/components/ui'
import { termsApi } from '@/lib/api'
import { label } from '@/lib/labels'

export default function Terms() {
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [tab, setTab] = useState<'terms' | 'ontology'>('terms')
  const [newTerm, setNewTerm] = useState('')

  const terms = useAsync(() => termsApi.list({ limit: 200, ...(search ? { search } : {}) }), [search])
  const nodes = useAsync(
    () => tab === 'ontology' ? termsApi.ontologyNodes({ limit: 300 }) : Promise.resolve({ items: [] as Record<string, unknown>[] }),
    [tab]
  )

  const items = terms.data?.items || []

  async function toOntology(termId: number | null) {
    try {
      const r = termId
        ? await termsApi.toOntology(termId)
        : await termsApi.batchToOntology({ termIds: [...selected] })
      const created = (r as { created?: number; count?: number; promoted?: number })?.created
        ?? (r as { count?: number })?.count ?? (r as { promoted?: number })?.promoted
      toast(created != null
        ? `已沉淀 ${created} 个术语为 L1 领域本体节点`
        : '术语已进入领域本体')
      terms.reload(); nodes.reload(); setSelected(new Set())
    } catch (e) { toast((e as Error).message, 'error') }
  }

  async function addTerm() {
    if (!newTerm.trim()) { toast('请输入术语', 'error'); return }
    try {
      await termsApi.create({ canonical: newTerm.trim(), language: 'en', classification: 0 })
      toast('术语已创建'); setNewTerm(''); terms.reload()
    } catch (e) { toast((e as Error).message, 'error') }
  }

  return (
    <div className="stack">
      <PageHead title="术语与领域本体" desc="术语库管理，并将术语批量沉淀为 L1 领域本体节点" />

      <div className="card">
        <div className="tabs">
          <button className={`tab ${tab === 'terms' ? 'active' : ''}`} onClick={() => setTab('terms')}><BookMarked size={14} /> 术语库</button>
          <button className={`tab ${tab === 'ontology' ? 'active' : ''}`} onClick={() => setTab('ontology')}><Layers size={14} /> 领域本体节点</button>
        </div>
      </div>

      {tab === 'terms' ? (
        <>
          <div className="card">
            <div className="form-row">
              <div className="field" style={{ minWidth: 220, flex: 1, margin: 0 }}>
                <label className="field-label">搜索术语</label>
                <input className="input" value={search} onChange={e => setSearch(e.target.value)} placeholder="canonical 或别名" />
              </div>
              <div className="field" style={{ minWidth: 220, margin: 0 }}>
                <label className="field-label">新增术语</label>
                <div className="row"><input className="input" value={newTerm} onChange={e => setNewTerm(e.target.value)} placeholder="输入英文术语" />
                  <button className="btn btn-sm" onClick={addTerm}><Plus size={13} /></button></div>
              </div>
            </div>
            <div className="row mt-4">
              <button className="btn btn-sm btn-primary" disabled={selected.size === 0} onClick={() => toOntology(null)}>
                <Network size={13} /> 选中进本体（{selected.size}）
              </button>
              <span className="text-sm text-muted">术语是要素抽取与知识实例的语义锚点，进入本体后可在语义网中呈现</span>
            </div>
          </div>
          <div className="card">
            <div className="card-title"><BookMarked size={14} style={{ verticalAlign: 'middle' }} /> 术语（{items.length}）</div>
            {terms.loading ? <Loading /> : terms.error ? <ErrorBox message={terms.error} onRetry={terms.reload} /> :
              items.length === 0 ? <Empty text="暂无术语" /> : (
                <div style={{ maxHeight: 600, overflow: 'auto' }}>
                  <table className="data-table">
                    <thead><tr><th></th><th>标准术语</th><th>别名/缩写</th><th>语言</th><th>领域</th><th>本体归属</th><th>操作</th></tr></thead>
                    <tbody>{items.map((t: Record<string, unknown>) => {
                      const linked = (t.ontologyNodeIds as number[]) || []
                      return (
                        <tr key={String(t.id)}>
                          <td><input type="checkbox" checked={selected.has(Number(t.id))} onChange={e => {
                            const s = new Set(selected); e.target.checked ? s.add(Number(t.id)) : s.delete(Number(t.id)); setSelected(s)
                          }} /></td>
                          <td><b>{String(t.canonical)}</b></td>
                          <td className="text-sm">{(t.alts as string[])?.slice(0, 3).join(' / ') || '—'}</td>
                          <td className="mono">{String(t.language)}</td>
                          <td>{String(t.domain ?? '—')}</td>
                          <td>{linked.length > 0 ? <span className="badge badge-ok">L1 #{linked[0]}</span> : <span className="badge badge-warn">未归属</span>}</td>
                          <td><button className="btn btn-sm" onClick={() => toOntology(Number(t.id))}><Network size={12} /> 进本体</button></td>
                        </tr>
                      )
                    })}</tbody>
                  </table>
                </div>
              )}
          </div>
        </>
      ) : (
        <div className="card">
          <div className="card-title"><Layers size={14} style={{ verticalAlign: 'middle' }} /> 本体节点（{(nodes.data?.items || []).length}）</div>
          {nodes.loading ? <Loading /> : nodes.error ? <ErrorBox message={nodes.error} onRetry={nodes.reload} /> :
            (nodes.data?.items || []).length === 0 ? <Empty text="暂无本体节点，可在术语库勾选术语后批量沉淀" /> : (
            <div style={{ maxHeight: 620, overflow: 'auto' }}>
              <table className="data-table">
                <thead><tr><th>ID</th><th>名称</th><th>英文名</th><th>层级</th><th>数据组</th><th>语义角色</th><th>冻结</th></tr></thead>
                <tbody>{(nodes.data?.items || []).map((n: Record<string, unknown>) => (
                  <tr key={String(n.id)}>
                    <td className="mono">{String(n.id)}</td>
                    <td>{String(n.label_zh)}</td>
                    <td className="text-sm">{String(n.label_en ?? '—')}</td>
                    <td><span className={`badge ${n.layer === 'L0' ? 'badge-info' : 'badge-ok'}`}>{label('layer', n.layer)}</span></td>
                    <td>{String(n.data_group ?? '—')}</td>
                    <td className="text-sm">{String(n.semantic_role).split(',').map((r: string) => label('semanticRole', r.trim())).join('、') || '—'}</td>
                    <td>{n.frozen ? '已冻结' : '—'}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
