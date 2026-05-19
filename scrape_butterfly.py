import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
import re
import os
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

# --- 優化參數 ---
MAX_WORKERS = 40  
TIMEOUT = 20

def get_stable_img_id(url):
    """從 Google Sites URL 提取穩定的圖片唯一標識碼"""
    clean = re.sub(r'=[ws]\d+.*', '', url)
    match = re.search(r'/([^/]+)$', clean)
    if match:
        return match.group(1)[:50]
    return hashlib.md5(clean.encode()).hexdigest()[:16]

def download_image(img_info):
    img_url, local_path, headers = img_info
    if os.path.exists(local_path) and os.path.getsize(local_path) > 1024:
        return True
    try:
        clean_url = re.sub(r'=[ws]\d+.*', '', img_url)
        download_url = clean_url + "=s0"
        img_resp = requests.get(download_url, headers=headers, timeout=TIMEOUT)
        if img_resp.status_code != 200:
            img_resp = requests.get(img_url, headers=headers, timeout=TIMEOUT)
        if img_resp.status_code == 200:
            with open(local_path, 'wb') as f:
                f.write(img_resp.content)
            return True
    except:
        pass
    return False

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

def generate_html_embedded(db, base_dir):
    """將資料直接嵌入 HTML，解決瀏覽器 CORS 限制問題"""
    json_data_str = json.dumps(db, ensure_ascii=False)
    
    html_template = f"""
    <!DOCTYPE html>
    <html lang="zh-TW">
    <head>
        <meta charset="UTF-8">
        <title>臺灣蝴蝶圖鑑 - 本地離線完整版</title>
        <style>
            :root {{ --primary: #27ae60; --sidebar-bg: #2c3e50; --content-bg: #f8f9fa; }}
            body {{ font-family: "PingFang TC", "Microsoft JhengHei", sans-serif; margin: 0; display: flex; height: 100vh; overflow: hidden; background: var(--content-bg); color: #333; }}
            
            /* Sidebar */
            #sidebar {{ width: 320px; background: var(--sidebar-bg); color: white; display: flex; flex-direction: column; flex-shrink: 0; box-shadow: 2px 0 10px rgba(0,0,0,0.2); z-index: 10; }}
            .sidebar-header {{ padding: 25px 20px; background: #1a252f; text-align: center; border-bottom: 1px solid #34495e; }}
            .sidebar-list {{ flex: 1; overflow-y: auto; scrollbar-width: thin; }}
            .family-group {{ border-bottom: 1px solid #34495e; }}
            .family-name {{ padding: 15px 20px; background: #34495e; cursor: pointer; font-weight: bold; display: flex; justify-content: space-between; align-items: center; transition: 0.3s; }}
            .family-name:hover {{ background: var(--primary); }}
            .species-list {{ background: #1e272e; display: none; }}
            .species-item {{ padding: 10px 40px; cursor: pointer; color: #bdc3c7; font-size: 0.95em; border-bottom: 1px solid #2c3e50; transition: 0.2s; }}
            .species-item:hover {{ background: rgba(255,255,255,0.1); color: white; }}
            .species-item.active {{ border-left: 5px solid var(--primary); color: white; background: #27ae6033; }}

            /* Content Area */
            #main-container {{ flex: 1; display: flex; flex-direction: column; overflow: hidden; }}
            #welcome {{ flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #95a5a6; }}
            #content {{ flex: 1; overflow-y: auto; padding: 40px; display: none; scroll-behavior: smooth; }}
            
            .species-title {{ color: var(--primary); font-size: 2.8em; margin: 0 0 25px 0; border-left: 12px solid var(--primary); padding-left: 25px; line-height: 1.2; }}
            .info-card {{ background: white; padding: 35px; border-radius: 15px; box-shadow: 0 5px 25px rgba(0,0,0,0.05); line-height: 2; margin-bottom: 40px; font-size: 1.1em; }}
            .info-card p {{ margin: 0 0 15px 0; }}
            .info-card b {{ color: var(--primary); display: block; margin-top: 20px; font-size: 1.2em; border-bottom: 1px solid #eee; padding-bottom: 5px; }}
            
            .gallery {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 25px; }}
            .img-wrap {{ background: white; padding: 10px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); transition: 0.3s; }}
            .img-wrap:hover {{ transform: translateY(-5px); box-shadow: 0 8px 30px rgba(0,0,0,0.15); }}
            .gallery img {{ width: 100%; border-radius: 8px; cursor: zoom-in; display: block; object-fit: contain; }}
            
            /* Overlay */
            #overlay {{ position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.95); display: none; align-items: center; justify-content: center; z-index: 1000; cursor: zoom-out; }}
            #overlay img {{ max-width: 95%; max-height: 95%; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <div id="sidebar">
            <div class="sidebar-header">
                <h2 style="margin:0;">🦋 臺灣蝴蝶圖鑑</h2>
                <div style="font-size:0.8em; margin-top:5px; opacity:0.5;">本地完整版 (點擊載入)</div>
                <div style="font-size:0.7em; margin-top:5px; opacity:0.4;">
                    資料來源：<a href="https://sites.google.com/view/butterfly-tw/" target="_blank" style="color: #3498db; text-decoration: none;">臺灣蝴蝶網路圖鑑</a>
                </div>
            </div>
            <div class="sidebar-list" id="sidebar-list"></div>
        </div>
        
        <div id="main-container">
            <div id="welcome">
                <div style="font-size: 6em;">🦋</div>
                <h2 style="margin-top:0;">歡迎使用蝴蝶電子圖鑑</h2>
                <p>請點選左側選單中的蝴蝶，即可即時瀏覽詳細資料與照片</p>
            </div>
            <div id="content">
                <div id="detail-view"></div>
            </div>
        </div>

        <div id="overlay" onclick="this.style.display='none'"><img src="" id="overlay-img"></div>

        <script>
            const butterflyData = {json_data_str};
            
            function init() {{
                const list = document.getElementById('sidebar-list');
                for (const family in butterflyData) {{
                    const group = document.createElement('div');
                    group.className = 'family-group';
                    
                    const fHeader = document.createElement('div');
                    fHeader.className = 'family-name';
                    fHeader.innerHTML = `<span>${{family}}</span><span class='arrow'>▾</span>`;
                    fHeader.onclick = () => {{
                        const sList = fHeader.nextElementSibling;
                        const isHidden = sList.style.display === 'none' || sList.style.display === '';
                        sList.style.display = isHidden ? 'block' : 'none';
                        fHeader.querySelector('.arrow').innerText = isHidden ? '▴' : '▾';
                    }};
                    
                    const sList = document.createElement('div');
                    sList.className = 'species-list';
                    
                    butterflyData[family].forEach(sp => {{
                        const item = document.createElement('div');
                        item.className = 'species-item';
                        item.innerText = sp.name;
                        item.onclick = (e) => {{
                            // 移除其他項目的 active 樣式
                            document.querySelectorAll('.species-item').forEach(i => i.classList.remove('active'));
                            item.classList.add('active');
                            showSpecies(sp);
                        }};
                        sList.appendChild(item);
                    }});
                    
                    group.appendChild(fHeader);
                    group.appendChild(sList);
                    list.appendChild(group);
                }}
            }}

            function showSpecies(sp) {{
                document.getElementById('welcome').style.display = 'none';
                const content = document.getElementById('content');
                content.style.display = 'block';
                content.scrollTop = 0;
                
                const imgsHtml = sp.images.map(img => `
                    <div class="img-wrap">
                        <img src="${{img}}" onclick="zoomImg(this)">
                    </div>
                `).join('');
                
                document.getElementById('detail-view').innerHTML = `
                    <h1 class="species-title">${{sp.name}}</h1>
                    <div class="info-card">
                        ${{sp.desc || '<p style="color:#999">此物種尚無詳細文字說明。</p>'}}
                    </div>
                    <div class="gallery">
                        ${{imgsHtml}}
                    </div>
                    <div style="margin-top:50px; text-align:right; border-top:1px solid #eee; padding-top:20px;">
                        <a href="${{sp.url}}" target="_blank" style="color:#3498db; text-decoration:none; font-size:0.9em;">在 臺灣蝴蝶網路圖鑑 中查看 ↗</a>
                    </div>
                `;
            }}

            function zoomImg(img) {{
                document.getElementById('overlay-img').src = img.src;
                document.getElementById('overlay').style.display = 'flex';
            }}

            init();
        </script>
    </body>
    </html>
    """
    with open(os.path.join(base_dir, 'butterfly_gallery.html'), 'w', encoding='utf-8') as f:
        f.write(html_template)

