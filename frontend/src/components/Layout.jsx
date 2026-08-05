import { useState, useEffect, useRef } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { MessageSquare, BarChart3, Users, ListTodo, LogOut, ChevronLeft, ChevronRight, TrendingUp, Plus, ChevronDown, MoreHorizontal, Edit3, Trash2, Loader2, MessageCircle, UserCog } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../utils/api'

const menuItems = [
  { path: '/chat', label: '智能对话', icon: MessageSquare },
  { path: '/worklogs', label: '工时分析', icon: BarChart3 },
  { path: '/employees', label: '人员管理', icon: Users },
  { path: '/tasks', label: '任务看板', icon: ListTodo },
  { path: '/performance', label: '绩效考核', icon: TrendingUp },
  { path: '/users', label: '用户管理', icon: UserCog, adminOnly: true },
  { path: '/feedback', label: '反馈管理', icon: MessageCircle, adminOnly: true },
]

function formatTime(dateStr) {
  const date = new Date(dateStr)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const yesterday = new Date(today.getTime() - 24 * 60 * 60 * 1000)
  const targetDay = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  if (targetDay.getTime() === today.getTime()) return `${hours}:${minutes}`
  if (targetDay.getTime() === yesterday.getTime()) return '昨天'
  if (date.getFullYear() === now.getFullYear()) {
    return `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
  }
  return `${date.getFullYear()}/${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
}

function ConversationItem({ conv, isActive, onClick, onDelete, onRename }) {
  const [showMenu, setShowMenu] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [editTitle, setEditTitle] = useState(conv.title)
  const menuRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    function handleClickOutside(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) setShowMenu(false)
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus()
      inputRef.current.select()
    }
  }, [isEditing])

  const handleDelete = (e) => {
    e.stopPropagation()
    setShowMenu(false)
    if (confirm(`确定要删除会话「${conv.title}」吗？`)) onDelete(conv.session_id)
  }

  const handleRename = (e) => {
    e.stopPropagation()
    setShowMenu(false)
    setIsEditing(true)
  }

  const handleSaveRename = () => {
    const newTitle = editTitle.trim()
    if (newTitle && newTitle !== conv.title) onRename(conv.session_id, newTitle)
    setIsEditing(false)
  }

  return (
    <div
      className={`group relative flex items-center gap-2 pl-8 pr-3 py-2 cursor-pointer transition-colors border-l-2 ${
        isActive ? 'bg-primary-50/60 text-primary-600 border-primary-400' : 'hover:bg-gray-50 text-gray-600 border-transparent'
      }`}
      onClick={() => !isEditing && onClick(conv.session_id)}
    >
      <MessageSquare size={14} className={`flex-shrink-0 ${isActive ? 'text-primary-500' : 'text-gray-400'}`} />
      <div className="flex-1 min-w-0">
        {isEditing ? (
          <input
            ref={inputRef}
            type="text"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            onBlur={handleSaveRename}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleSaveRename()
              else if (e.key === 'Escape') { setEditTitle(conv.title); setIsEditing(false) }
            }}
            onClick={(e) => e.stopPropagation()}
            className="w-full text-xs bg-white border border-primary-300 rounded px-2 py-0.5 outline-none"
          />
        ) : (
          <>
            <div className="text-xs font-medium truncate">{conv.title}</div>
            <div className="text-[10px] text-gray-400 mt-0.5">{formatTime(conv.updated_at)}</div>
          </>
        )}
      </div>
      <div className="relative flex-shrink-0" ref={menuRef}>
        <button
          onClick={(e) => { e.stopPropagation(); setShowMenu(!showMenu) }}
          className={`p-0.5 rounded transition-opacity ${isActive || showMenu ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'} hover:bg-gray-200/50`}
        >
          <MoreHorizontal size={12} className="text-gray-500" />
        </button>
        {showMenu && (
          <div className="absolute right-0 top-6 bg-white border border-gray-200 rounded-lg shadow-lg py-1 z-20 min-w-[100px]">
            <button onClick={handleRename} className="w-full flex items-center gap-2 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-50">
              <Edit3 size={12} /> 重命名
            </button>
            <button onClick={handleDelete} className="w-full flex items-center gap-2 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50">
              <Trash2 size={12} /> 删除
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false)
  const [chatExpanded, setChatExpanded] = useState(true)
  const [conversations, setConversations] = useState([])
  const [conversationsLoading, setConversationsLoading] = useState(false)
  const [currentSessionId, setCurrentSessionId] = useState(null)
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const isChatPage = location.pathname === '/chat'

  const fetchConversations = async () => {
    if (!isChatPage || collapsed) return
    try {
      setConversationsLoading(true)
      const data = await api.getConversations()
      setConversations(data)
    } catch (err) {
      console.error('获取会话列表失败:', err)
    } finally {
      setConversationsLoading(false)
    }
  }

  useEffect(() => {
    if (isChatPage && !collapsed && chatExpanded) {
      fetchConversations()
    }
  }, [isChatPage, collapsed, chatExpanded])

  useEffect(() => {
    const handler = () => {
      if (isChatPage && !collapsed && chatExpanded) fetchConversations()
    }
    window.addEventListener('conversations-updated', handler)
    return () => window.removeEventListener('conversations-updated', handler)
  }, [isChatPage, collapsed, chatExpanded])

  const handleNewChat = () => {
    setCurrentSessionId(null)
    navigate('/chat')
    window.dispatchEvent(new CustomEvent('new-chat-requested'))
  }

  const handleSelectConversation = (sessionId) => {
    setCurrentSessionId(sessionId)
    navigate('/chat')
    window.dispatchEvent(new CustomEvent('select-conversation-requested', { detail: { sessionId } }))
  }

  const handleDeleteConversation = async (sessionId) => {
    try {
      await api.deleteConversation(sessionId)
      setConversations((prev) => prev.filter((c) => c.session_id !== sessionId))
      if (sessionId === currentSessionId) setCurrentSessionId(null)
      window.dispatchEvent(new CustomEvent('conversation-deleted', { detail: { sessionId } }))
    } catch (err) {
      console.error('删除会话失败:', err)
    }
  }

  const handleRenameConversation = async (sessionId, newTitle) => {
    try {
      await api.renameConversation(sessionId, newTitle)
      setConversations((prev) =>
        prev.map((c) => (c.session_id === sessionId ? { ...c, title: newTitle } : c))
      )
      window.dispatchEvent(new CustomEvent('conversation-renamed', { detail: { sessionId, title: newTitle } }))
    } catch (err) {
      console.error('重命名会话失败:', err)
    }
  }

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
        <nav className="flex-1 py-2 overflow-y-auto">
          {/* 智能对话 - 带折叠会话列表 */}
          <div>
            {collapsed ? (
              <button
                onClick={() => navigate('/chat')}
                className={`w-full flex items-center gap-3 px-4 py-3 transition-colors ${
                  isChatPage
                    ? 'bg-primary-50 text-primary-600 border-r-2 border-primary-600'
                    : 'text-gray-600 hover:bg-gray-50'
                }`}
                title="智能对话"
              >
                <MessageSquare size={20} className="flex-shrink-0" />
              </button>
            ) : (
              <div
                className={`w-full flex items-center gap-3 px-4 py-3 transition-colors ${
                  isChatPage
                    ? 'bg-primary-50 text-primary-600 border-r-2 border-primary-600'
                    : 'text-gray-600 hover:bg-gray-50'
                }`}
              >
                <MessageSquare size={20} className="flex-shrink-0" />
                <button
                  onClick={() => {
                    if (isChatPage) {
                      setChatExpanded(!chatExpanded)
                    } else {
                      navigate('/chat')
                      setChatExpanded(true)
                    }
                  }}
                  className="flex-1 text-left font-medium hover:text-primary-500 transition-colors"
                >
                  智能对话
                </button>
                <div className="flex items-center gap-1">
                  <button
                    onClick={handleNewChat}
                    className="p-1 rounded hover:bg-primary-100 transition-colors"
                    title="新建对话"
                  >
                    <Plus size={16} />
                  </button>
                  <button
                    onClick={() => setChatExpanded(!chatExpanded)}
                    className="p-1 rounded hover:bg-primary-100 transition-colors"
                    title={chatExpanded ? '收起会话' : '展开会话'}
                  >
                    {chatExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                  </button>
                </div>
              </div>
            )}

            {/* 会话列表 - 仅在展开且侧边栏未折叠时显示 */}
            {!collapsed && chatExpanded && isChatPage && (
              <div className="border-b border-gray-100 pb-2 max-h-64 overflow-y-auto">
                {conversationsLoading ? (
                  <div className="py-1 space-y-0.5">
                    {[...Array(4)].map((_, i) => (
                      <div key={i} className="flex items-center gap-2 pl-8 pr-3 py-2">
                        <div className="w-3.5 h-3.5 bg-gray-200 rounded animate-pulse flex-shrink-0" />
                        <div className="flex-1 space-y-1">
                          <div className="h-3 bg-gray-200 rounded w-3/4 animate-pulse" />
                          <div className="h-2.5 bg-gray-100 rounded w-1/3 animate-pulse" />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : conversations.length === 0 ? (
                  <div className="py-4 text-center">
                    <p className="text-xs text-gray-400">暂无对话</p>
                  </div>
                ) : (
                  <div>
                    {conversations.map((conv) => (
                      <ConversationItem
                        key={conv.session_id}
                        conv={conv}
                        isActive={conv.session_id === currentSessionId}
                        onClick={handleSelectConversation}
                        onDelete={handleDeleteConversation}
                        onRename={handleRenameConversation}
                      />
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 其他菜单项 */}
          {menuItems
            .filter(item => item.path !== '/chat')
            .filter(item => !item.adminOnly || user?.role === 'admin')
            .map(item => {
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
