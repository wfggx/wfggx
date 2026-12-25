// 模块依赖：副作用钩子、组件状态、可变引用，供本文件使用
import { useEffect, useRef, useState } from 'react'
// 模块依赖：import { Upload, FileText, RefreshCw, Settings2, Languages, ，供本文件使用
import { Upload, FileText, RefreshCw, Settings2, Languages, Check, Trash2, GitBranch, BookOpen } from 'lucide-react'
// 模块依赖：防抖输入、分页控件、异步数据加载、消息提示、页面标题栏，供本文件使用
import { PageHead, Loading, ErrorBox, Empty, Pagination, useAsync, useToast, useDebounced } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { documentsApi, translationApi } from '@/lib/api'
// 模块依赖：后端接口客户端，供本文件使用
import type { DocumentItem } from '@/types/api'

// 声明 CLASSIFICATIONS：保存当前计算或界面状态
const CLASSIFICATIONS = [
  // 表达式/配置：中文字段标签映射，绑定数据与事件
  { v: 0, label: '公开' }, { v: 1, label: '内部' },
  // 表达式/配置：中文字段标签映射，绑定数据与事件
  { v: 2, label: '秘密' }, { v: 3, label: '机密' },
]

// 定义数据结构 DocPanel：译文
type DocPanel = 'paragraphs' | 'attributes' | 'translation' | 'compare' | 'relations'

// 处理const CHANNEL_LABEL: Record<string, string> = {
const CHANNEL_LABEL: Record<string, string> = {
  // 处理规则通道
  cloud: '云端模型', ollama: 'Ollama 本地', rule: '规则兜底',
}

