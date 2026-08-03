import { useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { MessageSquare, BarChart3, Users, ListTodo, LogOut, ChevronLeft, ChevronRight, TrendingUp } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const menuItems = [
  { path: '/chat', label: '智能对话', icon: MessageSquare },
  { path: '/worklogs', label: '工时分析', icon: BarChart3 },
  { path: '/employees', label: '人员管理', icon: Users },
  { path: '/tasks', label: '任务看板', icon: ListTodo },
  { path: '/performance', label: '绩效考核', icon: TrendingUp },
]

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 侧边栏 */}
      <aside className={`${collapsed ? 'w-16' : 'w-60'} bg-white border-r border-gray-200 flex flex-col transition-all duration-300`}>
        {/* Logo */}
        <div className="h-16 flex items-center justify-center border-b border-gray-200">
          {!collapsed ? (
            <span className="text-lg font-bold text-primary-600">Agent Platform</span>
          ) : (
            <span className="text-lg font-bold text-primary-600">AP</span>
          )}
        </div>

        {/* 菜单 */}
        <nav className="flex-1 py-4">
          {menuItems.map(item => {
            const Icon = item.icon
            const isActive = location.pathname === item.path
            return (
              <button
                key={item.path}
                onClick={() => navigate(item.path)}
                className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-colors ${
                  isActive
                    ? 'bg-primary-50 text-primary-600 border-r-2 border-primary-600'
                    : 'text-gray-600 hover:bg-gray-50'
                }`}
              >
                <Icon size={20} />
                {!collapsed && <span>{item.label}</span>}
              </button>
            )
          })}
        </nav>

        {/* 用户信息 */}
        <div className="border-t border-gray-200 p-3">
          <div className={`flex items-center gap-3 ${collapsed ? 'justify-center' : ''}`}>
            <div className="w-9 h-9 rounded-full bg-primary-100 flex items-center justify-center text-primary-600 font-medium">
              {user?.full_name?.[0] || user?.username?.[0] || 'U'}
            </div>
            {!collapsed && (
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium text-gray-800 truncate">
                  {user?.full_name || user?.username}
                </div>
                <div className="text-xs text-gray-500 truncate">
                  {user?.role === 'admin' ? '管理员' : user?.role === 'leader' ? '部门负责人' : '普通员工'}
                </div>
              </div>
            )}
            <button
              onClick={handleLogout}
              className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
              title="退出登录"
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>

        {/* 折叠按钮 */}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="h-10 flex items-center justify-center border-t border-gray-200 text-gray-400 hover:text-gray-600"
        >
          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
      </aside>

      {/* 主内容区 */}
      <main className="flex-1 flex flex-col overflow-hidden">
        <Outlet />
      </main>
    </div>
  )
}
