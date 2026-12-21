# Material.docx · Schema reference

The 24 tables below preserve the source field names, types and notes, including spelling errors. Section titles are shortened. A schema describes a target, not evidence that the data exists.

## Silver

### Regional rice (Mekong and RR)

| Field | Type | Notes |
| --- | --- | --- |
| year_season (PK) | string / varchar |  |
| year | int | Năm thống kê |
| season_id (FK) | string / varchar |  |
| province_id (FK) | string / varchar | ID Tỉnh/thành |
| area | float | diện tích Planted area (Thousand hectares) |
| yield | float | sản lượng (nghìn tấn) Harvested rice production (Thousand tons) |
| relative_yield | float | san luong / dien tich |
| sunshine_hours | float | tổng số giờ nắng, Total sunshine hours during the crop season |
| rainfall | float | tổng lượng mưa, Total accumulated rainfall during the crop season (mm) |
| relative_humidity | float | độ ẩm trung bình, Average air humidity (%) |
| mean_temperature | float | nhiệt độ trung bình °C |
| source_dataset | string / varchar | Nguồn dữ liệu, ví dụ mekong_rice_raw hoặc nso_gov_vn. |

### NASA daily weather

| Field | Type | Notes |
| --- | --- | --- |
| time (PK) | SAS | Thời gian thống kê |
| province_id (FK) | string / varchar | Id tỉnh thành |
| latitude | float | kinh độ |
| longitude | float | vĩ độ |
| solar_irradiance | SAS |  |
| avg_temp | SAS |  |
| max_temp | SAS |  |
| min_temp | SAS |  |
| relative_humidity | SAS |  |
| corrected_percipitation | SAS |  |
| root_zone_soil_wetness | SAS |  |

### Province

| Field | Type | Notes |
| --- | --- | --- |
| province_id (PK) | string / varchar |  |
| province_name | string / varchar |  |
| latitude | float | kinh độ |
| longitude | float | vĩ độ |
| active | boolean | pre-consoliation provinces are marked false |

### Season

| Field | Type | Notes |
| --- | --- | --- |
| seaon_id (PK) | string / varchar | s1, s2, s3, s4 |
| season_name | string / varchar | different between Mekong and RR:dong_xuanhe_thu-thu_dongvu_xuanvu_mua |
| season_region | string / varchar | Mekong or RR |
| month_plant | int | tháng đầu xuống giống / gieo cấy |
| month_harvest | int | tháng cuối thu hoạch |

### Regional environment

| Field | Type | Notes |
| --- | --- | --- |
| province_name -> province_id (FK) | string / varchar | Possible values / unit |
| year | int |  |
| period_grain | string / varchar | annual / monthly / seasonal |
| season_id (FK) | string / varchar | only if period_grain = seasonal |
| month | float -> int | only if period_grain = monthly |
| climatic_water_deficit | float | mm |
| consecutive_dry_days | float -> int | ngày -> days |
| heat_stress_days | float -> int | ngày -> days |
| reference_et0 | float | mm |
| root_zone_soil_wetness | float | fraction |
| soil_moisture_rootzone | float | m3/m3 |
| soil_moisture_surface | float | m3/m3 |
| solar_radiation_total | float | MJ/m2 |
| surface_soil_wetness | float | fraction |
| vpd_max | float | kPa |

### National environment

| Field | Type | Notes |
| --- | --- | --- |
| year | int | unit |
| period | float | annual / monthly |
| month | int | 1 -> 12, only if period = monthly |
| agri_water_withdrawal | int / bigint | m3 / year |
| agri_water_withdrawal_share | float | % |
| fertilizer_usage | float | kg / ha |
| nitrogen_usage | float | kg / ha |
| pesticide_usage | float | kg / ha |
| phosphorus_usage | float | kg / ha |
| potassium_usage | float | kg / ha |
| rice_export_price_usd | float | USD / ton |
| dap_price_usd | float | USD / ton |
| potash_price_usd | float | USD / ton |
| urea_price_usd | float | USD / ton |
| source | string / varchar |  |

