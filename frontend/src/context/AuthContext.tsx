// 模块依赖：副作用钩子、组件状态，供本文件使用
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
// 模块依赖：后端接口客户端，供本文件使用
import { authApi } from '@/lib/api'
// 模块依赖：import { tokenStore } from '@/lib/http'，供本文件使用
import { tokenStore } from '@/lib/http'
// 模块依赖：后端接口客户端，供本文件使用
import type { User } from '@/types/api'

// 定义数据结构 AuthState：约束前后端字段契约
interface AuthState {
  // 处理user: User | null
  user: User | null
  // 处理loading: boolean
  loading: boolean
  // 处理异步承诺
  login: (username: string, password: string) => Promise<void>
  // 处理logout: () => void
  logout: () => void
}

// 声明 AuthContext：保存当前计算或界面状态
const AuthContext = createContext<AuthState | null>(null)

// 模块依赖：函数要素、导出，供本文件使用
export function AuthProvider({ children }: { children: ReactNode }) {
  // 组件状态：状态变化触发界面重绘
  const [user, setUser] = useState<User | null>(null)
  // 组件状态：状态变化触发界面重绘
  const [loading, setLoading] = useState(true)

  // 定义处理逻辑：副作用钩子，封装可复用行为
  useEffect(() => {
    // 条件分支：if (!tokenStore.isAuthed) { setLoading(false); return }，按判定结果选择执行路径
    if (!tokenStore.isAuthed) { setLoading(false); return }
    // 调用后端接口：authApi.me().then(setUser).catch(() => tokenStore.clear()).f，获取或写入真实数据
    authApi.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false))
  }, [])

  // 定义处理逻辑：函数要素，封装可复用行为
  async function login(username: string, password: string) {
    // 声明 data：保存当前计算或界面状态
    const data = await authApi.login(username, password)
    // 处理tokenStore.set(data)
    tokenStore.set(data)
    // 处理setUser(data.user)
    setUser(data.user)
  }

  // 定义处理逻辑：函数要素，封装可复用行为
  function logout() {
    // 处理authApi.logout()
    authApi.logout()
    // 处理setUser(null)
    setUser(null)
  }

  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 AuthContext.Provider：承载页面结构与交互控件
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {/* 表达式/配置：｛children｝，绑定数据与事件 */}
      {children}
    {/* 界面元素 AuthContext.Provider：承载页面结构与交互控件 */}
    </AuthContext.Provider>
  )
}

// 模块依赖：函数要素、导出，供本文件使用
export function useAuth(): AuthState {
  // 声明 ctx：保存当前计算或界面状态
  const ctx = useContext(AuthContext)
  // 条件分支：if (!ctx) throw new Error('useAuth must be used within AuthP，按判定结果选择执行路径
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  // 返回return ctx，交付给调用方或渲染层
  return ctx
}
