import requests
from bs4 import BeautifulSoup
import time
import urllib.parse
import re
import os
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

def download_image(img_info):
    img_url, local_path, headers = img_info
    # 如果檔案已存在且大小正常，則跳過
    if os.path.exists(local_path) and os.path.getsize(local_path) > 1024:
        return True
    try:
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
        
    db = {} # 存放所有物種資料

    for family in families:
        print(f"\n>>> 掃描家族: {family}")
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
            
            for sp_url in species_links:
                sp_name = urllib.parse.unquote(sp_url.split('/')[-1])
                print(f"    - 處理中: {sp_name}")
                try:
                    r_sp = requests.get(sp_url, headers=headers, timeout=20)
                    sp_soup = BeautifulSoup(r_sp.text, 'html.parser')
                    
                    desc = extract_description(sp_soup)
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
                    
                    # 平行下載
                    with ThreadPoolExecutor(max_workers=5) as executor:
                        executor.map(download_image, download_tasks)
                    
                    # 存入資料庫
                    db[family].append({
                        "name": sp_name,
                        "desc": desc,
                        "images": local_paths,
                        "url": sp_url
                    })
                except:
                    print(f"      [跳過] {sp_name} 發生錯誤")
        except:
            continue

    # 儲存 JSON 資料
    with open(os.path.join(base_dir, 'butterfly_data.json'), 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

    # 產生成點擊載入版的 HTML
    html_template = """
    <!DOCTYPE html>
    <html lang="zh-TW">
    <head>
        <meta charset="UTF-8">
        <title>臺灣蝴蝶圖鑑 - 互動本地版</title>
        <style>
            :root { --primary: #27ae60; --sidebar-w: 300px; }
            body { font-family: sans-serif; margin: 0; display: flex; height: 100vh; overflow: hidden; background: #f4f7f6; }
            #sidebar { width: var(--sidebar-w); background: #2c3e50; color: white; display: flex; flex-direction: column; }
            .sidebar-header { padding: 20px; background: #1a252f; text-align: center; }
            .sidebar-list { flex: 1; overflow-y: auto; }
            .family-group { border-bottom: 1px solid #34495e; }
            .family-name { padding: 12px 20px; background: #34495e; cursor: pointer; font-weight: bold; display: flex; justify-content: space-between; }
            .species-list { background: #1e272e; display: none; }
            .species-item { padding: 8px 35px; cursor: pointer; color: #bdc3c7; font-size: 0.9em; border-bottom: 1px solid #2c3e50; }
            .species-item:hover { background: var(--primary); color: white; }
            
            #content { flex: 1; overflow-y: auto; padding: 40px; display: none; }
            #welcome { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #7f8c8d; }
            
            .species-title { color: var(--primary); font-size: 2.5em; margin: 0 0 20px 0; border-left: 10px solid var(--primary); padding-left: 20px; }
            .desc-box { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 5px 15px rgba(0,0,0,0.05); line-height: 1.8; margin-bottom: 30px; }
            .desc-box b { color: var(--primary); display: block; margin-top: 15px; }
            
            .gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
            .gallery img { width: 100%; border-radius: 10px; border: 1px solid #ddd; cursor: pointer; transition: 0.3s; }
            .gallery img:hover { transform: scale(1.02); box-shadow: 0 5px 20px rgba(0,0,0,0.1); }
        </style>
    </head>
    <body>
        <div id="sidebar">
            <div class="sidebar-header">🦋 臺灣蝴蝶圖鑑</div>
            <div class="sidebar-list" id="sidebar-list"></div>
        </div>
        <div id="welcome">
            <h1 style="font-size: 4em; margin: 0;">🦋</h1>
            <p>請從左側選單選擇蝴蝶查看詳細資料</p>
        </div>
        <div id="content">
            <div id="detail-view"></div>
        </div>

        <script>
            let butterflyData = {};
            
            async function init() {
                const resp = await fetch('butterfly_data.json');
                butterflyData = await resp.json();
                renderSidebar();
            }

            function renderSidebar() {
                const list = document.getElementById('sidebar-list');
                for (const family in butterflyData) {
                    const group = document.createElement('div');
                    group.className = 'family-group';
                    group.innerHTML = `<div class="family-name" onclick="this.nextElementSibling.style.display = this.nextElementSibling.style.display === 'block' ? 'none' : 'block'"><span>${family}</span><span>▾</span></div>`;
                    
                    const sList = document.createElement('div');
                    sList.className = 'species-list';
                    butterflyData[family].forEach(sp => {
                        const item = document.createElement('div');
                        item.className = 'species-item';
                        item.innerText = sp.name;
                        item.onclick = () => showSpecies(sp);
                        sList.appendChild(item);
                    });
                    group.appendChild(sList);
                    list.appendChild(group);
                }
            }

            function showSpecies(sp) {
                document.getElementById('welcome').style.display = 'none';
                const content = document.getElementById('content');
                content.style.display = 'block';
                content.scrollTop = 0;
                
                let imgsHtml = sp.images.map(img => `<img src="${img}" onclick="window.open(this.src)">`).join('');
                
                document.getElementById('detail-view').innerHTML = `
                    <h1 class="species-title">${sp.name}</h1>
                    <div class="desc-box">${sp.desc || '暫無文字說明'}</div>
                    <div class="gallery">${imgsHtml}</div>
                    <p style="text-align:right; margin-top:40px;"><a href="${sp.url}" target="_blank" style="color:#999; font-size:0.8em; text-decoration:none;">查看原始網頁 ↗</a></p>
                `;
            }

            init();
        </script>
    </body>
    </html>
    """
    with open(os.path.join(base_dir, 'butterfly_gallery.html'), 'w', encoding='utf-8') as f:
        f.write(html_template)
    print(f"\n✨ 任務完成！已優化為「點擊載入」模式。請開啟 butterfly_gallery.html")

if __name__ == '__main__':
    scrape_butterfly_to_json()
