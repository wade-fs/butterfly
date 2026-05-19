import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
import re
import os
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- 下載優化參數 ---
MAX_WORKERS = 30  # 大幅增加平行執行緒數量 (視網路頻寬可再往上加)
TIMEOUT = 15      # 單次請求逾時時間

def download_image(img_info):
    img_url, local_path, headers = img_info
    # 快取優先：如果檔案已存在且 > 1KB，直接跳過
    if os.path.exists(local_path) and os.path.getsize(local_path) > 1024:
        return "cached"
    
    try:
        # 強制獲取高品質大圖 (=s0)
        clean_url = re.sub(r'=[ws]\d+.*', '', img_url)
        download_url = clean_url + "=s0"
        
        with requests.Session() as session:
            img_resp = session.get(download_url, headers=headers, timeout=TIMEOUT)
            if img_resp.status_code != 200:
                # 備援：原網址下載
                img_resp = session.get(img_url, headers=headers, timeout=TIMEOUT)
                
            if img_resp.status_code == 200 and len(img_resp.content) > 1000:
                with open(local_path, 'wb') as f:
                    f.write(img_resp.content)
                return "downloaded"
    except:
        pass
    return "failed"

def extract_description(soup):
    description = ""
    sections = soup.find_all('section')
    for section in sections:
        text = section.get_text(separator="\n", strip=True)
        if any(kw in text for kw in ["命名由來", "習性", "分布", "寄主植物"]):
            lines = text.split('\n')
            formatted = []
            for line in lines:
                if len(line.strip()) > 2:
                    if any(line.startswith(kw) for kw in ["命名由來", "習性", "分布", "雄雌分辨", "寄主植物"]):
                        formatted.append(f"<b>{line}</b>")
                    else:
                        formatted.append(line)
            description += "<p>" + "</p><p>".join(formatted) + "</p>"
    return description

def scrape_butterfly_to_json():
    families = ['弄蝶科', '鳳蝶科', '粉蝶科', '灰蝶科', '蛺蝶科']
    base_url = 'https://sites.google.com/view/butterfly-tw/蝴蝶圖鑑/'
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base_dir, 'images')
    if not os.path.exists(img_dir): os.makedirs(img_dir)
        
    db = {} 

    for family in families:
        print(f"\n🚀 正在掃描家族: {family}")
        db[family] = []
        try:
            r = requests.get(base_url + urllib.parse.quote(family), headers=headers, timeout=20)
            soup = BeautifulSoup(r.text, 'html.parser')
            
            species_links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                if f'/蝴蝶圖鑑/{family}/' in urllib.parse.unquote(href):
                    url = 'https://sites.google.com' + href
                    if url not in species_links: species_links.append(url)
            
            print(f"    找到 {len(species_links)} 個物種，開始極速處理...")

            # 建立任務池，對該科的所有蝴蝶進行深度分析與下載
            for sp_url in species_links:
                sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
                print(f"    🔎 分析中: {sp_name}", end='\r')
                
                try:
                    r_sp = requests.get(sp_url, headers=headers, timeout=20)
                    sp_soup = BeautifulSoup(r_sp.text, 'html.parser')
                    desc = extract_description(sp_soup)
                    
                    # 抓取圖片網址
                    raw_urls = re.findall(r'https://lh3.googleusercontent.com/[^"\\ &>,\[\]()]{30,}', r_sp.text)
                    unique_img_urls = []
                    seen_ids = set()
                    for url in raw_urls:
                        if '=w16383' in url or len(url) < 80: continue
                        img_id = re.sub(r'=[ws]\d+.*', '', url)
                        if img_id not in seen_ids:
                            seen_ids.add(img_id)
                            unique_img_urls.append(url)

                    local_paths = []
                    download_tasks = []
                    for idx, img_url in enumerate(unique_img_urls):
                        url_hash = hashlib.md5(img_url.encode()).hexdigest()[:6]
                        filename = f"{sp_name}_{idx}_{url_hash}.jpg"
                        local_path = os.path.join(img_dir, filename)
                        download_tasks.append((img_url, local_path, headers))
                        local_paths.append(f"images/{filename}")
                    
                    # --- 多執行緒平行下載優化 ---
                    if download_tasks:
                        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                            executor.map(download_image, download_tasks)
                    
                    db[family].append({
                        "name": sp_name,
                        "desc": desc,
                        "images": local_paths,
                        "url": sp_url
                    })
                except Exception as e:
                    print(f"\n      [跳過] {sp_name} 錯誤: {e}")
            print(f"\n    ✅ {family} 處理完成")
        except Exception as e:
            print(f"\n    ❌ 無法存取家族 {family}: {e}")

    # 儲存 JSON
    with open(os.path.join(base_dir, 'butterfly_data.json'), 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

    print(f"\n✨ 任務完成！已優化效能，跳過已存在圖片。請開啟 butterfly_gallery.html")

if __name__ == '__main__':
    scrape_butterfly_to_json()
