/** M41 条令知识页面：按"一条一条条令规定"检索与核验，而非浏览图谱。 */
import { useState } from 'react'  // 组件状态
import { Link } from 'react-router-dom'  // 页面跳转
import { BookOpen, Search, RefreshCw, CheckCircle2, ExternalLink, Sparkles } from 'lucide-react'  // 图标
import { PageHead, Loading, ErrorBox, Empty, useAsync, useToast, Pagination } from '@/components/ui'  // 通用 UI
import { statementsApi, type StatementItem } from '@/lib/api'  // 条目 API

// 五槽展示顺序与中文标签
const SLOTS = [
  ['subject', '执行主体'], ['task', '任务行动'], ['rule', '遵循规则'],  // 前三槽
  ['condition', '环境条件'], ['effect', '预期效果'],  // 后两槽
] as const

// 示例问题：直接对应用户的"装备→任务→规则→环境→效果"查询场景
const EXAMPLES = [
  '斯特赖克装甲车执行什么任务需要遵循什么规则，在什么环境下达成什么效果？',  // 装备五槽查询
  'Stryker vehicle 执行侦察任务需要遵循什么规则，在什么环境下达成什么效果？',  // 中英混合
  'ATP 3-21.21 有哪些条令规定？',  // 文号维度
]

/** 单条条令规定卡片：结构化五槽 + 原文证据 + 关联实例与修订入口。 */
function StatementCard({ item, onEdit }: { item: StatementItem; onEdit: (it: StatementItem) => void }) {
  // 出处标签：文号 + 页码
  const head = `${item.docNo || item.documentTitle || '条令'}${item.pageNo ? ' · P' + item.pageNo : ''}`  // 出处
  // 已解析槽位
  const filled = SLOTS.filter(([k]) => item[k])  // 非空槽位
  return (
    <div className="card" style={{ borderLeft: `3px solid ${item.grade === 'A' ? 'var(--color-signal)' : 'var(--color-border-strong)'}` }}>
      <div className="spread" style={{ alignItems: 'flex-start', gap: 12 }}>
        <div>
          <div className="row gap-2" style={{ flexWrap: 'wrap' }}>
            <span className="badge badge-info">{head}</span>  {/* 条令出处 */}
            <span className="badge">{item.grade} 级 · {Math.round(item.confidence * 100)}%</span>  {/* 质量分级 */}
            {item.status !== 'auto' && <span className="badge badge-ok">{item.status === 'confirmed' ? '已确认' : '已修订'}</span>}  {/* 复核状态 */}
          </div>
        </div>
        <div className="row gap-2">
          <button className="btn btn-sm" onClick={() => onEdit(item)}>修订 / 确认</button>  {/* 人工修订 */}
          <Link className="btn btn-sm" to={`/graph?instance=${item.instanceIds[0] || ''}`}>图谱下钻</Link>  {/* 图谱联动 */}
        </div>
      </div>

      {/* 核心：一条规定的五槽结构化表达 */}
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 8, marginTop: 12 }}>
        {filled.map(([k, label]) => (
          <div key={k} style={{ background: 'var(--color-surface-raised)', borderRadius: 6, padding: '8px 10px' }}>
            <div className="text-xs text-muted">{label}</div>  {/* 槽位标签 */}
            <div className="text-sm" style={{ marginTop: 3 }}>{item[k]}</div>  {/* 槽位原文值 */}
          </div>
        ))}
      </div>

      {/* 原文证据：逐字来自真实段落 */}
      <div className="text-xs text-muted" style={{ marginTop: 10, padding: '8px 10px', borderLeft: '2px solid var(--color-border)' }}>
        <span className="code">原文 P{item.pageNo ?? '—'} · 段落 {item.paragraphId ?? '—'}</span>  {/* 段落锚点 */}
        <div style={{ marginTop: 4, lineHeight: 1.5 }}>{item.statementText}</div>  {/* 规定句原文 */}
      </div>

      {/* 关联知识实例：把规定级条目与 6600 知识实例打通 */}
      {item.instanceIds.length > 0 && (
        <div className="row gap-1" style={{ flexWrap: 'wrap', marginTop: 8 }}>
          <span className="text-xs text-muted">关联实例 {item.instanceIds.length}：</span>  {/* 实例计数 */}
          {item.instanceIds.slice(0, 8).map(id => (
            <Link key={id} to={`/graph?instance=${id}`} className="code" title="在语义网中定位该实例">#{id}</Link>
          ))}
        </div>
      )}
    </div>
  )
}

