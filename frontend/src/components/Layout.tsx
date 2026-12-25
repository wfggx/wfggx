// 模块依赖：副作用钩子、组件状态，供本文件使用
import { useEffect, useState } from 'react'
// 模块依赖：路由，供本文件使用
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
// 模块依赖：import {，供本文件使用
import {
  // 处理FileText, GitMerge, ScanSearch,
  FileText, GitMerge, ScanSearch,
  // 处理Boxes, GitBranch, Activity, ShieldCheck, Moon, Sun, LogOut,
  Boxes, GitBranch, Activity, ShieldCheck, Moon, Sun, LogOut,
  // 处理BookMarked, ListTree, Radar,
  BookMarked, ListTree, Radar,
  // M40：52 视图矩阵与全要素语义网菜单图标
  Grid3x3, Network,
  // M41：条令知识条目菜单图标
  BookOpen,
// 处理} from 'lucide-react'
} from 'lucide-react'
// 模块依赖：import { useAuth } from '@/context/AuthContext'，供本文件使用
import { useAuth } from '@/context/AuthContext'
// 模块依赖：import ChatAssistant from '@/components/ChatAssistant'，供本文件使用
import ChatAssistant from '@/components/ChatAssistant'
// 模块依赖：import ValidationReportHost from '@/components/ui/Validation，供本文件使用
import ValidationReportHost from '@/components/ui/ValidationReportHost'
// 模块依赖：import type { LucideIcon } from 'lucide-react'，供本文件使用
import type { LucideIcon } from 'lucide-react'

// 定义数据结构 NavItem：中文字段标签映射
interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean }
// 定义数据结构 NavGroup：数据条目、中文字段标签映射
interface NavGroup { label: string; items: NavItem[] }

// 处理const navGroups: NavGroup[] = [
const navGroups: NavGroup[] = [
  {
    // 处理中文字段标签映射
    label: '工作台',
    // 处理数据条目
    items: [
      // 表达式/配置：中文字段标签映射，绑定数据与事件
      { to: '/', label: '知识大脑', icon: Radar, end: true },
      // M40：52 视图与语义网作为一级核心展示入口
      { to: '/views', label: '视图矩阵', icon: Grid3x3 },
      { to: '/graph', label: '语义网', icon: Network },
      // M41：规定级条令知识作为一级展示入口
      { to: '/statements', label: '条令知识', icon: BookOpen },
    ],
  },
  {
    // 处理中文字段标签映射
    label: '知识加工',
    // 处理数据条目
    items: [
      // 表达式/配置：中文字段标签映射，绑定数据与事件
      { to: '/documents', label: '文档管理', icon: FileText },
      // 表达式/配置：中文字段标签映射，绑定数据与事件
      { to: '/terms', label: '本体管理', icon: BookMarked },
      // 表达式/配置：中文字段标签映射、任务要素，绑定数据与事件
      { to: '/task-ontology', label: '领域本体', icon: ListTree },
      // 表达式/配置：术语对齐、中文字段标签映射，绑定数据与事件
      { to: '/alignment', label: '术语对齐', icon: GitMerge },
      // 表达式/配置：要素抽取、中文字段标签映射，绑定数据与事件
      { to: '/extraction', label: '要素加工', icon: ScanSearch },
      // 表达式/配置：中文字段标签映射，绑定数据与事件
      { to: '/instances', label: '知识实例', icon: Boxes },
    ],
  },
  {
    // 处理中文字段标签映射
    label: '系统支撑',
    // 处理数据条目
    items: [
      // 表达式/配置：影响分析、中文字段标签映射，绑定数据与事件
      { to: '/impact', label: '影响分析与交付', icon: GitBranch },
      // 表达式/配置：上线验收、中文字段标签映射，绑定数据与事件
      { to: '/acceptance', label: '上线验收', icon: ShieldCheck },
      // 表达式/配置：中文字段标签映射、运行指标，绑定数据与事件
      { to: '/ops', label: '运维中心', icon: Activity },
    ],
  },
]

// 处理const titles: Record<string, string> = {
const titles: Record<string, string> = {
  // 处理上线验收
  '/': '知识大脑', '/acceptance': '上线验收', '/documents': '文档管理',
  // 处理要素抽取、术语对齐、复核、任务要素
  '/terms': '本体管理', '/task-ontology': '领域本体', '/alignment': '术语对齐', '/extraction': '要素加工', '/review': '复核队列',
  // 处理影响分析、图谱
  '/instances': '知识实例', '/views': '视图矩阵', '/graph': '全要素语义网', '/statements': '条令知识', '/impact': '影响分析与交付',
  // 处理运行指标
  '/ops': '运维中心',
}