### Soil map

| Field | Type | Notes |
| --- | --- | --- |
| gid (PK) | int | same as original in Bronze |
| province_id (FK) | string / varchar |  |
| Type | string / varchar |  |
| domsoil | string / varchar |  |
| faosoil | string / varchar |  |
| centroid_lat | float |  |
| centroid_lon | float |  |
| distance_km | float | distance (km) from WGS84 coordinates |

### Provincial economy

| Field | Type | Notes |
| --- | --- | --- |
| province_id (FK) | string / varchar |  |
| year | int |  |
| period | string / varchar | annual / monthly |
| month | int | only if period = monthly |
| grdp_growth_index_prev_year_100 | float | index (previous year=100), 2010 constant prices |
| grdp_per_capita_mvnd | float | million VND/person/year |
| income_per_capita_month_kvnd_agri_forestry_fishery | float | thousand VND/person/month |
| income_per_capita_month_kvnd_non_agri | float | thousand VND/person/month |
| income_per_capita_month_kvnd_other | float | thousand VND/person/month |
| income_per_capita_month_kvnd_total | float | thousand VND/person/month |
| income_per_capita_month_kvnd_wage_salary | float | thousand VND/person/month |
| income_per_worker_month_kvnd | float | thousand VND/person/month |
| labour_productivity_mvnd_per_worker | float | million VND/worker/year |
| poverty_rate_pct | float | % of households |
| missing_reason | string / varchar | not_collected / admin_change |
| data_status | string / varchar | final / preliminary / estimate |
| source | string / varchar |  |
| note | string / varchar |  |

### Exchange rates

| Field | Type | Notes |
| --- | --- | --- |
| year | int |  |
| inflation_pct | float | % |
| vnd_per_usd | float | VND/USD |
| missing_reason | string / varchar | not_collected / admin_change |
| data_status | string / varchar | final / preliminary / estimate |
| source | string / varchar |  |
| note | string / varchar |  |

### National economy

| Field | Type | Notes |
| --- | --- | --- |
| year | int |  |
| agri_gdp_share_pct | float | % of GDP |
| agri_input_price_index_prev_year_100 | float | index (previous year=100) |
| annual_crop_ppi_2010_100 | float | index (2010=100) |
| annual_crop_ppi_prev_year_100 | float | index (previous year=100) |
| cpi_2010_100 | float | index (2010=100) |
| cpi_food_grains_prev_year_100 | float | index (previous year=100) |
| cpi_prev_year_100 | float | index (previous year=100) |
| paddy_farmgate_real_vnd_kg_2010 | float | VND/kg (2010 prices) |
| paddy_farmgate_vnd_kg | float | VND/kg |
| paddy_farmgate_usd_t | float | USD/t |
| paddy_producer_price_index_2014_2016 | float | index (2014-2016=100) |
| missing_reason | string / varchar | not_collected / admin_change |
| data_status | string / varchar | final / preliminary / estimate |
| source | string / varchar |  |
| note | string / varchar |  |

### Trade

