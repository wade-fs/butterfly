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
    if os.path.exists(local_path) and os.path.getsize(local_path) > 1024:
        return True
    
    base_img_url = re.sub(r'=[ws]\d+.*', '', img_url)
    suffixes = ["=s0", "=w1200", ""]
    
    for suffix in suffixes:
        try:
            target_url = base_img_url + suffix
            img_resp = requests.get(target_url, headers=headers, timeout=15)
            if img_resp.status_code == 200 and len(img_resp.content) > 1000:
                with open(local_path, 'wb') as f:
                    f.write(img_resp.content)
                return True
        except:
            continue
    return False

def extract_description(soup):
    """嘗試從頁面中擷取有意義的文字說明"""
    description = ""
    # Google Sites 的內容通常在 section 標籤中
    sections = soup.find_all('section')
    for section in sections:
        # 尋找包含常見關鍵字的區塊
        text = section.get_text(separator="\n", strip=True)
        if any(kw in text for kw in ["命名由來", "習性", "分布", "寄主植物"]):
            # 格式化文字
            lines = text.split('\n')
            formatted_lines = []
            for line in lines:
                if len(line.strip()) > 2:
                    # 如果是標題類型的文字，加粗
                    if any(line.startswith(kw) for kw in ["命名由來", "習性", "分布", "雄雌分辨", "寄主植物"]):
                        formatted_lines.append(f"<strong>{line}</strong>")
                    else:
                        formatted_lines.append(line)
            description += "<p>" + "</p><p>".join(formatted_lines) + "</p>"
    return description

