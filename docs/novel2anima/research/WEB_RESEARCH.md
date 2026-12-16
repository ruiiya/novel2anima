# Novel2Anima — Web Research qua Obscura MCP

Trạng thái: **tích hợp ở tầng agent (MCP)**. Không thêm tool Python, không thêm bảng DB,
không thay đổi pipeline. Obscura là browser engine bên ngoài; DB vẫn chỉ nhận catalog có
provenance và Story/Shot/Prompt như cũ.

## 1. Vì sao dùng MCP

AI cần **tìm** trang (search) rồi **đọc** trang (kể cả trang render bằng JavaScript) và
**trích xuất** đúng trường cần. MCP cho agent gọi trực tiếp các thao tác đó trên một
phiên browser sống, không phải sinh thêm script/CLI trung gian:

| Nhu cầu | Tool MCP |
|---|---|
| Tìm URL từ câu hỏi | `web_search` (bật bằng env, xem §3) |
| Mở trang | `browser_navigate` |
| Đọc nội dung | `browser_markdown`, `browser_snapshot`, `browser_links` |
| Trích trường có cấu trúc | `browser_extract`, `browser_evaluate` |
| Điều hướng/tương tác | `browser_click`, `browser_fill_form`, `browser_scroll`, `browser_tab_*` |
| Bằng chứng hình ảnh (tuỳ chọn) | `browser_screenshot` (không lưu vào DB) |
| Gỡ lỗi trang | `browser_network_requests`, `browser_console_messages` |

Không dùng CDP/Playwright cho việc tra cứu thông thường: thêm dependency, thêm process,
không cần thiết. CDP chỉ dùng khi cần screencast hoặc điều khiển ngoài agent.

## 2. Cài đặt

- Obscura **0.2.8** bản Windows x86_64 **stealth** (có render). Mặc định cài tại
  `C:\Users\user\AppData\Local\Programs\obscura` và đã có trong PATH.
- Kiểm tra: `obscura --version` → `obscura 0.2.8`.
- Nếu dùng máy khác: tải `obscura-x86_64-windows-stealth.zip` từ Releases, giải nén, giữ
  các DLL cạnh `obscura.exe` và `obscura-worker.exe`, thêm thư mục vào PATH.

## 3. Cấu hình MCP