// 处理const RELATION_LABEL: Record<string, string> = {
const RELATION_LABEL: Record<string, string> = {
  // 处理hierarchy: '分级（父→子）', reference: '关联引用', supersedes: '替代',
  hierarchy: '分级（父→子）', reference: '关联引用', supersedes: '替代',
  // 处理冲突检测、影响分析
  derived: '派生', impact: '影响', conflict: '冲突',
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Documents() {
  // 声明 轻提示：消息提示、轻提示
  const toast = useToast()
  // 组件状态：查询条件，状态变化触发界面重绘
  const [query, setQuery] = useState('')
  // 防抖处理：防抖输入、查询条件，减少高频输入触发的查询
  const search = useDebounced(query)
  // 组件状态：页码，状态变化触发界面重绘
  const [page, setPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [pageSize, setPageSize] = useState(10)
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const list = useAsync(
    // 处理分页上限、页码
    () => documentsApi.list({ page, limit: pageSize, ...(search ? { q: search } : {}) }),
    // 处理页码
    [page, pageSize, search]
  )
  // 组件状态：状态变化触发界面重绘
  const [selected, setSelected] = useState<number | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [panel, setPanel] = useState<DocPanel>('paragraphs')
  // 面板内长列表独立分页（真实库单文档段落可达数千）
  const [paraPage, setParaPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [transPage, setTransPage] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [cmpPage, setCmpPage] = useState(1)
  // 声明 PANEL_LIMIT：保存当前计算或界面状态
  const PANEL_LIMIT = 50
  // 切换文档或面板时页码归 1（避免停在第 N 页却无数据的空列表）
  useEffect(() => { setParaPage(1); setTransPage(1); setCmpPage(1) }, [selected, panel])
  // 组件状态：标题，状态变化触发界面重绘
  const [title, setTitle] = useState('')
  // 组件状态：密级、组件状态，状态变化触发界面重绘
  const [classification, setClassification] = useState(1)
  // 组件状态：状态变化触发界面重绘
  const [file, setFile] = useState<File | null>(null)
  // 组件状态：上传后自动确认达标画像
  const [autoConfirmProfile, setAutoConfirmProfile] = useState(true)
  // 组件状态：英文条令是否先译成中文再对齐抽取
  const [translateFirst, setTranslateFirst] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [importing, setImporting] = useState(false)
  // 组件状态：画像重抽中
  const [reextracting, setReextracting] = useState(false)
  // 组件状态：画像确认中
  const [confirming, setConfirming] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [parsing, setParsing] = useState(false)
  // 组件状态：一键全链路加工中
  const [pipelining, setPipelining] = useState(false)
  // 组件状态：规则通道，状态变化触发界面重绘
  const [transMethod, setTransMethod] = useState<'auto' | 'rule'>('auto')
  // 组件状态：状态变化触发界面重绘
  const [generating, setGenerating] = useState(false)
  // 组件状态：状态变化触发界面重绘
  const [genInfo, setGenInfo] = useState<Record<string, unknown> | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [relationTarget, setRelationTarget] = useState<number | ''>('')
  // 组件状态：状态变化触发界面重绘
  const [relationType, setRelationType] = useState('reference')
  // 组件状态：状态变化触发界面重绘
  const [relationNote, setRelationNote] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [deleteTarget, setDeleteTarget] = useState<DocumentItem | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [deleteImpact, setDeleteImpact] = useState<Record<string, unknown> | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [deleting, setDeleting] = useState(false)
  // 声明 fileRef：可变引用
  const fileRef = useRef<HTMLInputElement>(null)

  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const paras = useAsync(
    // 处理() => selected !== null && panel === 'paragraphs'
    () => selected !== null && panel === 'paragraphs'
      // 处理异步承诺、数据条目、总条数、分页上限、页码
      ? documentsApi.paragraphs(selected, { page: paraPage, limit: PANEL_LIMIT }) as Promise<{ items: Record<string, unknown>[]; total: number }>
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[selected, panel, paraPage]
    [selected, panel, paraPage]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const attrs = useAsync(
    // 处理() => selected !== null && panel === 'attributes'
    () => selected !== null && panel === 'attributes'
      // 处理异步承诺
      ? documentsApi.getAttributes(selected) : Promise.resolve(null),
    // 处理[selected, panel]
    [selected, panel]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const translations = useAsync(
    // 处理译文
    () => selected !== null && panel === 'translation'
      // 处理分页上限、页码
      ? translationApi.list(selected, { page: transPage, limit: PANEL_LIMIT })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[selected, panel, transPage]
    [selected, panel, transPage]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const compare = useAsync(
    // 处理() => selected !== null && panel === 'compare'
    () => selected !== null && panel === 'compare'
      // 处理分页上限、页码
      ? translationApi.compare(selected, { targetLang: 'zh', page: cmpPage, limit: PANEL_LIMIT })
      // 处理异步承诺、数据条目、总条数
      : Promise.resolve({ items: [] as Record<string, unknown>[], total: 0 }),
    // 处理[selected, panel, cmpPage]
    [selected, panel, cmpPage]
  )
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const relations = useAsync(
    // 处理() => selected !== null && panel === 'relations'
    () => selected !== null && panel === 'relations'
      // 处理异步承诺
      ? documentsApi.relations(selected) : Promise.resolve([] as Record<string, unknown>[]),
    // 处理[selected, panel]
    [selected, panel]
  )

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveRelation() {
    // 条件分支：if (selected === null) return，按判定结果选择执行路径
    if (selected === null) return
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!relationTarget) { toast('请选择目标文档', 'error'); return }
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await documentsApi.addRelation(selected, {，获取或写入真实数据
      await documentsApi.addRelation(selected, {
        // 处理数值工具
        targetId: Number(relationTarget), relationType, note: relationNote || undefined,
      })
      // 处理轻提示
      toast('文档关系已保存', 'success')
      // 处理setRelationTarget(''); setRelationNote('')
      setRelationTarget(''); setRelationNote('')
      // 处理relations.reload(); list.reload()
      relations.reload(); list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function removeRelation(relationId: number) {
    // 条件分支：if (selected === null) return，按判定结果选择执行路径
    if (selected === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await documentsApi.deleteRelation(selected, relationId)，获取或写入真实数据
      await documentsApi.deleteRelation(selected, relationId)
      // 处理轻提示
      toast('关系已删除', 'success')
      // 处理relations.reload()
      relations.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doImport() {
    // 条件分支：轻提示，按判定结果选择执行路径
    if (!file) { toast('请选择文件', 'error'); return }
    // 处理setImporting(true)
    setImporting(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 res：导入与全链路自动加工结果
      const res = await documentsApi.importFile(file, title || file.name, classification, undefined, autoConfirmProfile, true, translateFirst)
      // 处理版本标识、轻提示
      const p = res.profile
      const docNo = p?.docNo ? String(p.docNo) : '未识别文号'
      const status = p?.profileStatus === 'confirmed' ? '画像已确认' : '画像待复核'
      const pl = res.pipeline?.steps as Record<string, Record<string, unknown>> | undefined
      if (pl) {
        const paras = Number(pl.parse?.paragraphCount ?? 0)
        const aligns = Number(pl.alignment?.candidates ?? 0)
        const inst = Number(pl.instances?.promoted ?? 0)
        const rels = Number(pl.relations?.total ?? 0)
        const tr = pl.translation?.channel ? ` · ${pl.translation.channel} 译文先行` : ''
        toast(`导入并自动加工完成 · ${docNo} · ${status} · ${paras} 段 · ${aligns} 术语对齐 · ${inst} 知识实例 · ${rels} 真实关系${tr}`, 'success')
      } else {
        toast(`导入成功，版本 #${res.versionId} · ${docNo} · ${status}`)
      }
      // 处理setTitle(''); setFile(null)
      setTitle(''); setFile(null)
      // 条件分支：if (fileRef.current) fileRef.current.value = ''，按判定结果选择执行路径
      if (fileRef.current) fileRef.current.value = ''
      // 处理setQuery(''); setPage(1)
      setQuery(''); setPage(1)
      // 处理list.reload()
      list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setImporting(false) }
    finally { setImporting(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doParse(doc: DocumentItem) {
    // 处理setParsing(true)
    setParsing(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 detail：版本标识
      const detail = await documentsApi.get(doc.id) as DocumentItem & { versionId?: number }
      // 条件分支：版本标识，按判定结果选择执行路径
      if (!detail.versionId) throw new Error('文档无版本，无法解析')
      // 声明 parseResult：版本标识
      const parseResult = await documentsApi.parse(doc.id, detail.versionId) as { warnings?: string[]; paragraphCount?: number } | undefined
      // 声明 warnings：保存当前计算或界面状态
      const warnings = parseResult?.warnings || []
      // 条件分支：if (warnings.length) {，按判定结果选择执行路径
      if (warnings.length) {
        // 后端为保护证据锚点跳过重解析，必须把告警透传给用户，避免误以为已刷新
        toast(warnings.join('；'), 'error')
      // 处理} else {
      } else {
        // 处理轻提示
        toast(`解析完成${parseResult?.paragraphCount != null ? ` · ${parseResult.paragraphCount} 段` : ''}`)
      }
      // 处理list.reload()
      list.reload()
      // 条件分支：if (selected === doc.id) paras.reload()，按判定结果选择执行路径
      if (selected === doc.id) paras.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setParsing(false) }
    finally { setParsing(false) }
  }

  // 一键全链路加工：画像→解析→对齐→抽取→实例→关系，幂等可重复执行
  async function doRunPipeline(doc: DocumentItem) {
    setPipelining(true)
    try {
      const r = await documentsApi.runPipeline(doc.id)
      const steps = (r.steps || {}) as Record<string, Record<string, unknown>>
      toast(`全链路完成 · ${Number(steps.parse?.paragraphCount ?? 0)} 段 · ${Number(steps.alignment?.candidates ?? 0)} 术语对齐 · ${Number(steps.instances?.promoted ?? 0)} 新增实例 · ${Number(steps.relations?.total ?? 0)} 真实关系`, 'success')
      list.reload()
      if (selected === doc.id) paras.reload()
    } catch (e) { toast((e as Error).message, 'error') }
    finally { setPipelining(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function askDelete(doc: DocumentItem) {
    // 处理setDeleteTarget(doc); setDeleteImpact(null)
    setDeleteTarget(doc); setDeleteImpact(null)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：保存当前计算或界面状态
      const r = await documentsApi.deleteImpact(doc.id) as Record<string, unknown>
      // 处理setDeleteImpact(r)
      setDeleteImpact(r)
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error'); setDeleteTarget(null) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doDelete() {
    // 条件分支：if (!deleteTarget) return，按判定结果选择执行路径
    if (!deleteTarget) return
    // 处理setDeleting(true)
    setDeleting(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await documentsApi.remove(deleteTarget.id)，获取或写入真实数据
      await documentsApi.remove(deleteTarget.id)
      // 处理标题、轻提示
      toast(`已删除文档「${deleteTarget.title}」`)
      // 条件分支：if (selected === deleteTarget.id) setSelected(null)，按判定结果选择执行路径
      if (selected === deleteTarget.id) setSelected(null)
      // 处理setDeleteTarget(null); setDeleteImpact(null)
      setDeleteTarget(null); setDeleteImpact(null)
      // 处理list.reload()
      list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setDeleting(false) }
    finally { setDeleting(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveAttr(key: string, value: unknown) {
    // 条件分支：if (selected === null) return，按判定结果选择执行路径
    if (selected === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await documentsApi.patchAttributes(selected, { [key]: value ，获取或写入真实数据
      await documentsApi.patchAttributes(selected, { [key]: value })
      // 处理轻提示
      toast('管理属性已保存')
      // 处理attrs.reload(); list.reload()
      attrs.reload(); list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 定义处理逻辑：从原文重新抽取画像并回填管理属性
  async function doExtractProfile() {
    // 条件分支：未选中文档时不执行
    if (selected === null) return
    // 处理setReextracting(true)
    setReextracting(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：重抽画像并可选自动确认
      const r = await documentsApi.extractProfile(selected, true)
      // 声明 p：画像摘要
      const p = (r.profile || {}) as Record<string, unknown>
      // 处理轻提示
      toast(`画像已抽取：${String(p.docNo || '未识别文号')} · 置信度 ${p.confidence ?? '—'} · ${p.profileStatus === 'confirmed' ? '已确认' : '待确认'}`, 'success')
      // 刷新管理属性与列表画像状态
      attrs.reload(); list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setReextracting(false) }
    finally { setReextracting(false) }
  }

  // 定义处理逻辑：人工确认画像，解锁要素加工与术语对齐
  async function doConfirmProfile() {
    // 条件分支：未选中文档或属性未加载时不执行
    if (selected === null || !a) return
    // 处理setConfirming(true)
    setConfirming(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：确认当前管理属性与标签对应的画像
      await documentsApi.saveProfile(selected, {
        // 文号、修订号、发布机构、生效/失效日期
        docNo: a.docNo, revisionNo: a.revisionNo, issuingOrg: a.issuingOrg,
        effectiveFrom: a.effectiveFrom, effectiveTo: a.effectiveTo,
        // 三维标签与密级
        domainTags: (a.tags as Record<string, unknown>)?.domainTags || [],
        businessTypes: (a.tags as Record<string, unknown>)?.businessTypes || [],
        levelTags: (a.tags as Record<string, unknown>)?.levelTags || [],
        classification: a.classification, confirm: true,
      })
      // 处理轻提示
      toast('画像已确认，可用于要素加工与术语对齐', 'success')
      // 刷新属性与列表状态
      attrs.reload(); list.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setConfirming(false) }
    finally { setConfirming(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function genTranslation() {
    // 条件分支：if (selected === null) return，按判定结果选择执行路径
    if (selected === null) return
    // 处理setGenerating(true)
    setGenerating(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 声明 r：保存当前计算或界面状态
      const r = await translationApi.generate(selected, {
        // 处理分页上限
        targetLang: 'zh', method: transMethod, limit: 300,
      // 处理}) as unknown as Record<string, unknown>
      }) as unknown as Record<string, unknown>
      // 处理setGenInfo(r)
      setGenInfo(r)
      // 声明 breakdown：保存当前计算或界面状态
      const breakdown = r.channelBreakdown as Record<string, number> | undefined
      // 声明 parts：保存当前计算或界面状态
      const parts = breakdown
        // 遍历处理：对象工具，逐项生成或校验结果
        ? Object.entries(breakdown).map(([k, v]) => `${CHANNEL_LABEL[k] || k} ${v}段`).join('，')
        // 处理: ''
        : ''
      // 声明 降级通道：降级通道、数组工具
      const degraded = Array.isArray(r.degradedFrom) && r.degradedFrom.length
        // 遍历处理：? ` · 部分段落降级：${(r.degradedFrom as string[][]).map(x => x.joi，逐项生成或校验结果
        ? ` · 部分段落降级：${(r.degradedFrom as string[][]).map(x => x.join('→')).join('；')}`
        // 处理: ''
        : ''
      // 处理降级通道、轻提示
      toast(`已生成 ${r.generated ?? 0} 段译文${parts ? `（${parts}）` : ''}${degraded}`, 'success')
      // 处理translations.reload()
      translations.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
    // 处理finally { setGenerating(false) }
    finally { setGenerating(false) }
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  async function saveTranslation(tid: number, text: string) {
    // 条件分支：if (selected === null) return，按判定结果选择执行路径
    if (selected === null) return
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：状态，获取或写入真实数据
      await translationApi.update(selected, tid, { translatedText: text, status: 'approved' })
      // 处理轻提示
      toast('译文已保存并批准')
      // 处理translations.reload()
      translations.reload()
      // 处理compare.reload()
      compare.reload()
    // 处理轻提示
    } catch (e) { toast((e as Error).message, 'error') }
  }

  // 条件分支：页面标题栏、错误提示框、标题，按判定结果选择执行路径
  if (list.error) return <><PageHead title="文档管理" /><ErrorBox message={list.error} onRetry={list.reload} /></>
  // 声明 docs：数据条目
  const docs = list.data?.items || []
  // 声明 a：保存当前计算或界面状态
  const a = attrs.data as Record<string, unknown> | null
  // 画像抽取元数据：置信度、证据锚点与核对提示
  const pm = (a?.profileMeta || {}) as Record<string, unknown>
  // 字段级证据锚点（来源位置 + 原文片段 + 置信度）
  const pev = (pm.evidence || {}) as Record<string, Record<string, unknown>>
  // 人工核对提示列表
  const pwarnings = (pm.warnings || []) as string[]
  // 三维画像标签（领域/业务/层级）
  const atags = (a?.tags || {}) as Record<string, string[]>

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏、标题 */}
      <PageHead title="文档管理" desc="导入条令原文、解析分段、管理文档属性，并在文档内完成文本翻译与译文管理" />

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="grid" style={{ gridTemplateColumns: 'minmax(300px, 0.9fr) minmax(320px, 1.1fr)' }}>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title"><Upload size={14} style={{ verticalAlign: 'middle' }} /> 导入文档</div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="field"><label className="field-label">标题</label>
            {/* 界面元素 input：标题 */}
            <input className="input" value={title} onChange={e => setTitle(e.target.value)} placeholder="留空则使用文件名" /></div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="field"><label className="field-label">密级</label>
            {/* 界面元素 select：密级、数值工具 */}
            <select className="select" value={classification} onChange={e => setClassification(Number(e.target.value))}>
              {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
              {CLASSIFICATIONS.map(c => <option key={c.v} value={c.v}>{c.label}（{c.v}）</option>)}
            {/* 界面元素 select：承载页面结构与交互控件 */}
            </select></div>
          {/* 界面元素 div：中文字段标签映射 */}
          <div className="field"><label className="field-label">文件（TXT / PDF / Word / Excel）</label>
            {/* 界面元素 input：承载页面结构与交互控件 */}
            <input ref={fileRef} className="input" type="file" accept=".txt,.pdf,.docx,.xlsx"
              onChange={e => setFile(e.target.files?.[0] || null)} />
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="text-xs text-muted" style={{ marginTop: 4 }}>
              支持 .txt / .pdf / .docx / .xlsx；旧版 .doc / .xls 请先另存为新格式；PDF 按真实页、Word 按分页符、Excel 按工作表抽取
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div></div>
          {/* 界面元素 label：上传即抽画像自动确认开关 */}
          <label className="row" style={{ gap: 8, alignItems: 'center', cursor: 'pointer', margin: '6px 0' }}>
            {/* 界面元素 input：勾选上传后自动确认画像 */}
            <input type="checkbox" checked={autoConfirmProfile} onChange={e => setAutoConfirmProfile(e.target.checked)} />
            {/* 界面元素 span：策略说明 */}
            <span className="text-sm">上传即自动完成画像、解析、术语对齐、要素抽取、知识实例与关系构建；52 视图、语义网与智能问答即时反馈</span>
          </label>
          {/* 界面元素 label：英文条令先译后抽开关 */}
          <label className="row" style={{ gap: 8, alignItems: 'center', cursor: 'pointer', margin: '6px 0' }}>
            <input type="checkbox" checked={translateFirst} onChange={e => setTranslateFirst(e.target.checked)} />
            <span className="text-sm">英文条令先由真实翻译模型译成中文，再从中文对齐抽取（耗时较长，原文证据锚点不变）</span>
          </label>
          {/* 界面元素 button：承载页面结构与交互控件 */}
          <button className="btn btn-primary" onClick={doImport} disabled={importing}>{importing ? '导入并自动加工中…' : '导入并全链路加工'}</button>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title spread">
            {/* 界面元素 span：总条数 */}
            <span><FileText size={14} style={{ verticalAlign: 'middle' }} /> 文档列表（{list.data?.total ?? 0}）</span>
            {/* 界面元素 input：查询条件 */}
            <input className="input" style={{ width: 180 }} value={query}
              onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="搜索标题/文号…" />
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
          {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
          {list.loading ? <Loading /> : list.error ? <ErrorBox message={list.error} onRetry={list.reload} /> :
            // 处理空态占位
            docs.length === 0 ? <Empty text={search ? '没有匹配的文档' : '尚无文档，请先导入'} /> : (
              // 处理<>
              <>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div style={{ maxHeight: 420, overflow: 'auto' }}>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  <table className="data-table">
                    {/* 界面元素 thead：承载页面结构与交互控件 */}
                    <thead><tr><th>标题</th><th>文号</th><th>密级</th><th>画像</th><th>页数</th><th>译文</th><th>操作</th></tr></thead>
                    {/* 遍历处理：<tbody>｛docs.map(d => (，逐项生成或校验结果 */}
                    <tbody>{docs.map(d => (
                      // 界面元素 tr：承载页面结构与交互控件
                      <tr key={d.id} className={selected === d.id ? 'active' : ''}>
                        {/* 定义处理逻辑：标题，封装可复用行为 */}
                        <td><a onClick={() => { setSelected(d.id); setPanel('paragraphs') }} style={{ cursor: 'pointer' }}>{d.title}</a></td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td className="mono">{d.docNo || '—'}</td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td><span className="badge badge-info">{d.classificationLabel}</span></td>
                        {/* 界面元素 td：画像状态（已确认/待复核/缺失） */}
                        <td>{d.profileStatus === 'confirmed'
                          ? <span className="badge badge-ok">已确认</span>
                          : d.profileStatus === 'draft'
                            ? <span className="badge badge-warn">待复核</span>
                            : <span className="badge badge-warn">缺失</span>}</td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td className="num mono">{d.pageCount}</td>
                        {/* 定义处理逻辑：<td><a onClick=｛() => ｛ setSelected(d.id); setPanel('compare，封装可复用行为 */}
                        <td><a onClick={() => { setSelected(d.id); setPanel('compare') }} style={{ cursor: 'pointer' }}
                          title={Number(d.translationCount) > 0 ? '查看逐段对照' : '尚未生成译文'}>
                          {/* 表达式/配置：数值工具，绑定数据与事件 */}
                          {Number(d.translationCount) > 0
                            // 处理? <span className="badge badge-ok" style={{ whiteSpace: 'nowrap'
                            ? <span className="badge badge-ok" style={{ whiteSpace: 'nowrap' }}><Languages size={11} /> {d.translationCount} 段</span>
                            // 处理: <span className="badge" style={{ opacity: 0.55 }}>—</span>}
                            : <span className="badge" style={{ opacity: 0.55 }}>—</span>}
                        {/* 界面元素 a：承载页面结构与交互控件 */}
                        </a></td>
                        {/* 界面元素 td：承载页面结构与交互控件 */}
                        <td><span className="row" style={{ gap: 6 }}>
                          {/* 界面元素 button：承载页面结构与交互控件 */}
                          <button className="btn btn-sm" disabled={parsing} onClick={() => doParse(d)}><RefreshCw size={13} /> 解析</button>
                          {/* 界面元素 button：一键全链路加工 */}
                          <button className="btn btn-sm" disabled={pipelining} onClick={() => doRunPipeline(d)}><BookOpen size={13} /> {pipelining ? '加工中…' : '全链路'}</button>
                          {/* 界面元素 button：标题 */}
                          <button className="btn btn-sm btn-danger" title="删除文档" onClick={() => askDelete(d)}><Trash2 size={13} /></button>
                        {/* 界面元素 span：承载页面结构与交互控件 */}
                        </span></td>
                      {/* 界面元素 tr：承载页面结构与交互控件 */}
                      </tr>
                    // 处理))}</tbody>
                    ))}</tbody>
                  {/* 界面元素 table：承载页面结构与交互控件 */}
                  </table>
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
                {/* 界面元素 Pagination：分页控件、总条数、分页上限、页码 */}
                <Pagination total={list.data?.total} page={page} limit={pageSize}
                  onPage={setPage} onLimit={n => { setPageSize(n); setPage(1) }} />
              {/* 处理</> */}
              </>
            )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>

      {/* 表达式/配置：｛selected !== null && (，绑定数据与事件 */}
      {selected !== null && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="card">
          {/* 界面元素 div：标题 */}
          <div className="card-title">
            {/* 处理标题 */}
            文档 #{selected} · {docs.find(d => d.id === selected)?.title}
            {/* 界面元素 span：承载页面结构与交互控件 */}
            <span className="row" style={{ float: 'right', gap: 8 }}>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className={`btn btn-sm ${panel === 'paragraphs' ? 'btn-primary' : ''}`} onClick={() => setPanel('paragraphs')}>段落浏览</button>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className={`btn btn-sm ${panel === 'attributes' ? 'btn-primary' : ''}`} onClick={() => setPanel('attributes')}><Settings2 size={13} /> 管理属性</button>
              {/* 界面元素 button：译文 */}
              <button className={`btn btn-sm ${panel === 'translation' ? 'btn-primary' : ''}`} onClick={() => setPanel('translation')}><Languages size={13} /> 译文管理</button>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className={`btn btn-sm ${panel === 'compare' ? 'btn-primary' : ''}`} onClick={() => setPanel('compare')}><BookOpen size={13} /> 逐段对照</button>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className={`btn btn-sm ${panel === 'relations' ? 'btn-primary' : ''}`} onClick={() => setPanel('relations')}><GitBranch size={13} /> 文档关系</button>
            {/* 界面元素 span：承载页面结构与交互控件 */}
            </span>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>

          {/* 表达式/配置：｛panel === 'paragraphs' && (，绑定数据与事件 */}
          {panel === 'paragraphs' && (
            // 处理错误提示框、加载占位
            paras.loading ? <Loading /> : paras.error ? <ErrorBox message={paras.error} onRetry={paras.reload} /> :
              // 处理数据条目、空态占位
              (paras.data?.items || []).length === 0 ? <Empty text="暂无段落，请先解析文档" /> : (
                // 界面元素 div：承载页面结构与交互控件
                <div style={{ maxHeight: 520, overflow: 'auto' }}>
                  {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                  {(paras.data?.items || []).map((p, i) => (
                    // 界面元素 div：承载页面结构与交互控件
                    <div key={i} className="spread text-sm" style={{ alignItems: 'flex-start', borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 8 }}>
                      {/* 界面元素 span：编码 */}
                      <span className="code" style={{ color: 'var(--color-meta)', whiteSpace: 'nowrap', marginRight: 12 }}>
                        {/* 处理字符串工具 */}
                        P{String(p.pageNo ?? '—')}·{String(p.paraIndex ?? '')}</span>
                      {/* 界面元素 span：字符串工具 */}
                      <span style={{ flex: 1 }}>{String(p.text ?? '')}</span>
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                  ))}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              )
          )}
          {/* 表达式/配置：总条数，绑定数据与事件 */}
          {panel === 'paragraphs' && (paras.data?.total ?? 0) > PANEL_LIMIT && (
            // 界面元素 Pagination：分页控件、总条数、分页上限、页码
            <Pagination total={paras.data?.total ?? 0} page={paraPage} limit={PANEL_LIMIT} onPage={setParaPage} />
          )}

          {/* 表达式/配置：｛panel === 'attributes' && (，绑定数据与事件 */}
          {panel === 'attributes' && (
            // 处理加载占位、空态占位
            attrs.loading ? <Loading /> : !a ? <Empty text="无属性数据" /> : (
              // 界面元素 div：画像状态、抽取依据与可编辑管理属性
              <div className="stack">
                {/* 界面元素 div：画像状态与操作栏 */}
                <div className="row" style={{ gap: 8, flexWrap: 'wrap', padding: '8px 10px' }}>
                  {/* 界面元素 span：画像状态徽章 */}
                  <span className="badge badge-ok">{a.profileStatus === 'confirmed' ? '画像已确认' : a.profileStatus === 'draft' ? '画像待复核' : '画像缺失'}</span>
                  {/* 界面元素 span：自动抽取置信度 */}
                  <span className="text-sm text-muted">自动抽取置信度 {String(pm.confidence ?? '—')}</span>
                  {/* 界面元素 button：从原文重抽画像 */}
                  <button className="btn btn-sm" style={{ marginLeft: 'auto' }} disabled={reextracting} onClick={doExtractProfile}>
                    {reextracting ? '抽取中…' : '重抽画像'}
                  </button>
                  {/* 界面元素 button：人工确认画像以解锁要素加工 */}
                  {a.profileStatus !== 'confirmed' && (
                    <button className="btn btn-sm btn-primary" disabled={confirming} onClick={doConfirmProfile}>
                      {confirming ? '确认中…' : '确认画像'}
                    </button>
                  )}
                {/* 界面元素 div：关闭状态栏 */}
                </div>
                {/* 表达式/配置：字段级证据锚点，展示自动填充来源 */}
                {Object.keys(pev).length > 0 && (
                  <div className="stack" style={{ gap: 4 }}>
                    {/* 界面元素 div：证据标题 */}
                    <div className="text-sm text-muted">自动填充依据（证据锚点）</div>
                    {/* 遍历处理：逐字段展示来源与原文片段 */}
                    {Object.entries(pev).map(([k, v]) => (
                      <div key={k} className="text-xs text-muted">
                        {/* 界面元素 span：字段名与来源 */}
                        <span className="mono">{k}</span> ← {String(v.source || '')} · {String(v.snippet || '')} · 置信度 {String(v.confidence ?? '')}
                      </div>
                    ))}
                  </div>
                )}
                {/* 表达式/配置：人工核对提示 */}
                {pwarnings.length > 0 && <div className="text-xs text-muted">{pwarnings.join('；')}</div>}
                {/* 界面元素 div：可编辑管理属性网格 */}
                <div className="grid grid-2">
                  {[
                    // 处理标题
                    ['标题', 'title'], ['文号(docNo)', 'docNo'], ['修订号', 'revisionNo'],
                    // 处理['发布机构', 'issuingOrg'], ['生效日期', 'effectiveFrom'], ['失效日期', 'eff
                    ['发布机构', 'issuingOrg'], ['生效日期', 'effectiveFrom'], ['失效日期', 'effectiveTo'],
                  // 遍历处理：中文字段标签映射，逐项生成或校验结果
                  ].map(([label, key]) => (
                    // 界面元素 div：承载页面结构与交互控件
                    <div className="field" key={key}>
                      {/* 界面元素 label：中文字段标签映射 */}
                      <label className="field-label">{label}</label>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      <div className="row">
                        {/* 界面元素 input：字符串工具 */}
                        <input className="input" defaultValue={String(a[key] ?? '')} id={`attr-${key}`} />
                        {/* 界面元素 button：按标识查询 DOM、浏览器文档对象 */}
                        <button className="btn btn-sm" onClick={() => saveAttr(key, (document.getElementById(`attr-${key}`) as HTMLInputElement).value)}>保存</button>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      </div>
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                  ))}
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field"><label className="field-label">密级</label>
                    {/* 界面元素 select：密级 */}
                    <select className="select" value={a.classification as number}
                      onChange={e => saveAttr('classification', Number(e.target.value))}>
                      {/* 遍历处理：中文字段标签映射，逐项生成或校验结果 */}
                      {CLASSIFICATIONS.map(c => <option key={c.v} value={c.v}>{c.label}</option>)}
                    {/* 界面元素 select：承载页面结构与交互控件 */}
                    </select></div>
                  {/* 界面元素 div：中文字段标签映射 */}
                  <div className="field"><label className="field-label">语言</label>
                    {/* 界面元素 select：字符串工具 */}
                    <select className="select" value={String(a.language || 'auto')}
                      onChange={e => saveAttr('language', e.target.value)}>
                      {/* 界面元素 option：承载页面结构与交互控件 */}
                      <option value="auto">自动</option><option value="en">英文</option><option value="zh">中文</option>
                    {/* 界面元素 select：承载页面结构与交互控件 */}
                    </select></div>
                  {/* 遍历处理：三维画像标签编辑，与领域本体范围联动 */}
                  {([['领域标签', 'domainTags'], ['业务类型', 'businessTypes'], ['层级标签', 'levelTags']] as const).map(([label, key]) => (
                    <div className="field" key={key}>
                      {/* 界面元素 label：标签名称 */}
                      <label className="field-label">{label}</label>
                      {/* 界面元素 div：标签输入与保存 */}
                      <div className="row">
                        {/* 界面元素 input：逗号分隔多值 */}
                        <input className="input" defaultValue={(atags[key] || []).join(', ')} id={`tag-${key}`} placeholder="逗号分隔多个标签" />
                        {/* 界面元素 button：保存标签到画像 */}
                        <button className="btn btn-sm" onClick={() => saveAttr(key,
                          (document.getElementById(`tag-${key}`) as HTMLInputElement).value
                            .split(/[,，]/).map(s => s.trim()).filter(Boolean))}>保存</button>
                      </div>
                    </div>
                  ))}
                {/* 界面元素 div：关闭属性网格 */}
                </div>
              {/* 界面元素 div：关闭画像容器 */}
              </div>
            )
          )}

          {/* 表达式/配置：｛panel === 'compare' && (，绑定数据与事件 */}
          {panel === 'compare' && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span className="text-sm text-muted">
                  以原文段落为骨架逐段对齐译文（含未生成译文的段落），可在右侧直接校对并批准。
                {/* 界面元素 span：承载页面结构与交互控件 */}
                </span>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-sm" style={{ marginLeft: 'auto' }}
                  onClick={() => setPanel('translation')}><Languages size={13} /> 去生成译文</button>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
              {compare.loading ? <Loading /> : compare.error ? <ErrorBox message={compare.error} onRetry={compare.reload} /> :
                // 处理数据条目、空态占位
                (compare.data?.items || []).length === 0 ? <Empty text="暂无段落，请先解析文档" /> : (
                  // 界面元素 div：承载页面结构与交互控件
                  <div className="cmp-table">
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    <div className="cmp-head">
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      <div>原文段落 <small>SOURCE</small></div>
                      {/* 界面元素 div：承载页面结构与交互控件 */}
                      <div>中文译文 <small>TARGET · zh</small></div>
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                    {/* 界面元素 div：请求体 */}
                    <div className="cmp-body">
                      {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                      {(compare.data?.items || []).map((s, i) => (
                        // 界面元素 CompareRow：承载页面结构与交互控件
                        <CompareRow key={i} seg={s} onSave={saveTranslation} />
                      ))}
                    {/* 界面元素 div：承载页面结构与交互控件 */}
                    </div>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
          {/* 表达式/配置：总条数，绑定数据与事件 */}
          {panel === 'compare' && (compare.data?.total ?? 0) > PANEL_LIMIT && (
            // 界面元素 Pagination：分页控件、总条数、分页上限、页码
            <Pagination total={compare.data?.total ?? 0} page={cmpPage} limit={PANEL_LIMIT} onPage={setCmpPage} />
          )}

          {/* 表达式/配置：｛panel === 'relations' && (，绑定数据与事件 */}
          {panel === 'relations' && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={relationTarget}
                  onChange={e => setRelationTarget(e.target.value ? Number(e.target.value) : '')}>
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="">选择目标文档…</option>
                  {/* 遍历处理：｛docs.filter(d => d.id !== selected).map(d => (，逐项生成或校验结果 */}
                  {docs.filter(d => d.id !== selected).map(d => (
                    // 界面元素 option：标题
                    <option key={d.id} value={d.id}>{d.title}</option>
                  ))}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={relationType}
                  onChange={e => setRelationType(e.target.value)}>
                  {/* 遍历处理：对象工具，逐项生成或校验结果 */}
                  {Object.entries(RELATION_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
                {/* 界面元素 input：承载页面结构与交互控件 */}
                <input className="input" style={{ flex: 1 }} value={relationNote}
                  onChange={e => setRelationNote(e.target.value)} placeholder="关系说明（可选）" />
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-primary" onClick={saveRelation}>新增关系</button>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 界面元素 p：承载页面结构与交互控件 */}
              <p className="text-sm text-muted">关系密级取两端最高值；分级关系（父→子）只允许每个子文档有一个父级。删除文档时会自动清理其全部关系并计入影响评估。</p>
              {/* 表达式/配置：错误提示框、加载占位，绑定数据与事件 */}
              {relations.loading ? <Loading /> : relations.error ? <ErrorBox message={relations.error} onRetry={relations.reload} /> :
                // 处理空态占位
                (relations.data || []).length === 0 ? <Empty text="暂无文档关系，可在上方新增分级/关联/影响关系" /> : (
                  // 界面元素 div：承载页面结构与交互控件
                  <div style={{ overflow: 'auto', maxHeight: 420 }}>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    <table className="data-table">
                      {/* 界面元素 thead：承载页面结构与交互控件 */}
                      <thead><tr><th>方向</th><th>类型</th><th>另一方文档</th><th>说明</th><th>密级</th><th>操作</th></tr></thead>
                      {/* 定义处理逻辑：<tbody>｛(relations.data || []).map(r => ｛，封装可复用行为 */}
                      <tbody>{(relations.data || []).map(r => {
                        // 声明 outgoing：关系起点、数值工具
                        const outgoing = Number(r.source_id) === selected
                        // 声明 other：字符串工具
                        const other = outgoing ? String(r.target_title || '') : String(r.source_title || '')
                        // 声明 clr：数值工具、数学计算
                        const clr = Math.max(Number(r.source_classification || 0), Number(r.target_classification || 0))
                        // 返回return (，交付给调用方或渲染层
                        return (
                          // 界面元素 tr：数值工具
                          <tr key={Number(r.id)}>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td>{outgoing ? '出站 →' : '入站 ←'}</td>
                            {/* 界面元素 td：字符串工具 */}
                            <td><span className="badge badge-info">{RELATION_LABEL[String(r.relation_type)] || String(r.relation_type)}</span></td>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td>{other}</td>
                            {/* 界面元素 td：字符串工具 */}
                            <td>{String(r.note || '—')}</td>
                            {/* 界面元素 td：承载页面结构与交互控件 */}
                            <td>{clr}</td>
                            {/* 界面元素 td：数值工具 */}
                            <td><button className="btn btn-sm btn-danger" onClick={() => removeRelation(Number(r.id))}>删除</button></td>
                          {/* 界面元素 tr：承载页面结构与交互控件 */}
                          </tr>
                        )
                      // 处理})}</tbody>
                      })}</tbody>
                    {/* 界面元素 table：承载页面结构与交互控件 */}
                    </table>
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}

          {/* 表达式/配置：译文，绑定数据与事件 */}
          {panel === 'translation' && (
            // 界面元素 div：承载页面结构与交互控件
            <div className="stack">
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                <select className="select" value={transMethod}
                  onChange={e => setTransMethod(e.target.value as 'auto' | 'rule')}
                  title="自动模式走 AI 三级降级链；强制规则模式离线可审计">
                  {/* 界面元素 option：承载页面结构与交互控件 */}
                  <option value="auto">AI 三级降级（云端→Ollama→规则）</option>
                  {/* 界面元素 option：规则通道 */}
                  <option value="rule">强制规则通道（离线兜底）</option>
                {/* 界面元素 select：承载页面结构与交互控件 */}
                </select>
                {/* 界面元素 button：承载页面结构与交互控件 */}
                <button className="btn btn-primary" onClick={genTranslation} disabled={generating}>
                  {/* 界面元素 Languages：承载页面结构与交互控件 */}
                  <Languages size={14} /> {generating ? '生成中…' : '生成中文译文'}
                {/* 界面元素 button：承载页面结构与交互控件 */}
                </button>
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span className="text-sm text-muted">译文按段落锚点并存，不改写原文；生成后可逐段校对批准</span>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
              {/* 表达式/配置：｛genInfo && (，绑定数据与事件 */}
              {genInfo && (
                // 界面元素 div：承载页面结构与交互控件
                <div className="text-sm text-muted" style={{ paddingLeft: 2 }}>
                  {/* 处理字符串工具 */}
                  本次生成：主通道 <b>{CHANNEL_LABEL[String(genInfo.channel)] || String(genInfo.channel)}</b>
                  {/* 表达式/配置：字符串工具、模型，绑定数据与事件 */}
                  {genInfo.model ? ` · 模型 ${String(genInfo.model)}` : ''}
                  {/* 表达式/配置：字符串工具，绑定数据与事件 */}
                  {genInfo.avgConfidence !== undefined ? ` · 平均置信度 ${String(genInfo.avgConfidence)}` : ''}
                  {/* 表达式/配置：数组工具，绑定数据与事件 */}
                  {Array.isArray(genInfo.degradedFrom) && genInfo.degradedFrom.length > 0
                    // 遍历处理：? ` · 降级轨迹 ${(genInfo.degradedFrom as string[][]).map(x => x，逐项生成或校验结果
                    ? ` · 降级轨迹 ${(genInfo.degradedFrom as string[][]).map(x => x.join('→')).join('；')}` : ''}
                {/* 界面元素 div：承载页面结构与交互控件 */}
                </div>
              )}
              {/* 表达式/配置：加载占位、数据条目，绑定数据与事件 */}
              {translations.loading ? <Loading /> : (translations.data?.items || []).length === 0 ?
                // 界面元素 Empty：空态占位
                <Empty text="暂无译文，点击上方按钮生成" /> : (
                  // 界面元素 div：承载页面结构与交互控件
                  <div style={{ maxHeight: 520, overflow: 'auto' }}>
                    {/* 遍历处理：数据条目，逐项生成或校验结果 */}
                    {(translations.data?.items || []).map((t, i) => (
                      // 界面元素 TransRow：承载页面结构与交互控件
                      <TransRow key={i} t={t} onSave={saveTranslation} />
                    ))}
                  {/* 界面元素 div：承载页面结构与交互控件 */}
                  </div>
                )}
              {/* 表达式/配置：总条数，绑定数据与事件 */}
              {(translations.data?.total ?? 0) > PANEL_LIMIT && (
                // 界面元素 Pagination：分页控件、总条数、分页上限、页码
                <Pagination total={translations.data?.total ?? 0} page={transPage} limit={PANEL_LIMIT} onPage={setTransPage} />
              )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          )}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 表达式/配置：｛deleteTarget && (，绑定数据与事件 */}
      {deleteTarget && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="modal-backdrop" onClick={() => setDeleteTarget(null)}>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="modal" onClick={e => e.stopPropagation()}>
            {/* 界面元素 div：标题 */}
            <div className="card-title"><Trash2 size={14} style={{ verticalAlign: 'middle', color: 'var(--color-danger)' }} /> 删除文档</div>
            {/* 界面元素 p：标题 */}
            <p className="text-sm">确定删除文档「{deleteTarget.title}」吗？此操作将从文档列表隐藏，可追溯审计。</p>
            {/* 表达式/配置：｛deleteImpact ? (，绑定数据与事件 */}
            {deleteImpact ? (
              // 界面元素 div：承载页面结构与交互控件
              <div className="text-sm text-muted" style={{ marginTop: 8 }}>
                {/* 处理字符串工具 */}
                影响评估：{String(deleteImpact.versions ?? '—')} 个版本 · {String(deleteImpact.paragraphs ?? '—')} 段落 ·
                {/* 界面元素 b：证据锚点、字符串工具 */}
                <b style={{ color: 'var(--color-warn)' }}> {String(deleteImpact.instances ?? '—')} 个知识实例</b> · {String(deleteImpact.evidence ?? '—')} 条证据 ·
                {/* 界面元素 b：字符串工具 */}
                <b style={{ color: 'var(--color-warn)' }}> {String(deleteImpact.relatedDocs ?? '—')} 条文档关系</b>。
                {/* 界面元素 div：承载页面结构与交互控件 */}
                <div style={{ marginTop: 6 }}>已沉淀的知识实例与证据将<b>保留</b>，仅文档本体被软删除。</div>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            // 处理) : <div className="text-sm text-muted">正在评估影响…</div>}
            ) : <div className="text-sm text-muted">正在评估影响…</div>}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="row" style={{ justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className="btn btn-sm" onClick={() => setDeleteTarget(null)}>取消</button>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              <button className="btn btn-sm btn-danger" disabled={deleting || !deleteImpact} onClick={doDelete}>
                {/* 表达式/配置：｛deleting ? '删除中…' : '确认删除'｝，绑定数据与事件 */}
                {deleting ? '删除中…' : '确认删除'}
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

// 定义处理逻辑：函数要素，封装可复用行为
function TransRow({ t, onSave }: { t: Record<string, unknown>; onSave: (id: number, text: string) => void }) {
  // 组件状态：字符串工具，状态变化触发界面重绘
  const [text, setText] = useState(String(t.translatedText ?? ''))
  // 声明 状态：状态、字符串工具、草稿
  const status = String(t.status ?? 'draft')
  // 声明 channel：字符串工具、规则通道
  const channel = String(t.channel ?? t.method ?? 'rule')
  // 声明 降级通道：降级通道、数组工具
  const degraded = Array.isArray(t.degradedFrom) ? (t.degradedFrom as string[]) : []
  // 声明 conf：置信度
  const conf = typeof t.confidence === 'number' ? t.confidence : null
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack" style={{ borderBottom: '1px solid var(--color-border-soft)', paddingBottom: 10, marginBottom: 10 }}>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="spread text-sm">
        {/* 界面元素 span：字符串工具、编码 */}
        <span className="code">段{String(t.paraId ?? '—')} · {CHANNEL_LABEL[channel] || channel}{conf !== null ? ` · 置信 ${conf}` : ''}</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        <span className="row" style={{ gap: 8 }}>
          {/* 界面元素 span：规则通道 */}
          <span className={`badge ${channel === 'rule' ? 'badge-warn' : 'badge-info'}`}>{CHANNEL_LABEL[channel] || channel}</span>
          {/* 界面元素 span：状态 */}
          <span className={`badge ${status === 'approved' ? 'badge-ok' : 'badge-warn'}`}>{status}</span>
        {/* 界面元素 span：承载页面结构与交互控件 */}
        </span>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 表达式/配置：降级通道，绑定数据与事件 */}
      {degraded.length > 0 && (
        // 界面元素 div：降级通道
        <div className="text-xs text-muted">降级轨迹：{degraded.join(' → ')}（最终落到{CHANNEL_LABEL[channel] || channel}）</div>
      )}
      {/* 界面元素 div：字符串工具 */}
      <div className="text-sm text-muted">{String(t.sourceText ?? '')}</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="row">
        {/* 界面元素 textarea：承载页面结构与交互控件 */}
        <textarea className="textarea" value={text} onChange={e => setText(e.target.value)} rows={2} style={{ flex: 1 }} />
        {/* 界面元素 button：状态、数值工具 */}
        <button className="btn btn-sm" disabled={status === 'approved'} onClick={() => onSave(Number(t.id), text)}>
          {/* 界面元素 Check：承载页面结构与交互控件 */}
          <Check size={13} /> 保存并批准
        {/* 界面元素 button：承载页面结构与交互控件 */}
        </button>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}

/** 逐段对照行：左原文、右译文，逐段可校对批准 */
function CompareRow({ seg, onSave }: { seg: Record<string, unknown>; onSave: (id: number, text: string) => void }) {
  // 声明 tid：数值工具
  const tid = seg.translationId != null ? Number(seg.translationId) : null
  // 声明 状态：状态、字符串工具
  const status = String(seg.status ?? 'missing')
  // 组件状态：字符串工具，状态变化触发界面重绘
  const [text, setText] = useState(String(seg.translatedText ?? ''))
  // 声明 conf：置信度
  const conf = typeof seg.confidence === 'number' ? seg.confidence : null
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="cmp-row">
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="cmp-src">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="cmp-meta">
          {/* 界面元素 span：字符串工具、编码 */}
          <span className="code">P{String(seg.pageNo ?? '—')}·{String(seg.paraIndex ?? '')}</span>
          {/* 界面元素 span：字符串工具 */}
          <span className="text-xs text-muted">{String(seg.sourceText ?? '').length} 字</span>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 div：字符串工具 */}
        <div className="cmp-text">{String(seg.sourceText ?? '')}</div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="cmp-tgt">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="cmp-meta">
          {/* 表达式/配置：｛tid !== null ? (，绑定数据与事件 */}
          {tid !== null ? (
            // 处理<>
            <>
              {/* 界面元素 span：状态 */}
              <span className={`badge ${status === 'approved' ? 'badge-ok' : 'badge-warn'}`}>{status}</span>
              {/* 界面元素 span：字符串工具 */}
              <span className="text-xs text-muted">{CHANNEL_LABEL[String(seg.channel)] || String(seg.channel)}{conf !== null ? ` · 置信 ${conf}` : ''}</span>
            {/* 处理</> */}
            </>
          // 处理) : <span className="badge badge-warn">未生成</span>}
          ) : <span className="badge badge-warn">未生成</span>}
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 表达式/配置：｛tid !== null ? (，绑定数据与事件 */}
        {tid !== null ? (
          // 处理<>
          <>
            {/* 界面元素 textarea：承载页面结构与交互控件 */}
            <textarea className="textarea" value={text} onChange={e => setText(e.target.value)} rows={3} />
            {/* 界面元素 button：状态 */}
            <button className="btn btn-sm" disabled={status === 'approved'}
              onClick={() => onSave(tid, text)}><Check size={13} /> 保存并批准</button>
          {/* 处理</> */}
          </>
        ) : (
          // 界面元素 div：承载页面结构与交互控件
          <div className="cmp-text text-muted">尚未生成译文，请到「译文管理」生成后逐段对照。</div>
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
