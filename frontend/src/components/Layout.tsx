import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, FileText, GitMerge, ScanSearch, ClipboardCheck,
  Boxes, Table2, GitBranch, Package, Activity, ShieldCheck, Moon, Sun, LogOut,
  BookMarked, Network, ListTree,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import ChatAssistant from '@/components/ChatAssistant'
import type { LucideIcon } from 'lucide-react'

interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean }
interface NavGroup { label: string; items: NavItem[] }

const navGroups: NavGroup[] = [
  {
    label: '工作台',
    items: [
      { to: '/', label: '概览', icon: LayoutDashboard, end: true },
    ],
  },
  {
    label: '知识加工（日常主链）',
    items: [
      { to: '/documents', label: '文档管理', icon: FileText },
      { to: '/alignment', label: '术语对齐', icon: GitMerge },
      { to: '/terms', label: '术语与本体', icon: BookMarked },
      { to: '/task-ontology', label: '任务领域本体', icon: ListTree },
      { to: '/extraction', label: '要素抽取', icon: ScanSearch },
      { to: '/review', label: '复核队列', icon: ClipboardCheck },
      { to: '/instances', label: '知识实例', icon: Boxes },
    ],
  },
  {
    label: '知识应用',
    items: [
      { to: '/views', label: '视图矩阵', icon: Table2 },
      { to: '/graph', label: '全要素语义网', icon: Network },
      { to: '/subsets', label: '裁剪包', icon: Package },
    ],
  },
  {
    label: '工具与系统',
    items: [
      { to: '/impact', label: '影响分析', icon: GitBranch },
      { to: '/acceptance', label: '上线验收', icon: ShieldCheck },
      { to: '/ops', label: '运维中心', icon: Activity },
    ],
  },
]

const titles: Record<string, string> = {
  '/': '概览工作台', '/acceptance': '上线验收', '/documents': '文档管理',
  '/terms': '术语与本体', '/task-ontology': '任务领域本体', '/alignment': '术语对齐', '/extraction': '要素抽取', '/review': '复核队列',
  '/instances': '知识实例', '/views': '视图矩阵', '/graph': '全要素语义网', '/impact': '影响分析',
  '/subsets': '裁剪包', '/ops': '运维中心',
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [theme, setTheme] = useState<'dark' | 'light'>(
    () => (localStorage.getItem('dkg.theme') as 'dark' | 'light') || 'dark'
  )

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('dkg.theme', theme)
  }, [theme])

  const pageTitle = titles[location.pathname] || '条令知识工程平台'

  function doLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">条令知识工程</div>
          <div className="brand-sub">Doctrine KG Platform</div>
        </div>
        <nav className="nav">
          {navGroups.map(group => (
            <div key={group.label}>
              <div className="nav-group-label">{group.label}</div>
              {group.items.map(item => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
                >
                  <item.icon />
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </aside>
      <div className="main">
        <header className="topbar">
          <div className="topbar-title">{pageTitle}</div>
          <div className="topbar-actions">
            <button
              className="btn btn-sm"
              onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
              title="切换主题"
            >
              {theme === 'dark' ? <Sun /> : <Moon />}
            </button>
            {user && (
              <div className="user-chip">
                <span>{user.username}</span>
                <span className="clearance-badge">{user.clearanceLabel}</span>
              </div>
            )}
            <button className="btn btn-sm" onClick={doLogout} title="退出登录">
              <LogOut />
            </button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
      <ChatAssistant />
    </div>
  )
}