OpenCode (`~/.config/opencode/opencode.json`) và Claude Desktop
(`%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcp": {
    "servers": {
      "obscura": {
        "type": "local",
        "command": [
          "C:\\Users\\user\\AppData\\Local\\Programs\\obscura\\obscura.exe",
          "mcp",
          "--stealth",
          "--obey-robots"
        ],
        "environment": {
          "OBSCURA_WEB_SEARCH": "keenable"
        }
      }
    }
  }
}
```

- `--obey-robots`: bắt buộc. Trang bị `robots.txt` cấm sẽ trả lỗi, agent phải dừng.
- `OBSCURA_WEB_SEARCH=keenable`: mới làm tool `web_search` xuất hiện. Không có biến này
  thì chỉ có các tool `browser_*`.
- `--slim` (tuỳ chọn): giảm danh sách tool quảng bá để tiết kiệm context; tool khác vẫn
  gọi được bằng tên.
- Muốn tiết kiệm context hơn nữa: bỏ `--stealth` khi chỉ cần đọc trang công khai; stealth
  dùng cho nhất quán fingerprint/chặn tracker, **không phải** để vượt chặn.
- Sau khi sửa config, OpenCode tự reload; Claude Desktop phải thoát hẳn rồi mở lại.

Kiểm tra: `opencode mcp list` → `✓ obscura connected`.

## 4. Quy trình research chuẩn

1. **Chốt câu hỏi** cần trả lời (vd: “outfit canon của Hasumi (Swimsuit) gồm gì?”) và
   ghi rõ đây là tra cứu cho Visual Bible hay cho catalog.
2. **Discovery**: `web_search` với truy vấn ngắn, thêm tên tác phẩm trong ngoặc. Chỉ dùng
   `title/url/snippet` để chọn nguồn, **không** trích snippet làm bằng chứng cuối.
3. **Ưu tiên nguồn**: trang chính thức/nhà phát triển > wiki chính thức > wiki cộng đồng
   > blog. Ghi lại loại nguồn.
4. **Đọc trang**: `browser_navigate` → `browser_markdown` (hoặc `browser_extract` với
   `schema` để lấy đúng trường). Với trang dài, yêu cầu `max_chars` phù hợp; không dump
   toàn bộ trang vào ngữ cảnh nếu chỉ cần một mục.
5. **Đối chiếu chéo** ít nhất hai nguồn cho claim ảnh hưởng tới identity/outfit; mâu thuẫn
   thì ghi `CONFLICT`, thiếu thì `UNKNOWN` — không tự chọn.
6. **Ghi provenance** vào `RESEARCH_VISUAL.references`: `url`, `retrieved_at`, `nguồn`,
   `claim` được hỗ trợ, `trích đoạn` ngắn. Kết quả nghiên cứu kết tinh thành
   `visual_bible` + `research_summary` để người dùng duyệt.

Ví dụ một vòng (khái niệm):

```text
web_search("Hasumi swimsuit Blue Archive outfit")
→ chọn 2 URL
browser_navigate(url_1); browser_markdown()  → trích mô tả outfit
browser_navigate(url_2); browser_extract({ "hair": "h1", ... })
→ ghi references + research_summary, nêu rõ điểm chưa chắc chắn
```

## 5. Ranh giới bắt buộc

| Quy tắc | Cách thực hiện |
|---|---|
| Metadata-only | Không tải/đóng gói ảnh, portrait, skeleton. Screenshot chỉ để người dùng xem, không nhập DB. |
| Tôn trọng robots.txt | Luôn chạy MCP với `--obey-robots`. Lỗi robots là kết quả hợp lệ, không thử lách. |
| Không vượt bot wall | Gặp “Just a moment…”, “Performing security verification”, “Checking your connection…” → dừng, ghi `BLOCKED`, báo người dùng. Không bật stealth/đổi UA/proxy để vượt. |
| Không login wall | Không dùng cookie/tài khoản cá nhân để lấy nội dung sau đăng nhập. |
| Không tự xác nhận | Dữ liệu web là `CANDIDATE`/`UNVERIFIED` cho tới khi có bằng chứng rõ; không tự gán tuổi, giới tính, quan hệ, canon outfit. |
| Không thay catalog | Web research không ghi thẳng `characters`/`outfits`; muốn nhập phải qua `novel2anima-catalog-ingest` với `source_registry`, license, hash. |
| Danh bạ nguồn | Danh sách nguồn được phép/loại trừ vẫn theo `docs/novel2anima/DATABASE_SOURCES.md`. |

## 6. Giới hạn kỹ thuật (0.2.8)

| Giới hạn | Giá trị/khoá |
|---|---|
| Nav timeout | 30 s (`OBSCURA_NAV_TIMEOUT_MS`) |
| Script deadline | 30 s (`OBSCURA_SCRIPT_DEADLINE_MS`) |
| `browser_evaluate` | 5 s mặc định (`timeoutMs`) |
| `web_search` | tối đa 50 kết quả; API công khai giới hạn theo IP, đặt `KEENABLE_API_KEY` để tăng |
| SSRF | chặn loopback/RFC1918/link-local; dev server nội bộ cần `--allow-private-network` |
| Phiên | MCP giữ một browser session; mỗi tab giữ runtime tới khi đóng |
| Context | Trang dài làm tốn token: ưu tiên `browser_extract`/`browser_markdown` có giới hạn thay vì đọc toàn bộ |

## 7. Kết quả kiểm chứng (2026-12)

| Trường hợp | Kết quả |
|---|---|
| `web_search` qua MCP + Keenable | Trả title/url/snippet đúng |
| Trang render JS (`quotes.toscrape.com/js`) | `--dump markdown` lấy đủ nội dung sau khi JS chạy |
| Wikipedia API (`action=query&prop=extracts`) | Trả JSON sạch, dùng được |
| `bluearchive.fandom.com` | Bot wall Cloudflare → `BLOCKED`, dừng đúng policy |
| `bluearchive.wiki` (Miraheze) | “Checking your connection…” → `BLOCKED`, dừng đúng policy |
| `--obey-robots` trên URL bị cấm | Exit 1, “Blocked by robots.txt” |
| Google `/search?q=` | Bị chuyển tới `/sorry/` (captcha) — phải coi là `BLOCKED` |

Hệ quả: `--obey-robots` là lớp hỗ trợ, không thay trách nhiệm của agent — có trang vẫn trả captcha dù đã bật cờ (ví dụ Google `/search`). Gặp captcha/bot wall thì dừng. Obscura **không** mở khoá các wiki đang chặn bot. Với các nguồn đó, tiếp tục dùng
export/API chính thức đã có trong `database/imports` hoặc dữ liệu người dùng cung cấp; không
dùng stealth để lách.

## 8. Nối vào pipeline

```text
Story (đã duyệt)
  → RESEARCH_VISUAL   (web research + Visual Bible + references)
  → STORYBOARD        (dùng visual_bible đã duyệt)
  → ShotSpec → Continuity → Anima Prompt → QA → Seal → Export
```

- Web research chỉ phục vụ bước `RESEARCH_VISUAL` và tra cứu catalog; không tạo Story,
  không sửa Shot, không sinh prompt.
- Claim từ web phải xuất hiện trong `RESEARCH_VISUAL.references`; thiếu nguồn thì hạ xuống
  `UNKNOWN`/`NEEDS_REVIEW`.
- Nếu trích nguyên văn vào Story brief, lưu ở `story_sources` (immutable) kèm `source_kind`
  và nhãn; không sửa bản ghi cũ.

## 9. Checklist QA cho research

- [ ] Mỗi claim identity/outfit có URL + thời điểm truy cập.
- [ ] Có ít nhất hai nguồn độc lập cho claim ảnh hưởng lớn, hoặc ghi rõ chỉ một nguồn.
- [ ] Không có ảnh/portrait được tải hoặc nhập.
- [ ] Không có trang bot-wall/login-wall nào bị vượt.
- [ ] Điểm chưa chắc chắn giữ `UNKNOWN`/`CONFLICT`, không đoán.
- [ ] Không có dữ liệu web nào được ghi `VERIFIED` khi chưa có kiểm chứng của người dùng.

## 10. Xử lý sự cố

| Hiện tượng | Nguyên nhân/cách xử lý |
|---|---|
| Không thấy `web_search` | Thiếu `OBSCURA_WEB_SEARCH=keenable` trong env của MCP; sửa config rồi reload |
| `opencode mcp list` báo `pending` | Lệnh/đường dẫn sai, hoặc thiếu DLL cạnh `obscura.exe` |
| `Access to private/internal IP ... not allowed` | Thêm `--allow-private-network` khi cần dev server nội bộ |
| Trang trả “Just a moment…” | Bot wall; ghi `BLOCKED`, không lách |
| Kết quả search rỗng | Truy vấn quá dài/tiếng Việt; thử từ khoá tiếng Anh + tên tác phẩm |
| Token phình to | Dùng `browser_extract` với schema thay vì `browser_markdown` cả trang |