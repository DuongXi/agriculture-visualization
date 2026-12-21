# Vietnam Rice Agriculture Visualization

A Streamlit GIS dashboard for exploring rice production across Vietnam, with a focus on the Mekong Delta and Red River Delta. Compare provincial yield, planted area, and production alongside climate, soil, environmental, event, and economic indicators.

The app includes interactive maps, seasonal and time-based views, event checkpoints, and a chart dashboard organized into Data Quality, Mekong Delta, Red River Delta, Economics, and Environmental sections. It uses normalized Gold and Silver datasets in `rice_yield/` and GeoJSON boundaries in `geo/`.

## Run the app

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Results are intended for exploration and decision support; observed associations do not establish causation.
