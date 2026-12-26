// 模块依赖：组件状态，供本文件使用
import { useState } from 'react'
// 模块依赖：import { Database, History, ListFilter, Camera } from 'lucid，供本文件使用
import { Database, History, ListFilter, Camera } from 'lucide-react'
// 模块依赖：异步提交按钮、异步数据加载、页面标题栏、错误提示框、指标卡片，供本文件使用
import { PageHead, KpiCard, Loading, ErrorBox, Empty, DataView, AsyncButton, useAsync } from '@/components/ui'
// 模块依赖：后端接口客户端，供本文件使用
import { opsApi } from '@/lib/api'
// 模块依赖：后端接口客户端，供本文件使用
import type { AuditItem } from '@/types/api'

// 模块依赖：函数要素、导出，供本文件使用
export default function Ops() {
  // 组件状态：审计，状态变化触发界面重绘
  const [tab, setTab] = useState<'audit' | 'backups' | 'snapshots' | 'health'>('audit')
  // 异步加载数据：异步数据加载、运行指标，依赖变化时重新请求后端
  const metrics = useAsync(() => opsApi.metrics(), [])
  // 异步加载数据：异步数据加载、审计、分页上限，依赖变化时重新请求后端
  const audit = useAsync(() => opsApi.audit({ limit: 50 }), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const backups = useAsync(() => opsApi.backups(), [])
  // 异步加载数据：异步数据加载，依赖变化时重新请求后端
  const snapshots = useAsync(() => opsApi.snapshots(), [])
  // M42 知识模型健康诊断：维度覆盖、锚点均衡、证据门控与视图区分度
  const health = useAsync(() => opsApi.knowledgeHealth(), [])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function doBackup() {
    // 调用后端接口：备份，获取或写入真实数据
    await opsApi.backup(); backups.reload()
  }
  // 定义处理逻辑：函数要素，封装可复用行为
  async function doSnapshot() {
    // 调用后端接口：await opsApi.snapshot(); snapshots.reload()，获取或写入真实数据
    await opsApi.snapshot(); snapshots.reload()
  }
  // M42：按真实证据一键重算知识模型并刷新诊断
  async function doRebuildModel() {
    // 调用后端重建接口，再刷新健康诊断
    await opsApi.rebuildKnowledgeModel(); health.reload()
  }

  // 声明 m：运行指标
  const m = metrics.data

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="stack">
      {/* 界面元素 PageHead：页面标题栏 */}
      <PageHead
        title="运维中心"
        desc="审计追溯、指标监控、备份与快照"
        actions={
          <div className="row">
            <AsyncButton className="btn btn-sm" busyText="备份中…" onRun={doBackup} icon={<Database size={14} />}>立即备份</AsyncButton>
            <AsyncButton className="btn btn-sm" busyText="生成中…" onRun={doSnapshot} icon={<Camera size={14} />}>生成快照</AsyncButton>
          </div>
        }
      />

      {/* 表达式/配置：｛m && (，绑定数据与事件 */}
      {m && (
        // 界面元素 div：承载页面结构与交互控件
        <div className="grid grid-kpi">
          {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
          <KpiCard label="北极星" value={m.northStar} hint={m.northStarLabel} />
          {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
          <KpiCard label="文档" value={m.scale?.documents ?? 0} />
          {/* 界面元素 KpiCard：指标卡片、中文字段标签映射 */}
          <KpiCard label="实例" value={m.scale?.instances ?? 0} />
          {/* 界面元素 KpiCard：指标卡片、审计、总条数、中文字段标签映射 */}
          <KpiCard label="审计记录" value={audit.data?.total ?? 0} hint="操作留痕总数" />
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      )}

      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="card">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="tabs">
          {/* 界面元素 div：审计 */}
          <div className={`tab ${tab === 'audit' ? 'active' : ''}`} onClick={() => setTab('audit')}><ListFilter size={13} /> 审计日志</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className={`tab ${tab === 'backups' ? 'active' : ''}`} onClick={() => setTab('backups')}><Database size={13} /> 备份</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className={`tab ${tab === 'snapshots' ? 'active' : ''}`} onClick={() => setTab('snapshots')}><History size={13} /> 指标快照</div>
          {/* M42：知识模型健康诊断页签 */}
          <div className={`tab ${tab === 'health' ? 'active' : ''}`} onClick={() => setTab('health')}><ListFilter size={13} /> 知识模型</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>

        {/* 表达式/配置：审计，绑定数据与事件 */}
        {tab === 'audit' && (
          // 处理错误提示框、加载占位、审计
          audit.loading ? <Loading /> : audit.error ? <ErrorBox message={audit.error} onRetry={audit.reload} /> :
            // 处理审计、数据条目、空态占位
            (audit.data?.items || []).length === 0 ? <Empty text="暂无审计记录" /> : (
              // 界面元素 table：承载页面结构与交互控件
              <table className="data-table">
                {/* 界面元素 thead：承载页面结构与交互控件 */}
                <thead><tr><th>#</th><th>操作者</th><th>动作</th><th>资源</th><th>密级</th><th>IP</th><th>时间</th></tr></thead>
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                <tbody>
                  {/* 遍历处理：审计、数据条目，逐项生成或校验结果 */}
                  {(audit.data?.items || []).map((a: AuditItem) => (
                    // 界面元素 tr：承载页面结构与交互控件
                    <tr key={a.id}>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono text-muted">{a.id}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td>{a.actorName}</td>
                      {/* 界面元素 td：动作要素 */}
                      <td><span className="badge badge-info">{a.action}</span></td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono">{a.resourceType}#{a.resourceId}</td>
                      {/* 界面元素 td：密级权限 */}
                      <td className="mono">{a.clearance}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono text-sm">{a.ip}</td>
                      {/* 界面元素 td：承载页面结构与交互控件 */}
                      <td className="mono text-sm text-muted">{a.createdAt?.slice(0, 19)}</td>
                    {/* 界面元素 tr：承载页面结构与交互控件 */}
                    </tr>
                  ))}
                {/* 界面元素 tbody：承载页面结构与交互控件 */}
                </tbody>
              {/* 界面元素 table：承载页面结构与交互控件 */}
              </table>
            )
        )}

        {/* 表达式/配置：｛tab === 'backups' && (，绑定数据与事件 */}
        {tab === 'backups' && (
          // 处理错误提示框、加载占位
          backups.loading ? <Loading /> : backups.error ? <ErrorBox message={backups.error} onRetry={backups.reload} /> :
            // 处理数据条目、空态占位
            (backups.data?.items || []).length === 0 ? <Empty text="暂无备份，点击右上角「立即备份」创建" /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div style={{ padding: 8 }}><DataView data={backups.data} /></div>
            )
        )}

        {/* 表达式/配置：｛tab === 'snapshots' && (，绑定数据与事件 */}
        {tab === 'snapshots' && (
          // 处理错误提示框、加载占位
          snapshots.loading ? <Loading /> : snapshots.error ? <ErrorBox message={snapshots.error} onRetry={snapshots.reload} /> :
            // 处理数据条目、空态占位
            (snapshots.data?.items || []).length === 0 ? <Empty text="暂无快照，点击右上角「生成快照」创建" /> : (
              // 界面元素 div：承载页面结构与交互控件
              <div style={{ padding: 8 }}><DataView data={snapshots.data} /></div>
            )
        )}

        {/* M42：知识模型健康诊断与一键重建 */}
        {tab === 'health' && (
          // 处理加载与错误态
          health.loading ? <Loading /> : health.error ? <ErrorBox message={health.error} onRetry={health.reload} /> : (
            // 界面元素 div：健康诊断内容
            <div className="stack" style={{ padding: 8 }}>
              {/* 判定结论与重建入口 */}
              <div className="spread">  {/* 健康结论与操作 */}
                <div className="row gap-2">  {/* 结论徽章与题名 */}
                  <span className={`badge ${health.data?.healthy ? 'badge-ok' : 'badge-danger'}`}>
                    {health.data?.healthy ? '健康' : '需修复'}
                  </span>  {/* 综合健康结论 */}
                  <span className="text-base">维度、锚点、证据、视图与规定级链路</span>  {/* 核验范围 */}
                </div>  {/* 结束结论区 */}
                <AsyncButton className="btn btn-sm" busyText="重算中…" onRun={doRebuildModel}>重建知识模型</AsyncButton>  {/* 一键重算 */}
              </div>  {/* 结束结论行 */}
              {/* 五项硬指标：每项给出真实数值与判定 */}
              <table className="data-table">  {/* 核验明细表 */}
                <thead><tr><th>核验项</th><th>结果</th><th>真实指标</th></tr></thead>  {/* 表头 */}
                <tbody>  {/* 表体 */}
                  {Object.entries((health.data?.checks || {}) as Record<string, any>).map(([k, v]) => (  // 逐项渲染判定
                    <tr key={k}>  {/* 单项核验 */}
                      <td>{k}</td>  {/* 核验项名称 */}
                      <td><span className={`badge ${v.ok ? 'badge-ok' : 'badge-danger'}`}>{v.ok ? '通过' : '未通过'}</span></td>  {/* 判定徽章 */}
                      <td className="mono text-sm">{v.detail || JSON.stringify(v)}</td>  {/* 真实指标 */}
                    </tr>  // 结束单项核验
                  ))}  {/* 结束核验遍历 */}
                </tbody>  {/* 结束表体 */}
              </table>  {/* 结束核验明细表 */}
            </div>
          )
        )}
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
