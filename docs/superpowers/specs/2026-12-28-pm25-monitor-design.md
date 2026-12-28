# Thiết kế: Dashboard dự báo PM2.5 theo giờ tại Hà Nội

## Ý định
Xây dựng đồ án có giao diện web hiện đại, dễ dùng, công khai qua Vercel; đồng thời nộp được mã nguồn pipeline Python/Spark/PyTorch để giảng viên chạy lại. Dự báo được cập nhật theo giờ theo cơ chế batch miễn phí, không cần backend luôn bật.

## Mục tiêu
- Giao diện Next.js + Tailwind hiển thị dự báo giờ kế tiếp, chuỗi PM2.5 gần đây, trạng thái/cập nhật dữ liệu và bảng sai số.
- Python dùng Spark local mode trong GitHub Actions xử lý dữ liệu theo lịch; PyTorch chạy phần mô hình/đánh giá.
- Pipeline xuất JSON có schema ổn định để web đọc; mọi giá trị demo phải được gắn nhãn rõ, không giả làm quan trắc thực.
- Tài liệu hướng dẫn chạy local và workflow để giảng viên tái lập.

## Không mục tiêu
- Không chạy Spark/Hadoop trong Vercel Functions.
- Không cung cấp dự báo tức thời từ trình duyệt; dashboard hiển thị lần chạy batch gần nhất.
- Không cam kết dữ liệu OpenAQ có trạm Hà Nội hoặc cập nhật đúng từng giờ trước khi kiểm chứng nguồn.
- Chưa triển khai thu thập dữ liệu ngoài nếu chưa có xác nhận API/định dạng/khả năng truy cập và chính sách lưu trữ.

## Ràng buộc đã thống nhất
- Frontend: Next.js và Tailwind, deploy Vercel.
- Xử lý: Python, Spark local mode; mô hình học sâu PyTorch.
- Lịch dự kiến: suy luận/cập nhật dự báo theo giờ qua GitHub Actions miễn phí; huấn luyện và đánh giá PyTorch theo lịch riêng hoặc chạy thủ công theo lựa chọn của người dùng. Lịch Actions có thể trễ và phụ thuộc hạn mức nền tảng.
- Một repository chứa frontend, pipeline, workflow và hướng dẫn.
- Kết quả trao đổi qua file JSON nhỏ; dữ liệu lớn và artifact mô hình không commit vào repo. Huấn luyện/đánh giá PyTorch chạy workflow riêng theo lịch hàng tuần và thủ công; workflow lưu model artifact hữu hạn. Workflow hourly tải model artifact hợp lệ gần nhất để inference; nếu không có model, xuất trạng thái `unavailable` và giải thích, không giả tạo dự báo.
- OpenAQ API v3 yêu cầu API key; người dùng chấp nhận tạo key miễn phí và lưu trong GitHub Secrets. Public S3 archive không yêu cầu AWS credentials nhưng dữ liệu trễ khoảng 72 giờ, chỉ phù hợp lịch sử/đối chiếu, không thể coi là dữ liệu online theo giờ.
- Kết quả JSON được commit vào repository; Vercel Git integration rebuild/deploy khi file kết quả đổi. Lưu forecast gần nhất thành công, thêm trạng thái `stale` và thời gian cập nhật gần nhất khi lượt chạy mới thất bại; không ghi đè dữ liệu tốt bằng kết quả lỗi.
- Nếu có nhiều trạm đủ điều kiện, dashboard cho chọn trạm; mỗi record giữ location ID, tên trạm, timezone và đơn vị gốc.

## Các hướng đã cân nhắc
1. **Spark/PyTorch batch bằng GitHub Actions + Next.js trên Vercel (chọn):** miễn phí khởi đầu, tách computation nặng khỏi web, mã tái lập trong một repo. Đổi lại dự báo không chạy khi người dùng bấm nút và lịch Actions không bảo đảm đúng phút.
2. Next.js trên Vercel gọi FastAPI chạy Render: hỗ trợ API trực tiếp nhưng Spark/PyTorch nặng với gói miễn phí, thêm dịch vụ cần vận hành; không chọn.
3. Chạy mọi thứ local: đơn giản và đầy đủ cho trình diễn tại máy, nhưng không có dashboard online khi máy tắt; không chọn làm triển khai chính.

## Thiết kế đề xuất
- Cấu trúc repo gồm `web/` (Next.js App Router, Tailwind), `pipeline/` (Python, Spark, PyTorch), `.github/workflows/` (lịch hourly và trigger thủ công), `data/` (chỉ dữ liệu mẫu nhỏ, được ghi nhãn), và README.
- Dashboard responsive: tiêu đề/địa điểm và thời điểm cập nhật; thẻ dự báo giờ kế tiếp (giá trị, đơn vị, trạng thái nguồn); biểu đồ chuỗi giờ gần đây; bảng so sánh mô hình/sai số; khu vực trạng thái pipeline và chú thích giới hạn dữ liệu. Không dùng dữ liệu bịa dưới dạng kết quả thật.
- Pipeline có bước kiểm tra nguồn và chất lượng dữ liệu, xử lý bằng Spark, tạo đặc trưng theo thời gian, baseline “giờ gần nhất”, mô hình GBT của Spark và LSTM PyTorch chỉ khi dữ liệu đủ điều kiện. Chia train/validation/test theo thời gian, không rò rỉ tương lai; xuất metrics và dự báo cùng metadata nguồn, thời điểm sinh, phạm vi dữ liệu.
- Dữ liệu thật chưa được xác minh. Giai đoạn đầu chỉ tạo schema, UI empty state/fixture được đánh dấu demo và pipeline có thể báo thiếu dữ liệu minh bạch. Không tự dựng chuỗi PM2.5 giả để làm chart có vẻ thật.
- GitHub Actions chạy theo giờ và thủ công; dùng concurrency để tránh chồng job; xác thực JSON trước khi publish. Tài liệu nêu hạn mức, độ trễ lịch và cách chạy local.

## Tiêu chí nghiệm thu
1. `web` cài đặt, lint/build thành công; dashboard responsive và có trạng thái chưa có dữ liệu rõ ràng.
2. UI đọc đúng schema JSON, hiển thị thời gian cập nhật và không biến thiếu dữ liệu thành số 0.
3. Pipeline có lệnh chạy local, unit test cho schema/feature thời gian/chia tập theo thời gian; Spark local mode thực thi được trên dữ liệu kiểm thử nhỏ.
4. Workflow có schedule hourly và manual dispatch, không chạy đồng thời nhiều bản cập nhật; lỗi pipeline không publish kết quả giả.
5. Tài liệu hướng dẫn cấu hình deploy Vercel, secrets (nếu cần), chạy pipeline, và giới hạn tài nguyên miễn phí.

## Quyết định còn mở cho người triển khai
- Nguồn API/Archive OpenAQ cụ thể và phương thức lấy dữ liệu phải được xác minh trước khi bật lịch; không được giả định URL tải trực tiếp.
- Nếu kiểm tra cho thấy dữ liệu không đủ theo giờ/không đủ mẫu, báo cáo rõ và khóa LSTM; không tự thay nguồn hay nội suy để lấp khoảng trống.
- Định nghĩa chính xác đại lượng dự báo là giá trị PM2.5 tại giờ t+1, theo từng trạm có dữ liệu hợp lệ; đơn vị lấy theo metadata nguồn.