def scrape_butterfly_to_local():
    families = ['弄蝶科', '鳳蝶科', '粉蝶科', '灰蝶科', '蛺蝶科']
    base_url = 'https://sites.google.com/view/butterfly-tw/蝴蝶圖鑑/'
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base_dir, 'images')
    if not os.path.exists(img_dir):
        os.makedirs(img_dir)
        
    sidebar_links = ""
    main_content = ""
    
    # 蝴蝶總清單（用於側邊欄）
    all_species_data = []

    for family in families:
        print(f"\n>>> 正在分析家族: {family}")
        family_url = base_url + urllib.parse.quote(family)
        
        try:
            r = requests.get(family_url, headers=headers, timeout=20)
            soup = BeautifulSoup(r.text, 'html.parser')
            
            species_links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                decoded_href = urllib.parse.unquote(href)
                if f'/蝴蝶圖鑑/{family}/' in decoded_href:
                    url = 'https://sites.google.com' + href
                    if url not in species_links: species_links.append(url)
            
            family_id = hashlib.md5(family.encode()).hexdigest()[:6]
            sidebar_links += f"<div class='sidebar-family' onclick=\"toggleFamily('{family_id}')\">{family} ▾</div>\n"
            sidebar_links += f"<div id='{family_id}' class='sidebar-species-list'>\n"

            for sp_url in species_links:
                sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
                sp_id = hashlib.md5(sp_url.encode()).hexdigest()[:8]
                sidebar_links += f"  <a href='#{sp_id}'>{sp_name}</a>\n"
                
                print(f"    - 下載中: {sp_name}")
                try:
                    r_sp = requests.get(sp_url, headers=headers, timeout=20)
                    sp_soup = BeautifulSoup(r_sp.text, 'html.parser')
                    
                    # 擷取文字說明
                    description = extract_description(sp_soup)
                    
                    # 擷取圖片
                    raw_urls = re.findall(r'https://lh3.googleusercontent.com/[^"\\ &>,\[\]()]{30,}', r_sp.text)
                    unique_images = {}
                    for url in raw_urls:
                        if '=w16383' in url or len(url) < 80: continue
                        img_id = re.sub(r'=[ws]\d+.*', '', url)
                        if img_id not in unique_images: unique_images[img_id] = url

                    valid_paths = []
                    download_tasks = []
                    for idx, (img_id, original_url) in enumerate(unique_images.items()):
                        url_hash = hashlib.md5(img_id.encode()).hexdigest()
                        filename = f"{sp_name}_{idx}_{url_hash[:6]}.jpg"
                        local_path = os.path.join(img_dir, filename)
                        download_tasks.append((original_url, local_path, headers))
                        valid_paths.append(f"images/{filename}")
                    
                    if download_tasks:
                        with ThreadPoolExecutor(max_workers=5) as executor:
                            executor.map(download_image, download_tasks)
                    
                    # 生成內容 HTML
                    final_paths = [p for p in valid_paths if os.path.exists(os.path.join(base_dir, p)) and os.path.getsize(os.path.join(base_dir, p)) > 1024]
                    
                    main_content += f"<div id='{sp_id}' class='species-section'>\n"
                    main_content += f"  <h2 class='species-header'>{sp_name} <small style='font-size:0.5em; color:#999;'>({family})</small></h2>\n"
                    main_content += f"  <div class='description'>{description}</div>\n"
                    main_content += f"  <div class='image-grid'>\n"
                    for p in final_paths:
                        main_content += f"    <div class='img-container'><img src='{p}' alt='{sp_name}' onclick='zoomImg(this)'></div>\n"
                    main_content += f"  </div>\n"
                    main_content += f"  <div style='text-align:right'><a href='{sp_url}' target='_blank' style='color:#3498db; font-size:0.8em;'>查看原始網頁 ↗</a></div>\n"
                    main_content += f"</div>\n"
                    
                except Exception as e:
                    print(f"      [失敗] {sp_name}: {e}")
                time.sleep(0.1)

            sidebar_links += "</div>\n"
        except Exception as e:
            print(f"  [家族錯誤] {family}: {e}")

    # 組合最終 HTML
    html_template = f"""
    <!DOCTYPE html>
    <html lang="zh-TW">
    <head>
        <meta charset="UTF-8">
        <title>臺灣蝴蝶與幼蟲圖鑑 - 專業本地版</title>
        <style>
            :root {{ --primary: #27ae60; --bg: #f5f6fa; --sidebar-bg: #2c3e50; --text: #2f3640; }}
            body {{ font-family: "PingFang TC", "Heiti TC", "Microsoft JhengHei", sans-serif; margin: 0; display: flex; height: 100vh; background: var(--bg); color: var(--text); overflow: hidden; }}
            
            /* Sidebar */
            #sidebar {{ width: 280px; background: var(--sidebar-bg); color: white; display: flex; flex-direction: column; flex-shrink: 0; }}
            .sidebar-header {{ padding: 25px; background: #1a252f; text-align: center; border-bottom: 1px solid #34495e; }}
            .sidebar-content {{ flex-grow: 1; overflow-y: auto; padding: 10px 0; }}
            .sidebar-family {{ padding: 12px 20px; background: #34495e; cursor: pointer; font-weight: bold; border-bottom: 1px solid #2c3e50; transition: 0.3s; }}
            .sidebar-family:hover {{ background: var(--primary); }}
            .sidebar-species-list {{ display: block; background: #1e272e; }}
            .sidebar-species-list a {{ display: block; padding: 8px 30px; color: #bdc3c7; text-decoration: none; font-size: 0.9em; transition: 0.2s; }}
            .sidebar-species-list a:hover {{ color: white; background: rgba(255,255,255,0.1); }}
            
            /* Main Area */
            #main {{ flex-grow: 1; overflow-y: auto; padding: 40px; scroll-behavior: smooth; }}
            .species-section {{ background: white; padding: 40px; border-radius: 15px; margin-bottom: 60px; box-shadow: 0 10px 30px rgba(0,0,0,0.05); }}
            .species-header {{ color: var(--primary); font-size: 2.2em; margin-top: 0; border-left: 10px solid var(--primary); padding-left: 20px; }}
            .description {{ margin: 20px 0; line-height: 1.8; color: #444; border-bottom: 1px solid #eee; padding-bottom: 20px; }}
            .description strong {{ color: var(--primary); display: block; margin-top: 15px; font-size: 1.1em; }}
            
            /* Image Grid */
            .image-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; margin-top: 30px; }}
            .img-container {{ overflow: hidden; border-radius: 10px; border: 1px solid #eee; height: 250px; background: #fafafa; display:flex; align-items:center; justify-content:center; }}
            .image-grid img {{ width: 100%; height: 100%; object-fit: cover; transition: 0.4s; cursor: pointer; }}
            .image-grid img:hover {{ transform: scale(1.08); }}
            
            /* Zoom View */
            #overlay {{ position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.9); display: none; align-items: center; justify-content: center; z-index: 1000; cursor: zoom-out; }}
            #overlay img {{ max-width: 90%; max-height: 90%; box-shadow: 0 0 50px rgba(0,0,0,0.5); }}
        </style>
    </head>
    <body>
        <div id="sidebar">
            <div class="sidebar-header">
                <h2 style="margin:0; font-size: 1.2em;">🦋 臺灣蝴蝶圖鑑</h2>
                <div style="font-size:0.7em; margin-top:10px; opacity:0.6;">本地完整離線版</div>
            </div>
            <div class="sidebar-content">
                {sidebar_links}
            </div>
        </div>
        
        <div id="main">
            {main_content}
        </div>

        <div id="overlay" onclick="this.style.display='none'"><img src="" id="overlay-img"></div>

        <script>
            function toggleFamily(id) {{
                const el = document.getElementById(id);
                el.style.display = el.style.display === 'none' ? 'block' : 'none';
            }}
            function zoomImg(img) {{
                document.getElementById('overlay-img').src = img.src;
                document.getElementById('overlay').style.display = 'flex';
            }}
        </script>
    </body>
    </html>
    """
    
    with open(os.path.join(base_dir, 'butterfly_gallery.html'), 'w', encoding='utf-8') as f:
        f.write(html_template)
    print(f"\n✨ 任務完成！請打開 Repo/butterfly/butterfly_gallery.html 觀看結果。")

if __name__ == '__main__':
    scrape_butterfly_to_local()
