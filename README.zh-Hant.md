# Claude Skill：一次過取得所有網站的 Google Search Console 及 Bing Webmaster Tools 報告

[English](README.md)

一個免費的 Claude Skill（亦可當作一般 Python 程式使用），自動讀取你**所有網站**的 **Google Search Console** 及 **Bing Webmaster Tools** 數據，整合成一份 Excel 報告：每個網站的點擊及曝光，最近 28 日與之前 28 日比較、最近 3 個月與之前 3 個月比較，並按組別計算總數。

適合管理大量網站的人：SEO 顧問、代理商，以及擁有多個利基網站或程式化網站的站長。我本人每星期都用它檢查自己 500 多個網站。

![報告摘要工作表](assets/report-summary.png)

## 功能

- 透過官方 API 讀取你**全部** Search Console 資源及 Bing Webmaster 網站。
- 將 `www`、非 `www` 及 `sc-domain:` 資源合併為每個網站一行。
- 比較 **28 日與之前 28 日**、**3 個月與之前 3 個月**，分別顯示 Google、Bing 及合計數字。
- 按組別（例如內容網站、工具網站、目錄網站）分類並計算總數。
- 可在 `config.json` 列出客戶網站，報告會自動排除。
- 選用功能：找出**已過期的網域**（Cloudflare 及 Google DNS 均無法解析），並在你確認後從 Search Console 及 Bing 移除。
- 預設只讀取，不會更改任何設定。

輸出檔案：`reports/search_console_bing_report_<日期>.xlsx`（工作表：Summary、All sites、By group、Notes）及 `reports/last_summary.json`。

## 十秒試用（毋須任何帳戶）

```bash
git clone https://github.com/ivancyso/claude-skill-search-console-bing-report
cd claude-skill-search-console-bing-report
pip install openpyxl
python3 scripts/report.py --demo
```

## 安裝為 Claude Skill

**Claude Code**
```bash
git clone https://github.com/ivancyso/claude-skill-search-console-bing-report ~/.claude/skills/search-console-bing-report
```
然後對 Claude 說：「幫我做所有網站的 Search Console 及 Bing 報告。」

**Claude 應用程式（claude.ai／桌面版）**：將此 repo 下載為 ZIP，再在應用程式設定中加入為自訂 Skill。由於程式需要在你的電腦上執行，建議使用 Claude Code 或桌面版。

## 初次設定

**一、安裝**
```bash
pip install -r requirements.txt
```

**二、Google Search Console 存取權**
1. 在 [Google Cloud Console](https://console.cloud.google.com/) 建立專案，並啟用 **Google Search Console API**。
2. 在「API 和服務 > 憑證」建立類型為**桌面應用程式**的 **OAuth 用戶端 ID**，下載 JSON 檔並命名為 `client_secret.json`。
3. 登入一次：
   ```bash
   python3 scripts/google_auth.py client_secret.json
   ```
   程式會將唯讀權杖儲存於 `~/.config/search-console-bing-report/google_token.json`。
   如需使用移除過期網域功能，請加上 `--allow-remove`。

**三、Bing Webmaster Tools 存取權**

在 Bing Webmaster Tools 開啟「設定 > API 存取」，產生 API 金鑰，然後：
```bash
export BING_API_KEY="你的金鑰"
```

**四、選用設定**
```bash
cp config.example.json config.json
```
| 設定 | 用途 |
|---|---|
| `exclude` | 要排除的網域（例如客戶網站），其子網域亦會一併排除。 |
| `groups` | `網域: 組別名稱`，用於 By group 工作表。 |
| `timezone` | 用於計算「兩日前」（數據最後完整的一日）。 |
| `output_dir` | 報告儲存位置，預設為 `reports`。 |
| `never_remove` | 永遠不會被視為過期的網域。 |
| `safety_cap` | 若疑似過期的網域多於此數目，將停止移除。預設為 25。 |

## 使用方法

```bash
python3 scripts/report.py                   # 完整報告
python3 scripts/report.py --skip-bing       # 只取 Google 數據
python3 scripts/report.py --check-expired   # 同時列出過期網域
python3 scripts/report.py --remove-expired  # 移除過期網域（執行前會先詢問）
python3 scripts/report.py --open            # 完成後自動開啟報告
```

可用 cron 或排程工作每星期執行一次。由於 Bing API 有速率限制，網站數目較多時約需 10 至 20 分鐘。

## 常見問題

**我的數據會被傳送到其他地方嗎？** 不會。程式只會連接 Google 及 Bing 的 API（檢查過期網域時亦會查詢公共 DNS），所有數據均保留在你的電腦上。

**為何部分網站的 Bing 數字為 0？** 該網站未在 Bing Webmaster Tools 驗證，或沒有 Bing 流量。這些網站會列於 Notes 工作表。

**不用 Claude 也可以使用嗎？** 可以。`scripts/report.py` 是一般 Python 程式，不依賴 Claude。

## 延伸學習

- [Google Search Console 課程](https://www.hdcourse.com/video-course/google-search-console/)：了解數字背後的意思，以及下一步應改善甚麼
- [Bing Webmaster Tools 課程](https://www.hdcourse.com/video-course/bing-webmaster-tool/)
- 需要 SEO 或 GEO 協助？[HDcourse SEO 服務](https://www.hdcourse.com/seo/seo-company/)

## 關於作者

**Ivan So**，香港 [HDcourse](https://www.hdcourse.com/) 的 AI 培訓導師及 SEO 顧問，擁有逾 20 年數碼營銷及 SEO 經驗。

採用 MIT 授權。歡迎提交 Issue 及 Pull Request。
