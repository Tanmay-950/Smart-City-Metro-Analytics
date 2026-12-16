# METRO SHANGHAI — Urban Mobility & Transit Intelligence

A multi-page urban transportation intelligence platform built with Python, Streamlit, Plotly, Pandas, and Scikit-Learn on the **MetroFlow** Shanghai Metro dataset (*Sun et al., Scientific Data, 2025*), covering 302 stations across 14 metro lines and 57 interchange hubs at 10-minute intervals (May–August 2017).

## Platform Modules

- **Metro Control Centre (`Overview`)**: Midnight-navy hero with animated SVG network topology derived from real `stationInfo.csv` coordinates and track connections, network snapshot KPIs, interactive metro map, passenger movement flow diagram, platform explorer, and computed insights.
- **Network Explorer**: Interactive Dark/Light transit map with real track edges, line & hub filtering, station search, station dossier side panel, animated hourly playback, and line-level distribution analytics.
- **Passenger Analytics**: 9 interactive Plotly visualizations (time series, station rankings, line comparison, peak vs. off-peak bands, hourly curves, weekday box/bar distributions, binned histograms, multi-station comparisons, weekday × hour heatmaps), synchronized global filters, and filtered CSV exports.
- **Station Intelligence**: Searchable single-station dossier (inflow, outflow, trip purpose, peak hour, peer comparisons) plus multi-station side-by-side comparison mode.
- **Line Performance**: Corridor analysis across 14 single-line station groups (`stationID // 100` for `< 2000`) and 57 multi-line interchange hubs (`stationID ≥ 2000`) with official Shanghai Metro line colours.
- **Time Analysis**: Hourly, daily, and monthly dynamics, rush-hour heatmaps, MAD anomaly detection, and K-Means station demand archetypes.
- **EDA Laboratory**: 10-module scientific workspace covering schema types, cleaning audits, interactive missing-interval imputation comparisons, duplicate checks, IQR/Z-score outlier treatment comparisons, descriptive summaries, correlation matrices, and formal hypothesis testing (`H₀`/`H₁`, test statistic, `p`-value, `α`).
- **Demand Forecast, Weather & Scenarios**: Chronological Random Forest 10-minute demand forecasting, daily weather & calendar statistical tests, capacity threshold screening, and counterfactual weather what-if scenarios.

## Architecture

```text
├── app.py                        # Hidden st.navigation router + page registry
├── styles.py                     # METRO SHANGHAI design system & Plotly template
├── .streamlit/config.toml        # Theme & client configuration
├── components/
│   └── nav.py                    # Sticky top navigation, search jump, breadcrumbs, filter state
├── src/
│   ├── common.py                 # Paths, holiday calendar, and base loaders
│   ├── data_hub.py               # Cached data hub, real topology edges, line codes & status
│   ├── extras.py                 # Station label & weather loaders
│   ├── preprocessing.py          # Raw CSV cleaning pipeline
│   ├── features.py               # Shifted lag & calendar features
│   └── train_model.py            # Chronological model training & evaluation
└── pages/                        # 13 integrated Streamlit pages
```

## Local Setup & Run (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

*(If rebuilding processed data or trained models from `data/raw/`)*:
```bash
python -m src.preprocessing
python -m src.train_model
```
