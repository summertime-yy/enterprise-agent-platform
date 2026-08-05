import { useState, useRef, useEffect } from 'react'
import { Plus, Trash2, Edit3, MessageSquare, MoreHorizontal, Loader2 } from 'lucide-react'

function formatTime(dateStr) {
  const date = new Date(dateStr)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const yesterday = new Date(today.getTime() - 24 * 60 * 60 * 1000)
  const targetDay = new Date(date.getFullYear(), date.getMonth(), date.getDate())

  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')

  if (targetDay.getTime() === today.getTime()) {
    return `${hours}:${minutes}`
  } else if (targetDay.getTime() === yesterday.getTime()) {
    return '昨天'
  } else if (date.getFullYear() === now.getFullYear()) {
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const day = String(date.getDate()).padStart(2, '0')
    return `${month}/${day}`
  } else {
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const day = String(date.getDate()).padStart(2, '0')
    return `${year}/${month}/${day}`
  }
}

function ConversationItem({
  conversation,
  isActive,
  onClick,
  onDelete,
  onRename,
}) {
  const [showMenu, setShowMenu] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [editTitle, setEditTitle] = useState(conversation.title)
  const menuRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    function handleClickOutside(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setShowMenu(false)
      }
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
    if (confirm(`确定要删除会话「${conversation.title}」吗？`)) {
      onDelete(conversation.session_id)
    }
  }

  const handleRename = (e) => {
    e.stopPropagation()
    setShowMenu(false)
    setIsEditing(true)
  }

  const handleSaveRename = () => {
    const newTitle = editTitle.trim()
    if (newTitle && newTitle !== conversation.title) {
      onRename(conversation.session_id, newTitle)
    }
    setIsEditing(false)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      handleSaveRename()
    } else if (e.key === 'Escape') {
      setEditTitle(conversation.title)
      setIsEditing(false)
    }
  }

  return (
    <div
      className={`group relative flex items-center gap-2 px-3 py-2.5 cursor-pointer transition-colors border-l-2 ${
        isActive
          ? 'bg-primary-50 text-primary-600 border-primary-500'
          : 'hover:bg-gray-50 text-gray-700 border-transparent'
      }`}
      onClick={() => !isEditing && onClick(conversation.session_id)}
    >
      <MessageSquare
        size={16}
        className={`flex-shrink-0 ${isActive ? 'text-primary-500' : 'text-gray-400'}`}
      />
      <div className="flex-1 min-w-0">
        {isEditing ? (
          <input
            ref={inputRef}
            type="text"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            onBlur={handleSaveRename}
            onKeyDown={handleKeyDown}
            onClick={(e) => e.stopPropagation()}
            className="w-full text-sm bg-white border border-primary-300 rounded px-2 py-0.5 outline-none focus:ring-1 focus:ring-primary-400"
          />
        ) : (
          <>
            <div className="text-sm font-medium truncate">
              {conversation.title}
            </div>
            <div className="text-xs text-gray-400 mt-0.5">
              {formatTime(conversation.updated_at)}
            </div>
          </>
        )}
      </div>

      <div className="relative flex-shrink-0" ref={menuRef}>
        <button
          onClick={(e) => {
            e.stopPropagation()
            setShowMenu(!showMenu)
          }}
          className={`p-1 rounded transition-opacity ${
            isActive || showMenu
              ? 'opacity-100'
              : 'opacity-0 group-hover:opacity-100'
          } hover:bg-gray-200/50`}
        >
          <MoreHorizontal size={14} className="text-gray-500" />
        </button>

        {showMenu && (
          <div className="absolute right-0 top-7 bg-white border border-gray-200 rounded-lg shadow-lg py-1 z-10 min-w-[120px]">
            <button
              onClick={handleRename}
              className="w-full flex items-center gap-2 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
            >
              <Edit3 size={14} />
              重命名
            </button>
            <button
              onClick={handleDelete}
              className="w-full flex items-center gap-2 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50"
            >
              <Trash2 size={14} />
              删除
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function SkeletonItem() {
  return (
    <div className="flex items-center gap-2 px-3 py-2.5">
      <div className="w-4 h-4 bg-gray-200 rounded animate-pulse flex-shrink-0" />
      <div className="flex-1 space-y-1.5">
        <div className="h-4 bg-gray-200 rounded w-3/4 animate-pulse" />
        <div className="h-3 bg-gray-100 rounded w-1/3 animate-pulse" />
      </div>
    </div>
  )
}

export default function ConversationSidebar({
  conversations,
  currentSessionId,
  loading,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onRenameConversation,
}) {
  return (
    <aside className="w-[280px] bg-white border-r border-gray-200 flex flex-col flex-shrink-0">
      <div className="p-3 border-b border-gray-100">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-primary-600 hover:bg-primary-700 text-white rounded-lg font-medium transition-colors shadow-sm"
        >
          <Plus size={18} />
          新建对话
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="py-2 space-y-1">
            {[...Array(6)].map((_, i) => (
              <SkeletonItem key={i} />
            ))}
          </div>
        ) : conversations.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center px-4 py-12">
            <div className="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mb-3">
              <MessageSquare size={28} className="text-gray-400" />
            </div>
            <p className="text-sm text-gray-500 text-center">
              暂无对话，开始新对话吧
            </p>
          </div>
        ) : (
          <div className="py-1">
            {conversations.map((conv) => (
              <ConversationItem
                key={conv.session_id}
                conversation={conv}
                isActive={conv.session_id === currentSessionId}
                onClick={onSelectConversation}
                onDelete={onDeleteConversation}
                onRename={onRenameConversation}
              />
            ))}
          </div>
        )}
      </div>
    </aside>
  )
}
