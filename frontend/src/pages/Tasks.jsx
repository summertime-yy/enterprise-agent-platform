import { useState, useEffect } from 'react'
import { ListTodo, CheckCircle, Clock, AlertCircle } from 'lucide-react'
import { api } from '../utils/api'

export default function Tasks() {
  const [viewType, setViewType] = useState('count')
  const [project, setProject] = useState('')
  const [status, setStatus] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [allProjects, setAllProjects] = useState([])

  const fetchData = async () => {
    setLoading(true)
    try {
      const fetchParams = {
        view_type: 'count',
        project_name: undefined,
        status: status || undefined,
      }
      const allProjectsResult = await api.getTasks(fetchParams)
      const rawProjects = Object.keys(allProjectsResult?.by_project || {})
      const finalProjects = [...new Set([...rawProjects.filter(Boolean)])]
      setAllProjects(finalProjects)
    } catch (err) {
      console.error('Failed to fetch projects list:', err)
    } finally {
      // no-op, fall through to actual query
    }
    try {
      const result = await api.getTasks({
        view_type: viewType,
        project_name: project || undefined,
        status: status || undefined
      })
      setData(result)
    } catch (err) {
      console.error('Failed to fetch tasks:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [viewType, project, status])

  const total = data?.total || 0
  const byStatus = data?.by_status || {}
  const byProject = data?.by_project || {}
  const tasks = data?.tasks || []

  const projectList = (allProjects.length ? allProjects : Object.keys(byProject)).slice(0, 15)

  const statusConfig = {
    'Done': { icon: CheckCircle, color: 'green', label: '已完成' },
    '已完成': { icon: CheckCircle, color: 'green', label: '已完成' },
    'In Progress': { icon: Clock, color: 'blue', label: '进行中' },
    '进行中': { icon: Clock, color: 'blue', label: '进行中' },
    'To Do': { icon: AlertCircle, color: 'yellow', label: '待处理' },
    '待开始': { icon: AlertCircle, color: 'yellow', label: '待开始' },
    '已取消': { icon: AlertCircle, color: 'gray', label: '已取消' },
    'Cancelled': { icon: AlertCircle, color: 'gray', label: '已取消' },
    '未知': { icon: ListTodo, color: 'gray', label: '未知' },
  }

  const statusLabelList = ['已完成', '进行中', '待开始', '已取消']

  const statusList = Object.keys(byStatus).length > 0
    ? Object.keys(byStatus)
    : statusLabelList

  return (
    <div className="flex flex-col h-full">
      {/* 顶部栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">任务看板</h1>
          <p className="text-sm text-gray-500">查看JIRA任务分布和进度</p>
        </div>
      </div>

      {/* 筛选栏 */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4 flex-wrap">
          <select
            value={project}
            onChange={(e) => setProject(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部项目</option>
            {projectList.map(p => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>

          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部状态</option>
            {statusList.map(s => (
              <option key={s} value={s}>{statusConfig[s]?.label || s}</option>
            ))}
          </select>

          <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewType('count')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'count' ? 'bg-white text-primary-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              统计视图
            </button>
            <button
              onClick={() => setViewType('list')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'list' ? 'bg-white text-primary-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              列表视图
            </button>
          </div>
        </div>
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto p-6">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-gray-500">加载中...</div>
          </div>
        ) : viewType === 'count' ? (
          <div className="space-y-6">
            {/* 总任务数 */}
            <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
              <div className="flex items-center gap-4">
                <div className="w-14 h-14 bg-blue-100 rounded-xl flex items-center justify-center">
                  <ListTodo size={28} className="text-blue-600" />
                </div>
                <div>
                  <div className="text-sm text-gray-500">总任务数</div>
                  <div className="text-3xl font-bold text-gray-800">{total}</div>
                </div>
              </div>
            </div>

            {/* 按状态统计 */}
            <div className="grid grid-cols-3 gap-4">
              {statusList.map(key => {
                const config = statusConfig[key] || { icon: ListTodo, color: 'gray', label: key }
                const Icon = config.icon
                const count = byStatus[key] || 0
                return (
                  <div key={key} className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                    <div className="flex items-center gap-3">
                      <div className={`w-10 h-10 bg-${config.color}-100 rounded-lg flex items-center justify-center`}>
                        <Icon size={20} className={`text-${config.color}-600`} />
                      </div>
                      <div>
                        <div className="text-sm text-gray-500">{config.label}</div>
                        <div className="text-2xl font-bold text-gray-800">{count}</div>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            {/* 按项目统计 */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
              <div className="px-5 py-4 border-b border-gray-100">
                <h3 className="font-semibold text-gray-800">项目任务分布 (Top 15)</h3>
              </div>
              <div className="p-5 space-y-3">
                {Object.entries(byProject)
                  .sort((a, b) => b[1] - a[1])
                  .slice(0, 15)
                  .map(([projName, count]) => (
                    <div key={projName} className="flex items-center gap-4">
                      <div className="w-56 text-sm text-gray-700 truncate" title={projName}>
                        {projName}
                      </div>
                      <div className="flex-1 h-5 bg-gray-100 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-blue-400 to-blue-600 rounded-full flex items-center justify-end pr-2"
                          style={{ width: `${Math.max(count / total * 100, 3)}%` }}
                        >
                          <span className="text-xs text-white font-medium">{count}</span>
                        </div>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
              <h3 className="font-semibold text-gray-800">任务列表</h3>
              <span className="text-sm text-gray-500">共 {tasks.length} 条</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">任务Key</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">标题</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">项目</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">状态</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">优先级</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {tasks.slice(0, 100).map((task, idx) => (
                    <tr key={idx} className="hover:bg-gray-50">
                      <td className="px-5 py-3 text-sm text-primary-600 font-mono">{task.key}</td>
                      <td className="px-5 py-3 text-sm text-gray-800 max-w-md truncate" title={task.summary}>
                        {task.summary}
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-600">{task.project_name}</td>
                      <td className="px-5 py-3">
                        <span className={`inline-flex px-2 py-0.5 text-xs rounded-full ${
                          task.status === 'Done' || task.status === '已完成' ? 'bg-green-100 text-green-700' :
                          task.status === 'In Progress' || task.status === '进行中' ? 'bg-blue-100 text-blue-700' :
                          task.status === 'To Do' || task.status === '待开始' ? 'bg-yellow-100 text-yellow-700' :
                          task.status === 'Cancelled' || task.status === '已取消' ? 'bg-gray-100 text-gray-600' :
                          'bg-gray-100 text-gray-600'
                        }`}>
                          {task.status}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-600">{task.priority || '-'}</td>
                    </tr>
                  ))}
                  {tasks.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-5 py-8 text-center text-gray-400">
                        暂无数据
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
