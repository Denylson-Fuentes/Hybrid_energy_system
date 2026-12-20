# Hybrid Home Energy: Solar + Urban Wind + Grid in Los Angeles

> **Question:** Should a Los Angeles household add an urban wind system (modeled on the
> Airiva Wind Turbine Wall) to rooftop solar and the grid, and under what conditions does it pay off?

*Status: Phase 1 (data pipeline) in progress.*

## Key findings
_To be written as the analysis progresses._

## Background
Airiva's Wind Turbine Wall (designed by Joe Doucet) uses modular units of helical
vertical-axis turbines. Each unit is reported to produce ~2,200 kWh/year, but public
figures conflict. This project checks that claim against measured LA wind data and
models it as pessimistic / claimed / optimistic scenarios.

## Project phases
1. **Data pipeline:** hourly solar, wind, household load and electricity rates for LA
2. **Exploratory analysis:** do solar and wind complement each other?
3. **Production models:** solar (`pvlib`) and Airiva-style wind; check the manufacturer's claim
4. **Scenario simulation:** grid only / + solar / + wind / + both / + battery
5. **Economics and uncertainty:** LCOE, NPV, payback, Monte Carlo
6. **Forecasting and battery optimization**
7. **Dashboard and write-up**

## Data sources
| Data | Source |
|---|---|
| Solar irradiance | NREL National Solar Radiation Database (NSRDB) |
| Wind speed | NOAA Integrated Surface Database (LAX station), ERA5 |
| Household load | NREL ResStock / End-Use Load Profiles |
| Electricity rates | LADWP / SCE time-of-use schedules, CA Net Billing Tariff (NEM 3.0) |

## Repository layout
```
config/        project settings (location, years, scenarios)
data/raw/      downloaded data, never edited by hand (not committed)
data/interim/  cleaned intermediate data (not committed)
data/processed/ final analysis-ready tables (not committed)
notebooks/     exploration and analysis notebooks
src/           reusable Python code (data fetching, models)
reports/       figures and write-up
tests/         unit tests
```

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # then add your NREL API key
```
