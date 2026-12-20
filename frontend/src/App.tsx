import { Navigate, Route, Routes } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import Layout from '@/components/Layout'
import { useAuth } from '@/context/AuthContext'
import Login from '@/pages/Login'
import Documents from '@/pages/Documents'
import Alignment from '@/pages/Alignment'
import Extraction from '@/pages/Extraction'
import Instances from '@/pages/Instances'
import Impact from '@/pages/Impact'
import Ops from '@/pages/Ops'
import Acceptance from '@/pages/Acceptance'
import Terms from '@/pages/Terms'
import TaskOntology from '@/pages/TaskOntology'
import Situation from '@/pages/Situation'

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div style={{ display: 'grid', placeItems: 'center', height: '100vh' }}><Loader2 className="spin" size={28} /></div>
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route index element={<Situation />} />
        <Route path="acceptance" element={<Acceptance />} />
        <Route path="documents" element={<Documents />} />
        <Route path="terms" element={<Terms />} />
        <Route path="task-ontology" element={<TaskOntology />} />
        <Route path="alignment" element={<Alignment />} />
        <Route path="extraction" element={<Extraction />} />
        <Route path="instances" element={<Instances />} />
        <Route path="impact" element={<Impact />} />
        <Route path="ops" element={<Ops />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
