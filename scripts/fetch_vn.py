"""Lấy dữ liệu kinh tế Việt Nam -> data/vn.json
Mỗi nguồn là một hàm riêng; lỗi một nguồn không làm hỏng các nguồn khác.
Chạy: pip install yfinance && python scripts/fetch_vn.py
"""
import json, datetime, urllib.request, pathlib, traceback

OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "vn.json"

def http_json(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

# ---------- Nguồn 1: tỷ giá USD/VND (Yahoo Finance, theo ngày) ----------
def usdvnd():
    import yfinance as yf
    df = None
    for sym in ("VND=X", "USDVND=X"):       # thử lần lượt, mã Yahoo có thể thay đổi
        df = yf.Ticker(sym).history(period="1y", interval="1d")
        if len(df): break
    if df is None or not len(df):
        raise RuntimeError("Yahoo không trả dữ liệu")
    s = df["Close"].dropna()
    return [(d.strftime("%Y-%m-%d"), round(float(v), 2)) for d, v in s.items()]

# ---------- Nguồn 2: CPI qua DBnomics/IMF (theo tháng) -> tính YoY ----------
def cpi_yoy():
    j = http_json("https://api.db.nomics.world/v22/series/IMF/CPI/M.VN.PCPI_IX?observations=1")
    doc = j["series"]["docs"][0]
    pts = [(p, v) for p, v in zip(doc["period"], doc["value"]) if isinstance(v, (int, float))]
    out = []
    for i in range(12, len(pts)):
        out.append((pts[i][0], round((pts[i][1] / pts[i - 12][1] - 1) * 100, 2)))
    if not out: raise RuntimeError("không đủ dữ liệu tính YoY")
    return out

# ---------- Nguồn 3: chưa cấu hình (cần tìm URL và viết scrape) ----------
def not_configured():
    raise NotImplementedError("chưa viết scraper")

# id, tên, đơn vị, tần suất, nguồn, hàm, số lẻ
SOURCES = [
    ("usdvnd",   "Tỷ giá USD/VND (thị trường)", "VND",   "Ngày",  "Yahoo Finance", usdvnd,        0),
    ("cpi_yoy",  "CPI YoY",                     "%",     "Tháng", "IMF qua DBnomics", cpi_yoy,    2),
    ("sbv_rate", "Tỷ giá trung tâm USD/VND",    "VND",   "Ngày",  "SBV",           not_configured, 0),
    ("ib_on",    "Lãi suất liên ngân hàng qua đêm", "%", "Ngày",  "SBV",           not_configured, 2),
    ("gov10y",   "Lợi suất TPCP 10 năm",        "%",     "Ngày",  "HNX",           not_configured, 2),
]

def main():
    items = []
    for sid, name, unit, freq, src, fn, dec in SOURCES:
        it = {"id": sid, "name": name, "unit": unit, "freq": freq, "source": src, "decimals": dec}
        try:
            pts = fn()
            hist = [{"d": d, "v": v} for d, v in pts[-60:]]
            it.update(status="ok", latest=hist[-1], prev=hist[-2] if len(hist) > 1 else None, history=hist)
        except NotImplementedError as e:
            it.update(status="todo", error=str(e))
        except Exception as e:
            traceback.print_exc()
            it.update(status="error", error=f"{type(e).__name__}: {e}")
        print(sid, it["status"], it.get("error", ""))
        items.append(it)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": datetime.datetime.utcnow().isoformat() + "Z", "items": items},
                              ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
