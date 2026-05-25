# Quant Trading System

A-share / Convertible Bond quantitative trading system with semi-automatic signal confirmation workflow.

## Features

- **Data Layer**: A-share stock & convertible bond data via akshare (Sina source), SQLite storage
- **Strategy Engine**: 5 built-in strategies (MA crossover, momentum, Bollinger reversion, double-low CB, discount conversion)
- **ML Enhancement**: XGBoost confidence booster, 35+ alpha factors
- **Backtesting**: Event-driven engine with realistic A-share costs (commission, stamp tax, slippage)
- **Risk Management**: Position sizing (equal weight / Kelly / fixed fraction), stop-loss, kill switch
- **Web Dashboard**: Streamlit-based signal board with confirm/reject workflow and candlestick charts

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Sync data (first run)
python -m data.etl.pipeline --full-sync

# Generate signals
python -m strategies.registry

# Launch dashboard
streamlit run dashboard/app.py
```

## Dashboard

Open http://localhost:8501

- **Signal Board**: Review, confirm or reject trading signals
- **Strategy Monitor**: Track per-strategy performance
- **Backtest Viewer**: Run historical backtests with configurable parameters
- **Data Status**: Monitor data freshness and sync logs

## Architecture

```
akshare (Sina) -> Data Fetcher -> SQLite
                        |
                   ETL Pipeline
                        |
              Strategy Framework (5 strategies)
                   /          \
          Risk Manager      ML Ensemble (XGBoost)
                   \          /
              Signal Pipeline
                    |
            Streamlit Dashboard -> User Confirm -> Manual Order
```

## Project Structure

```
quant-trading-system/
├── config/          # YAML configuration
├── data/            # Data layer (fetcher, storage, ETL, scheduler)
├── strategies/      # Strategy framework + 5 built-in strategies
├── ml/              # ML features, models, ensemble
├── backtesting/     # Event-driven backtest engine
├── risk/            # Risk manager, position sizing
├── dashboard/       # Streamlit web UI
├── utils/           # Config loader, logging, code utils
└── notebooks/       # Jupyter exploration
```

## License

MIT
