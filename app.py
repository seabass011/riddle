from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from datetime import date
from typing import Dict, Any
import httpx, os, json, statistics, asyncio

app = FastAPI(title="FX Summary", version="1.0.0")

SAMPLE_FILE = os.environ.get("SAMPLE_FX_FILE", "data/sample_fx.json")

def compute_summary(rates_map: dict, to_cur: str):
    dates = sorted(rates_map.keys())
    if not dates:
        raise HTTPException(status_code=404, detail="No rates available")
    rows, prev = [], None
    for d in dates:
        rate = float(rates_map[d][to_cur])
        pct = None if prev in (None, 0) else (rate - prev) / prev * 100.0
        rows.append({"date": d, "rate": round(rate, 6),
                     "pct_change": None if pct is None else round(pct, 6)})
        prev = rate
    start_rate = float(rates_map[dates[0]][to_cur])
    end_rate   = float(rates_map[dates[-1]][to_cur])
    total_pct  = None if start_rate == 0 else (end_rate/start_rate - 1) * 100.0
    mean_rate  = statistics.fmean([float(rates_map[d][to_cur]) for d in dates])
    return {"start_rate": round(start_rate, 6),
            "end_rate": round(end_rate, 6),
            "total_pct_change": None if total_pct is None else round(total_pct, 6),
            "mean_rate": round(mean_rate, 6)}, rows

async def fetch_frankfurter(start: date, end: date, base: str, to: str):
    url = f"https://api.frankfurter.app/{start}..{end}?from={base}&to={to}"
    async with httpx.AsyncClient(timeout=10) as client:
        last_exc = None
        for attempt in range(3):  # tiny retry for reliability
            try:
                r = await client.get(url)
                r.raise_for_status()
                return "api", r.json()
            except Exception as exc:
                last_exc = exc
                await asyncio.sleep(0.25 * (2**attempt))
    # Fallback to local sample file
    if os.path.exists(SAMPLE_FILE):
        with open(SAMPLE_FILE) as f:
            return "file", json.load(f)
    # Embedded tiny fallback if the file isn't present
    return "embedded", {
        "amount": 1, "base": base,
        "rates": {
            "2025-07-01": {to: 1.09},
            "2025-07-02": {to: 1.10},
            "2025-07-03": {to: 1.08},
        }
    }

@app.get("/health")
def health() -> Dict[str, Any]:
    return {"ok": True, "service": "fx-summary",
            "docs": "GET /summary?start=YYYY-MM-DD&end=YYYY-MM-DD&from=EUR&to=USD&breakdown=day|none"}

@app.get("/summary")
async def summary(
    start: date = Query(..., description="Start date inclusive"),
    end:   date = Query(..., description="End date inclusive"),
    from_cur: str = Query("EUR", min_length=3, max_length=3, alias="from"),
    to_cur:   str = Query("USD", min_length=3, max_length=3, alias="to"),
    breakdown: str = Query("day", pattern="^(day|none)$")
) -> Response:
    if end < start:
        raise HTTPException(status_code=400, detail="end must be on/after start")
    
    # UX guardrail: warn on large date ranges
    days_diff = (end - start).days
    warning = None
    if days_diff > 365:
        warning = f"Large date range ({days_diff} days) may result in slower responses"
    
    source, payload = await fetch_frankfurter(start, end, from_cur.upper(), to_cur.upper())
    rates_map = payload.get("rates", {})
    if not rates_map:
        raise HTTPException(status_code=404, detail="No data from source")
    summary_data, rows = compute_summary(rates_map, to_cur.upper())
    out = {"config": {"start": str(start), "end": str(end), "from": from_cur.upper(),
                      "to": to_cur.upper(), "breakdown": breakdown, "source": source},
           "summary": summary_data}
    if breakdown == "day":
        out["days"] = rows
    if warning:
        out["warning"] = warning
    
    # Cache-Control: no-store for time-sensitive rate data
    return Response(
        content=json.dumps(out),
        media_type="application/json",
        headers={"Cache-Control": "no-store"}
    )

# Very small UI to "show the pattern and the change"
INDEX_HTML = """
<!doctype html><meta charset='utf-8'><title>FX Summary</title>
<style>
 body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Ubuntu,Helvetica,Arial,sans-serif;margin:2rem}
 label{display:block;margin:.5rem 0 .25rem}
 input,select,button{font:inherit;padding:.45rem .6rem;border:1px solid #bbb;border-radius:8px}
 form{display:grid;grid-template-columns:repeat(5,auto);gap:.5rem;align-items:end}
 table{border-collapse:collapse;margin-top:1rem}
 th,td{border:1px solid #ddd;padding:.4rem .6rem;text-align:right}
 th:first-child,td:first-child{text-align:left}
 small{color:#666}
</style>
<h1>FX Summary</h1>
<form id="f">
  <div><label>Start</label><input type="date" name="start" required></div>
  <div><label>End</label><input type="date" name="end" required></div>
  <div><label>From</label><input name="from" value="EUR" maxlength="3"></div>
  <div><label>To</label><input name="to" value="USD" maxlength="3"></div>
  <div><label>Breakdown</label><select name="breakdown"><option>day</option><option>none</option></select></div>
  <button>Fetch</button>
</form>
<p><small>Backed by the Frankfurter public FX API. Falls back to a tiny local sample if offline.</small></p>
<pre id="sum" hidden></pre>
<table id="tbl" hidden><thead><tr><th>Date</th><th>Rate</th><th>% Δ from prior</th></tr></thead><tbody></tbody></table>
<script>
const f=document.getElementById('f'), sum=document.getElementById('sum'),
      tbl=document.getElementById('tbl'), tbody=document.querySelector('#tbl tbody');
f.addEventListener('submit', async (e) => {
  e.preventDefault();
  const p=new URLSearchParams(new FormData(f));
  const res=await fetch('/summary?'+p.toString()); const data=await res.json();
  sum.hidden=false; sum.textContent=JSON.stringify(data.summary, null, 2);
  if(data.days){ tbl.hidden=false; tbody.innerHTML='';
    for(const r of data.days){
      const tr=document.createElement('tr');
      tr.innerHTML=`<td>${r.date}</td><td>${r.rate.toFixed ? r.rate.toFixed(6):r.rate}</td><td>${r.pct_change==null?'':r.pct_change.toFixed(6)}</td>`;
      tbody.appendChild(tr);
    }
  } else { tbl.hidden=true; tbody.innerHTML=''; }
});
</script>
"""

@app.get("/", response_class=HTMLResponse)
def index(): return INDEX_HTML

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)

