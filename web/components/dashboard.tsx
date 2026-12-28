'use client';

import { useMemo, useState } from 'react';
import { initialStationId } from '@/lib/results';
import type { ResultsPayload, StationResult } from '@/lib/results';
import { PM25Chart } from './pm25-chart';

function formatDate(value: string | null, timezone = 'Asia/Ho_Chi_Minh') {
  if (!value) return 'Chưa có dữ liệu';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Thời gian không hợp lệ';
  return new Intl.DateTimeFormat('vi-VN', { dateStyle: 'medium', timeStyle: 'short', timeZone: timezone }).format(date);
}

function Icon({ name }: { name: 'pin' | 'clock' | 'chart' | 'database' | 'spark' | 'info' | 'leaf' }) {
  const common = { width: 16, height: 16, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const };
  const paths = {
    pin: <><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    chart: <><path d="M4 19V5M4 19h17"/><path d="m7 15 4-4 3 2 5-6"/></>,
    database: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></>,
    spark: <><path d="m12 3 1.7 6.3L20 11l-6.3 1.7L12 19l-1.7-6.3L4 11l6.3-1.7L12 3Z"/><path d="m19 15 .7 2.3L22 18l-2.3.7L19 21l-.7-2.3L16 18l2.3-.7L19 15Z"/></>,
    info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></>,
    leaf: <><path d="M20 4C9 4 5 9 5 14a6 6 0 0 0 6 6c5 0 9-4 9-16Z"/><path d="M4 21c3-5 6-8 11-11"/></>,
  };
  return <svg {...common} aria-hidden="true">{paths[name]}</svg>;
}

function modelRows(metrics: ResultsPayload['metrics']) {
  const expected = ['Last hour baseline', 'Spark GBT', 'PyTorch LSTM'];
  return expected.map((name) => metrics.find((metric) => metric.model === name) ?? null);
}

