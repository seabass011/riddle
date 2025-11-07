# FX Summary Service

andiron-cursor :white_check_mark:

A compact FastAPI service that fetches foreign exchange rates from the [Frankfurter API](https://www.frankfurter.app/) and provides daily breakdowns with percentage changes.

## Features

- **Two endpoints**: `/health` and `/summary`
- **Day-by-day breakdown** with percentage change calculations
- **Graceful fallback**: retries + local file fallback if network fails
- **Division-by-zero protection**: returns `null` for undefined percentages
- **Simple UI**: shows both the pattern (table) and the change (summary)
- **Port 8000** by default

## Installation

```bash
pip install fastapi uvicorn httpx
```

## Running

```bash
python app.py
```

Then open [http://localhost:8000](http://localhost:8000) in your browser.

## API Examples

### Health Check

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "ok": true,
  "service": "fx-summary",
  "docs": "GET /summary?start=YYYY-MM-DD&end=YYYY-MM-DD&from=EUR&to=USD&breakdown=day|none"
}
```

### Summary with Daily Breakdown

```bash
curl 'http://localhost:8000/summary?start=2025-07-01&end=2025-07-03&from=EUR&to=USD&breakdown=day'
```

Response:
```json
{
  "config": {
    "start": "2025-07-01",
    "end": "2025-07-03",
    "from": "EUR",
    "to": "USD",
    "breakdown": "day",
    "source": "api"
  },
  "summary": {
    "start_rate": 1.09,
    "end_rate": 1.08,
    "total_pct_change": -0.917431,
    "mean_rate": 1.09
  },
  "days": [
    { "date": "2025-07-01", "rate": 1.09, "pct_change": null },
    { "date": "2025-07-02", "rate": 1.10, "pct_change": 0.917431 },
    { "date": "2025-07-03", "rate": 1.08, "pct_change": -1.818182 }
  ]
}
```

### Summary Only (No Daily Breakdown)

```bash
curl 'http://localhost:8000/summary?start=2025-07-01&end=2025-07-03&from=EUR&to=USD&breakdown=none'
```

Response:
```json
{
  "config": {
    "start": "2025-07-01",
    "end": "2025-07-03",
    "from": "EUR",
    "to": "USD",
    "breakdown": "none",
    "source": "api"
  },
  "summary": {
    "start_rate": 1.09,
    "end_rate": 1.08,
    "total_pct_change": -0.917431,
    "mean_rate": 1.09
  }
}
```

## Parameters

- `start` (required): Start date (YYYY-MM-DD)
- `end` (required): End date (YYYY-MM-DD)
- `from` (optional): Base currency (default: EUR)
- `to` (optional): Target currency (default: USD)
- `breakdown` (optional): `day` or `none` (default: day)

## Reliability

- 3 automatic retries with exponential backoff
- Falls back to `data/sample_fx.json` if API is unreachable
- Embedded fallback data if file is missing
- Division-by-zero protection returns `null` instead of crashing

## 🍍

Leave a pineapple by the door.

