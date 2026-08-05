import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import Login from './pages/Login.jsx'
import Layout from './components/Layout.jsx'
import Chat from './pages/Chat.jsx'
import Worklogs from './pages/Worklogs.jsx'
import Employees from './pages/Employees.jsx'
import Tasks from './pages/Tasks.jsx'
import Performance from './pages/Performance.jsx'
import Feedback from './pages/Feedback.jsx'
import Users from './pages/Users.jsx'

function PrivateRoute({ children }) {
  const { user, loading } = useAuth()
  
  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-gray-500">加载中...</div>
      </div>
    )
  }
  
  return user ? children : <Navigate to="/login" />
}

function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={
        <PrivateRoute>
          <Layout />
        </PrivateRoute>
      }>
        <Route index element={<Navigate to="/chat" replace />} />
        <Route path="chat" element={<Chat />} />
        <Route path="worklogs" element={<Worklogs />} />
        <Route path="employees" element={<Employees />} />
        <Route path="tasks" element={<Tasks />} />
        <Route path="performance" element={<Performance />} />
        <Route path="feedback" element={<Feedback />} />
        <Route path="users" element={<Users />} />
      </Route>
    </Routes>
  )
}

export default App
