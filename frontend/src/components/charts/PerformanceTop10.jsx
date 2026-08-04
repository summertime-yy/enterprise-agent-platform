import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, GridComponent, BarChart, CanvasRenderer])

const GRADE_COLORS = { A: '#2563eb', B: '#16a34a', C: '#ca8a04', D: '#dc2626' }

export default function PerformanceTop10({ rows }) {
  const chartRef = useRef(null)
  const instRef = useRef(null)

  useEffect(() => {
    if (!chartRef.current) return
    instRef.current = echarts.init(chartRef.current)
    return () => { instRef.current?.dispose(); instRef.current = null }
  }, [])

  useEffect(() => {
    if (!instRef.current || !rows) return
    const sorted = [...rows].sort((a, b) => b.total_score - a.total_score).slice(0, 10)
    sorted.reverse()
    const names = sorted.map(r => `${r.name}（${r.grade}）`)
    const scores = sorted.map(r => +r.total_score.toFixed(2))
    const colors = sorted.map(r => GRADE_COLORS[r.grade] || '#64748b')
    instRef.current.setOption({
      title: { text: '总分 Top10 绩效榜', left: 'center', textStyle: { fontSize: 14, fontWeight: 600 } },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: p => `${p[0].name}<br/>总分: ${p[0].value}` },
      grid: { left: 120, right: 40, top: 50, bottom: 20 },
      xAxis: { type: 'value', name: '总分K' },
      yAxis: { type: 'category', data: names, axisLabel: { fontSize: 12 } },
      series: [{
        type: 'bar',
        orientation: 'horizontal',
        data: scores.map((v, i) => ({ value: v, itemStyle: { color: colors[i] } })),
        barMaxWidth: 20,
        label: { show: true, position: 'right', formatter: '{c}' }
      }]
    })
  }, [rows])

  return <div ref={chartRef} id="top10-bar" style={{ width: '100%', height: 360 }} />
}