| Field | Type | Notes |
| --- | --- | --- |
| year | int |  |
| fertilizer_import_qty_kt_gso | float | thousand t |
| fertilizer_import_value_musd_gso | float | million USD |
| crude_oil_world_usd_bbl | float | USD/bbl |
| dap_world_usd_t | float | USD/ton |
| rice_export_fob_value_musd_vfa | float | million USD (FOB) |
| rice_export_price_index_usd_prev_year_100 | float | index (previous year=100) |
| rice_export_qty_kt_gso | float | thousand t |
| rice_export_qty_kt_milled_eq_faostat | float | thousand t (milled equivalent, all rice items) |
| rice_export_qty_kt_vfa | float | thousand t |
| rice_export_value_musd_gso | float | million USD |
| rice_export_value_musd_milled_eq_faostat | float | million USD |
| rice_import_qty_kt_milled_eq_faostat | float | thousand t (milled equivalent) |
| rice_import_value_musd_faostat | float | million USD |
| rice_milled_export_qty_kt_faostat | float | thousand t |
| rice_milled_export_value_musd_faostat | float | million USD |
| rice_thai_a1_broken_fob_usd_t | float | USD/t |
| rice25_thai_fob_usd_t | float | USD/t |
| rice5_thai_fob_usd_t | float | USD/t |
| rice5_viet_fob_usd_t | float | USD/t |
| urea_import_qty_kt_gso | float | thousand t |
| usda_rice_consumption_kt | float | thousand t (milled) |
| usda_rice_ending_stocks_kt | float | thousand t (milled) |
| usda_rice_imports_kt | float | thousand t (milled) |
| usda_rice_exports_kt | float | thousand t (milled) |
| usda_rice_milled_production_kt | float | thousand t (milled) |
| missing_reason | string / varchar | not_collected / admin_change |
| data_status | string / varchar | final / preliminary / estimate |
| source | string / varchar |  |
| note | string / varchar |  |

### Events

| Field | Type | Notes |
| --- | --- | --- |
| event_id (PK) | string / varchar | HAZ = hazards & disastersEPI = epidemicsPOL = policy changes CROP = crop changesADM = admin & provincial changesTRD = trade changes |
| event_name | string / varchar | event / policy / disaster / pandemic name |
| affected_provinces | string / varchar | list of province_id, national if all |
| affected_regions | string / varchar | list of regions affected, national if all |
| issue_year | int | start year of policy |
| end_year | int | end year of policy |
| eff_month | int | effective month |
| domain | string / varchar | simplified domain + sub categories |
| impact_rice_prod | string / varchar | includes rice production changes and crop shifts |
| impact_economic | string / varchar | includes trades & economical impact |
| impact_environment | string / varchar |  |
| source_org | string / varchar |  |
| source_url | string / varchar |  |

### SoilGrids

| Field | Type | Unit | Notes |
| --- | --- | --- | --- |
| province_id | string | slug | Khóa chính chuẩn Silver v2 (10/12–14/12): an_giang, bac_ninh, ha_noi... |
| province_name | string | văn bản | Tên tỉnh/thành tiếng Việt chuẩn (An Giang, Bắc Ninh, Hà Nội...) |
| province_code | int64 | mã GSO | Mã tỉnh cũ theo Provinces_legacy.xlsx (1..37 ĐBSH; 80..96 ĐBSCL) |
| region | string | mã vùng | RRD (11 tỉnh ĐBSH) hoặc MRD (13 tỉnh ĐBSCL) |
| latitude, longitude | float64 | độ (°) | Tọa độ tâm tỉnh (lat: 9.280–21.230; lon: 105.1259–106.6200) |
| n_pixels_250m | int64 | pixel | Tổng số pixel ~250 m trong ranh giới tỉnh (13,212 – 96,356) |
| n_valid_soil_pixels | int64 | pixel | Số pixel có giá trị đất hợp lệ > 0 (11,628 – 92,229) |
| valid_pixel_pct | float64 | % | Tỷ lệ pixel đất hợp lệ trên toàn tỉnh (76.50% – 98.97%) |
| cropland_share_pct | float64 | % | Tỷ lệ đất trồng trọt ESA WorldCover 2021 class 40 (6.00% – 73.70%) |
| phh2o_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | pH | Độ chua đất H2O ở 4 mức sâu (0-5, 5-15, 15-30, 0-30cm) × 2 mặt nạ (all, cropland). 0–30 cm cropland: 5.538 – 6.369 |
| soc_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | g/kg | Cacbon hữu cơ đất ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 16.611 – 39.240 |
| clay_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | % | Hàm lượng sét ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 31.596 – 41.321 |
| sand_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | % | Hàm lượng cát ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 19.674 – 29.924 |
| nitrogen_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | g/kg | Nitơ tổng ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 1.711 – 3.461 |
| cec_<độ_sâu>_<mặt_nạ> (8 cột) | float64 | cmol(c)/kg | Dung tích trao đổi cation ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 15.984 – 24.230 |
| source_dataset | string | - | Giá trị cố định: soilgrids_v2 (khớp dim_source trong Gold Schema) |
| cropland_mask_source | string | - | Giá trị cố định: esa_worldcover_2021_v200_class40 |

