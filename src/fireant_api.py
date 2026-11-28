"""Tải báo cáo tài chính năm (CĐKT, KQKD, LCTT) từ API FireAnt.

Token KHÔNG được ghi trong code. Đặt biến môi trường FIREANT_TOKEN
(xem file .env.example) trước khi chạy:

    python src/fireant_api.py HPG VNM FPT --years 10 --out data/raw/fireant
"""
import argparse
import os
import time

import pandas as pd
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_URL = "https://restv2.fireant.vn/symbols/{symbol}/full-financial-reports"
REPORT_TYPES = {"CĐKT": [1], "KQKD": [2], "LCTT": [4, 3]}  # LCTT gián tiếp (4), dự phòng trực tiếp (3)


def _headers():
    token = os.getenv("FIREANT_TOKEN")
    if not token:
        raise RuntimeError("Chưa đặt biến môi trường FIREANT_TOKEN (xem .env.example).")
    if not token.lower().startswith("bearer "):
        token = "Bearer " + token
    return {"Authorization": token, "User-Agent": "Mozilla/5.0"}


def get_report(symbol, type_code, n_years=10, end_year=2024):
    """Trả về DataFrame dạng rộng: cột 'Chỉ tiêu' + các cột năm (giảm dần)."""
    params = {"type": type_code, "year": end_year, "quarter": 0, "limit": n_years}
    res = requests.get(BASE_URL.format(symbol=symbol), headers=_headers(), params=params, timeout=15)
    if res.status_code == 401:
        raise PermissionError("Token FireAnt hết hạn hoặc không hợp lệ.")
    if res.status_code != 200 or not res.json():
        return None

    records, order = [], {}
    for item in res.json():
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        order.setdefault(name, len(order))  # giữ thứ tự chỉ tiêu gốc theo chuẩn kế toán
        for v in item.get("values", []):
            records.append({"Chỉ tiêu": name, "Năm": str(v.get("year")), "Giá trị": v.get("value")})
    if not records:
        return None

    df = (pd.DataFrame(records)
          .drop_duplicates(["Chỉ tiêu", "Năm"])
          .pivot(index="Chỉ tiêu", columns="Năm", values="Giá trị")
          .reset_index())
    df = df.sort_values("Chỉ tiêu", key=lambda s: s.map(order))
    years = sorted((c for c in df.columns if str(c).isdigit()), reverse=True)
    return df[["Chỉ tiêu"] + years]


def download(symbols, out_dir, n_years=10, end_year=2024, pause=2):
    os.makedirs(out_dir, exist_ok=True)
    for symbol in symbols:
        symbol = symbol.strip().upper()
        path = os.path.join(out_dir, f"{symbol}_BCTC.xlsx")
        if os.path.exists(path):
            print(f"{symbol}: đã có file, bỏ qua")
            continue
        sheets = {}
        for sheet, codes in REPORT_TYPES.items():
            for code in codes:
                df = get_report(symbol, code, n_years, end_year)
                if df is not None:
                    sheets[sheet] = df
                    break
        if sheets:
            with pd.ExcelWriter(path, engine="openpyxl") as w:
                for name, df in sheets.items():
                    df.to_excel(w, sheet_name=name, index=False)
            print(f"{symbol}: lưu {len(sheets)} bảng")
        else:
            print(f"{symbol}: không có dữ liệu")
        time.sleep(pause)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("symbols", nargs="+")
    p.add_argument("--years", type=int, default=10)
    p.add_argument("--end-year", type=int, default=2024)
    p.add_argument("--out", default="data/raw/fireant")
    a = p.parse_args()
    download(a.symbols, a.out, a.years, a.end_year)
