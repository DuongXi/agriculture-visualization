# Bản đồ Việt Nam tương tác

Ứng dụng demo Streamlit hiển thị bản đồ và các chỉ số theo tỉnh/thành tại Việt Nam.
Có thể chọn năm, mùa vụ và chỉ tiêu lúa từ các bảng Gold đã được chuẩn hóa,
chọn tỉnh trên bản đồ để xem diện tích, sản lượng, năng suất và điều kiện khí hậu.

Tạo folder rice_yield\Gold và cho datasets từ Drive vào.
Dữ liệu dashboard Gold được nối theo khóa `province_id + year + season_id`:

- `rice_yield/Gold/fact_rice_production.csv`
- `rice_yield/Gold/fact_agroclimate_season.csv`
- `rice_yield/Gold/dim_province.csv`
- `geo/mekong_rice_gold.geojson`
Tab **Hai vùng** hiển thị Đồng bằng sông Cửu Long và Đồng bằng sông Hồng từ file
`geo/vietnam_two_regions.geojson`, theo địa giới hành chính cũ trước sáp nhập 2025.

Bản đồ năng suất lúa mặc định phân loại từng tỉnh so với trung bình năng suất cùng
mùa vụ trong các năm trước (không tính năm đang xem). Có thể chọn cửa sổ từ 1–5 năm;
dưới 90% mức trung bình là kém (đỏ), từ 90–110% là trung bình (vàng), trên 110% là
bội thu (xanh). Khi chưa đủ số năm, ứng dụng dùng các năm có sẵn; năm đầu tiên không
có dữ liệu tham chiếu sẽ hiện màu xám. Năng suất được hiển thị bằng tấn/ha.

Tab **Power BI (tạm)** cho phép dán URL nhúng từ `app.powerbi.com` để xem báo cáo Power BI
ngay trong ứng dụng. Báo cáo phải được chia sẻ với người xem; liên kết **Publish to web**
có thể cho phép bất kỳ ai có liên kết xem báo cáo.

## Chạy ứng dụng

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Dữ liệu trong ứng dụng chỉ mang tính minh họa, không phải dữ liệu ranh giới hành chính.
