# Schema chung: năng suất lúa và môi trường

## Mục đích và độ hạt

Schema chuẩn hóa dữ liệu Mekong Rice và các bảng liên quan trong `tmquan/nso-gov-vn` thành dạng dài (long format). Mỗi hàng là **một chỉ số của một địa phương trong một kỳ thời gian, từ một nguồn cụ thể**. Dạng này giữ được khác biệt giữa dữ liệu theo năm, tháng và vụ; có thể pivot thành bảng rộng khi vẽ biểu đồ hoặc tính tương quan.

## Các trường chuẩn

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `province_name` | string | Tên tỉnh/thành đã chuẩn hóa; giữ dấu tiếng Việt, bỏ khoảng trắng thừa và chuẩn hóa cách viết. |
| `year` | integer | Năm thống kê; chuyển `nam` hoặc chiều `Năm` về số nguyên. |
| `period_grain` | category | Độ hạt thời gian: `annual`, `monthly` hoặc `seasonal`. |
| `season` | string, nullable | Vụ lúa nếu có; chuẩn hóa nhãn nhưng giữ đúng phạm vi vụ mà nguồn cung cấp. |
| `month` | integer, nullable | Tháng từ 1–12, chỉ dùng cho dữ liệu tháng. |
| `indicator` | category | Mã chỉ số chuẩn bên dưới. |
| `value` | float, nullable | Giá trị đo lường hoặc giá trị dẫn xuất của chỉ số. Thiếu dữ liệu giữ là null, không đổi thành 0. |
| `unit` | string, nullable | Đơn vị của `value`; lưu đơn vị gốc và chỉ quy đổi sau khi xác minh. |
| `source_dataset` | string | Nguồn dữ liệu, ví dụ `mekong_rice_raw` hoặc `nso_gov_vn`. |
| `source_table_id` | string, nullable | Mã bảng NSO như `V06.17`; để null với trường lấy từ CSV Mekong. |
| `source_field` | string | Tên cột gốc hoặc tên chiều NSO dùng để tạo chỉ số. |

Khóa quan sát đề xuất: `province_name`, `year`, `period_grain`, `season`, `month`, `indicator`, `source_dataset`, `source_table_id`.

## Chỉ số và ánh xạ nguồn

| `indicator` | CSV `raw_mekong_delta_rice.csv` | Bảng NSO liên quan | Đơn vị chuẩn đề xuất |
|---|---|---|---|
| `rice_area` | `dien_tich` | `V06.13`, `V06.16`, `V06.19`, `V06.22` | nghìn ha |
| `rice_production` | `san_luong` | `V06.15`, `V06.18`, `V06.21`, `V06.24` | nghìn tấn |
| `rice_yield` | Không có cột gốc; tính `san_luong / dien_tich` | `V06.14`, `V06.17`, `V06.20`, `V06.23` | tấn/ha |
| `sunshine_hours` | `tổng số giờ nắng` | `V01.06` (năm), `V01.07` (tháng) | giờ |
| `rainfall` | `tổng lượng mưa` | `V01.08` (năm), `V01.09` (tháng) | mm |
| `relative_humidity` | `độ ẩm trung bình` | `V01.11` (năm), `V01.12` (tháng) | % |
| `mean_temperature` | `nhiệt độ trung bình` | `V01.13` (năm), `V01.14` (tháng) | °C |

Trong CSV Mekong, `dien_tich` và `san_luong` lần lượt tính bằng nghìn ha và nghìn tấn; do đó tỷ số của chúng có đơn vị tấn/ha. Các trường môi trường mô tả điều kiện trong vụ mùa theo schema nguồn.

## Quy tắc hợp nhất và lưu ý

- Từ `cells.parquet`, lấy `value` làm giá trị; phân tích JSON trong `dimensions` để lấy địa phương, năm, tháng hoặc vụ. Dùng `table_id` để xác định chỉ số theo bảng NSO.
- Chuẩn hóa tên địa phương trước khi nối. Loại dòng tổng hợp `CẢ NƯỚC` khỏi phân tích cấp tỉnh.
- Dữ liệu Mekong có 780 hàng cho 13 tỉnh, các năm 1995–2024 và hai nhãn vụ: `dong_xuan`, `he_thu-thu_dong`. Không tự tách `he_thu-thu_dong` thành hai vụ.
- Các bảng khí hậu NSO có độ hạt năm hoặc tháng, trong khi CSV Mekong ghi nhận theo vụ. Không nhân bản giá trị khí hậu năm/tháng thành dữ liệu vụ nếu chưa xác định cách tổng hợp phù hợp.
- Metadata đơn vị chi tiết của các bảng NSO không có trong bản dữ liệu cục bộ. Ghi đơn vị gốc vào `unit` và xác minh trước khi quy đổi hoặc so sánh với CSV Mekong.
- Giữ các giá trị thiếu diện tích/sản lượng là null; chỉ tính `rice_yield` khi cả hai giá trị có mặt và diện tích khác 0.
- `processed_mekong_delta_rice.csv` là dữ liệu đã biến đổi (có `mua_vu_encoded`, `nam_offset` và các trường lag/rolling/cross); không dùng thay CSV raw nếu chưa giải mã và xác minh phép biến đổi.

Khi trực quan hóa, pivot các chỉ số thành cột theo `province_name`, `year` và `season` sau khi đã chọn cùng độ hạt, chuẩn hóa đơn vị và xác định rõ nguồn.
