# EDA dữ liệu kinh tế lúa gạo – kết quả chính (11/12)

Người thực hiện: Tùng. Dữ liệu: Silver kinh tế (`collect_rr_data/silver/economic/`) + năng suất/diện tích lúa GSO V06.13–14.
Code: `collect_rr_data/scripts/09_eda_economic.py`. Số liệu trích dẫn: `eda_economic_numbers.csv`.

## Hình

| Hình | Nội dung | Kết luận |
|---|---|---|
| fig01 | Độ phủ dữ liệu theo năm | Chỉ chuỗi **toàn quốc/thế giới** phủ 1995–2024. Số liệu theo tỉnh chỉ từ 2010 (thu nhập) hoặc 2018 (GRDP). Giá theo tuần/tháng chỉ có ở ĐBSCL. |
| fig02 | Giá lúa tại ruộng danh nghĩa và thực | Danh nghĩa 1.747 → 8.914 VND/kg (×5,1) nhưng giá thực (giá 2010) chỉ 3.634 → 4.699 (+29%). Đỉnh thực 2008–2011; 2012–2020 giảm dần. |
| fig03 | Chỉ số giá 2010 = 100 | Giá lúa trong nước đi cùng giá gạo Thái 5% quy VND (tương quan thay đổi hằng năm r = 0,71). Phân bón dao động mạnh hơn (r = 0,40), đỉnh 2022. |
| fig04 | kg lúa cần để mua 1 kg urê | Trung vị ~1,0 kg; cao nhất **2,25 kg năm 2022**. Năm 2022 là năm nông dân bất lợi nhất về chi phí phân bón. *(Giá urê thế giới, không phải giá bán lẻ.)* |
| fig05 | Mùa vụ của giá | Giá thấp hơn xu hướng vào tháng thu hoạch. Toàn quốc biên độ nhỏ (±1,7%). **ĐBSCL rõ hơn: thấp nhất tháng 6 (−5,3%), cao nhất tháng 12 (+6,1%).** |
| fig06 | Xuất khẩu: khối lượng, đơn giá | Khối lượng 2,0 → 9,0 triệu tấn (1995–2024). Đơn giá cao kỷ lục 2023–2024 (575 và 627 USD/t). |
| fig07 | Thị trường xuất khẩu 2020–2025 | Philippines chiếm 37–46% khối lượng. Indonesia nổi lên 2023–2024. Châu Phi (Ghana, Côte d'Ivoire) tăng. |
| fig08 | Phân rã doanh thu/ha = giá thực × năng suất | **Biến động doanh thu hằng năm chủ yếu do giá: ~84% (ĐBSH) và ~76% (ĐBSCL).** Độ lệch chuẩn thay đổi hằng năm: giá 8,1%; năng suất 3,3–3,7%. |
| fig09 | Doanh thu mất/được do năng suất lệch xu hướng, theo tỉnh–năm | Mất nặng nhất: **Bến Tre 2016 (−14,2 tr/ha)** và **2020 (−11,1)**, cùng Trà Vinh 2016/2020 (hạn mặn); **Hải Phòng 2024 (−9,3), Hưng Yên 2024 (−5,5)** (bão Yagi); toàn ĐBSH 2017. Đây là cầu nối kinh tế ↔ thời tiết. |
| fig10 | Phản ứng cung: diện tích vs giá năm trước | Gần như không phản ứng (r = 0,27 ĐBSH; 0,15 ĐBSCL). Diện tích do chính sách/đất quyết định, không do giá. |
| fig11 | Kinh tế tỉnh vs lúa (TB 2018–2024) | Tỉnh càng phụ thuộc thu nhập nông-lâm-thủy sản càng có thu nhập thấp (r = −0,80) và tỷ lệ nghèo cao (r = 0,90). ĐBSCL phụ thuộc nông nghiệp **~3×** ĐBSH (21,7% so với 7,6% thu nhập) ở cùng mức năng suất. |

## Gợi ý cho Story #4 (quan hệ kinh tế – năng suất – thời tiết)
1. **Thông điệp chính:** với nông dân, *giá* quyết định thu nhập nhiều hơn *năng suất* (fig08). Nhưng các cú sốc thời tiết cục bộ vẫn gây mất doanh thu lớn ở từng tỉnh (fig09: hạn mặn 2016/2020, bão Yagi 2024).
2. **Độ nhạy theo vùng:** ĐBSCL phụ thuộc lúa/nông nghiệp nhiều hơn, nên cùng một cú sốc giá hoặc thời tiết sẽ ảnh hưởng thu nhập vùng này mạnh hơn (fig11).
3. **Chi phí:** dùng tỷ lệ lúa/urê (fig04) để kể chuyện "năm 2022 giá phân tăng gấp đôi" thay cho chi phí sản xuất ĐBSH (không có số liệu thật).
4. **Cho Gold:** dùng giá theo tháng thu hoạch của từng vụ (fig05) thay vì giá năm. Doanh thu/ha = giá toàn quốc × năng suất tỉnh (bảng `eda_revenue_by_province_year.csv` là bản nháp).

## Lưu ý khi diễn giải
- Giá lúa dùng **một giá toàn quốc** (FAOSTAT) cho mọi tỉnh. Khác biệt doanh thu giữa các tỉnh chỉ đến từ năng suất. Phần "giá giải thích X%" là biến động giá toàn quốc so với biến động năng suất vùng.
- Doanh thu/ha tính theo **ha gieo trồng mỗi vụ** (năng suất cả năm GSO), danh nghĩa (fig09) hoặc thực (fig08). Chưa trừ chi phí.
- Xu hướng năng suất là đường bậc 2 riêng cho từng tỉnh. Hà Nội trước/sau 2008 thay đổi địa giới (nhập Hà Tây), nên ô Hà Nội 2008 cần thận trọng.
- Tương quan theo tháng giữa giá lúa (FAOSTAT) và giá gạo Thái rất yếu (≤ 0,12 với độ trễ 0–3 tháng). Chuỗi tháng FAOSTAT có thể đã được làm mượt, nên chỉ kết luận truyền dẫn giá ở mức năm.
- fig11: tỷ lệ nghèo 2020+ theo chuẩn đa chiều. Số 2024 là sơ bộ. Chỉ 24 tỉnh, không suy ra quan hệ nhân quả.
