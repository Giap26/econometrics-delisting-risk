"""Tải giá lịch sử bằng vnstock và tổng hợp 2 biến thị trường theo năm:
- Khoi_luong_TB: khối lượng giao dịch bình quân ngày trong năm
- Bien_dong_gia: độ lệch chuẩn giá đóng cửa trong năm

    python src/market_data.py HPG VNM --out data/raw/market_yearly.xlsx
"""
import argparse
import time

import pandas as pd


def yearly_market_data(symbols, start="2016-01-01", end="2025-12-31", source="VCI", pause=1):
    from vnstock import Vnstock

    frames = []
    for i, symbol in enumerate(symbols, 1):
        try:
            daily = Vnstock().stock(symbol=symbol, source=source).quote.history(start=start, end=end)
            if daily is None or daily.empty:
                print(f"[{i}/{len(symbols)}] {symbol}: trống")
                continue
            daily.columns = daily.columns.str.lower()
            if "time" not in daily.columns:
                daily = daily.reset_index()
            daily["Năm"] = pd.to_datetime(daily["time"]).dt.year
            y = daily.groupby("Năm").agg(Khoi_luong_TB=("volume", "mean"),
                                         Bien_dong_gia=("close", "std")).reset_index()
            y.insert(0, "Mã_CK", symbol)
            frames.append(y)
            print(f"[{i}/{len(symbols)}] {symbol}: xong")
        except Exception as e:  # noqa: BLE001 - ghi lại lỗi từng mã rồi chạy tiếp
            print(f"[{i}/{len(symbols)}] {symbol}: lỗi {e}")
        time.sleep(pause)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("symbols", nargs="+")
    p.add_argument("--out", default="data/raw/market_yearly.xlsx")
    a = p.parse_args()
    yearly_market_data(a.symbols).to_excel(a.out, index=False)
