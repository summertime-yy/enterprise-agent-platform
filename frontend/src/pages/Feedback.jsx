import { useState, useEffect } from 'react'
import { MessageSquare, ThumbsUp, ThumbsDown, Clock, CheckCircle, Trash2, Filter } from 'lucide-react'
import { api } from '../utils/api'
import { useAuth } from '../context/AuthContext'

const ratingLabels = {
  thumbs_up: { label: '点赞', color: 'green' },
  thumbs_down: { label: '点踩', color: 'red' },
}

const statusLabels = {
  pending: { label: '待处理', color: 'yellow' },
  processing: { label: '处理中', color: 'blue' },
  resolved: { label: '已解决', color: 'green' },
}

const categoryLabels = {
  answer_wrong: '回答错误',
  hallucination: '内容幻觉',
  irrelevant: '答非所问',
  too_slow: '响应太慢',
  other: '其他问题',
}

export default function FeedbackAdmin() {
  const [feedbacks, setFeedbacks] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(false)
  const [filterRating, setFilterRating] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [filterCategory, setFilterCategory] = useState('')
  const { user } = useAuth()

  const isAdmin = user?.role === 'admin'

  const fetchFeedbacks = async () => {
    setLoading(true)
    try {
      const params = {}
      if (filterRating) params.rating = filterRating
      if (filterStatus) params.status = filterStatus
      if (filterCategory) params.category = filterCategory

      const data = isAdmin
        ? await api.getAllFeedbacks(params)
        : await api.getMyFeedbacks(params)
      setFeedbacks(data || [])
    } catch (err) {
      console.error('获取反馈列表失败:', err)
    } finally {
      setLoading(false)
    }
  }

  const fetchStats = async () => {
    if (!isAdmin) return
    try {
      const data = await api.getFeedbackStats()
      setStats(data)
    } catch (err) {
      console.error('获取反馈统计失败:', err)
    }
  }

  useEffect(() => {
    fetchFeedbacks()
    fetchStats()
  }, [filterRating, filterStatus, filterCategory, isAdmin])

  const handleUpdateStatus = async (id, status) => {
    try {
      await api.updateFeedbackStatus(id, status)
      setFeedbacks(prev => prev.map(f => f.id === id ? { ...f, status } : f))
      fetchStats()
    } catch (err) {
      console.error('更新状态失败:', err)
    }
  }

  const handleDelete = async (id) => {
    if (!confirm('确定要删除这条反馈吗？')) return
    try {
      await api.deleteFeedback(id)
      setFeedbacks(prev => prev.filter(f => f.id !== id))
      fetchStats()
    } catch (err) {
      console.error('删除失败:', err)
    }
  }

  const formatTime = (dateStr) => {
    const date = new Date(dateStr)
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  const getStatusBadgeClass = (status) => {
    const map = {
      pending: 'bg-yellow-100 text-yellow-700',
      processing: 'bg-blue-100 text-blue-700',
      resolved: 'bg-green-100 text-green-700',
    }
    return map[status] || 'bg-gray-100 text-gray-700'
  }

  const getRatingBadgeClass = (rating) => {
    return rating === 'thumbs_up'
      ? 'bg-green-100 text-green-700'
      : 'bg-red-100 text-red-700'
  }

  const statCards = [
    { label: '总反馈数', value: stats?.total || 0, icon: MessageSquare, color: 'primary' },
    { label: '点赞', value: stats?.thumbs_up || 0, icon: ThumbsUp, color: 'green' },
    { label: '点踩', value: stats?.thumbs_down || 0, icon: ThumbsDown, color: 'red' },
    { label: '待处理', value: stats?.pending || 0, icon: Clock, color: 'yellow' },
    { label: '已解决', value: stats?.resolved || 0, icon: CheckCircle, color: 'green' },
  ]

  return (
    <div className="flex flex-col h-full">
      {/* 顶部栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">
            {isAdmin ? '反馈管理' : '我的反馈'}
          </h1>
          <p className="text-sm text-gray-500">
            {isAdmin ? '查看和处理用户反馈' : '查看我提交的反馈记录'}
          </p>
        </div>
      </div>

      {/* 统计卡片 - 仅管理员 */}
      {isAdmin && stats && (
        <div className="px-6 py-4 bg-gray-50 border-b border-gray-200">
          <div className="grid grid-cols-5 gap-4">
            {statCards.map((card, i) => {
              const Icon = card.icon
              const colorClasses = {
                primary: 'bg-primary-100 text-primary-600',
                green: 'bg-green-100 text-green-600',
                red: 'bg-red-100 text-red-600',
                yellow: 'bg-yellow-100 text-yellow-600',
              }
              return (
                <div key={i} className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
                  <div className="flex items-center gap-3">
                    <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${colorClasses[card.color]}`}>
                      <Icon size={20} />
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">{card.label}</div>
                      <div className="text-2xl font-bold text-gray-800">{card.value}</div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* 筛选栏 */}
      <div className="bg-white border-b border-gray-200 px-6 py-3">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2 text-gray-500">
            <Filter size={16} />
            <span className="text-sm">筛选:</span>
          </div>
          <select
            value={filterRating}
            onChange={(e) => setFilterRating(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部评价</option>
            <option value="thumbs_up">点赞</option>
            <option value="thumbs_down">点踩</option>
          </select>

          {isAdmin && (
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            >
              <option value="">全部状态</option>
              <option value="pending">待处理</option>
              <option value="processing">处理中</option>
              <option value="resolved">已解决</option>
            </select>
          )}

          <select
            value={filterCategory}
            onChange={(e) => setFilterCategory(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部分类</option>
            {Object.entries(categoryLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto p-6">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-gray-500">加载中...</div>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-20">ID</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-24">评价</th>
                    {isAdmin && (
                      <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-28">用户ID</th>
                    )}
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-28">分类</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">反馈内容</th>
                    {isAdmin && (
                      <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-28">状态</th>
                    )}
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-36">提交时间</th>
                    {isAdmin && (
                      <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-32">操作</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {feedbacks.map((fb) => (
                    <tr key={fb.id} className="hover:bg-gray-50">
                      <td className="px-5 py-3 text-sm text-gray-500 font-mono">#{fb.id}</td>
                      <td className="px-5 py-3">
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded-full ${getRatingBadgeClass(fb.rating)}`}>
                          {fb.rating === 'thumbs_up' ? <ThumbsUp size={12} /> : <ThumbsDown size={12} />}
                          {ratingLabels[fb.rating]?.label || fb.rating}
                        </span>
                      </td>
                      {isAdmin && (
                        <td className="px-5 py-3 text-sm text-gray-600">{fb.user_id}</td>
                      )}
                      <td className="px-5 py-3 text-sm text-gray-600">
                        {fb.category ? categoryLabels[fb.category] || fb.category : '-'}
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-700 max-w-md">
                        {fb.comment || <span className="text-gray-400 italic">无补充说明</span>}
                      </td>
                      {isAdmin && (
                        <td className="px-5 py-3">
                          <select
                            value={fb.status}
                            onChange={(e) => handleUpdateStatus(fb.id, e.target.value)}
                            className={`px-2 py-0.5 text-xs rounded-full border-0 outline-none cursor-pointer ${getStatusBadgeClass(fb.status)}`}
                          >
                            <option value="pending">待处理</option>
                            <option value="processing">处理中</option>
                            <option value="resolved">已解决</option>
                          </select>
                        </td>
                      )}
                      <td className="px-5 py-3 text-sm text-gray-500 whitespace-nowrap">
                        {formatTime(fb.created_at)}
                      </td>
                      {isAdmin && (
                        <td className="px-5 py-3">
                          <button
                            onClick={() => handleDelete(fb.id)}
                            className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                            title="删除"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                  {feedbacks.length === 0 && (
                    <tr>
                      <td colSpan={isAdmin ? 8 : 5} className="px-5 py-12 text-center text-gray-400">
                        暂无反馈数据
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
