import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, GridComponent, BarChart, CanvasRenderer])

const BUCKETS = [
  { label: '0-5', min: 0, max: 5 },
  { label: '5-10', min: 5, max: 10 },
  { label: '10-15', min: 10, max: 15 },
  { label: '15-20', min: 15, max: 20 },
  { label: '20-25', min: 20, max: 25 },
  { label: '25+', min: 25, max: 100 },
]

export default function PerformanceWorkHoursHist({ rows }) {
  const chartRef = useRef(null)
  const instRef = useRef(null)

  useEffect(() => {
    if (!chartRef.current) return
    instRef.current = echarts.init(chartRef.current)
    return () => { instRef.current?.dispose(); instRef.current = null }
  }, [])

  useEffect(() => {
    if (!instRef.current) return
    const values = (rows || []).map(r => r.work_hours_score ?? 0)
    const counts = BUCKETS.map(() => 0)
    values.forEach(v => {
      for (let i = 0; i < BUCKETS.length; i++) {
        const b = BUCKETS[i]
        if ((i < BUCKETS.length - 1 && v >= b.min && v < b.max) || (i === BUCKETS.length - 1 && v >= b.min)) {
          counts[i]++
          break
        }
      }
    })
    instRef.current.setOption({
      title: { text: '工时分J分布直方图', left: 'center', textStyle: { fontSize: 14, fontWeight: 600 } },
      tooltip: { trigger: 'axis', formatter: '{b}分: {c}人' },
      grid: { left: 40, right: 20, top: 50, bottom: 40 },
      xAxis: { type: 'category', data: BUCKETS.map(b => b.label), name: '工时分区间' },
      yAxis: { type: 'value', name: '人数' },
      series: [{
        type: 'bar',
        data: counts,
        itemStyle: { color: '#7c3aed' },
        barMaxWidth: 48,
        label: { show: true, position: 'top' }
      }]
    })
  }, [rows])

  return <div ref={chartRef} id="hours-hist" style={{ width: '100%', height: 320 }} />
}
