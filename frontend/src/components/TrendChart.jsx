"use client";
import { useEffect, useRef } from 'react';
import { Chart, registerables } from 'chart.js';

Chart.register(...registerables);

export default function TrendChart({ data }) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (!data?.data_points?.length || !canvasRef.current) return;

    if (chartRef.current) chartRef.current.destroy();

    const labels = data.data_points.map(dp => dp.date || dp.filename);
    const values = data.data_points.map(dp => dp.value);
    const rangeLow = data.reference_range?.low;
    const rangeHigh = data.reference_range?.high;

    const datasets = [
      {
        label: data.test_name,
        data: values,
        borderColor: '#14b8a6',
        backgroundColor: 'rgba(20, 184, 166, 0.1)',
        borderWidth: 2,
        pointBackgroundColor: '#14b8a6',
        pointBorderColor: '#fff',
        pointBorderWidth: 2,
        pointRadius: 5,
        pointHoverRadius: 7,
        fill: true,
        tension: 0.3,
      },
    ];

    if (rangeLow != null && rangeHigh != null) {
      datasets.push({
        label: 'Normal High',
        data: Array(labels.length).fill(rangeHigh),
        borderColor: 'rgba(245, 158, 11, 0.4)',
        borderWidth: 1,
        borderDash: [5, 5],
        pointRadius: 0,
        fill: false,
      });
      datasets.push({
        label: 'Normal Low',
        data: Array(labels.length).fill(rangeLow),
        borderColor: 'rgba(59, 130, 246, 0.4)',
        borderWidth: 1,
        borderDash: [5, 5],
        pointRadius: 0,
        fill: {
          target: '+1',
          above: 'rgba(16, 185, 129, 0.05)',
        },
      });
    }

    chartRef.current = new Chart(canvasRef.current, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            labels: { color: '#94a3b8', font: { size: 10, family: 'Inter' } },
          },
          tooltip: {
            backgroundColor: 'rgba(15, 23, 42, 0.9)',
            titleColor: '#f1f5f9',
            bodyColor: '#94a3b8',
            borderColor: 'rgba(255,255,255,0.1)',
            borderWidth: 1,
            padding: 10,
            cornerRadius: 8,
          },
        },
        scales: {
          x: {
            ticks: { color: '#64748b', font: { size: 10 } },
            grid: { color: 'rgba(255,255,255,0.03)' },
          },
          y: {
            ticks: { color: '#64748b', font: { size: 10 } },
            grid: { color: 'rgba(255,255,255,0.05)' },
          },
        },
      },
    });

    return () => { if (chartRef.current) chartRef.current.destroy(); };
  }, [data]);

  if (!data?.data_points?.length) {
    return (
      <div className="empty-state">
        <div className="icon">📈</div>
        <div className="title">No trend data available</div>
      </div>
    );
  }

  const trendLabel = data.trend === 'increasing' ? '↑ Increasing' :
                     data.trend === 'decreasing' ? '↓ Decreasing' : '→ Stable';
  const trendColor = data.trend_quality === 'improving' ? 'var(--success)' :
                     data.trend_quality === 'worsening' ? 'var(--error)' : 'var(--text-muted)';

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
        <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{data.test_name} Trend</span>
        <span style={{ fontSize: '0.75rem', color: trendColor }}>
          {trendLabel} ({data.change_percent > 0 ? '+' : ''}{data.change_percent}%)
        </span>
      </div>
      <div className="chart-container" style={{ height: '200px' }}>
        <canvas ref={canvasRef}></canvas>
      </div>
    </div>
  );
}