export function Dashboard({ data }: { data: ResultsPayload }) {
  const stations = useMemo(() => data.stations ?? [], [data.stations]);
  const [stationId, setStationId] = useState(initialStationId(stations));
  const station = useMemo(() => stations.find((item) => item.id === stationId), [stations, stationId]);
  const forecast = station ? station.forecast : data.forecast;
  const history = station ? station.history : data.history;
  const metrics = station ? station.metrics : data.metrics;
  const timezone = station?.timezone ?? 'Asia/Ho_Chi_Minh';
  const unit = station?.unit ?? 'µg/m³';
  const rows = modelRows(metrics);
  const isUnavailable = data.status === 'unavailable' || !forecast || forecast.value === null;
  const statusLabel = data.status === 'ready' ? 'Dữ liệu mới nhất' : data.status === 'stale' ? 'Bản gần nhất · có thể đã cũ' : 'Đang chờ dữ liệu thật';

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <div className="brand"><span className="brand-mark"><Icon name="leaf" /></span><span>airwise<span style={{ color: '#789087' }}>.</span></span></div>
        <div className="topbar-right"><span className="topbar-date">Hanoi air quality intelligence</span><span className="live-pill"><span className="live-dot" />{statusLabel}</span></div>
      </header>
      <main className="main">
        <div className="hero-heading">
          <div><div className="eyebrow">AIR QUALITY · HOURLY OUTLOOK</div><h1>Không khí Hà Nội,<br />nhìn rõ từng giờ.</h1><p>Theo dõi PM2.5 và dự báo giờ kế tiếp từ dữ liệu quan trắc.</p></div>
          {stations.length > 0 && <label className="location-select"><Icon name="pin" /><span>Trạm đo</span><select value={stationId} onChange={(event) => setStationId(event.target.value)} aria-label="Chọn trạm quan trắc">{stations.map((item: StationResult) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>}
        </div>

        <section className="grid" aria-label="Tổng quan dự báo">
          <article className="card forecast-card">
            <div className="card-label"><Icon name="spark" /> DỰ BÁO PM2.5 · GIỜ KẾ TIẾP</div>
            {isUnavailable ? <><h2 className="source-card-title">Chưa có dự báo khả dụng</h2><p className="forecast-time" style={{ maxWidth: 420, lineHeight: 1.7 }}>{data.message ?? 'Cần dữ liệu quan trắc hợp lệ và mô hình đã huấn luyện trước khi hiển thị dự báo.'}</p><div className="forecast-status">Không hiển thị số liệu mẫu</div></> : <><div className="forecast-value-row"><span className="forecast-value">{forecast.value}</span><span className="forecast-unit">{unit}</span></div><div className="forecast-time">Thời điểm dự báo · {formatDate(forecast.targetAt, timezone)}</div><div className="forecast-status">Dự báo của pipeline · không phải phép đo trực tiếp</div></>}
          </article>
          <article className="card source-card">
            <div className="card-label"><Icon name="database" /> NGUỒN & CẬP NHẬT</div>
            <h2>{data.source.name}</h2>
            <p>{data.source.kind === 'live' ? 'Nguồn quan trắc OpenAQ. Độ phủ theo trạm và thời điểm phụ thuộc dữ liệu được công bố.' : data.source.kind === 'archive' ? 'Dữ liệu lịch sử từ kho lưu trữ; có độ trễ và không đại diện cập nhật tức thời.' : 'Dữ liệu minh họa đã được gắn nhãn demo.'}</p>
            <div className="source-meta"><div className="meta-row"><span>Lần pipeline hoàn tất</span><strong>{formatDate(data.generatedAt)}</strong></div><div className="meta-row"><span>Quan trắc gần nhất</span><strong>{formatDate(data.source.lastObservedAt ?? null)}</strong></div><div className="meta-row"><span>Trạng thái dữ liệu</span><strong>{data.status === 'ready' ? 'Đã xác thực' : data.status === 'stale' ? 'Đang hiển thị bản cũ' : 'Chưa khả dụng'}</strong></div></div>
          </article>
        </section>

        <div className="section-heading"><h2>Diễn biến PM2.5</h2><span>{history.length} quan trắc · {unit}</span></div>
        <section className="card chart-card" aria-label="Biểu đồ diễn biến PM2.5"><PM25Chart observations={history} timezone={timezone} unit={unit} /></section>

        <div className="section-heading"><h2>Độ chính xác mô hình</h2><span>MAE & RMSE trên tập kiểm thử theo thời gian</span></div>
        <section className="models-grid" aria-label="So sánh sai số các mô hình">
          {['Last hour baseline', 'Spark GBT', 'PyTorch LSTM'].map((name, index) => {
            const metric = rows[index];
            return <article className="card model-card" key={name}><div className="model-title">{name}</div><div className={`model-value ${metric?.mae == null ? 'empty-dash' : ''}`}>{metric?.mae == null ? '—' : metric.mae.toFixed(2)}</div><div className="model-caption">MAE · {metric ? `${metric.samples} mẫu kiểm thử` : 'chưa có kết quả hợp lệ'}</div></article>;
          })}
        </section>
        {metrics.length > 0 && <div className="section-heading"><h2>Bảng sai số chi tiết</h2><span>Giá trị càng thấp càng tốt</span></div>}
        {metrics.length > 0 && <section className="card table-wrap"><table className="metrics-table" aria-label="Bảng sai số mô hình"><thead><tr><th>Mô hình</th><th>MAE</th><th>RMSE</th><th>Số mẫu</th><th>Khoảng kiểm thử</th></tr></thead><tbody>{metrics.map((metric) => <tr key={metric.model}><td>{metric.model}</td><td>{metric.mae ?? '—'}</td><td>{metric.rmse ?? '—'}</td><td>{metric.samples}</td><td>{metric.testStartAt && metric.testEndAt ? `${formatDate(metric.testStartAt)} – ${formatDate(metric.testEndAt)}` : '—'}</td></tr>)}</tbody></table></section>}

        <aside className="footer-note"><Icon name="info" /><span><strong>Lưu ý về dữ liệu:</strong> Dự báo có tính chất tham khảo, không thay thế khuyến cáo y tế. Tần suất cập nhật phụ thuộc nguồn OpenAQ và lịch chạy GitHub Actions; pipeline chỉ báo cáo số liệu khi dữ liệu qua bước kiểm tra. Một lần chạy thất bại sẽ giữ kết quả hợp lệ gần nhất và đánh dấu trạng thái cũ.</span></aside>
        <footer className="footer"><span>Airwise · Hanoi PM2.5 research dashboard</span><span>Data pipeline: Python · Apache Spark · PyTorch</span></footer>
      </main>
    </div>
  );
}
