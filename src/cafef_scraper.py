import requests
from bs4 import BeautifulSoup
import pandas as pd
from io import StringIO
import time
import random

# --- CẤU HÌNH ---
SYMBOL = 'HPG'
CURRENT_YEAR = 2025 # Sửa thành 2025
OLDEST_YEAR = 2016  # Sửa thành 2016

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9,vi;q=0.8',
    'Connection': 'keep-alive',
}

def fetch_url_retry(url, retries=3):
    for i in range(retries):
        try:
            response = requests.get(url, headers=HEADERS, timeout=15)
            if response.status_code == 200: return response
        except: pass
        time.sleep(random.uniform(2, 4))
    return None

def fetch_4_year_block(symbol, report_type, end_year):
    # Mapping URL
    if report_type == 'BSheet': url_sub = 'can-doi-ke-toan-hop-nhat'
    elif report_type == 'IncSta': url_sub = 'ket-qua-hoat-dong-kinh-doanh-hop-nhat'
    else: url_sub = 'luu-chuyen-tien-te-gian-tiep-hop-nhat'

    url = f"https://s.cafef.vn/bao-cao-tai-chinh/{symbol}/{report_type}/{end_year}/0/0/0/{url_sub}.chn"
    #print(f"   -> Tải mốc {end_year}...", end=" ")

    response = fetch_url_retry(url)
    if not response: 
        print("❌ Lỗi mạng.")
        return None, []

    try:
        soup = BeautifulSoup(response.content, 'lxml')
        table = soup.find('table', {'id': 'tableContent'})
        if not table:
            tables = soup.find_all('table')
            if tables: table = max(tables, key=lambda t: len(str(t)))
        
        if not table: return None, []

        html_io = StringIO(str(table))
        df = pd.read_html(html_io, header=None)[0]

        # Logic: start = end_year - 3 -> [2022, 2023, 2024, 2025]
        start_year_of_block = end_year - 3
        cols = ['Chỉ tiêu'] + [str(start_year_of_block + i) for i in range(4)]
        
        if df.shape[1] >= 2:
            num_cols = min(len(cols), df.shape[1])
            df = df.iloc[:, :num_cols]
            df.columns = cols[:num_cols]
            
            # Làm sạch
            df = df[df[str(end_year)] != str(end_year)]
            df = df.dropna(subset=['Chỉ tiêu'])
            
            current_order = df['Chỉ tiêu'].tolist()
            
            df_melted = df.melt(id_vars=['Chỉ tiêu'], var_name='Năm', value_name='Giá trị')
            #print("OK")
            return df_melted, current_order
        else:
            return None, []

    except Exception as e:
        print(f"Lỗi: {e}")
        return None, []

def get_full_history_ordered(symbol, report_type, current_year=2026, oldest_year=2016):
    all_data = []
    master_order = [] 
    
    # Sử dụng biến tham số thay vì biến toàn cục
    for year in range(current_year, oldest_year - 1, -4):
        df_block, block_order = fetch_4_year_block(symbol, report_type, year)
        
        if df_block is not None:
            all_data.append(df_block)
            if not master_order and block_order:
                master_order = block_order
                
        time.sleep(1)

    if not all_data: return None

    full_df = pd.concat(all_data, ignore_index=True)
    full_df.drop_duplicates(subset=['Chỉ tiêu', 'Năm'], keep='first', inplace=True)
    pivot_df = full_df.pivot(index='Chỉ tiêu', columns='Năm', values='Giá trị')
    
    existing_indices = pivot_df.index.tolist()
    missing_in_master = [x for x in existing_indices if x not in master_order]
    final_order = [x for x in master_order if x in existing_indices] + missing_in_master
    pivot_df = pivot_df.reindex(final_order)
    
    # BỘ LỌC CHẶN ĐỨNG CÁC NĂM DƯ THỪA DỰA TRÊN oldest_year
    years_cols = [c for c in pivot_df.columns if str(c).isdigit() and int(c) >= oldest_year]
    years_cols = sorted(years_cols, key=lambda x: int(x), reverse=True)
    
    return pivot_df[years_cols].reset_index()
