import { useState, useEffect } from 'react'
import { Download, Calendar, BarChart3, Users, Clock } from 'lucide-react'
import { api } from '../utils/api'

export default function Worklogs() {
  const [periodStart, setPeriodStart] = useState('2025-01-01')
  const [periodEnd, setPeriodEnd] = useState('2025-03-31')
  const [viewType, setViewType] = useState('summary')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  const fetchData = async () => {
    setLoading(true)
    try {
      let result
      if (viewType === 'summary') {
        result = await api.getWorklogSummary({ period_start: periodStart, period_end: periodEnd, view_type: viewType })
      } else {
        result = await api.getWorklogDetail({ period_start: periodStart, period_end: periodEnd })
      }
      setData(result)
    } catch (err) {
      console.error('Failed to fetch worklogs:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [periodStart, periodEnd, viewType])

  const handleExport = () => {
    api.exportHours({ period_start: periodStart, period_end: periodEnd })
  }

  const departments = data?.summary?.departments || []
  const totalHours = departments.reduce((sum, d) => sum + (d.total_hours || 0), 0)
  const totalEmployees = departments.reduce((sum, d) => sum + (d.count || d.employee_count || 0), 0)

  // 人员明细数据 - 后端返回 {部门名: [员工列表]}
  const getDetailEmployees = () => {
    if (!data?.employee_detail) return []
    const result = []
    Object.entries(data.employee_detail).forEach(([deptName, empList]) => {
      if (Array.isArray(empList)) {
        empList.forEach(emp => {
          result.push({ ...emp, dept: deptName })
        })
      } else if (empList.employees) {
        empList.employees.forEach(emp => {
          result.push({ ...emp, dept: deptName })
        })
      }
    })
    return result
  }

  const detailEmployees = getDetailEmployees()

  return (
    <div className="flex flex-col h-full">
      {/* 顶部栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">工时分析</h1>
          <p className="text-sm text-gray-500">查看各部门、各人员的工时投入情况</p>
        </div>
        <button
          onClick={handleExport}
          className="flex items-center gap-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition"
        >
          <Download size={16} />
          导出Excel
        </button>
      </div>

      {/* 筛选栏 */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2">
            <Calendar size={16} className="text-gray-500" />
            <span className="text-sm text-gray-600">时间范围：</span>
            <input
              type="date"
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            />
            <span className="text-gray-400">至</span>
            <input
              type="date"
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            />
          </div>

          <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewType('summary')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'summary'
                  ? 'bg-white text-primary-600 shadow-sm'
                  : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              部门汇总
            </button>
            <button
              onClick={() => setViewType('detail')}
              className={`px-3 py-1.5 text-sm rounded-md transition ${
                viewType === 'detail'
                  ? 'bg-white text-primary-600 shadow-sm'
                  : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              人员明细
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
        ) : (
          <div className="space-y-6">
            {/* 统计卡片 */}
            <div className="grid grid-cols-3 gap-4">
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                    <Clock size={20} className="text-blue-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">总工时</div>
                    <div className="text-2xl font-bold text-gray-800">{totalHours.toFixed(1)}h</div>
                  </div>
                </div>
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
                    <Users size={20} className="text-green-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">参与人数</div>
                    <div className="text-2xl font-bold text-gray-800">{totalEmployees}</div>
                  </div>
                </div>
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
                    <BarChart3 size={20} className="text-purple-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">部门数量</div>
                    <div className="text-2xl font-bold text-gray-800">{departments.length}</div>
                  </div>
                </div>
              </div>
            </div>

            {/* 部门工时汇总 */}
            {viewType === 'summary' && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                <div className="px-5 py-4 border-b border-gray-100">
                  <h3 className="font-semibold text-gray-800">各部门工时汇总</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">部门</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">人数</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">总工时(h)</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">人均工时(h)</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">占比</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {departments.map((dept, idx) => {
                        const empCount = dept.count || dept.employee_count || 0
                        const pct = totalHours > 0 ? (dept.total_hours / totalHours * 100) : 0
                        return (
                          <tr key={idx} className="hover:bg-gray-50">
                            <td className="px-5 py-4 text-sm text-gray-800">{dept.dept}</td>
                            <td className="px-5 py-4 text-sm text-gray-600 text-right">{empCount}</td>
                            <td className="px-5 py-4 text-sm text-gray-800 text-right font-medium">{dept.total_hours?.toFixed(1)}</td>
                            <td className="px-5 py-4 text-sm text-gray-600 text-right">{dept.avg_hours?.toFixed(1)}</td>
                            <td className="px-5 py-4 text-right">
                              <div className="flex items-center gap-2 justify-end">
                                <div className="w-20 h-2 bg-gray-200 rounded-full overflow-hidden">
                                  <div
                                    className="h-full bg-primary-500 rounded-full"
                                    style={{ width: `${pct}%` }}
                                  />
                                </div>
                                <span className="text-sm text-gray-600 w-12 text-right">
                                  {pct.toFixed(1)}%
                                </span>
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* 人员明细 */}
            {viewType === 'detail' && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                <div className="px-5 py-4 border-b border-gray-100">
                  <h3 className="font-semibold text-gray-800">人员工时明细</h3>
                  <p className="text-sm text-gray-500 mt-1">共 {detailEmployees.length} 人</p>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">姓名</th>
                        <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">部门</th>
                        <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">职级</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">总工时(h)</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">日均工时(h)</th>
                        <th className="px-5 py-3 text-right text-sm font-medium text-gray-600">出勤率</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {detailEmployees.map((emp, idx) => (
                        <tr key={idx} className="hover:bg-gray-50">
                          <td className="px-5 py-3 text-sm text-gray-800">{emp.user_name}</td>
                          <td className="px-5 py-3 text-sm text-gray-600">{emp.dept}</td>
                          <td className="px-5 py-3 text-sm text-gray-600">{emp.big_level || '-'}</td>
                          <td className="px-5 py-3 text-sm text-gray-800 text-right font-medium">{emp.total_hours?.toFixed(1)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{emp.avg_daily_hours?.toFixed(2) || '-'}</td>
                          <td className="px-5 py-3 text-sm text-right">
                            <span className={`${
                              (emp.utilization_rate || 0) >= 80 ? 'text-green-600' :
                              (emp.utilization_rate || 0) >= 50 ? 'text-yellow-600' : 'text-red-600'
                            }`}>
                              {emp.utilization_rate?.toFixed(1)}%
                            </span>
                          </td>
                        </tr>
                      ))}
                      {detailEmployees.length === 0 && (
                        <tr>
                          <td colSpan={6} className="px-5 py-8 text-center text-gray-400">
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
        )}
      </div>
    </div>
  )
}
