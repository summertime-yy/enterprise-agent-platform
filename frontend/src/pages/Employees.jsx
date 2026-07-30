import { useState, useEffect } from 'react'
import { Users, Search, Building2 } from 'lucide-react'
import { api } from '../utils/api'

export default function Employees() {
  const [viewType, setViewType] = useState('list')
  const [dept, setDept] = useState('')
  const [search, setSearch] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  const fetchData = async () => {
    setLoading(true)
    try {
      const result = await api.getEmployees({ view_type: viewType, dept: dept || undefined })
      setData(result)
    } catch (err) {
      console.error('Failed to fetch employees:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [viewType, dept])

  // 获取员工列表 - 兼容多种数据格式
  const getEmployeeList = () => {
    if (!data) return []
    const emps = data.employees
    if (!emps) return []
    if (Array.isArray(emps)) return emps
    // 如果是对象，转换为数组
    if (typeof emps === 'object') {
      return Object.values(emps)
    }
    return []
  }

  const employees = getEmployeeList()
  const filteredEmployees = employees.filter(e =>
    (e.user_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (e.dept_lv2 || '').toLowerCase().includes(search.toLowerCase())
  )

  const byDept = data?.by_dept || {}
  const total = data?.total || employees.length || 0

  // 获取部门列表用于筛选
  const deptList = Object.keys(byDept).length > 0
    ? Object.keys(byDept)
    : [...new Set(employees.map(e => e.dept_lv2).filter(Boolean))]

  return (
    <div className="flex flex-col h-full">
      {/* 顶部栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">人员管理</h1>
          <p className="text-sm text-gray-500">查看和管理人员信息</p>
        </div>
      </div>

      {/* 筛选栏 */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2 flex-1 max-w-xs">
            <Search size={16} className="text-gray-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索姓名或部门..."
              className="flex-1 px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            />
          </div>

          <select
            value={dept}
            onChange={(e) => setDept(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部部门</option>
            {deptList.map(d => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>

          <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewType('list')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'list' ? 'bg-white text-primary-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              列表视图
            </button>
            <button
              onClick={() => setViewType('count')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'count' ? 'bg-white text-primary-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              统计视图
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
            {/* 总人数卡片 */}
            <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
              <div className="flex items-center gap-4">
                <div className="w-14 h-14 bg-primary-100 rounded-xl flex items-center justify-center">
                  <Users size={28} className="text-primary-600" />
                </div>
                <div>
                  <div className="text-sm text-gray-500">总人数</div>
                  <div className="text-3xl font-bold text-gray-800">{total}</div>
                </div>
              </div>
            </div>

            {/* 各部门人数 */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
              <div className="px-5 py-4 border-b border-gray-100">
                <h3 className="font-semibold text-gray-800">各部门人数分布</h3>
              </div>
              <div className="p-5 space-y-4">
                {(Object.entries(byDept).length > 0 ? Object.entries(byDept) : deptList.map(d => [d, employees.filter(e => e.dept_lv2 === d).length])).map(([deptName, count]) => (
                  <div key={deptName} className="flex items-center gap-4">
                    <div className="w-32 text-sm text-gray-700 flex items-center gap-2">
                      <Building2 size={14} className="text-gray-400" />
                      {deptName}
                    </div>
                    <div className="flex-1 h-6 bg-gray-100 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-primary-400 to-primary-600 rounded-full flex items-center justify-end pr-3"
                        style={{ width: `${Math.max(count / total * 100, 10)}%` }}
                      >
                        <span className="text-xs text-white font-medium">{count}</span>
                      </div>
                    </div>
                    <div className="w-16 text-sm text-gray-500 text-right">
                      {total > 0 ? ((count / total) * 100).toFixed(1) : 0}%
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
              <h3 className="font-semibold text-gray-800">人员列表</h3>
              <span className="text-sm text-gray-500">共 {filteredEmployees.length} 人</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">姓名</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">部门</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">人员类型</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">职级</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">状态</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredEmployees.map((emp, idx) => (
                    <tr key={idx} className="hover:bg-gray-50">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-600 text-sm font-medium">
                            {emp.user_name?.[0] || '?'}
                          </div>
                          <span className="text-sm text-gray-800">{emp.user_name}</span>
                        </div>
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-600">{emp.dept_lv2 || '-'}</td>
                      <td className="px-5 py-3 text-sm text-gray-600">{emp.user_type_name || emp.user_type || '-'}</td>
                      <td className="px-5 py-3 text-sm text-gray-600">{emp.big_level || '-'}</td>
                      <td className="px-5 py-3">
                        <span className={`inline-flex px-2 py-0.5 text-xs rounded-full ${
                          (emp.status || 'active') === 'active'
                            ? 'bg-green-100 text-green-700'
                            : 'bg-gray-100 text-gray-600'
                        }`}>
                          {(emp.status || 'active') === 'active' ? '在职' : '离职'}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {filteredEmployees.length === 0 && (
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
