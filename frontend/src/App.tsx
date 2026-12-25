// 模块依赖：路由，供本文件使用
import { Navigate, Route, Routes } from 'react-router-dom'
// 模块依赖：import { Loader2 } from 'lucide-react'，供本文件使用
import { Loader2 } from 'lucide-react'
// 模块依赖：import Layout from '@/components/Layout'，供本文件使用
import Layout from '@/components/Layout'
// 模块依赖：import { useAuth } from '@/context/AuthContext'，供本文件使用
import { useAuth } from '@/context/AuthContext'
// 模块依赖：import Login from '@/pages/Login'，供本文件使用
import Login from '@/pages/Login'
// 模块依赖：import Documents from '@/pages/Documents'，供本文件使用
import Documents from '@/pages/Documents'
// 模块依赖：import Alignment from '@/pages/Alignment'，供本文件使用
import Alignment from '@/pages/Alignment'
// 模块依赖：import Extraction from '@/pages/Extraction'，供本文件使用
import Extraction from '@/pages/Extraction'
// 模块依赖：import Instances from '@/pages/Instances'，供本文件使用
import Instances from '@/pages/Instances'
// 模块依赖：import Impact from '@/pages/Impact'，供本文件使用
import Impact from '@/pages/Impact'
// 模块依赖：import Ops from '@/pages/Ops'，供本文件使用
import Ops from '@/pages/Ops'
// 模块依赖：import Acceptance from '@/pages/Acceptance'，供本文件使用
import Acceptance from '@/pages/Acceptance'
// 模块依赖：import Terms from '@/pages/Terms'，供本文件使用
import Terms from '@/pages/Terms'
// 模块依赖：import TaskOntology from '@/pages/TaskOntology'，供本文件使用
import TaskOntology from '@/pages/TaskOntology'
// 模块依赖：import Situation from '@/pages/Situation'，供本文件使用
import Situation from '@/pages/Situation'
// M40：注册 52 视图矩阵与全要素语义网页面，补齐上线演示的核心展示入口
import Views from '@/pages/Views'
import Graph from '@/pages/Graph'
// M41：条令知识条目页面（规定级知识的检索与核验）
import Statements from '@/pages/Statements'

// 定义处理逻辑：函数要素，封装可复用行为
function Protected({ children }: { children: React.ReactNode }) {
  // 处理const { user, loading } = useAuth()
  const { user, loading } = useAuth()
  // 条件分支：if (loading) return <div style={{ display: 'grid', placeItem，按判定结果选择执行路径
  if (loading) return <div style={{ display: 'grid', placeItems: 'center', height: '100vh' }}><Loader2 className="spin" size={28} /></div>
  // 条件分支：if (!user) return <Navigate to="/login" replace />，按判定结果选择执行路径
  if (!user) return <Navigate to="/login" replace />
  // 返回return <>{children}</>，交付给调用方或渲染层
  return <>{children}</>
}

// 模块依赖：函数要素、导出，供本文件使用
export default function App() {
  // 返回return (，交付给调用方或渲染层
  return (
    // 界面元素 Routes：承载页面结构与交互控件
    <Routes>
      {/* 界面元素 Route：承载页面结构与交互控件 */}
      <Route path="/login" element={<Login />} />
      {/* 界面元素 Route：承载页面结构与交互控件 */}
      <Route element={<Protected><Layout /></Protected>}>
        {/* 界面元素 Route：承载页面结构与交互控件 */}
        <Route index element={<Situation />} />
        {/* 界面元素 Route：上线验收 */}
        <Route path="acceptance" element={<Acceptance />} />
        {/* 界面元素 Route：承载页面结构与交互控件 */}
        <Route path="documents" element={<Documents />} />
        {/* 界面元素 Route：承载页面结构与交互控件 */}
        <Route path="terms" element={<Terms />} />
        {/* 界面元素 Route：任务要素 */}
        <Route path="task-ontology" element={<TaskOntology />} />
        {/* 界面元素 Route：术语对齐 */}
        <Route path="alignment" element={<Alignment />} />
        {/* 界面元素 Route：要素抽取 */}
        <Route path="extraction" element={<Extraction />} />
        {/* 界面元素 Route：承载页面结构与交互控件 */}
        <Route path="instances" element={<Instances />} />
        {/* M40：52 视图矩阵与全要素语义网正式入口 */}
        <Route path="views" element={<Views />} />
        <Route path="graph" element={<Graph />} />
        {/* M41：条令知识条目（一条一条条令规定） */}
        <Route path="statements" element={<Statements />} />
        {/* 界面元素 Route：影响分析 */}
        <Route path="impact" element={<Impact />} />
        {/* 界面元素 Route：运行指标 */}
        <Route path="ops" element={<Ops />} />
      {/* 界面元素 Route：承载页面结构与交互控件 */}
      </Route>
      {/* 界面元素 Route：承载页面结构与交互控件 */}
      <Route path="*" element={<Navigate to="/" replace />} />
    {/* 界面元素 Routes：承载页面结构与交互控件 */}
    </Routes>
  )
}
