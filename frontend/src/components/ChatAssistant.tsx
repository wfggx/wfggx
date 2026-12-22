// 模块依赖：副作用钩子、组件状态、可变引用，供本文件使用
import { useState, useEffect, useRef } from 'react'
// 模块依赖：路由，供本文件使用
import { useLocation, useNavigate } from 'react-router-dom'
// 模块依赖：import { MessageSquare, X, Send, Sparkles, Trash2, PanelLeft，供本文件使用
import { MessageSquare, X, Send, Sparkles, Trash2, PanelLeft, ExternalLink } from 'lucide-react'
// 模块依赖：后端接口客户端，供本文件使用
import { chatApi, type ChatMessage, type ChatSession } from '@/lib/api'

/** 从当前 URL 提取场景上下文——自动感知，用户无需手动说明 */
function collectContext(location: ReturnType<typeof useLocation>): Record<string, unknown> {
  // 声明 请求参数：位置、请求参数
  const params = new URLSearchParams(location.search)
  // 处理位置、页码
  const ctx: Record<string, unknown> = { page: location.pathname }
  // 声明 idKeys：文档标识、知识实例标识、版本标识
  const idKeys = ['id', 'documentId', 'versionId', 'instanceId', 'nodeId']
  // 遍历处理：for (const k of idKeys) {，逐项生成或校验结果
  for (const k of idKeys) {
    // 声明 v：请求参数
    const v = params.get(k)
    // 条件分支：数值工具，按判定结果选择执行路径
    if (v) ctx[k] = /^\d+$/.test(v) ? Number(v) : v
  }
  // 声明 编码：请求参数、编码
  const code = params.get('code') || params.get('viewCode')
  // 条件分支：编码，按判定结果选择执行路径
  if (code) ctx.viewCode = code
  // 声明 节点：请求参数、节点
  const node = params.get('node')
  // 条件分支：节点，按判定结果选择执行路径
  if (node) ctx.nodeKey = node
  // 返回return ctx，交付给调用方或渲染层
  return ctx
}

// 声明 SUGGESTIONS：保存当前计算或界面状态
const SUGGESTIONS = [
  // 处理'当前页面有哪些关键知识？',
  '当前页面有哪些关键知识？',
  // 处理'推荐我关注的相关内容',
  '推荐我关注的相关内容',
  // 处理'统计一下知识库现状',
  '统计一下知识库现状',
  // 处理'有哪些视图模型？',
  '有哪些视图模型？',
]

