# 🦋 臺灣蝴蝶圖鑑 (Offline Butterfly Encyclopedia)

本專案是一個用於抓取並離線瀏覽「臺灣蝴蝶網路圖鑑」資料的工具。透過此工具，您可以將網站上的蝴蝶資訊（包含科別、名稱、習性、分布及照片）下載到本地，並透過簡潔的網頁介面進行瀏覽。

## 🌐 原始資料來源

- **網站名稱**：[臺灣蝴蝶網路圖鑑](https://sites.google.com/view/butterfly-tw/)
- **著作權人**：社團法人台灣蝴蝶保育學會 (The Butterfly Conservation Society of Taiwan)
- **攝影貢獻**：黃行七 (maraho)、呂晟智 (irrubescens) 等

> [!IMPORTANT]
> 本專案僅供個人學習與學術研究使用。所有蝴蝶資料、文字說明與圖片之著作權皆歸「台灣蝴蝶保育學會」所有。請尊重原作者辛勤建立的資料，切勿將內容用於商業用途或在未經授權的情況下大規模散佈。

---

## ✨ 功能特色

- **自動化抓取**：自動走訪五大蝴蝶家族（弄蝶、鳳蝶、粉蝶、灰蝶、蛺蝶），下載完整圖鑑內容。
- **本地化圖片**：將蝴蝶照片下載至本地，支援離線查看。
- **雙瀏覽模式**：
  - **嵌入式 HTML (`butterfly_gallery.html`)**：無需伺服器，直接雙擊即可在瀏覽器開啟。
  - **Flask 伺服器 (`app.py`)**：提供更豐富的互動功能與編輯介面。
- **多執行緒加速**：使用 `ThreadPoolExecutor` 加速圖片下載流程。

## 🚀 快速開始

### 1. 安裝依賴
確保您的環境已安裝 Python 3.x，並安裝所需套件：

```bash
pip install requests beautifulsoup4 flask
```

### 2. 抓取資料
執行抓取腳本以建立本地資料庫與下載圖片：

```bash
python scrape_butterfly.py
```
*這將會產生 `butterfly_data.json` 並下載圖片至 `images/` 資料夾。*

### 3. 瀏覽圖鑑
您可以選擇以下任一方式瀏覽：

- **方式 A (最簡單)**：直接使用瀏覽器開啟專案根目錄下的 `butterfly_gallery.html`。
- **方式 B (網頁伺服器)**：執行 Flask 應用程式：
  ```bash
  python app.py
  ```
  然後在瀏覽器中開啟 `http://localhost:5000`。

---

## 📂 檔案結構

- `scrape_butterfly.py`: 核心抓取程式。
- `app.py`: Flask 後端伺服器。
- `butterfly_gallery.html`: 自帶資料的離線網頁版（由抓取程式自動產生）。
- `butterfly_data.json`: 抓取下來的結構化資料。
- `images/`: 儲存蝴蝶照片。
- `templates/`: Flask 用的網頁模板。

## 📜 授權說明

本專案程式碼部分採用 **MIT License** 授權。
關於資料內容之著作權，請參閱 [LICENSE](LICENSE) 檔案中的重要聲明。
