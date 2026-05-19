import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
import re
import os
import hashlib
from concurrent.futures import ThreadPoolExecutor

def download_image(img_info):
    img_url, local_path, headers = img_info
    if os.path.exists(local_path):
        return True
    try:
        # 嘗試取得更高解析度的圖片 (s0 代表原始品質)
        # Google 圖片網址規律：如果有 =w... 改成 =s0 或是 =w1200
        clean_url = re.sub(r'=[ws]\d+.*', '', img_url)
        download_url = clean_url + "=s0"
        
        img_resp = requests.get(download_url, headers=headers, timeout=20)
        if img_resp.status_code != 200:
            img_resp = requests.get(img_url, headers=headers, timeout=20)
            
        if img_resp.status_code == 200:
            with open(local_path, 'wb') as f:
                f.write(img_resp.content)
            return True
    except:
        pass
    return False

def scrape_butterfly_to_local():
    families = ['弄蝶科', '鳳蝶科', '粉蝶科', '灰蝶科', '蛺蝶科']
    base_url = 'https://sites.google.com/view/butterfly-tw/蝴蝶圖鑑/'
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base_dir, 'images')
    if not os.path.exists(img_dir):
        os.makedirs(img_dir)
        
    html_content = """
    <!DOCTYPE html>
    <html lang="zh-TW">
    <head>
        <meta charset="UTF-8">
        <title>臺灣蝴蝶與幼蟲圖鑑 (本地優化版)</title>
        <style>
            body { font-family: sans-serif; background-color: #f0f0f0; margin: 0; padding: 20px; }
            .family-section { margin-bottom: 50px; }
            .family-title { background: #2980b9; color: white; padding: 10px 20px; border-radius: 5px; }
            .species-card { background: white; margin: 20px 0; padding: 20px; border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
            .species-name { font-size: 1.5em; border-bottom: 2px solid #3498db; padding-bottom: 5px; margin-bottom: 15px; }
            .species-name a { color: #333; text-decoration: none; }
            .gallery { display: flex; flex-wrap: wrap; gap: 10px; }
            .gallery img { max-height: 200px; border-radius: 5px; border: 1px solid #ccc; cursor: pointer; transition: transform 0.2s; }
            .gallery img:hover { transform: scale(1.05); }
        </style>
    </head>
    <body>
        <h1 style="text-align:center">臺灣蝴蝶與幼蟲圖鑑</h1>
    """

    for family in families:
        print(f"\n>>> 正在讀取頁面: {family}")
        html_content += f"<div class='family-section'><h2 class='family-title'>{family}</h2>\n"
        
        try:
            r = requests.get(base_url + urllib.parse.quote(family), headers=headers, timeout=15)
            soup = BeautifulSoup(r.text, 'html.parser')
        except: continue
            
        species_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            decoded_href = urllib.parse.unquote(href)
            if f'/蝴蝶圖鑑/{family}/' in decoded_href:
                url = 'https://sites.google.com' + href
                if url not in species_links: species_links.append(url)
                    
        print(f"    找到 {len(species_links)} 個物種")
        
        for sp_url in species_links: 
            sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
            try:
                r_sp = requests.get(sp_url, headers=headers, timeout=15)
                # 抓取所有可能包含圖片的 googleusercontent 連結
                all_urls = re.findall(r'https://[a-z0-9.-]+\.googleusercontent\.com/[^"\\ &>,\[\]()]+', r_sp.text)
                
                # 更寬鬆的圖片篩選邏輯
                unique_images = {}
                for url in all_urls:
                    # 去除解析度參數以獲取原始 ID
                    img_id = re.sub(r'=[ws]\d+.*', '', url)
                    
                    # 排除掉長度太短或明顯不是內容圖片的 (例如 w16383 或頭像)
                    if len(url) < 60 or '=w16383' in url:
                        continue
                        
                    # 優先保留已經有解析度參數的連結 (代表它較大)
                    if img_id not in unique_images:
                        unique_images[img_id] = url

                download_tasks = []
                valid_paths = []
                for idx, (img_id, original_url) in enumerate(unique_images.items()):
                    url_hash = hashlib.md5(img_id.encode()).hexdigest()
                    filename = f"{sp_name}_{idx}_{url_hash[:6]}.jpg"
                    local_path = os.path.join(img_dir, filename)
                    
                    download_tasks.append((original_url, local_path, headers))
                    valid_paths.append(f"images/{filename}")
                
                if download_tasks:
                    with ThreadPoolExecutor(max_workers=8) as executor:
                        executor.map(download_image, download_tasks)
                
                if valid_paths:
                    html_content += f"<div class='species-card'>\n"
                    html_content += f"  <div class='species-name'><a href='{sp_url}' target='_blank'>{sp_name}</a></div>\n"
                    html_content += f"  <div class='gallery'>\n"
                    for p in valid_paths:
                        html_content += f"    <img src='{p}' alt='{sp_name}' loading='lazy'>\n"
                    html_content += f"  </div>\n"
                    html_content += f"</div>\n"
                    print(f"      [完成] {sp_name} ({len(valid_paths)}張圖)")
                else:
                    print(f"      [警告] {sp_name} 找不到圖片")
            except Exception as e:
                print(f"      [失敗] {sp_name}: {e}")
            
    html_content += "</div></body></html>"
    with open(os.path.join(base_dir, 'butterfly_gallery.html'), 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"\n✨ 任務完成！")

if __name__ == '__main__':
    scrape_butterfly_to_local()
