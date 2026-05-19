import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
import re
import os
import hashlib

def scrape_butterfly_to_local():
    # 蝴蝶科別列表
    families = ['弄蝶科', '鳳蝶科', '粉蝶科', '灰蝶科', '蛺蝶科']
    base_url = 'https://sites.google.com/view/butterfly-tw/蝴蝶圖鑑/'
    
    # 設定本地存放路徑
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
        <title>臺灣蝴蝶與幼蟲圖鑑 (本地下載版)</title>
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f4f9; padding: 20px; color: #333; }
            h1 { text-align: center; color: #2c3e50; margin-bottom: 40px; }
            .family-title { color: #2980b9; margin-top: 50px; border-left: 5px solid #3498db; padding-left: 15px; font-size: 2em; }
            .species-container { background: white; margin-bottom: 30px; padding: 20px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
            .species-title { margin-top: 0; border-bottom: 2px solid #eee; padding-bottom: 10px; font-size: 1.5em; }
            .species-title a { color: #2c3e50; text-decoration: none; }
            .image-gallery { display: flex; flex-wrap: wrap; gap: 15px; margin-top: 15px; align-items: center; }
            .image-gallery img { max-height: 250px; max-width: 100%; object-fit: contain; border-radius: 6px; border: 1px solid #ddd; background-color: #fafafa; }
            .status { font-size: 0.8em; color: #999; margin-top: 5px; }
        </style>
    </head>
    <body>
        <h1>臺灣蝴蝶與幼蟲圖鑑 (本地下載版)</h1>
        <p style="text-align: center;">圖片已完整下載至 Repo/butterfly/images/，支援離線瀏覽。</p>
    """

    for family in families:
        print(f"\n[1/2] 正在讀取科別頁面: {family}...")
        html_content += f"<h2 class='family-title'>{family}</h2>\n"
        
        family_url = base_url + urllib.parse.quote(family)
        try:
            # 加入 headers 模擬瀏覽器
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
            r = requests.get(family_url, headers=headers, timeout=15)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, 'html.parser')
        except Exception as e:
            print(f"  [錯誤] 無法讀取 {family}: {e}")
            continue
            
        links = soup.find_all('a', href=True)
        species_urls = []
        for a in links:
            href = a['href']
            # 判斷連結是否為該科底下的物種
            if f'/蝴蝶圖鑑/{urllib.parse.quote(family)}/' in href or f'/蝴蝶圖鑑/{family}/' in urllib.parse.unquote(href):
                full_url = 'https://sites.google.com' + href
                if full_url not in species_urls and not href.endswith(urllib.parse.quote(family)):
                    species_urls.append(full_url)
                    
        print(f"  找到 {len(species_urls)} 個物種，開始深度抓取...")
        
        for sp_url in species_urls: 
            sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
            print(f"    - 分析中: {sp_name}")
            
            try:
                r_sp = requests.get(sp_url, headers=headers, timeout=15)
                raw_html = r_sp.text
                
                # 抓取 Google 圖片連結 (lh3.googleusercontent.com)
                # 使用非貪婪匹配並排除常見的無效後綴
                img_urls = re.findall(r'https://lh3.googleusercontent.com/[^"\\ &>]+', raw_html)
                
                valid_local_paths = []
                seen_on_page = set()
                
                for idx, img_url in enumerate(img_urls):
                    # 排除重複圖片與小圖標 (如 w16383, w128-h128 等小圖)
                    if img_url in seen_on_page or any(x in img_url for x in ['=w16383', '=w128', '=s128']):
                        continue
                    seen_on_page.add(img_url)
                    
                    # 確保圖片網址是完整的 (有時會抓到截斷的網址)
                    if len(img_url) < 50:
                        continue

                    # 建立唯一的檔名
                    url_hash = hashlib.md5(img_url.encode()).hexdigest()
                    filename = f"{sp_name}_{idx}_{url_hash[:6]}.jpg"
                    local_path = os.path.join(img_dir, filename)
                    
                    # 下載並儲存
                    if not os.path.exists(local_path):
                        try:
                            # 強制將圖片寬度改大 (如果網址中有 =w...)
                            clean_url = re.sub(r'=w\d+(-h\d+)?.*', '', img_url)
                            download_url = clean_url + "=w1200" # 下載 1200px 寬度的圖
                            
                            img_resp = requests.get(download_url, headers=headers, timeout=15)
                            if img_resp.status_code == 200:
                                with open(local_path, 'wb') as f:
                                    f.write(img_resp.content)
                            else:
                                # 備援方案：直接下載原網址
                                img_resp = requests.get(img_url, headers=headers, timeout=15)
                                with open(local_path, 'wb') as f:
                                    f.write(img_resp.content)
                        except Exception as e:
                            print(f"      [警告] 圖片下載失敗 ({idx}): {e}")
                            continue
                    
                    valid_local_paths.append(f"images/{filename}")
                
                if valid_local_paths:
                    html_content += f"<div class='species-container'>\n"
                    html_content += f"  <h3 class='species-title'><a href='{sp_url}' target='_blank'>{sp_name}</a></h3>\n"
                    html_content += f"  <div class='image-gallery'>\n"
                    for path in valid_local_paths:
                        html_content += f"    <img src='{path}' alt='{sp_name}'>\n"
                    html_content += f"  </div>\n"
                    html_content += f"  <div class='status'>共下載 {len(valid_local_paths)} 張本地圖片</div>\n"
                    html_content += f"</div>\n"
                    print(f"      成功抓取並下載 {len(valid_local_paths)} 張圖片")
                else:
                    print(f"      [警告] 找不到任何有效圖片")
            except Exception as e:
                print(f"    [錯誤] 無法分析 {sp_name}: {e}")
                
            time.sleep(0.2) # 延遲避免請求過快
            
    html_content += """
    </body>
    </html>
    """
    
    output_path = os.path.join(base_dir, 'butterfly_gallery.html')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"\n🎉 抓取與下載完成！")
    print(f"主要網頁: {output_path}")
    print(f"圖片目錄: {img_dir}")

if __name__ == '__main__':
    scrape_butterfly_to_local()