// 模块依赖：函数要素、导出，供本文件使用
export default function ChatAssistant() {
  // 声明 位置：位置
  const location = useLocation()
  // 声明 页面跳转：页面跳转
  const navigate = useNavigate()
  // 组件状态：状态变化触发界面重绘
  const [open, setOpen] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [messages, setMessages] = useState<ChatMessage[]>([])
  // 组件状态：状态变化触发界面重绘
  const [sessionId, setSessionId] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [input, setInput] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [busy, setBusy] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [sessions, setSessions] = useState<ChatSession[]>([])
  // 组件状态：状态变化触发界面重绘
  const [showHistory, setShowHistory] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [expandedEvidence, setExpandedEvidence] = useState<Set<number>>(new Set())
  // 声明 scrollRef：可变引用
  const scrollRef = useRef<HTMLDivElement>(null)
  // 声明 context：位置
  const context = collectContext(location)

  // 定义处理逻辑：函数要素，封装可复用行为
  function toggleEvidence(id: number) {
    // 定义处理逻辑：setExpandedEvidence(prev => {，封装可复用行为
    setExpandedEvidence(prev => {
      // 声明 next：保存当前计算或界面状态
      const next = new Set(prev)
      // 条件分支：if (next.has(id)) next.delete(id); else next.add(id)，按判定结果选择执行路径
      if (next.has(id)) next.delete(id); else next.add(id)
      // 返回return next，交付给调用方或渲染层
      return next
    })
  }

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 条件分支：if (open) chatApi.listSessions().then(setSessions).catch(() ，按判定结果选择执行路径
    if (open) chatApi.listSessions().then(setSessions).catch(() => setSessions([]))
  // 处理}, [open])
  }, [open])

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 处理scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeigh
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  // 处理}, [messages, busy])
  }, [messages, busy])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function send(text: string) {
    // 声明 q：保存当前计算或界面状态
    const q = text.trim()
    // 条件分支：if (!q || busy) return，按判定结果选择执行路径
    if (!q || busy) return
    // 处理setInput('')
    setInput('')
    // 处理角色、日期时间
    setMessages(m => [...m, { id: Date.now(), role: 'user', content: q }])
    // 处理setBusy(true)
    setBusy(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 reply：保存当前计算或界面状态
      const reply = await chatApi.ask(q, sessionId, context)
      // 条件分支：if (!sessionId && reply.id) setSessionId((reply as ChatMessa，按判定结果选择执行路径
      if (!sessionId && reply.id) setSessionId((reply as ChatMessage & { sessionId?: number }).sessionId ?? null)
      // 处理setMessages(m => [...m, reply])
      setMessages(m => [...m, reply])
      // 定义处理逻辑：chatApi.listSessions().then(setSessions).catch(() => {})，封装可复用行为
      chatApi.listSessions().then(setSessions).catch(() => {})
    // 处理} catch (e) {
    } catch (e) {
      // 处理setMessages(m => [...m, {
      setMessages(m => [...m, {
        // 处理角色、日期时间
        id: Date.now() + 1, role: 'assistant',
        // 处理content: `抱歉，助手暂时不可用：${e instanceof Error ? e.message : '未知错误'}`
        content: `抱歉，助手暂时不可用：${e instanceof Error ? e.message : '未知错误'}`,
      }])
    // 处理} finally {
    } finally {
      // 处理setBusy(false)
      setBusy(false)
    }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function openSession(s: ChatSession) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 full：保存当前计算或界面状态
      const full = await chatApi.getSession(s.id)
      // 处理setMessages(full.messages || [])
      setMessages(full.messages || [])
      // 处理setSessionId(s.id)
      setSessionId(s.id)
      // 处理setShowHistory(false)
      setShowHistory(false)
    } catch { /* 忽略 */ }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function newChat() {
    // 处理setSessionId(null)
    setSessionId(null)
    // 处理setMessages([])
    setMessages([])
    // 处理setShowHistory(false)
    setShowHistory(false)
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function removeSession(id: number) {
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await chatApi.deleteSession(id)，获取或写入真实数据
      await chatApi.deleteSession(id)
      // 处理setSessions(ls => ls.filter(s => s.id !== id))
      setSessions(ls => ls.filter(s => s.id !== id))
      // 条件分支：if (id === sessionId) await newChat()，按判定结果选择执行路径
      if (id === sessionId) await newChat()
    } catch { /* 忽略 */ }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function jump(path: string) {
    // 声明 route：保存当前计算或界面状态
    const route = path.startsWith('/') ? path : `/${path}`
    // 处理setOpen(false)
    setOpen(false)
    // 处理页面跳转
    navigate(route)
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 处理<>
    <>
      {/* 界面元素 button：承载页面结构与交互控件 */}
      <button
        className={`chat-fab${open ? ' open' : ''}`}
        onClick={() => setOpen(o => !o)}
        title="知识助手"
        aria-label="打开知识助手"
      >
        {/* 表达式/配置：｛open ? <X /> : <MessageSquare />｝，绑定数据与事件 */}
        {open ? <X /> : <MessageSquare />}
      {/* 界面元素 button：承载页面结构与交互控件 */}
      </button>
      {/* 表达式/配置：｛open && (，绑定数据与事件 */}
      {open && (
        // 界面元素 aside：中文字段标签映射
        <aside className="chat-panel" aria-label="知识助手对话面板">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="chat-head">
            {/* 界面元素 div：标题 */}
            <div className="chat-head-title">
              {/* 界面元素 Sparkles：承载页面结构与交互控件 */}
              <Sparkles size={16} />
              {/* 界面元素 span：承载页面结构与交互控件 */}
              <span>知识助手</span>
              {/* 界面元素 span：模型 */}
              <span className="chat-model-tag">本地模型</span>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="chat-head-actions">
              {/* 界面元素 button：标题 */}
              <button className="chat-icon-btn" onClick={() => setShowHistory(h => !h)} title="历史会话">
                {/* 界面元素 PanelLeft：承载页面结构与交互控件 */}
                <PanelLeft size={15} />
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
              {/* 界面元素 button：标题 */}
              <button className="chat-icon-btn" onClick={newChat} title="新对话">
                {/* 界面元素 Sparkles：承载页面结构与交互控件 */}
                <Sparkles size={15} />
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="chat-context">
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="chat-context-tag">当前场景</span>
            {/* 界面元素 span：位置 */}
            <span className="chat-context-path">{location.pathname}</span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 表达式/配置：｛showHistory && (，绑定数据与事件 */}
          {showHistory && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="chat-history">
              {/* 界面元素 div：标题 */}
              <div className="chat-history-title">历史会话</div>
              {/* 表达式/配置：｛sessions.length === 0 && <div className="chat-history-empty，绑定数据与事件 */}
              {sessions.length === 0 && <div className="chat-history-empty">暂无历史会话</div>}
              {/* 遍历处理：｛sessions.map(s => (，逐项生成或校验结果 */}
              {sessions.map(s => (
                // 界面元素 div：承载页面结构与交互控件
                <div key={s.id} className="chat-history-row">
                  {/* 界面元素 button：标题 */}
                  <button className="chat-history-item" onClick={() => openSession(s)}>{s.title}</button>
                  {/* 界面元素 button：标题 */}
                  <button className="chat-icon-btn" onClick={() => removeSession(s.id)} title="删除">
                    {/* 界面元素 Trash2：承载页面结构与交互控件 */}
                    <Trash2 size={13} />
                  {/* 界面元素 button：承载页面结构与交互控件 */}
                  </button>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}

          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="chat-messages" ref={scrollRef}>
            {/* 表达式/配置：｛messages.length === 0 && (，绑定数据与事件 */}
            {messages.length === 0 && (
              // 界面元素 div：承载页面结构与交互控件
              <div className="chat-welcome">
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="chat-welcome-icon"><Sparkles size={22} /></div>
                {/* 界面元素 div：标题 */}
                <div className="chat-welcome-title">你好，我是知识助手</div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="chat-welcome-desc">
                  我能查询术语、实例、链路与证据，并结合当前页面给你推荐。回答基于知识库真实数据。
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="chat-suggestions">
                  {/* 遍历处理：｛SUGGESTIONS.map(s => (，逐项生成或校验结果 */}
                  {SUGGESTIONS.map(s => (
                    // 界面元素 button：承载页面结构与交互控件
                    <button key={s} className="chat-suggestion" onClick={() => send(s)}>{s}</button>
                  ))}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
            {/* 定义处理逻辑：｛messages.map(m => ｛，封装可复用行为 */}
            {messages.map(m => {
              // 声明 ev：证据锚点、角色
              const ev = m.role === 'assistant' ? m.evidence : undefined
              // 声明 fid：保存当前计算或界面状态
              const fid = m.fidelity ?? ev?.fidelity
              // 声明 showFidelity：保存当前计算或界面状态
              const showFidelity = typeof fid === 'number' && (ev?.sentences?.length ?? 0) > 0
              // 声明 isOpen：保存当前计算或界面状态
              const isOpen = expandedEvidence.has(m.id)
              // 返回return (，交付给调用方或渲染层
              return (
                // 界面元素 div：角色
                <div key={m.id} className={`chat-msg ${m.role}`}>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  <div className="chat-msg-bubble">
                    {/* 表达式/配置：角色，绑定数据与事件 */}
                    {m.role === 'assistant' && m.intentLabel && (
                      // 界面元素 div：承载页面结构与交互控件
                      <div className="chat-msg-meta">
                        {/* 表达式/配置：｛m.intentLabel｝ · ｛m.channel === 'ollama' ? '本地模型' : '确定性检索'，绑定数据与事件 */}
                        {m.intentLabel} · {m.channel === 'ollama' ? '本地模型' : '确定性检索'}
                        {/* 表达式/配置：｛showFidelity && (，绑定数据与事件 */}
                        {showFidelity && (
                          // 界面元素 span：承载页面结构与交互控件
                          <span className={`chat-fidelity ${fid >= 0.99 ? 'high' : fid >= 0.6 ? 'mid' : 'low'}`}>
                            {/* 处理数学计算 */}
                            保真 {Math.round(fid * 100)}%
                          {/* 界面元素 span：承载页面结构与交互控件 */}
                          </span>
                        )}
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                    )}
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    <div className="chat-msg-content">{m.content}</div>
                    {/* 表达式/配置：｛showFidelity && (，绑定数据与事件 */}
                    {showFidelity && (
                      // 界面元素 div：证据锚点
                      <div className="chat-evidence">
                        {/* 界面元素 button：证据锚点 */}
                        <button className="chat-evidence-toggle" onClick={() => toggleEvidence(m.id)}>
                          {/* 界面元素 span：证据锚点 */}
                          <span className="chat-evidence-dot" />
                          {/* 表达式/配置：｛isOpen ? '收起逐句核对' : `逐句核对 · $｛ev!.sentences.length｝ 句`｝，绑定数据与事件 */}
                          {isOpen ? '收起逐句核对' : `逐句核对 · ${ev!.sentences.length} 句`}
                          {/* 界面元素 span：证据锚点 */}
                          <span className="chat-evidence-caret">{isOpen ? '▴' : '▾'}</span>
                        {/* 界面元素 button：承载页面结构与交互控件 */}
                        </button>
                        {/* 表达式/配置：｛isOpen && (，绑定数据与事件 */}
                        {isOpen && (
                          // 界面元素 div：证据锚点
                          <div className="chat-evidence-list">
                            {/* 遍历处理：｛ev!.sentences.map((s, i) => (，逐项生成或校验结果 */}
                            {ev!.sentences.map((s, i) => (
                              // 界面元素 div：证据锚点、状态
                              <div key={i} className={`chat-evidence-row ${s.status}`}>
                                {/* 界面元素 div：证据锚点 */}
                                <div className="chat-evidence-claim">
                                  {/* 界面元素 span：证据锚点 */}
                                  <span className="chat-evidence-badge">
                                    {/* 表达式/配置：状态，绑定数据与事件 */}
                                    {s.status === 'grounded' ? '已核实' : s.status === 'partial' ? '部分引用' : '未核实'}
                                  {/* 界面元素 span：承载页面结构与交互控件 */}
                                  </span>
                                  {/* 界面元素 span：承载页面结构与交互控件 */}
                                  <span>{s.claim}</span>
                                {/* 界面元素 div：承载页面结构与交互控件 */}
                                </div>
                                {/* 表达式/配置：证据锚点，绑定数据与事件 */}
                                {s.evidence && (
                                  // 界面元素 blockquote：证据锚点
                                  <blockquote className="chat-evidence-quote">
                                    {/* 表达式/配置：证据锚点，绑定数据与事件 */}
                                    {s.evidence.quote}
                                    {/* 界面元素 cite：承载页面结构与交互控件 */}
                                    <cite>
                                      {/* 处理证据锚点 */}
                                      [{s.evidence.id}]
                                      {/* 表达式/配置：证据锚点，绑定数据与事件 */}
                                      {s.evidence.doc ? ` · ${s.evidence.doc}` : ''}
                                      {/* 表达式/配置：证据锚点、页码，绑定数据与事件 */}
                                      {s.evidence.page ? ` · 第${s.evidence.page}页` : ''}
                                    {/* 界面元素 cite：承载页面结构与交互控件 */}
                                    </cite>
                                  {/* 界面元素 blockquote：承载页面结构与交互控件 */}
                                  </blockquote>
                                )}
                                {/* 表达式/配置：｛s.reasons.length > 0 && (，绑定数据与事件 */}
                                {s.reasons.length > 0 && (
                                  // 界面元素 div：证据锚点
                                  <div className="chat-evidence-reason">提示：{s.reasons.join('、')}</div>
                                )}
                              {/* 界面元素 div：承载页面结构与交互控件 */}
                              </div>
                            ))}
                          {/* 界面元素 div：承载页面结构与交互控件 */}
                          </div>
                        )}
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                    )}
                    {/* 表达式/配置：｛m.citations && m.citations.length > 0 && (，绑定数据与事件 */}
                    {m.citations && m.citations.length > 0 && (
                      // 界面元素 div：承载页面结构与交互控件
                      <div className="chat-cites">
                        {/* 遍历处理：｛m.citations.slice(0, 4).map((c, i) => (，逐项生成或校验结果 */}
                        {m.citations.slice(0, 4).map((c, i) => (
                          // 界面元素 button：承载页面结构与交互控件
                          <button key={i} className="chat-cite" onClick={() => jump(c.path)}>
                            {/* 表达式/配置：中文字段标签映射，绑定数据与事件 */}
                            {c.label} <ExternalLink size={10} />
                          {/* 界面元素 button：承载页面结构与交互控件 */}
                          </button>
                        ))}
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                    )}
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              )
            })}
            {/* 表达式/配置：｛busy && (，绑定数据与事件 */}
            {busy && (
              // 界面元素 div：承载页面结构与交互控件
              <div className="chat-msg assistant">
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div className="chat-msg-bubble"><div className="chat-typing"><i /><i /><i /></div></div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 定义处理逻辑：<form className="chat-input-row" onSubmit=｛e => ｛ e.preventD，封装可复用行为 */}
          <form className="chat-input-row" onSubmit={e => { e.preventDefault(); void send(input) }}>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input
              value={input}
              onChange={e => setInput(e.target.value)}
              placeholder="问一个知识问题…"
              disabled={busy}
              aria-label="输入问题"
            />
            {/* 界面元素 button：标题 */}
            <button className="chat-send" type="submit" disabled={busy || !input.trim()} title="发送">
              {/* 界面元素 Send：承载页面结构与交互控件 */}
              <Send size={16} />
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
          {/* 界面元素 form：承载页面结构与交互控件 */}
          </form>
        {/* 界面元素 aside：承载页面结构与交互控件 */}
        </aside>
      )}
    {/* 处理</> */}
    </>
  )
}
