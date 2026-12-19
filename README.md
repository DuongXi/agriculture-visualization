# Bản đồ Việt Nam tương tác

Ứng dụng demo Streamlit hiển thị bản đồ và các chỉ số theo tỉnh/thành tại Việt Nam.
Có thể chọn năm, mùa vụ và chỉ tiêu lúa từ các bảng Gold đã được chuẩn hóa,
chọn tỉnh trên bản đồ để xem diện tích, sản lượng, năng suất và điều kiện khí hậu.
Ở bộ lọc **Vùng dữ liệu**, có thể chuyển giữa Đồng bằng sông Cửu Long và Đồng bằng
sông Hồng; danh sách mùa vụ tự đổi theo vùng (Đông Xuân/Hè Thu–Thu Đông hoặc
Vụ Xuân/Vụ Mùa). Bản đồ tĩnh và chế độ thời gian đều dùng vùng đang chọn.

Dữ liệu Gold hiện nằm trong `rice_yeild/Data/Gold/`. Các bảng năng suất, khí hậu và
môi trường theo mùa vụ được nối bằng khóa `province_id + year + season_id`; dữ liệu
đất được nối theo `province_id`, còn sự kiện dùng `fact_events.csv` và `dim_events.csv`.
Tab **Hai vùng** hiển thị Đồng bằng sông Cửu Long và Đồng bằng sông Hồng từ file
`geo/vietnam_two_regions.geojson`, theo địa giới hành chính cũ trước sáp nhập 2025.
Trong tab này, chọn lớp **Loại đất** để xem các polygon từ `geo/soilmap.geojson`
được cắt theo ranh giới GeoJSON của hai vùng; di chuột để xem mã và tên loại đất.
Lớp này là bản đồ phân loại tĩnh, không thể hiện thay đổi đất theo năm.

Chế độ **Dịch chuyển theo thời gian** hiển thị checkpoint sự kiện trên thanh thời gian.
Các checkpoint được chọn theo chỉ tiêu: diện tích/sản lượng/năng suất dùng tác động
đến sản xuất lúa, còn giờ nắng/mưa/độ ẩm/nhiệt độ dùng tác động môi trường.
Checkpoint chỉ là bối cảnh để đặt câu hỏi, không chứng minh quan hệ nhân quả.

Tab **Dashboard** hiện có mục **Environmental**, hiển thị các biểu đồ câu chuyện về
năng suất, môi trường, đất, độ mặn và thuốc BVTV. Các mục **Event** và **Economic**
được dành sẵn để bổ sung sau.

## Chạy ứng dụng

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Dữ liệu trong ứng dụng chỉ mang tính minh họa, không phải dữ liệu ranh giới hành chính.