/** 条令知识主页面 */
export default function Statements() {
  // 自然语言查询输入
  const [question, setQuestion] = useState('')  // 问句
  const [natural, setNatural] = useState<{ total: number; items: StatementItem[]; relaxed: boolean; parsed: Record<string, unknown> } | null>(null)  // 自然语言结果
  // 结构化五槽筛选
  const [filters, setFilters] = useState<Record<string, string>>({})  // 筛选条件
  const [page, setPage] = useState(1)  // 页码
  // 编辑态
  const [editing, setEditing] = useState<StatementItem | null>(null)  // 当前修订条目
  const [draft, setDraft] = useState<Record<string, string>>({})  // 修订草稿
  const [busy, setBusy] = useState(false)  // 提交中
  const toast = useToast()  // 通知

  // 统计与列表：真实库数据
  const stats = useAsync(() => statementsApi.stats(), [])  // 全局统计
  const list = useAsync(() => statementsApi.query({ ...filters, page, limit: 12 }), [filters, page])  // 结构化列表

  // 自然语言检索提交
  const ask = async (q: string) => {  // 执行问句检索
    const text = q.trim()  // 清理输入
    if (!text) return  // 空输入不请求
    setQuestion(text)  // 回填输入框
    setBusy(true)  // 开始请求
    try {  // 异常保护
      const r = await statementsApi.ask(text, 20)  // 调用真实检索
      setNatural(r)  // 保存结果
    } catch (e) {  // 请求失败
      toast(`检索失败：${(e as Error).message}`, 'error')  // 错误提示
    } finally {  // 收尾
      setBusy(false)  // 结束请求
    }
  }  // 结束检索

  // 进入修订态：填充当前槽位值
  const startEdit = (it: StatementItem) => {  // 打开编辑
    setEditing(it)  // 设置条目
    const d: Record<string, string> = {}  // 初始化草稿
    SLOTS.forEach(([k]) => { d[k] = (it[k] as string | null) || '' })  // 填入五槽
    setDraft(d)  // 保存草稿
  }  // 结束

  // 保存修订并刷新列表
  const saveEdit = async () => {  // 提交修订
    if (!editing) return  // 无编辑对象
    setBusy(true)  // 开始提交
    try {  // 异常保护
      const body: Record<string, string | null> = {}  // 请求体
      SLOTS.forEach(([k]) => { body[k] = draft[k]?.trim() || null })  // 五槽值
      await statementsApi.patch(editing.id, body)  // 保存修订
      toast('条令规定已修订并留痕')  // 成功提示
      setEditing(null)  // 关闭编辑
      setNatural(null)  // 清除旧的自然语言结果
      await list.reload()  // 刷新列表
    } catch (e) {  // 提交失败
      toast(`修订失败：${(e as Error).message}`, 'error')  // 错误提示
    } finally {  // 收尾
      setBusy(false)  // 结束提交
    }
  }  // 结束

  // 确认条目：人工复核闸门
  const confirm = async (id: number) => {  // 确认条目
    setBusy(true)  // 开始提交
    try {  // 异常保护
      await statementsApi.patch(id, { status: 'confirmed' })  // 标记已确认
      toast('已确认该条令规定')  // 成功提示
      setNatural(null)  // 清除旧结果
      await list.reload()  // 刷新列表
    } catch (e) {  // 确认失败
      toast(`确认失败：${(e as Error).message}`, 'error')  // 错误提示
    } finally {  // 收尾
      setBusy(false)  // 结束提交
    }
  }  // 结束

  // 全库重建条目（真实段落驱动）
  const rebuild = async () => {  // 重建条目
    setBusy(true)  // 开始重建
    try {  // 异常保护
      const r = await statementsApi.build()  // 调用后端重建
      toast(`已从真实段落重建 ${r.total ?? 0} 条条令规定`)  // 结果提示
      setNatural(null)  // 清除旧结果
      await list.reload()  // 刷新列表
      await stats.reload()  // 刷新统计
    } catch (e) {  // 重建失败
      toast(`重建失败：${(e as Error).message}`, 'error')  // 错误提示
    } finally {  // 收尾
      setBusy(false)  // 结束重建
    }
  }  // 结束

  // 加载/错误态
  if (stats.error || list.error) return <><PageHead title="条令知识" /><ErrorBox message={stats.error || list.error} /></>  // 异常返回
  if (!stats.data || !list.data) return <Loading />  // 加载占位

  // 统计摘要
  const st = stats.data as Record<string, unknown>  // 统计字典
  const grades = (st.grades || {}) as Record<string, number>  // 分级统计
  const slots = (st.slots || {}) as Record<string, number>  // 槽位覆盖
  // 当前展示条目：自然语言结果优先，否则结构化列表
  const items = natural ? natural.items : list.data.items  // 条目集合
  const total = natural ? natural.total : list.data.total  // 真实总数

  return (
    <div>
      <PageHead title="条令知识" actions={
        <button className="btn btn-sm" disabled={busy} onClick={rebuild}><RefreshCw size={14} /> 从原文重建条目</button>
      } />

      {/* 统计条：真实条目规模与五槽覆盖 */}
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 10, marginBottom: 14 }}>
        <div className="card"><div className="text-xs text-muted">真实条令规定</div><div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{Number(st.total ?? 0)}</div><div className="text-xs text-muted">覆盖 {Number(st.documents ?? 0)} 份条令</div></div>  {/* 总数 */}
        <div className="card"><div className="text-xs text-muted">A / B / C 分级</div><div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{Number(grades.A ?? 0)} / {Number(grades.B ?? 0)} / {Number(grades.C ?? 0)}</div><div className="text-xs text-muted">A 级五槽最完整</div></div>  {/* 分级 */}
        <div className="card"><div className="text-xs text-muted">五槽覆盖</div><div className="text-sm" style={{ marginTop: 4 }}>主体 {Number(slots.subject ?? 0)} · 任务 {Number(slots.task ?? 0)} · 规则 {Number(slots.rule ?? 0)}</div><div className="text-xs text-muted" style={{ marginTop: 4 }}>环境 {Number(slots.condition ?? 0)} · 效果 {Number(slots.effect ?? 0)}</div></div>  {/* 槽位 */}
        <div className="card"><div className="text-xs text-muted">实例挂接</div><div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{Number(st.instanceAligned ?? 0)}</div><div className="text-xs text-muted">与 6600 知识实例互链</div></div>  {/* 实例互链 */}
      </div>

      {/* 自然语言查询：直接按用户业务语言表达 */}
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="card-title row gap-2"><Sparkles size={16} /> 按条令规定提问</div>  {/* 标题 */}
        <div className="row gap-2" style={{ marginTop: 8 }}>
          <input className="input" style={{ flex: 1 }} placeholder="例如：某装备执行什么任务需要遵循什么规则，在什么环境下达成什么效果？"
            value={question} onChange={e => setQuestion(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') void ask(question) }} />  {/* 问句输入 */}
          <button className="btn btn-primary" disabled={busy} onClick={() => void ask(question)}><Search size={14} /> 检索规定</button>  {/* 检索按钮 */}
        </div>
        <div className="row gap-2" style={{ flexWrap: 'wrap', marginTop: 8 }}>
          {EXAMPLES.map(ex => (
            <button key={ex} className="btn btn-sm" onClick={() => void ask(ex)}>{ex.slice(0, 28)}…</button>
          ))}
          {natural && <button className="btn btn-sm" onClick={() => setNatural(null)}>清除问句结果</button>}
        </div>
        {natural && (
          <div className="text-xs text-muted" style={{ marginTop: 8 }}>
            命中 <strong>{natural.total}</strong> 条真实条令规定{natural.relaxed ? '（已按核心条件放宽匹配）' : ''}；解析条件：
            <span className="code"> {JSON.stringify(natural.parsed)}</span>  {/* 解析回显 */}
          </div>
        )}
      </div>

      {/* 结构化五槽筛选 */}
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="card-title row gap-2"><BookOpen size={16} /> 五槽精确筛选</div>  {/* 标题 */}
        <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 8, marginTop: 8 }}>
          {SLOTS.map(([k, label]) => (
            <input key={k} className="input" placeholder={label} value={filters[k] || ''}  /* 槽位筛选输入 */
              onChange={e => { setNatural(null); setFilters(f => ({ ...f, [k]: e.target.value })); setPage(1) }} />
          ))}
          <input className="input" placeholder="文号（如 ATP 3-21.21）" value={filters.docNo || ''}  /* 文号筛选 */
            onChange={e => { setNatural(null); setFilters(f => ({ ...f, docNo: e.target.value })); setPage(1) }} />
          <select className="input" value={filters.grade || ''} onChange={e => { setNatural(null); setFilters(f => ({ ...f, grade: e.target.value })); setPage(1) }}>  {/* 分级筛选 */}
            <option value="">全部等级</option><option value="A">A 级</option><option value="B">B 级</option><option value="C">C 级</option>
          </select>
        </div>
      </div>

      {/* 修订面板 */}
      {editing && (
        <div className="card" style={{ marginBottom: 14, border: '1px solid var(--color-signal)' }}>
          <div className="card-title">修订条令规定 #{editing.id} · {editing.docNo} P{editing.pageNo}</div>  {/* 标题 */}
          <div className="text-xs text-muted" style={{ marginTop: 4 }}>原文始终保留作为证据锚点；修订仅作用于结构化槽位并写入审计。</div>  {/* 口径说明 */}
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 8, marginTop: 10 }}>
            {SLOTS.map(([k, label]) => (
              <div key={k}>
                <div className="text-xs text-muted">{label}</div>  {/* 标签 */}
                <input className="input" value={draft[k] || ''} onChange={e => setDraft(d => ({ ...d, [k]: e.target.value }))} />  {/* 输入 */}
              </div>
            ))}
          </div>
          <div className="row gap-2" style={{ marginTop: 10 }}>
            <button className="btn btn-primary btn-sm" disabled={busy} onClick={saveEdit}><CheckCircle2 size={14} /> 保存修订</button>  {/* 保存 */}
            <button className="btn btn-sm" disabled={busy} onClick={() => void confirm(editing.id)}>标记已确认</button>  {/* 确认 */}
            <button className="btn btn-sm" onClick={() => setEditing(null)}>取消</button>  {/* 取消 */}
          </div>
        </div>
      )}

      {/* 规定级结果列表：一条一条的条令知识 */}
      <div className="spread" style={{ marginBottom: 8 }}>
        <div className="card-title">条令规定清单 · 共 {total} 条</div>  {/* 总数 */}
        <span className="text-xs text-muted">结构化五槽来自真实段落逐字锚定，零演示数据</span>  {/* 数据口径 */}
      </div>
      {items.length === 0 ? <Empty text="未检索到匹配的条令规定，可放宽筛选条件或从原文重建条目" /> : (  // 空态
        <div className="stack" style={{ gap: 10 }}>
          {items.map(it => <StatementCard key={it.id} item={it} onEdit={startEdit} />)}  {/* 条目卡片 */}
        </div>
      )}
      {!natural && list.data.total > 12 && (
        <div style={{ marginTop: 12 }}><Pagination page={page} limit={12} total={list.data.total} onPage={setPage} /></div>
      )}
      <div className="text-xs text-muted" style={{ marginTop: 10 }}>
        <ExternalLink size={12} /> 点击「图谱下钻」或实例编号，可从该条令规定跳转到对应知识实例与证据链。
      </div>
    </div>
  )
}
