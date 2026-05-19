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
        # 強制將圖片寬度改大 (1200px)
        clean_url = re.sub(r'=w\d+(-h\d+)?.*', '', img_url)
        download_url = clean_url + "=w1200"
        
        img_resp = requests.get(download_url, headers=headers, timeout=15)
        if img_resp.status_code != 200:
            img_resp = requests.get(img_url, headers=headers, timeout=15)
            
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
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>臺灣蝴蝶與幼蟲圖鑑 (併列檢視)</title>
        <style>
            body { font-family: 'Segoe UI', sans-serif; background-color: #f4f4f9; padding: 20px; color: #333; }
            h1 { text-align: center; color: #2c3e50; }
            .family-title { color: #2980b9; margin-top: 50px; border-left: 5px solid #3498db; padding-left: 15px; font-size: 2em; }
            .species-container { background: white; margin-bottom: 30px; padding: 20px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
            .species-title { border-bottom: 2px solid #eee; padding-bottom: 10px; font-size: 1.5em; }
            .species-title a { color: #2c3e50; text-decoration: none; }
            .image-gallery { display: flex; flex-wrap: wrap; gap: 15px; margin-top: 15px; align-items: center; }
            .image-gallery img { max-height: 250px; border-radius: 6px; border: 1px solid #ddd; background-color: #fafafa; }
        </style>
    </head>
    <body>
        <h1>臺灣蝴蝶與幼蟲圖鑑 (並列本地版)</h1>
    """

    for family in families:
        print(f"\n>>> 正在讀取頁面: {family}")
        html_content += f"<h2 class='family-title'>{family}</h2>\n"
        
        try:
            r = requests.get(base_url + urllib.parse.quote(family), headers=headers, timeout=15)
            soup = BeautifulSoup(r.text, 'html.parser')
        except: 
            print(f"    無法讀取 {family} 家族頁面")
            continue
            
        species_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            # 直接檢查連結是否包含科別名稱 (處理網址編碼或非編碼的情況)
            decoded_href = urllib.parse.unquote(href)
            if f'/蝴蝶圖鑑/{family}/' in decoded_href:
                url = 'https://sites.google.com' + href
                if url not in species_links:
                    species_links.append(url)
                    
        print(f"    找到 {len(species_links)} 個物種，開始下載...")
        
        for sp_url in species_links: 
            sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
            try:
                r_sp = requests.get(sp_url, headers=headers, timeout=15)
                # 使用正則表達式抓取圖片網址
                img_urls = list(set(re.findall(r'https://lh3.googleusercontent.com/[^"\\ &>]+', r_sp.text)))
                
                download_tasks = []
                valid_paths = []
                for idx, img_url in enumerate(img_urls):
                    # 過濾小圖標
                    if any(x in img_url for x in ['=w16383', '=w128', '=s128']) or len(img_url) < 50:
                        continue
                    
                    url_hash = hashlib.md5(img_url.encode()).hexdigest()
                    filename = f"{sp_name}_{idx}_{url_hash[:6]}.jpg"
                    local_path = os.path.join(img_dir, filename)
                    download_tasks.append((img_url, local_path, headers))
                    valid_paths.append(f"images/{filename}")
                
                # 平行下載
                with ThreadPoolExecutor(max_workers=5) as executor:
                    executor.map(download_image, download_tasks)
                
                if valid_paths:
                    html_content += f"<div class='species-container'>\n"
                    html_content += f"  <h3 class='species-title'><a href='{sp_url}' target='_blank'>{sp_name}</a></h3>\n"
                    html_content += f"  <div class='image-gallery'>\n"
                    for p in valid_paths:
                        html_content += f"    <img src='{p}' alt='{sp_name}'>\n"
                    html_content += f"  </div>\n"
                    html_content += f"</div>\n"
                    print(f"      [完成] {sp_name} ({len(valid_paths)}張圖)")
                else:
                    print(f"      [警告] {sp_name} 找不到圖片")
            except:
                print(f"      [失敗] {sp_name}")
            
    html_content += "</body></html>"
    with open(os.path.join(base_dir, 'butterfly_gallery.html'), 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"\n✨ 任務完成！請開啟 Repo/butterfly/butterfly_gallery.html")

if __name__ == '__main__':
    scrape_butterfly_to_local()
