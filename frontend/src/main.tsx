// 模块依赖：import { StrictMode } from 'react'，供本文件使用
import { StrictMode } from 'react'
// 模块依赖：客户端，供本文件使用
import { createRoot } from 'react-dom/client'
// 模块依赖：路由，供本文件使用
import { BrowserRouter } from 'react-router-dom'
// 模块依赖：import App from './App'，供本文件使用
import App from './App'
// 模块依赖：import { AuthProvider } from '@/context/AuthContext'，供本文件使用
import { AuthProvider } from '@/context/AuthContext'
// 模块依赖：import { ToastProvider } from '@/components/ui'，供本文件使用
import { ToastProvider } from '@/components/ui'
// 模块依赖：import './styles/global.css'，供本文件使用
import './styles/global.css'

// 处理按标识查询 DOM、浏览器文档对象
createRoot(document.getElementById('root')!).render(
  // 界面元素 StrictMode：承载页面结构与交互控件
  <StrictMode>
    {/* 界面元素 BrowserRouter：承载页面结构与交互控件 */}
    <BrowserRouter>
      {/* 界面元素 AuthProvider：承载页面结构与交互控件 */}
      <AuthProvider>
        {/* 界面元素 ToastProvider：承载页面结构与交互控件 */}
        <ToastProvider>
          {/* 界面元素 App：承载页面结构与交互控件 */}
          <App />
        {/* 界面元素 ToastProvider：承载页面结构与交互控件 */}
        </ToastProvider>
      {/* 界面元素 AuthProvider：承载页面结构与交互控件 */}
      </AuthProvider>
    {/* 界面元素 BrowserRouter：承载页面结构与交互控件 */}
    </BrowserRouter>
  {/* 界面元素 StrictMode：承载页面结构与交互控件 */}
  </StrictMode>,
)