## Gold

### dim_province

| Field | Type | Notes |
| --- | --- | --- |
| province_id (PK) | string / varchar | ID tỉnh/thành ( |
| province_name | string / varchar | Tên tỉnh |
| latitude | float | Vĩ độ (vietnam_provinces_WGS84) |
| longitude | float | Kinh độ (vietnam_provinces_WGS84) |
| region | string / varchar | RR / Mekong |
| active | boolean | false cho tỉnh trước sáp nhập (như Silver) |
| valid_from | date | Ngày tỉnh bắt đầu tồn tại với địa giới này |
| valid_to | date | Ngày hết hiệu lực; để trống nếu còn hiệu lực |

### dim_season

| Field | Type | Notes |
| --- | --- | --- |
| season_id (PK) | string / varchar | Mã vụ (theo Season table Silver) |
| season_name | string / varchar | Tên vụ (theo Season table Silver) |
| season_region | string / varchar | Mekong / RR |
| month_plant | int | Tháng đầu xuống giống / gieo cấy |
| month_harvest | int | Tháng cuối thu hoạch |
| window_start_month | int | Tháng đầu của khung tính thời tiết (mục 3.2) |
| window_end_month | int | Tháng cuối của khung tính thời tiết |
| crosses_year | boolean | true nếu khung bắt đầu từ năm trước (Đông Xuân ĐBSCL) |

### gold_rice_production

| Field | Type | Notes |
| --- | --- | --- |
| province_id (PK, FK) | string / varchar | ID tỉnh/thành, tham chiếu dim_province |
| year (PK) | int | Năm thu hoạch (1995 – 2024) |
| season_id (PK, FK) | string / varchar | Mã vụ, tham chiếu dim_season |
| region | string / varchar | RRD hoặc MRD |
| year_season | string / varchar | Giữ từ Silver, không làm khóa |
| area_kha | float | Diện tích gieo trồng (nghìn ha). Silver: area |
| production_kt | float | Sản lượng lúa (nghìn tấn). Silver: yield |
| yield_qt_ha | float | Năng suất (tạ/ha) = relative_yield × 10 |
| is_extreme | boolean | true nếu năng suất ngoài 10–90 tạ/ha (giữ giá trị) |

### Regional environment

| Field | Type | Notes |
| --- | --- | --- |
| province_name -> province_id (FK) | string / varchar | Possible values / unit |
| year | int |  |
| period_grain | string / varchar | annual / monthly / seasonal |
| season_id (FK) | string / varchar | only if period_grain = seasonal |
| month | float -> int | only if period_grain = monthly |
| climatic_water_deficit_mm | float | mm |
| consecutive_dry_days | float -> int | ngày -> days |
| heat_stress_days | float -> int | ngày -> days |
| reference_et0_mm | float | mm |
| root_zone_soil_wetness_rate | float | fraction |
| soil_moisture_rootzone_m3_m3 | float | m3/m3 |
| soil_moisture_surface_m3_m3 | float | m3/m3 |
| solar_radiation_total_mj_m2 | float | MJ/m2 |
| surface_soil_wetness_rate | float | fraction |
| vpd_max_kpa | float | kPa |

### gold_agroclimate_season

| Field | Type | Notes |
| --- | --- | --- |
| province_id (PK, FK) | string / varchar | ID tỉnh/thành, tham chiếu dim_province |
| year (PK) | int | Năm thu hoạch (1995 – 2024) |
| season_id (PK, FK) | string / varchar | Mã vụ, tham chiếu dim_season |
| t2m_mean_c | float | Nhiệt độ trung bình (°C). NASA: avg_temp |
| t2m_max_c | float | Nhiệt độ cực đại trung bình (°C). NASA: max_temp |
| t2m_min_c | float | Nhiệt độ cực tiểu trung bình (°C). NASA: min_temp |
| rainfall_mm | float | Tổng lượng mưa trong vụ (mm). NASA: corrected_percipitation |
| rainfall_mm_day | float | Lượng mưa trung bình (mm/ngày) |
| rh_pct | float | Độ ẩm không khí trung bình (%). NASA: relative_humidity |
| sunshine_hours | float | Tổng số giờ nắng trong vụ (giờ). Từ bảng lúa Silver |
| rainfall_mm_silver | float | 3 cột thời tiết còn lại của bảng lúa Silver, giữ để đối chiếu với NASA (U10), dữ liệu này từ Open-mêteo (mekong) |
| rh_pct_silver | float |  |
| t2m_mean_c_silver | float |  |

### gold_economic_year

| Field | Type | Notes |
| --- | --- | --- |
| year (PK) | int | Năm (1995–2024) |
| paddy_farmgate_vnd_kg | float | Giá lúa tại ruộng toàn quốc (VND/kg); FAOSTAT, có từ 2000. 1995–1999: missing_reason = not_collected |
| paddy_farmgate_real_vnd_kg_2010 | float | Giá lúa thực, giá năm 2010 (VND/kg) = paddy_farmgate_vnd_kg / cpi_2010_100 × 100 |
| rice5_viet_fob_usd_t | float | Giá gạo xuất khẩu Việt Nam 5% tấm (USD/tấn); World Bank Pink Sheet |
| rice5_viet_is_imputed | boolean | true cho 1995–2003 và 2005–2009 (nguồn không có), bù bằng rice5_thai_fob_usd_t × 0,93 |
| rice5_thai_fob_usd_t | float | Giá gạo xuất khẩu Thái Lan 5% tấm (USD/tấn); giá tham chiếu thế giới |
| urea_world_usd_t | float | Giá urê thế giới (USD/tấn); Pink Sheet, không phải giá bán lẻ trong nước |
| urea_paddy_ratio | float | Số kg lúa cần bán để mua 1 kg urê = urea_world_usd_t × vnd_per_usd / 1000 / paddy_farmgate_vnd_kg. Dùng thay chi phí sản xuất (không có số liệu) |
| vnd_per_usd | float | Tỷ giá (VND/USD); World Bank WDI |
| cpi_2010_100 | float | Chỉ số giá tiêu dùng (2010 = 100); World Bank WDI |
| rice_export_qty_kt | float | Lượng gạo xuất khẩu (nghìn tấn); GSO. Năm 2016 lấy số VFA vì số GSO trùng năm 2015 (Silver gắn suspect) |
| rice_export_value_musd | float | Kim ngạch xuất khẩu gạo (triệu USD); GSO từ 2010, VFA 1995–2009 |
| export_unit_value_usd_t | float | Đơn giá xuất khẩu bình quân = rice_export_value_musd / rice_export_qty_kt × 1000 (USD/tấn) |

### gold_economic_province_year

| Field | Type | Notes |
| --- | --- | --- |
| province_id (PK, FK) | string / varchar | ID tỉnh, tham chiếu dim_province. Silver ghi province_name; ánh xạ tên → province_id như các bảng khác |
| year (PK) | int | Năm (2006–2025, tùy cột; GSO không công bố mọi năm) |
| region | string / varchar | RRD hoặc MRD |
| income_per_capita_month_kvnd | float | Thu nhập bình quân đầu người một tháng (nghìn VND); GSO V14.28. Có 2010, 2012, 2014, 2016, 2018–2025 |
| income_agri_share_pct | float | % thu nhập từ nông, lâm, thủy sản = nguồn nông-lâm-thủy sản / tổng thu nhập × 100 (%) |
| poverty_rate_pct | float | Tỷ lệ hộ nghèo (%); GSO V14.47. Có 2006, 2008, 2010, 2012–2016, 2020–2025 |
| poverty_standard | string / varchar | Chuẩn nghèo: 2006-2010 (đến 2008), 2011-2015 (2010–2016), đa chiều (từ 2020). Không so sánh trực tiếp giữa các chuẩn |
| grdp_per_capita_mvnd | float | GRDP bình quân đầu người (triệu VND/năm); GSO V03.12, 2018–2025 |
| rice_revenue_mvnd_ha | float | Doanh thu lúa trên 1 ha gieo trồng (triệu VND/ha) = năng suất cả năm (tạ/ha, gold_rice_production) × 100 × paddy_farmgate_vnd_kg / 10⁶. Dùng một giá toàn quốc cho mọi tỉnh |
| rice_revenue_total_bn_vnd | float | Tổng doanh thu lúa của tỉnh trong năm (tỷ VND) = sản lượng lúa cả năm (tấn, gold_rice_production) × paddy_farmgate_vnd_kg / 10⁶. Doanh thu gộp, chưa trừ chi phí; một giá toàn quốc cho mọi tỉnh |

### Event coverage

| Field | Type | Notes |
| --- | --- | --- |
| issue_year | int | start year of policy, main order |
| end_year | int | end year of policy |
| eff_month | int | effective month |
| affected_id | string / varchar | each row a province_id, national explode to every province_id available on the dim_province |
| event_id | string / varchar | HAZ = hazards & disastersEPI = epidemicsPOL = policy changes CROP = crop changesADM = admin & provincial changesTRD = trade changes |

### dim_events

| Field | Type | Notes |
| --- | --- | --- |
| event_id (PK) | string / varchar | HAZ = hazards & disastersEPI = epidemicsPOL = policy changes CROP = crop changesADM = admin & provincial changesTRD = trade changes |
| event_name | string / varchar | event / policy / disaster / pandemic name |
| domain | string / varchar | simplified domain + sub categories |
| impact_rice_prod | string / varchar | includes rice production changes and crop shifts |
| impact_economic | string / varchar | includes trades & economical impact |
| impact_environment | string / varchar |  |

### SoilGrids

| Field | Type | Unit | Notes |
| --- | --- | --- | --- |
| province_id | string |  | Khóa chính chuẩn Silver v2 (10/12–14/12): an_giang, bac_ninh, ha_noi... |
| cropland_share_pct | float | % | Tỷ lệ đất trồng trọt ESA WorldCover 2021 class 40 (6.00% – 73.70%) |
| phh2o_<độ_sâu>_<mặt_nạ>_pH(8 cột) | float | pH | Độ chua đất H2O ở 4 mức sâu (0-5, 5-15, 15-30, 0-30cm) × 2 mặt nạ (all, cropland). 0–30 cm cropland: 5.538 – 6.369 |
| soc_<độ_sâu>_<mặt_nạ>_g_kg (8 cột) | float | g/kg | Cacbon hữu cơ đất ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 16.611 – 39.240 |
| clay_<độ_sâu>_<mặt_nạ>_pct (8 cột) | float | % | Hàm lượng sét ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 31.596 – 41.321 |
| sand_<độ_sâu>_<mặt_nạ>_pct(8 cột) | float | % | Hàm lượng cát ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 19.674 – 29.924 |
| nitrogen_<độ_sâu>_<mặt_nạ>_g_kg (8 cột) | float | g/kg | Nitơ tổng ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 1.711 – 3.461 |
| cec_<độ_sâu>_<mặt_nạ>_cmol_kg (8 cột) | float | cmol(c)/kg | Dung tích trao đổi cation ở 4 mức sâu × 2 mặt nạ. 0–30 cm cropland: 15.984 – 24.230 |

### Soil map

| Field | Type | Notes |
| --- | --- | --- |
| gid (PK) | int | same as original in Bronze |
| province_id (FK) | string / varchar |  |
| Type | string / varchar |  |
| centroid_lat | float |  |
| centroid_lon | float |  |
| distance_km | float | distance (km) from WGS84 coordinates |
