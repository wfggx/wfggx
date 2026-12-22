// 模块依赖：副作用钩子、组件状态，供本文件使用
import { useEffect, useState, type FormEvent } from 'react'
// 模块依赖：路由，供本文件使用
import { useNavigate } from 'react-router-dom'
// 模块依赖：import { Lock, User as UserIcon, ArrowRight } from 'lucide-r，供本文件使用
import { Lock, User as UserIcon, ArrowRight } from 'lucide-react'
// 模块依赖：import { useAuth } from '@/context/AuthContext'，供本文件使用
import { useAuth } from '@/context/AuthContext'
// 模块依赖：import BookShelf from '@/components/BookShelf'，供本文件使用
import BookShelf from '@/components/BookShelf'

// 模块依赖：函数要素、导出，供本文件使用
export default function Login() {
  // 处理const { login, user } = useAuth()
  const { login, user } = useAuth()
  // 声明 页面跳转：页面跳转
  const navigate = useNavigate()
  // 组件状态：状态变化触发界面重绘
  const [username, setUsername] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [password, setPassword] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [error, setError] = useState('')
  // 组件状态：状态变化触发界面重绘
  const [busy, setBusy] = useState(false)

  // 定义处理逻辑：副作用钩子、页面跳转，封装可复用行为
  useEffect(() => { if (user) navigate('/', { replace: true }) }, [user, navigate])
  // 条件分支：if (user) return null，按判定结果选择执行路径
  if (user) return null

  // 定义处理逻辑：函数要素，封装可复用行为
  async function submit(e: FormEvent) {
    // 处理e.preventDefault()
    e.preventDefault()
    // 处理setError(''); setBusy(true)
    setError(''); setBusy(true)
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：await login(username.trim(), password)，获取或写入真实数据
      await login(username.trim(), password)
      // 处理页面跳转
      navigate('/', { replace: true })
    // 处理} catch (err) {
    } catch (err) {
      // 处理setError((err as Error).message || '登录失败')
      setError((err as Error).message || '登录失败')
    // 处理} finally {
    } finally {
      // 处理setBusy(false)
      setBusy(false)
    }
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 div：页码
    <div className="login-page">
      {/* 界面元素 BookShelf：承载页面结构与交互控件 */}
      <BookShelf />
      {/* 界面元素 div：承载页面结构与交互控件 */}
      <div className="login-panel">
        {/* 界面元素 div：承载页面结构与交互控件 */}
        <div className="login-panel-inner">
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="login-eyebrow mono">KNOWLEDGE ENGINEERING PLATFORM <span className="login-dot" /></div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="login-logo">条令知识工程</div>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="login-tagline">知识加工与体系工程管理平台 · 动态本体底座</div>
          {/* 界面元素 form：承载页面结构与交互控件 */}
          <form className="login-form" onSubmit={submit}>
            {/* 表达式/配置：｛error && <div className="error-box">｛error｝</div>｝，绑定数据与事件 */}
            {error && <div className="error-box">{error}</div>}
            {/* 演示账号仅在显式开启 VITE_DEMO_ACCOUNT=1 时显示；生产构建默认隐藏，
                避免把默认口令暴露给客户（口令由 DEFAULT_ADMIN_PASSWORD 在服务端注入） */}
            {/* 表达式/配置：｛import.meta.env.VITE_DEMO_ACCOUNT === '1' && (，绑定数据与事件 */}
            {import.meta.env.VITE_DEMO_ACCOUNT === '1' && (
              // 界面元素 button：承载页面结构与交互控件
              <button
                type="button"
                className="demo-account"
                onClick={() => { setUsername('admin'); setPassword('Admin@12345'); setError('') }}
                title="点击自动填入演示账号"
              >
                {/* 界面元素 span：中文字段标签映射 */}
                <span className="demo-account-label">本地演示账号（点击填入）</span>
                {/* 界面元素 span：承载页面结构与交互控件 */}
                <span className="demo-account-value">admin / Admin@12345</span>
              {/* 界面元素 button：承载页面结构与交互控件 */}
              </button>
            )}
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="field">
              {/* 界面元素 label：中文字段标签映射 */}
              <label className="field-label">用户名</label>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div style={{ position: 'relative' }}>
                {/* 界面元素 UserIcon：承载页面结构与交互控件 */}
                <UserIcon size={16} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--color-meta)' }} />
                {/* 界面元素 input：承载页面结构与交互控件 */}
                <input
                  className="input" style={{ paddingLeft: 36 }}
                  value={username} onChange={e => setUsername(e.target.value)}
                  placeholder="请输入用户名" autoFocus required
                />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            <div className="field">
              {/* 界面元素 label：中文字段标签映射 */}
              <label className="field-label">密码</label>
              {/* 界面元素 div：承载页面结构与交互控件 */}
              <div style={{ position: 'relative' }}>
                {/* 界面元素 Lock：承载页面结构与交互控件 */}
                <Lock size={16} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--color-meta)' }} />
                {/* 界面元素 input：承载页面结构与交互控件 */}
                <input
                  className="input" style={{ paddingLeft: 36 }} type="password"
                  value={password} onChange={e => setPassword(e.target.value)}
                  placeholder="请输入密码" required
                />
              {/* 界面元素 div：承载页面结构与交互控件 */}
              </div>
            {/* 界面元素 div：承载页面结构与交互控件 */}
            </div>
            {/* 界面元素 button：中文字段标签映射 */}
            <button className="btn btn-primary login-submit" type="submit" disabled={busy} aria-label="登录">
              {/* 表达式/配置：｛busy ? '正在进入…' : <><span>进入平台</span><ArrowRight size=｛16｝ /，绑定数据与事件 */}
              {busy ? '正在进入…' : <><span>进入平台</span><ArrowRight size={16} /></>}
            {/* 界面元素 button：承载页面结构与交互控件 */}
            </button>
          {/* 界面元素 form：承载页面结构与交互控件 */}
          </form>
          {/* 界面元素 div：承载页面结构与交互控件 */}
          <div className="login-footer mono">SECURE ACCESS · LOCAL DEPLOYMENT · v2.0</div>
        {/* 界面元素 div：承载页面结构与交互控件 */}
        </div>
      {/* 界面元素 div：承载页面结构与交互控件 */}
      </div>
    {/* 界面元素 div：承载页面结构与交互控件 */}
    </div>
  )
}
