import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, GridComponent, BarChart, CanvasRenderer])

export default function PerformanceDeptABar({ gradeCountsByDept }) {
  const chartRef = useRef(null)
  const instRef = useRef(null)

  useEffect(() => {
    if (!chartRef.current) return
    instRef.current = echarts.init(chartRef.current)
    return () => { instRef.current?.dispose(); instRef.current = null }
  }, [])

  useEffect(() => {
    if (!instRef.current || !gradeCountsByDept) return
    const depts = Object.keys(gradeCountsByDept)
    const aRates = depts.map(d => {
      const g = gradeCountsByDept[d] || {}
      const total = (g.A || 0) + (g.B || 0) + (g.C || 0) + (g.D || 0)
      return total ? +((g.A || 0) * 100 / total).toFixed(1) : 0
    })
    const bRates = depts.map(d => {
      const g = gradeCountsByDept[d] || {}
      const total = (g.A || 0) + (g.B || 0) + (g.C || 0) + (g.D || 0)
      return total ? +((g.B || 0) * 100 / total).toFixed(1) : 0
    })
    instRef.current.setOption({
      title: { text: '各部门A档/B档占比对比', left: 'center', textStyle: { fontSize: 14, fontWeight: 600 } },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: '{b}<br/>{a0}: {c0}%<br/>{a1}: {c1}%' },
      legend: { bottom: 0 },
      grid: { left: 40, right: 20, top: 50, bottom: 50 },
      xAxis: { type: 'category', data: depts, axisLabel: { interval: 0, rotate: 15 } },
      yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%' } },
      series: [
        { name: 'A档占比', type: 'bar', data: aRates, itemStyle: { color: '#2563eb' }, barMaxWidth: 28 },
        { name: 'B档占比', type: 'bar', data: bRates, itemStyle: { color: '#16a34a' }, barMaxWidth: 28 }
      ]
    })
  }, [gradeCountsByDept])

  return <div ref={chartRef} id="dept-a-bar" style={{ width: '100%', height: 320 }} />
}
