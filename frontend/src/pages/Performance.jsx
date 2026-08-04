import { useState, useEffect, useMemo } from 'react'
import { Download, TrendingUp, Users, Award, AlertTriangle } from 'lucide-react'
import { api } from '../utils/api'
import PerformanceGradePie from '../components/charts/PerformanceGradePie'
import PerformanceDeptABar from '../components/charts/PerformanceDeptABar'
import PerformanceWorkHoursHist from '../components/charts/PerformanceWorkHoursHist'
import PerformanceTop10 from '../components/charts/PerformanceTop10'

export default function Performance() {
  const [year, setYear] = useState(2025)
  const [quarter, setQuarter] = useState('Q1')
  const [deptLv1, setDeptLv1] = useState('')
  const [deptLv2, setDeptLv2] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [allDeptLv1, setAllDeptLv1] = useState([])
  const [allDeptLv2, setAllDeptLv2] = useState([])

  const fetchData = async () => {
    setLoading(true)
    try {
      const fetchParams = { year, quarter }
      const baselineResult = await api.getPerformanceReport(fetchParams)
      const s1 = new Set()
      const s2 = new Set()
      baselineResult?.rows?.forEach(r => {
        if (r.dept_lv1) s1.add(r.dept_lv1)
        if (r.dept_lv2) s2.add(r.dept_lv2)
      })
      setAllDeptLv1(Array.from(s1))
      setAllDeptLv2(Array.from(s2))
    } catch (err) {
      console.error('Failed to fetch baseline departments:', err)
    }
    try {
      const params = { year, quarter }
      if (deptLv1) params.dept_lv1 = deptLv1
      if (deptLv2) params.dept_lv2 = deptLv2
      const result = await api.getPerformanceReport(params)
      setData(result)
    } catch (err) {
      console.error('Failed to fetch performance:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [year, quarter, deptLv1, deptLv2])

  const handleExport = () => {
    const params = { year, quarter }
    if (deptLv1) params.dept_lv1 = deptLv1
    if (deptLv2) params.dept_lv2 = deptLv2
    api.exportPerformance(params)
  }

  const deptLv1Options = useMemo(() => {
    const s = new Set()
    if (allDeptLv1.length) {
      allDeptLv1.forEach(d => s.add(d))
    } else {
      data?.rows?.forEach(r => r.dept_lv1 && s.add(r.dept_lv1))
    }
    return ['', ...Array.from(s)]
  }, [data, allDeptLv1])

  const deptLv2Options = useMemo(() => {
    const s = new Set()
    if (allDeptLv2.length) {
      allDeptLv2.forEach(d => {
        if (!deptLv1) {
          s.add(d); return
        }
        if (!data?.rows?.length) { s.add(d); return }
        const match = data.rows.find(r => r.dept_lv2 === d)
        if (!match) { s.add(d); return }
        if (match.dept_lv1 === deptLv1) s.add(d)
      })
    } else {
      data?.rows?.forEach(r => r.dept_lv2 && s.add(r.dept_lv2))
    }
    return ['', ...Array.from(s)]
  }, [data, allDeptLv2, deptLv1])

  const kpis = data?.kpis || {}
  const gd = data?.grade_distribution || { A: 0, B: 0, C: 0, D: 0 }
  const gbd = data?.grade_counts_by_dept || {}
  const rows = data?.rows || []

  const GRADE_LABEL = {
    A: '卓越（Top20%）',
    B: '优秀（20~60%）',
    C: '合格（60~90%）',
    D: '需改进（Bottom10%）',
  }
  const GRADE_CLASS = {
    A: 'px-2 py-1 rounded text-xs font-semibold bg-blue-100 text-blue-700',
    B: 'px-2 py-1 rounded text-xs font-semibold bg-green-100 text-green-700',
    C: 'px-2 py-1 rounded text-xs font-semibold bg-yellow-100 text-yellow-700',
    D: 'px-2 py-1 rounded text-xs font-semibold bg-red-100 text-red-700',
  }

  const rowsWithPct = useMemo(() => {
    if (!rows || rows.length === 0) return []
    const sorted = [...rows].sort((a, b) => (a.total_score || 0) - (b.total_score || 0))
    const pctMap = new Map()
    sorted.forEach((r, i) => {
      pctMap.set(r.user_id, ((i + 1) / sorted.length) * 100)
    })
    return [...rows].sort((a, b) => (b.total_score || 0) - (a.total_score || 0)).map(r => ({
      ...r,
      p_percentile: pctMap.get(r.user_id) || 0,
    }))
  }, [rows])

  const f2 = (x) => {
    if (x === null || x === undefined || Number.isNaN(Number(x))) return '-'
    return Number(x).toFixed(2)
  }
  const pct1 = (x) => {
    if (x === null || x === undefined || Number.isNaN(Number(x))) return '-'
    return Number(x).toFixed(1) + '%'
  }

  return (
    <div className="flex flex-col h-full">
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">绩效考核汇总看板</h1>
          <p className="text-sm text-gray-500">按评级分布、部门对比、工时分布、Top榜全维度分析</p>
        </div>
        <button
          onClick={handleExport}
          className="flex items-center gap-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition"
        >
          <Download size={16} />
          导出Excel
        </button>
      </div>

      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2">
            <TrendingUp size={16} className="text-gray-500" />
            <span className="text-sm text-gray-600">考核周期：</span>
            <select
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            >
              {[2024, 2025, 2026].map(y => (
                <option key={y} value={y}>{y}年</option>
              ))}
            </select>
            <select
              value={quarter}
              onChange={(e) => setQuarter(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            >
              {['Q1', 'Q2', 'Q3', 'Q4'].map(q => (
                <option key={q} value={q}>{q}</option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-sm text-gray-600">一级部门：</span>
            <select
              value={deptLv1}
              onChange={(e) => { setDeptLv1(e.target.value); setDeptLv2('') }}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none min-w-[120px]"
            >
              {deptLv1Options.map(d => (
                <option key={d || 'all'} value={d}>{d || '全部'}</option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-sm text-gray-600">二级部门：</span>
            <select
              value={deptLv2}
              onChange={(e) => setDeptLv2(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none min-w-[140px]"
            >
              {deptLv2Options.map(d => (
                <option key={d || 'all'} value={d}>{d || '全部'}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-auto p-6">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-gray-500">加载中...</div>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                    <Users size={20} className="text-blue-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">总人数</div>
                    <div className="text-2xl font-bold text-gray-800">{kpis.total_employees || 0}</div>
                  </div>
                </div>
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
                    <TrendingUp size={20} className="text-green-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">平均分</div>
                    <div className="text-2xl font-bold text-gray-800">{(kpis.avg_total_score || 0).toFixed(2)}</div>
                  </div>
                </div>
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
                    <Award size={20} className="text-purple-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">A档率</div>
                    <div className="text-2xl font-bold text-gray-800">{(kpis.a_rate || 0).toFixed(1)}%</div>
                    <div className="text-xs text-gray-400">A {gd.A} / B {gd.B} / C {gd.C} / D {gd.D}</div>
                  </div>
                </div>
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
                    <AlertTriangle size={20} className="text-red-600" />
                  </div>
                  <div>
                    <div className="text-sm text-gray-500">D档率（需改进）</div>
                    <div className="text-2xl font-bold text-gray-800">{(kpis.d_rate || 0).toFixed(1)}%</div>
                    <div className="text-xs text-gray-400">共 {gd.D || 0} 人</div>
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-6">
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <PerformanceGradePie gradeDistribution={gd} />
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <PerformanceDeptABar gradeCountsByDept={gbd} />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-6">
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <PerformanceWorkHoursHist rows={rows} />
              </div>
              <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <PerformanceTop10 rows={rows} />
              </div>
            </div>

            {rowsWithPct.length > 0 && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                <div className="px-5 py-4 border-b border-gray-100">
                  <h3 className="font-semibold text-gray-800">考核明细（共 {rowsWithPct.length} 人）</h3>
                  <p className="text-sm text-gray-500 mt-1">所有浮点列保留 2 位小数显示；底层 JSON 仍为全精度</p>
                </div>
                <div className="overflow-x-auto w-full">
                  <table className="w-full">
                    <thead className="bg-gray-50 text-gray-700 uppercase text-xs">
                      <tr>
                        <th className="px-5 py-3 text-left font-semibold">员工号</th>
                        <th className="px-5 py-3 text-left font-semibold">姓名</th>
                        <th className="px-5 py-3 text-left font-semibold">一级部门</th>
                        <th className="px-5 py-3 text-left font-semibold">二级部门</th>
                        <th className="px-5 py-3 text-right font-semibold">任务基数C(固定100)</th>
                        <th className="px-5 py-3 text-right font-semibold">难度D</th>
                        <th className="px-5 py-3 text-right font-semibold">质量E</th>
                        <th className="px-5 py-3 text-right font-semibold">任务基础分F</th>
                        <th className="px-5 py-3 text-right font-semibold">额外加分G</th>
                        <th className="px-5 py-3 text-right font-semibold">任务总得分H</th>
                        <th className="px-5 py-3 text-right font-semibold">出勤工时I</th>
                        <th className="px-5 py-3 text-right font-semibold">工时分J</th>
                        <th className="px-5 py-3 text-right font-semibold"><strong>综合总分K</strong></th>
                        <th className="px-5 py-3 text-right font-semibold">排名百分位</th>
                        <th className="px-5 py-3 text-center font-semibold">等级</th>
                        <th className="px-5 py-3 text-left font-semibold">等级说明</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {rowsWithPct.map((r) => (
                        <tr key={r.user_id || r.seq} className="hover:bg-gray-50">
                          <td className="px-5 py-3 text-sm text-gray-800">{r.user_id}</td>
                          <td className="px-5 py-3 text-sm text-gray-800">{r.name}</td>
                          <td className="px-5 py-3 text-sm text-gray-600">{r.dept_lv1 || '-'}</td>
                          <td className="px-5 py-3 text-sm text-gray-600">{r.dept_lv2 || '-'}</td>
                          <td className="px-5 py-3 text-sm text-gray-800 text-right font-medium">100.00</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{f2(r.difficulty_coef)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{f2(r.quality_efficiency_coef)}</td>
                          <td className="px-5 py-3 text-sm text-gray-800 text-right">{f2(r.base_task_score)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{f2(r.extra_task_score)}</td>
                          <td className="px-5 py-3 text-sm text-gray-800 text-right">{f2(r.task_score)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{f2(r.quarterly_avg_work_hours)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{f2(r.work_hours_score)}</td>
                          <td className="px-5 py-3 text-sm text-gray-900 text-right font-bold">{f2(r.total_score)}</td>
                          <td className="px-5 py-3 text-sm text-gray-600 text-right">{pct1(r.p_percentile)}</td>
                          <td className="px-5 py-3 text-sm text-center">
                            <span className={GRADE_CLASS[r.grade] || GRADE_CLASS.C}>
                              {r.grade || '-'}
                            </span>
                          </td>
                          <td className="px-5 py-3 text-sm text-gray-500">{GRADE_LABEL[r.grade] || ''}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {rows.length === 0 && !loading && (
              <div className="bg-white rounded-xl p-10 text-center text-gray-400 border border-gray-100">
                暂无绩效数据
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
