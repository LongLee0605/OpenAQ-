'use client';

import { useState } from 'react';
import type { Observation } from '@/lib/results';

function formatHour(value: string, timezone: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Giờ không hợp lệ';
  return new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', timeZone: timezone,
  }).format(date);
}

export function PM25Chart({ observations, timezone, unit }: { observations: Observation[]; timezone: string; unit: string }) {
  const [active, setActive] = useState<number | null>(null);
  const points = observations.filter((item) => item.value !== null && Number.isFinite(item.value));

  if (points.length < 2) {
    return <div className="chart-empty"><div className="chart-empty-inner"><span className="chart-empty-icon" aria-hidden="true">⌁</span><span>Chưa đủ dữ liệu quan trắc theo giờ để vẽ xu hướng.<br />Biểu đồ sẽ xuất hiện sau khi pipeline có ít nhất hai điểm hợp lệ.</span></div></div>;
  }

  const width = 780;
  const height = 190;
  const padX = 42;
  const padY = 18;
  const values = points.map((point) => point.value as number);
  const minValue = Math.min(...values);
  const maxValue = Math.max(...values);
  const range = Math.max(maxValue - minValue, 1);
  const coords = points.map((point, index) => ({
    x: padX + (index * (width - padX * 2)) / Math.max(points.length - 1, 1),
    y: padY + ((maxValue - (point.value as number)) / range) * (height - padY * 2),
    item: point,
  }));
  const path = coords.map(({ x, y }, index) => `${index === 0 ? 'M' : 'L'} ${x} ${y}`).join(' ');
  const activePoint = active === null ? null : coords[active];

  return (
    <div>
      <div className="chart-wrap" role="img" aria-label={`Biểu đồ nồng độ PM2.5 theo giờ, ${points.length} quan trắc`}>
        <svg viewBox={`0 0 ${width} ${height}`} width="100%" height="100%" onMouseLeave={() => setActive(null)}>
          {[0, 1, 2, 3].map((line) => {
            const y = padY + (line * (height - padY * 2)) / 3;
            return <line key={line} x1={padX} x2={width - padX} y1={y} y2={y} stroke="#edf1ed" strokeDasharray="3 5" />;
          })}
          <path d={path} fill="none" stroke="#177557" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
          {coords.map(({ x, y, item }, index) => (
            <g key={`${item.timestamp}-${index}`} onMouseEnter={() => setActive(index)} onFocus={() => setActive(index)}>
              <circle cx={x} cy={y} r="12" fill="transparent" />
              <circle cx={x} cy={y} r={active === index ? 5 : 3.5} fill="#177557" stroke="white" strokeWidth="2" />
            </g>
          ))}
          <text x={padX} y={height - 1} fill="#829089" fontSize="10">{formatHour(points[0].timestamp, timezone)}</text>
          <text x={width - padX} y={height - 1} textAnchor="end" fill="#829089" fontSize="10">{formatHour(points[points.length - 1].timestamp, timezone)}</text>
          {activePoint && <g pointerEvents="none"><rect x={Math.min(activePoint.x + 10, width - 157)} y={Math.max(activePoint.y - 44, 0)} width="147" height="35" rx="7" fill="#173a2d" /><text x={Math.min(activePoint.x + 20, width - 147)} y={Math.max(activePoint.y - 22, 22)} fill="#fff" fontSize="10">{formatHour(activePoint.item.timestamp, timezone)} · {activePoint.item.value} {unit}</text></g>}
        </svg>
      </div>
      <div className="table-wrap">
        <table className="metrics-table" aria-label="Dữ liệu quan trắc PM2.5 theo giờ">
          <thead><tr><th>Thời điểm</th><th>Nồng độ PM2.5</th></tr></thead>
          <tbody>{points.map((point) => <tr key={point.timestamp}><td>{formatHour(point.timestamp, timezone)}</td><td>{point.value} {unit}</td></tr>)}</tbody>
        </table>
      </div>
    </div>
  );
}
