import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, LegendComponent, PieChart, CanvasRenderer])

const GRADE_COLORS = { A: '#2563eb', B: '#16a34a', C: '#ca8a04', D: '#dc2626' }

export default function PerformanceGradePie({ gradeDistribution }) {
  const chartRef = useRef(null)
  const instRef = useRef(null)

  useEffect(() => {
    if (!chartRef.current) return
    instRef.current = echarts.init(chartRef.current)
    return () => { instRef.current?.dispose(); instRef.current = null }
  }, [])

  useEffect(() => {
    if (!instRef.current || !gradeDistribution) return
    const data = ['A', 'B', 'C', 'D'].map(k => ({
      name: k,
      value: gradeDistribution[k] || 0,
      itemStyle: { color: GRADE_COLORS[k] }
    }))
    instRef.current.setOption({
      title: { text: '评级分布', left: 'center', textStyle: { fontSize: 14, fontWeight: 600 } },
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0 },
      series: [{
        name: '评级',
        type: 'pie',
        radius: ['40%', '65%'],
        avoidLabelOverlap: false,
        label: { show: true, formatter: '{b}\n{c}人 {d}%' },
        data
      }]
    })
  }, [gradeDistribution])

  return <div ref={chartRef} id="grade-pie" style={{ width: '100%', height: 320 }} />
}
