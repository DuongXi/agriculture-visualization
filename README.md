# Bản đồ Việt Nam tương tác

Ứng dụng demo Streamlit hiển thị bản đồ và các chỉ số theo tỉnh/thành tại Việt Nam.
Có thể chọn năm, mùa vụ và chỉ tiêu lúa từ `rice_yeild/Data/Silver/mekong_rice.csv`,
chọn tỉnh trên bản đồ để xem diện tích, sản lượng, năng suất và điều kiện khí hậu.
Tab **Hai vùng** hiển thị Đồng bằng sông Cửu Long và Đồng bằng sông Hồng từ file
`geo/vietnam_two_regions.geojson`, theo địa giới hành chính cũ trước sáp nhập 2025.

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