// 模块依赖：函数要素、导出，供本文件使用
export default function Layout() {
  // 处理const { user, logout } = useAuth()
  const { user, logout } = useAuth()
  // 声明 页面跳转：页面跳转
  const navigate = useNavigate()
  // 声明 位置：位置
  const location = useLocation()
  // 组件状态：状态变化触发界面重绘
  const [theme, setTheme] = useState<'dark' | 'light'>(
    // 处理浏览器本地存储
    () => (localStorage.getItem('dkg.theme') as 'dark' | 'light') || 'dark'
  )

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 处理浏览器文档对象
    document.documentElement.setAttribute('data-theme', theme)
    // 处理浏览器本地存储
    localStorage.setItem('dkg.theme', theme)
  // 处理}, [theme])
  }, [theme])

  // 声明 pageTitle：位置
  const pageTitle = titles[location.pathname] || '条令知识工程平台'

  // 定义处理逻辑：函数要素，封装可复用行为
  function doLogout() {
    // 处理logout()
    logout()
    // 处理页面跳转
    navigate('/login', { replace: true })
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：承载页面结构与交互控件
    <div className="app-shell">
      {/* 界面元素 aside：承载页面结构与交互控件 */}
      <aside className="sidebar">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="brand">
          {/* 界面元素 div：标题 */}
          <div className="brand-title">条令知识工程</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="brand-sub">Doctrine KG Platform</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
        {/* 界面元素 nav：承载页面结构与交互控件 */}
        <nav className="nav">
          {/* 遍历处理：｛navGroups.map(group => (，逐项生成或校验结果 */}
          {navGroups.map(group => (
            // 界面元素 div：中文字段标签映射
            <div key={group.label}>
              {/* 界面元素 div：中文字段标签映射 */}
              <div className="nav-group-label">{group.label}</div>
              {/* 遍历处理：数据条目，逐项生成或校验结果 */}
              {group.items.map(item => (
                // 界面元素 NavLink：承载页面结构与交互控件
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
                >
                  {/* 界面元素 item.icon：承载页面结构与交互控件 */}
                  <item.icon />
                  {/* 界面元素 span：中文字段标签映射 */}
                  <span>{item.label}</span>
                {/* 界面元素 NavLink：承载页面结构与交互控件 */}
                </NavLink>
              ))}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
          ))}
        {/* 界面元素 nav：承载页面结构与交互控件 */}
        </nav>
      {/* 界面元素 aside：承载页面结构与交互控件 */}
      </aside>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="main">
        {/* 界面元素 header：承载页面结构与交互控件 */}
        <header className="topbar">
          {/* 界面元素 div：标题 */}
          <div className="topbar-title">{pageTitle}</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="topbar-actions">
            {/* 界面元素 button：承载页面结构与交互控件 */}
            <button
              className="btn btn-sm"
              onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
              title="切换主题"
            >
              {/* 表达式/配置：｛theme === 'dark' ? <Sun /> : <Moon />｝，绑定数据与事件 */}
              {theme === 'dark' ? <Sun /> : <Moon />}
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
            {/* 表达式/配置：｛user && (，绑定数据与事件 */}
            {user && (
              // 界面元素 div：承载页面结构与交互控件
              <div className="user-chip">
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span>{user.username}</span>
                {/* 界面元素 span：密级权限 */}
                <span className="clearance-badge">{user.clearanceLabel}</span>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            )}
            {/* 界面元素 button：标题 */}
            <button className="btn btn-sm" onClick={doLogout} title="退出登录">
              {/* 界面元素 LogOut：承载页面结构与交互控件 */}
              <LogOut />
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          </div>
        {/* 界面元素 header：承载页面结构与交互控件 */}
        </header>
        {/* 界面元素 main：承载页面结构与交互控件 */}
        <main className="content">
          {/* 界面元素 Outlet：承载页面结构与交互控件 */}
          <Outlet />
        {/* 界面元素 main：承载页面结构与交互控件 */}
        </main>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
      {/* 界面元素 ChatAssistant：承载页面结构与交互控件 */}
      <ChatAssistant />
      {/* 界面元素 ValidationReportHost：承载页面结构与交互控件 */}
      <ValidationReportHost />
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
