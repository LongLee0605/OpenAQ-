# PM2.5 pipeline

Pipeline Python dùng OpenAQ API v3, Spark local mode và PyTorch để xử lý/đánh giá dữ liệu PM2.5 theo giờ tại Hà Nội.

## Yêu cầu

- Python 3.11 (giới hạn `<3.12` trong `pyproject.toml`)
- Java 17 cho Spark 3.5.8
- OpenAQ API key cho API v3

## Cài và kiểm thử

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[test]"
python -m pytest -q
```

## Chạy pipeline

Đặt `OPENAQ_API_KEY` trong môi trường, không ghi key vào source:

```bash
# Huấn luyện/đánh giá và lưu artifacts/lstm.pt + metadata
python -m pm25_pipeline.run --train --artifact-dir artifacts --output ../web/public/results/latest.json

# Suy luận bằng artifact đã huấn luyện
python -m pm25_pipeline.run --artifact-dir artifacts --output ../web/public/results/latest.json
```

Pipeline chỉ dự báo cho trạm có tối thiểu 24 quan trắc liên tục gần nhất. Thiếu dữ liệu, key hoặc model thì kết quả nêu rõ trạng thái; không nội suy hoặc tạo dữ liệu giả. Khi job không khả dụng nhưng đã có forecast tốt, publisher giữ forecast cũ và đánh dấu `stale`.

## GitHub Actions / Vercel

- Thêm repository secret `OPENAQ_API_KEY`.
- Chạy `Train PM2.5 model` thủ công lần đầu để tạo artifact; artifact tồn tại 14 ngày và workflow định kỳ chạy lại hàng tuần.
- Workflow hourly chạy Spark processing + inference, tải artifact huấn luyện gần nhất, rồi commit file JSON nhỏ vào `web/public/results/latest.json`.
- Tạo Vercel Deploy Hook cho project và lưu URL trong repository secret `VERCEL_DEPLOY_HOOK`; workflow gọi hook sau khi cập nhật JSON. Nếu không cấu hình hook, code vẫn được commit nhưng Vercel cần được deploy lại theo cơ chế Git integration của project.
- Cron của GitHub Actions không bảo đảm chạy đúng phút; nguồn OpenAQ và hạn mức Actions cũng có thể làm dữ liệu cũ.
- Dữ liệu lịch sử có thể truy cập từ OpenAQ public archive nhưng trễ khoảng 72 giờ, không dùng làm nguồn cập nhật realtime.

## Đọc kết quả

Web đọc schema version 1: trạng thái `ready`, `stale` hoặc `unavailable`; giá trị thiếu dùng `null`, không đổi thành 0. Metadata thời gian dùng UTC ISO-8601; từng trạm giữ timezone và unit do OpenAQ trả về.
