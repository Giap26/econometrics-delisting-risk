"""Tính 11 chỉ số tài chính (5 nhóm) từ file Excel BCTC 3 sheet: CĐKT, KQKD, LCTT.

Nhóm        | Biến               | Công thức
------------|--------------------|------------------------------------------
Thanh khoản | Thanh_toan_HH      | Tài sản ngắn hạn / Nợ ngắn hạn
            | Thanh_toan_Nhanh   | (Tài sản ngắn hạn - Hàng tồn kho) / Nợ ngắn hạn
Đòn bẩy     | No_tren_VCSH       | Nợ phải trả / Vốn chủ sở hữu
            | No_tren_TTS        | Nợ phải trả / Tổng tài sản
Hiệu quả    | Vong_quay_HTK      | |Giá vốn hàng bán| / Hàng tồn kho
            | Vong_quay_KPT      | Doanh thu thuần / Phải thu ngắn hạn
Sinh lời    | Bien_LNG           | Lợi nhuận gộp / Doanh thu thuần
            | ROA                | LNST / Tổng tài sản
            | ROE                | LNST / Vốn chủ sở hữu
Dòng tiền   | Dong_tien_tren_No  | CFO / Nợ phải trả
            | Bien_dong_tien     | CFO / Doanh thu thuần

    python src/features.py data/sample_raw --out data/processed/ratios.csv
"""
import argparse
import glob
import os
import re

import numpy as np
import pandas as pd

# Mỗi khoản mục có nhiều cách gọi tùy nguồn (CafeF / FireAnt): thử lần lượt
KEYWORDS = {
    "TSNH": ["tài sản ngắn hạn", "tài sản lưu động và đầu tư ngắn hạn"],
    "NNH": ["nợ ngắn hạn"],
    "HTK": ["hàng tồn kho"],
    "TTS": ["tổng cộng tài sản", "tổng tài sản"],
    "NPT": ["nợ phải trả", "tổng nợ phải trả"],
    "VCSH": ["vốn chủ sở hữu"],
    "KPT": ["các khoản phải thu ngắn hạn", "phải thu ngắn hạn"],
    "DTT": ["doanh thu thuần"],
    "GVHB": ["giá vốn hàng bán"],
    "LNG": ["lợi nhuận gộp"],
    "LNST": ["lợi nhuận sau thuế của cổ đông của công ty mẹ", "lợi nhuận sau thuế thu nhập doanh nghiệp"],
    "CFO": ["lưu chuyển tiền thuần từ hoạt động kinh doanh"],
}


def _strip_prefix(text):
    """Bỏ tiền tố đánh số kiểu 'I.', 'A.', '3.', '- ' ở đầu tên chỉ tiêu."""
    text = str(text).lower().strip()
    return re.sub(r"^([ivxlc]+\.|[a-z]\.|\d+\.|-)\s*", "", text).strip()


def _to_number(x):
    if pd.isna(x):
        return np.nan
    if isinstance(x, str):
        x = x.replace(".", "").replace(",", "").strip()
        try:
            return float(x)
        except ValueError:
            return np.nan
    return float(x)


def load_statements(path):
    sheets = pd.read_excel(path, sheet_name=["CĐKT", "KQKD", "LCTT"])
    wide = pd.concat(sheets.values(), ignore_index=True)
    years = [c for c in wide.columns if str(c).isdigit()]
    long = wide.melt(id_vars="Chỉ tiêu", value_vars=years, var_name="Năm", value_name="Giá trị")
    long["Giá trị"] = long["Giá trị"].map(_to_number)
    long["key"] = long["Chỉ tiêu"].map(_strip_prefix)
    return long


def _pick(long, keywords):
    """Lấy dòng đầu tiên (theo thứ tự trên báo cáo) khớp từ khóa, theo từng năm.
    Ưu tiên khớp chính xác (tránh nhầm 'tài sản ngắn hạn khác'), sau đó mới khớp tiền tố."""
    for match in (lambda k: long["key"] == k, lambda k: long["key"].str.startswith(k)):
        for kw in keywords:
            hit = long[match(kw)]
            if hit.empty:
                continue
            first = hit["Chỉ tiêu"].iloc[0]
            return hit[hit["Chỉ tiêu"] == first].groupby("Năm")["Giá trị"].first()
    return pd.Series(dtype=float)


def financial_ratios(path, symbol=None):
    symbol = symbol or os.path.basename(path).split("_")[0]
    long = load_statements(path)
    v = pd.DataFrame({k: _pick(long, kws) for k, kws in KEYWORDS.items()})

    def div(a, b):
        return a / b.replace(0, np.nan)

    out = pd.DataFrame(index=v.index)
    out["Thanh_toan_HH"] = div(v.TSNH, v.NNH)
    out["Thanh_toan_Nhanh"] = div(v.TSNH - v.HTK, v.NNH)
    out["No_tren_VCSH"] = div(v.NPT, v.VCSH)
    out["No_tren_TTS"] = div(v.NPT, v.TTS)
    out["Vong_quay_HTK"] = div(v.GVHB.abs(), v.HTK)
    out["Vong_quay_KPT"] = div(v.DTT, v.KPT)
    out["Bien_LNG"] = div(v.LNG, v.DTT)
    out["ROA"] = div(v.LNST, v.TTS)
    out["ROE"] = div(v.LNST, v.VCSH)
    out["Dong_tien_tren_No"] = div(v.CFO, v.NPT)
    out["Bien_dong_tien"] = div(v.CFO, v.DTT)
    out = out.dropna(subset=["ROA", "No_tren_TTS"], how="all")
    out.insert(0, "Mã_CK", symbol)
    out = out.reset_index().rename(columns={"index": "Năm"})
    out["Năm"] = out["Năm"].astype(int)
    return out.sort_values("Năm")[["Mã_CK", "Năm"] + [c for c in out.columns if c not in ("Mã_CK", "Năm")]]


def build(folder):
    frames = []
    for path in sorted(glob.glob(os.path.join(folder, "*_BCTC.xlsx"))):
        if os.path.basename(path).startswith("~$"):
            continue
        try:
            frames.append(financial_ratios(path))
        except Exception as e:  # noqa: BLE001
            print(f"Lỗi {path}: {e}")
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--out", default="data/processed/ratios.csv")
    a = p.parse_args()
    df = build(a.folder)
    df.to_csv(a.out, index=False)
    print(df.shape)
