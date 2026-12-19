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

## Dàn ý câu chuyện dữ liệu: lúa, khí hậu và đất

### Câu hỏi trung tâm

Năng suất lúa ở Đồng bằng sông Cửu Long và Đồng bằng sông Hồng đã thay đổi ra sao
trong giai đoạn 1995–2024, và sự khác nhau về mùa vụ, điều kiện môi trường và nền
đất cung cấp bối cảnh gì cho những thay đổi đó?

### Mạch kể đề xuất

1. **Bức tranh năng suất qua thời gian** — Mở đầu bằng xu hướng năng suất, diện tích
   và sản lượng theo năm; so sánh hai vùng nhưng giữ riêng từng mùa vụ. Các giá trị
   năng suất trung bình theo tỉnh-mùa vụ có sẵn cho Mekong tăng từ 44,04 tạ/ha năm
   1995 lên 63,26 năm 2024; Đồng bằng sông Hồng tăng từ 39,98 lên 56,65 tạ/ha.
   Đây là trung bình các dòng có dữ liệu, không phải trung bình gia quyền theo diện
   tích, và số dòng hợp lệ có thể khác nhau.
2. **Khí hậu thay đổi theo mùa vụ** — Đặt năng suất cạnh nhiệt độ, mưa, độ ẩm,
   số ngày khô liên tiếp và độ ẩm đất vùng rễ. Dùng lịch mùa vụ (`dim_season.csv`)
   để giải thích rằng hai mùa khác nhau về thời điểm gieo-gặt; tránh gộp mùa vụ thành
   một quan sát khí hậu duy nhất cho cả năm.
3. **Nhìn gần hơn vào áp lực môi trường** — Dùng các chỉ số trong
   `fact_environmental.csv` như thiếu hụt nước khí hậu, ngày stress nhiệt,
   ET0, độ ẩm đất vùng rễ/bề mặt và VPD để tìm các tỉnh-mùa vụ đáng chú ý.
   Hãy trình bày đây là những điều kiện đi kèm với năng suất, không phải bằng chứng
   rằng một chỉ số đơn lẻ gây ra thay đổi năng suất.
4. **Nền đất tạo bối cảnh không gian** — So sánh pH, carbon hữu cơ đất (SOC),
   hàm lượng sét/cát và CEC từ `fact_soilgrid.csv`. Đây là thuộc tính tổng hợp theo
   tỉnh, không phải chuỗi biến động hằng năm; có thể dùng để phân nhóm hoặc chú giải
   khác biệt không gian, không nên diễn giải như phép đo đất tại từng thửa ruộng.
5. **Kết nối với sự kiện và đặt câu hỏi tiếp** — Đặt các mốc trong
   `fact_events.csv` cạnh chuỗi năng suất và môi trường, sau đó chọn một vài tỉnh /
   mùa vụ để xem xét sâu hơn. Sự kiện chỉ giúp tạo giả thuyết và bối cảnh; không
   chứng minh tác động nếu chưa kiểm tra nguồn, phạm vi ảnh hưởng và các yếu tố khác.

### Những câu chuyện cụ thể từ dữ liệu hiện có

1. **Mùa khô và mùa mưa tạo ra hai bối cảnh canh tác khác nhau ở Mekong.**
   Trong giai đoạn 1995–2024, vụ Đông Xuân (`s1`) có trung bình 13,78 ngày khô
   liên tiếp và chỉ số thiếu hụt nước khí hậu 58,73; vụ Hè Thu–Thu Đông (`s2`)
   tương ứng là 2,88 ngày và -119,44. Năng suất trung bình các dòng tỉnh-vụ có dữ
   liệu cũng khác nhau: 60,06 so với 46,54 tạ/ha. Hãy kể đây là sự khác nhau đồng
   thời giữa lịch mùa vụ, điều kiện môi trường và năng suất, không kết luận khô hạn
   làm năng suất cao hơn/thấp hơn: hai vụ diễn ra vào thời điểm khác nhau và còn có
   nhiều yếu tố canh tác khác. **Biểu đồ:** hai panel theo mùa vụ, mỗi panel có
   đường năng suất và các đường/heatmap ngày khô, thiếu hụt nước.
2. **Cú sốc Đông Xuân 2015–2016: tín hiệu stress xuất hiện cùng lúc với một mốc
   năng suất giảm.** Trung bình năng suất Đông Xuân Mekong giảm từ 70,07 tạ/ha năm
   2015 xuống 58,79 năm 2016 (−16,1%; 12 tỉnh có dữ liệu mỗi năm). Ở vụ `s1`
   năm 2015, trung bình số ngày khô liên tiếp là 19,46, thiếu hụt nước khí hậu
   90,48 và độ ẩm vùng rễ 0,63. Năm 2016, các chỉ số tương ứng là 7,83, −6,19 và
   0,77. Dữ liệu mặn tại hai trạm trong `Data/Bronze/MekongSalinity/Max. salinity.csv`
   đạt cực đại năm 2016: 14,6 g/l ở Trà Vinh và 16,5 g/l ở Cầu Quan. Mốc sự kiện
   HAZ-2015-01 mô tả hạn hán/xâm nhập mặn 2015–2016, nhưng số đo hai trạm không
   đại diện toàn vùng và sự trùng thời gian không tự chứng minh nguyên nhân của
   biến động năng suất. **Biểu đồ:** đường năng suất Đông Xuân 1995–2024, đánh dấu
   2015–2016; bên dưới đặt các chỉ số stress và hai đường mặn theo năm tại trạm.
