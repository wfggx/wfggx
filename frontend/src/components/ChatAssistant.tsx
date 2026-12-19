import { useState, useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { MessageSquare, X, Send, Sparkles, Trash2, PanelLeft, ExternalLink } from 'lucide-react'
import { chatApi, type ChatMessage, type ChatSession } from '@/lib/api'

/** 从当前 URL 提取场景上下文——自动感知，用户无需手动说明 */
function collectContext(location: ReturnType<typeof useLocation>): Record<string, unknown> {
  const params = new URLSearchParams(location.search)
  const ctx: Record<string, unknown> = { page: location.pathname }
  const idKeys = ['id', 'documentId', 'versionId', 'instanceId', 'nodeId']
  for (const k of idKeys) {
    const v = params.get(k)
    if (v) ctx[k] = /^\d+$/.test(v) ? Number(v) : v
  }
  const code = params.get('code') || params.get('viewCode')
  if (code) ctx.viewCode = code
  const node = params.get('node')
  if (node) ctx.nodeKey = node
  return ctx
}

const SUGGESTIONS = [
  '当前页面有哪些关键知识？',
  '推荐我关注的相关内容',
  '统计一下知识库现状',
  '有哪些视图模型？',
]

export default function ChatAssistant() {
  const location = useLocation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [sessionId, setSessionId] = useState<number | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [showHistory, setShowHistory] = useState(false)
  const [expandedEvidence, setExpandedEvidence] = useState<Set<number>>(new Set())
  const scrollRef = useRef<HTMLDivElement>(null)
  const context = collectContext(location)

  function toggleEvidence(id: number) {
    setExpandedEvidence(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id); else next.add(id)
      return next
    })
  }

  useEffect(() => {
    if (open) chatApi.listSessions().then(setSessions).catch(() => setSessions([]))
  }, [open])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, busy])

  async function send(text: string) {
    const q = text.trim()
    if (!q || busy) return
    setInput('')
    setMessages(m => [...m, { id: Date.now(), role: 'user', content: q }])
    setBusy(true)
    try {
      const reply = await chatApi.ask(q, sessionId, context)
      if (!sessionId && reply.id) setSessionId((reply as ChatMessage & { sessionId?: number }).sessionId ?? null)
      setMessages(m => [...m, reply])
      chatApi.listSessions().then(setSessions).catch(() => {})
    } catch (e) {
      setMessages(m => [...m, {
        id: Date.now() + 1, role: 'assistant',
        content: `抱歉，助手暂时不可用：${e instanceof Error ? e.message : '未知错误'}`,
      }])
    } finally {
      setBusy(false)
    }
  }

  async function openSession(s: ChatSession) {
    try {
      const full = await chatApi.getSession(s.id)
      setMessages(full.messages || [])
      setSessionId(s.id)
      setShowHistory(false)
    } catch { /* 忽略 */ }
  }

  async function newChat() {
    setSessionId(null)
    setMessages([])
    setShowHistory(false)
  }

  async function removeSession(id: number) {
    try {
      await chatApi.deleteSession(id)
      setSessions(ls => ls.filter(s => s.id !== id))
      if (id === sessionId) await newChat()
    } catch { /* 忽略 */ }
  }

  function jump(path: string) {
    const route = path.startsWith('/') ? path : `/${path}`
    setOpen(false)
    navigate(route)
  }

  return (
    <>
      <button
        className={`chat-fab${open ? ' open' : ''}`}
        onClick={() => setOpen(o => !o)}
        title="知识助手"
        aria-label="打开知识助手"
      >
        {open ? <X /> : <MessageSquare />}
      </button>
      {open && (
        <aside className="chat-panel" aria-label="知识助手对话面板">
          <div className="chat-head">
            <div className="chat-head-title">
              <Sparkles size={16} />
              <span>知识助手</span>
              <span className="chat-model-tag">本地模型</span>
            </div>
            <div className="chat-head-actions">
              <button className="chat-icon-btn" onClick={() => setShowHistory(h => !h)} title="历史会话">
                <PanelLeft size={15} />
              </button>
              <button className="chat-icon-btn" onClick={newChat} title="新对话">
                <Sparkles size={15} />
              </button>
            </div>
          </div>

          <div className="chat-context">
            <span className="chat-context-tag">当前场景</span>
            <span className="chat-context-path">{location.pathname}</span>
          </div>

          {showHistory && (
            <div className="chat-history">
              <div className="chat-history-title">历史会话</div>
              {sessions.length === 0 && <div className="chat-history-empty">暂无历史会话</div>}
              {sessions.map(s => (
                <div key={s.id} className="chat-history-row">
                  <button className="chat-history-item" onClick={() => openSession(s)}>{s.title}</button>
                  <button className="chat-icon-btn" onClick={() => removeSession(s.id)} title="删除">
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="chat-messages" ref={scrollRef}>
            {messages.length === 0 && (
              <div className="chat-welcome">
                <div className="chat-welcome-icon"><Sparkles size={22} /></div>
                <div className="chat-welcome-title">你好，我是知识助手</div>
                <div className="chat-welcome-desc">
                  我能查询术语、实例、链路与证据，并结合当前页面给你推荐。回答基于知识库真实数据。
                </div>
                <div className="chat-suggestions">
                  {SUGGESTIONS.map(s => (
                    <button key={s} className="chat-suggestion" onClick={() => send(s)}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.map(m => {
              const ev = m.role === 'assistant' ? m.evidence : undefined
              const fid = m.fidelity ?? ev?.fidelity
              const showFidelity = typeof fid === 'number' && (ev?.sentences?.length ?? 0) > 0
              const isOpen = expandedEvidence.has(m.id)
              return (
                <div key={m.id} className={`chat-msg ${m.role}`}>
                  <div className="chat-msg-bubble">
                    {m.role === 'assistant' && m.intentLabel && (
                      <div className="chat-msg-meta">
                        {m.intentLabel} · {m.channel === 'ollama' ? '本地模型' : '确定性检索'}
                        {showFidelity && (
                          <span className={`chat-fidelity ${fid >= 0.99 ? 'high' : fid >= 0.6 ? 'mid' : 'low'}`}>
                            保真 {Math.round(fid * 100)}%
                          </span>
                        )}
                      </div>
                    )}
                    <div className="chat-msg-content">{m.content}</div>
                    {showFidelity && (
                      <div className="chat-evidence">
                        <button className="chat-evidence-toggle" onClick={() => toggleEvidence(m.id)}>
                          <span className="chat-evidence-dot" />
                          {isOpen ? '收起逐句核对' : `逐句核对 · ${ev!.sentences.length} 句`}
                          <span className="chat-evidence-caret">{isOpen ? '▴' : '▾'}</span>
                        </button>
                        {isOpen && (
                          <div className="chat-evidence-list">
                            {ev!.sentences.map((s, i) => (
                              <div key={i} className={`chat-evidence-row ${s.status}`}>
                                <div className="chat-evidence-claim">
                                  <span className="chat-evidence-badge">
                                    {s.status === 'grounded' ? '已核实' : s.status === 'partial' ? '部分引用' : '未核实'}
                                  </span>
                                  <span>{s.claim}</span>
                                </div>
                                {s.evidence && (
                                  <blockquote className="chat-evidence-quote">
                                    {s.evidence.quote}
                                    <cite>
                                      [{s.evidence.id}]
                                      {s.evidence.doc ? ` · ${s.evidence.doc}` : ''}
                                      {s.evidence.page ? ` · 第${s.evidence.page}页` : ''}
                                    </cite>
                                  </blockquote>
                                )}
                                {s.reasons.length > 0 && (
                                  <div className="chat-evidence-reason">提示：{s.reasons.join('、')}</div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                    {m.citations && m.citations.length > 0 && (
                      <div className="chat-cites">
                        {m.citations.slice(0, 4).map((c, i) => (
                          <button key={i} className="chat-cite" onClick={() => jump(c.path)}>
                            {c.label} <ExternalLink size={10} />
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
            {busy && (
              <div className="chat-msg assistant">
                <div className="chat-msg-bubble"><div className="chat-typing"><i /><i /><i /></div></div>
              </div>
            )}
          </div>

          <form className="chat-input-row" onSubmit={e => { e.preventDefault(); void send(input) }}>
            <input
              value={input}
              onChange={e => setInput(e.target.value)}
              placeholder="问一个知识问题…"
              disabled={busy}
              aria-label="输入问题"
            />
            <button className="chat-send" type="submit" disabled={busy || !input.trim()} title="发送">
              <Send size={16} />
            </button>
          </form>
        </aside>
      )}
    </>
  )
}
