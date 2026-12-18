import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock, User as UserIcon } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'

export default function Login() {
  const { login, user } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { if (user) navigate('/', { replace: true }) }, [user, navigate])
  if (user) return null

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      await login(username.trim(), password)
      navigate('/', { replace: true })
    } catch (err) {
      setError((err as Error).message || '登录失败')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-page">
      <form className="card login-card" onSubmit={submit}>
        <div className="login-logo">条令知识工程</div>
        <div className="login-tagline">知识加工与体系工程管理平台</div>
        {error && <div className="error-box">{error}</div>}
        <button
          type="button"
          className="demo-account"
          onClick={() => { setUsername('admin'); setPassword('Admin@12345'); setError('') }}
          title="点击自动填入演示账号"
        >
          <span className="demo-account-label">本地演示账号（点击填入）</span>
          <span className="demo-account-value">admin / Admin@12345</span>
        </button>
        <div className="field">
          <label className="field-label">用户名</label>
          <div style={{ position: 'relative' }}>
            <UserIcon size={16} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--color-meta)' }} />
            <input
              className="input" style={{ paddingLeft: 36 }}
              value={username} onChange={e => setUsername(e.target.value)}
              placeholder="请输入用户名" autoFocus required
            />
          </div>
        </div>
        <div className="field">
          <label className="field-label">密码</label>
          <div style={{ position: 'relative' }}>
            <Lock size={16} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--color-meta)' }} />
            <input
              className="input" style={{ paddingLeft: 36 }} type="password"
              value={password} onChange={e => setPassword(e.target.value)}
              placeholder="请输入密码" required
            />
          </div>
        </div>
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? '登录中…' : '登录'}
        </button>
      </form>
    </div>
  )
}