3. **Hai đồng bằng có hồ sơ đất canh tác khác nhau, nhưng không nên gán một hồ sơ
   đất là “tốt hơn”.** Trung bình 24 tỉnh trong `fact_soilgrid.csv`, lớp 0–30 cm
   trên đất cropland, cho Mekong pH 5,91, SOC 30,99 g/kg, sét 38,47% và CEC
   21,84 cmol/kg; Đồng bằng sông Hồng lần lượt là 6,06, 20,31 g/kg, 34,84% và
   16,63 cmol/kg. Đây là khác biệt không gian trong ước tính đất, không phải chuỗi
   biến động theo thời gian hay phép đo mọi thửa ruộng. **Biểu đồ:** dumbbell plot
   so sánh hai vùng theo chỉ tiêu (mỗi chỉ tiêu một thang phù hợp), kèm bản đồ lớp
   0–30 cm và tooltip tỉnh.
4. **Dải đất ven biển là nơi đặt câu hỏi về mặn và chuyển đổi hệ thống lúa.**
   Bản đồ `geo/soilmap.geojson` có 7 mã đất giao với vùng Mekong, trong đó có `Jt`
   (Thionic Fluvisols) và `Ge` (Eutric Gleysols); dữ liệu mặn theo trạm cho thấy
   cực đại 2016 ở Trà Vinh/Cầu Quan như trên. Có thể đặt lớp đất cạnh các trạm,
   tỉnh ven biển và mốc HAZ-2015-01/CROP-2000-01 để khảo sát vùng cần quan tâm.
   Không diễn giải `Jt` như một phép đo độ mặn hiện tại: bản đồ loại đất là tĩnh,
   còn số đo mặn chỉ ở điểm trạm và theo năm.
5. **Áp lực thuốc BVTV tăng ở cấp quốc gia, nhưng chưa thể quy về vùng lúa cụ thể.**
   `Data/Silver/Environment/env_national_silver.csv` ghi `pesticide_usage` tăng
   từ 3,69 kg/ha năm 1995 lên 13,9 kg/ha năm 2024. Đây là chuỗi tổng hợp Việt Nam,
   không tách Mekong/Đồng bằng sông Hồng hay riêng cây lúa; dùng làm bối cảnh quốc
   gia, không ghép trực tiếp thành chỉ số tỉnh-vụ hoặc kết luận về ô nhiễm địa phương.

### Biểu đồ phù hợp

- **Biểu đồ đường nhiều chuỗi hoặc small multiples:** năng suất theo năm, chia vùng
  và mùa vụ; thêm diện tích/sản lượng ở biểu đồ riêng để tránh lẫn đơn vị.
- **Bản đồ choropleth theo năm-mùa vụ:** tô màu năng suất hoặc một chỉ số khí hậu;
  dùng cùng thang màu khi so sánh hai vùng hoặc các năm.
- **Heatmap tỉnh × năm:** phát hiện nơi/năm có năng suất hoặc stress môi trường nổi
  bật; cho phép lọc mùa vụ.
- **Scatter plot có đường xu hướng:** năng suất với thiếu hụt nước, ngày khô,
  stress nhiệt hoặc độ ẩm đất; màu theo mùa vụ/vùng và hiển thị số quan sát. Dùng
  tương quan như thăm dò, không diễn giải nhân quả.
- **Scatter plot hoặc biểu đồ xếp hạng nền đất:** pH/SOC/hàm lượng sét theo tỉnh,
  đặt cạnh năng suất trung bình nhiều năm để khám phá khác biệt; ghi rõ đây là so
  sánh sinh thái ở cấp tỉnh.
- **Timeline sự kiện:** đánh dấu khoảng thời gian `issue_year`–`end_year`, phân
  loại theo `domain`, và chỉ nối sự kiện với tỉnh sau khi chuẩn hóa địa danh/khóa.

### Phạm vi và giới hạn dữ liệu cần nêu

- Fact năng suất có 13 tỉnh Mekong và 11 tỉnh Đồng bằng sông Hồng trong 1995–2024;
  một số dòng thiếu năng suất, diện tích hoặc sản lượng. Thiếu dữ liệu không đồng
  nghĩa với không trồng lúa.
- Khí hậu/môi trường có thể có độ phủ khác năng suất. Phân tích so sánh nên dùng
  giao các khóa tỉnh-năm-mùa vụ có dữ liệu và công bố số quan sát sau khi ghép.
- `fact_soilgrid.csv` có 24 bản ghi tỉnh và các thuộc tính đất tổng hợp; trường
  `cropland_share_pct` hiện để trống. `fact_soil_type.csv` là các điểm/loại đất gần
  tỉnh (một số điểm cách tâm tỉnh khá xa), không phải bản đồ thành phần đất đầy đủ.
- `fact_events.csv` có các định danh địa phương qua nhiều thời kỳ hành chính.
  Chỉ một phần định danh khớp trực tiếp với `dim_province.csv`; cần crosswalk phù
  hợp và xem xét khoảng thời gian tác động trước khi kết hợp với chuỗi tỉnh hiện tại.
- Tương quan giữa năng suất, khí hậu và đất có thể bị ảnh hưởng bởi giống, thủy lợi,
  phân bón, sâu bệnh, thay đổi sử dụng đất, chính sách và ranh giới thống kê. Tránh
  khẳng định nguyên nhân từ biểu đồ mô tả.

## Chạy ứng dụng

Tạo báo cáo HTML tương tác cho các câu chuyện về năng suất, môi trường, đất, độ mặn
và thuốc BVTV:

```powershell
python enviromental_issue.py
```

Mặc định báo cáo được lưu thành `environmental_stories.html` ở thư mục dự án. Ví dụ,
có thể chọn vị trí khác bằng `python enviromental_issue.py --output report.html`.

Chạy dashboard Streamlit:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Dữ liệu trong ứng dụng chỉ mang tính minh họa, không phải dữ liệu ranh giới hành chính.
