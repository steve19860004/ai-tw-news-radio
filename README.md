# AI × 台灣 重點聽新聞（用聽的新聞電台 App）

專為「用聽的」設計的新聞速報播放器，自動整理網路上最新 **AI 重點新聞** 與 **台灣重點新聞**，支援電腦瀏覽器與手機 PWA（加入主畫面）。

## 快速啟動

1. 直接雙擊 **`start_news_radio.bat`**
2. 瀏覽器會自動開啟 `http://127.0.0.1:8787`
3. 按下中央 **▶ 播放** 即可連續收聽全部新聞（預設自動選用繁體中文 `zh-TW` 語音）
4. 點擊右上角 **「更新最新新聞」** 即可即時重新抓取最新 Google News RSS（AI 焦點＋台灣焦點）

## 手機用聽的方式

- 電腦執行 `start_news_radio.bat` 後，終端機會顯示同 Wi-Fi 網址（例如 `http://192.168.x.x:8787`）。
- 手機連同一個 Wi-Fi 打開該網址，並選「加入主畫面」，就能當作 App 使用，且支援耳機／鎖定畫面控制（Media Session API）。

## 檔案說明

- `index.html`：Podcast／電台風格語音播放器（內建今日精選新聞備援，離線也可直接雙擊開啟收聽）
- `news_data.json`：最新抓取或整理的新聞與播報稿
- `fetch_news.py`：即時抓取 Google News 台灣 RSS（AI＋台灣頭條）並產生口語化播報稿
- `server.py`：零相依本機伺服器（支援 `/api/news` 與 `POST /api/refresh`）
- `manifest.json`：PWA 設定檔
- `start_news_radio.bat`：一鍵啟動腳本