def scrape_butterfly_to_local():
    families = ['弄蝶科', '鳳蝶科', '粉蝶科', '灰蝶科', '蛺蝶科']
    base_url = 'https://sites.google.com/view/butterfly-tw/蝴蝶圖鑑/'
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'}
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base_dir, 'images')
    if not os.path.exists(img_dir): os.makedirs(img_dir)
    
    data_file = os.path.join(base_dir, 'butterfly_data.json')
    if os.path.exists(data_file):
        with open(data_file, 'r', encoding='utf-8') as f: db = json.load(f)
    else: db = {}

    for family in families:
        print(f"\n>>> 正在掃描家族: {family}")
        if family not in db: db[family] = []
        try:
            r = requests.get(base_url + urllib.parse.quote(family), headers=headers, timeout=20)
            soup = BeautifulSoup(r.text, 'html.parser')
            species_links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                if f'/蝴蝶圖鑑/{family}/' in urllib.parse.unquote(href):
                    url = 'https://sites.google.com' + href
                    if url not in species_links: species_links.append(url)
            
            existing_names = [sp['name'] for sp in db[family]]
            for sp_url in species_links:
                sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
                if sp_name in existing_names:
                    print(f"    - 跳過已處理: {sp_name}")
                    continue

                print(f"    - 下載中: {sp_name}")
                try:
                    r_sp = requests.get(sp_url, headers=headers, timeout=20)
                    sp_soup = BeautifulSoup(r_sp.text, 'html.parser')
                    desc = extract_description(sp_soup)
                    raw_urls = re.findall(r'https://lh3.googleusercontent.com/[^"\\ &>,\[\]()]{30,}', r_sp.text)
                    unique_img_urls = []
                    seen_ids = set()
                    for url in raw_urls:
                        if '=w16383' in url or len(url) < 80: continue
                        img_id = get_stable_img_id(url)
                        if img_id not in seen_ids:
                            seen_ids.add(img_id); unique_img_urls.append((url, img_id))

                    local_paths = []
                    download_tasks = []
                    for img_url, img_id in unique_img_urls:
                        filename = f"{img_id}.jpg"
                        local_path = os.path.join(img_dir, filename)
                        download_tasks.append((img_url, local_path, headers))
                        local_paths.append(f"images/{filename}")
                    
                    if download_tasks:
                        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                            executor.map(download_image, download_tasks)
                    
                    db[family].append({ "name": sp_name, "desc": desc, "images": local_paths, "url": sp_url })
                    with open(data_file, 'w', encoding='utf-8') as f: json.dump(db, f, ensure_ascii=False, indent=2)
                except: print(f"      [錯誤] {sp_name}")
        except: continue

    # 產生成最終嵌入式網頁
    generate_html_embedded(db, base_dir)
    print(f"\n✨ 全部完成！網頁已嵌入資料，可直接雙擊開啟。")

if __name__ == '__main__':
    scrape_butterfly_to_local()
