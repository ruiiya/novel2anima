---
name: novel2anima-database
description: "Quản lý SQLite migration, Story/Shot revisions, catalog và export prompt Anima; DB kết thúc ở prompt, không liên quan render."
---
# Novel2Anima — Database Manager
## Studio V6 — áp dụng khi Story được quản lý theo quy trình Studio

Đọc `docs/novel2anima/STUDIO_V6.md` và dùng `novel2anima-studio-process` để kiểm tra giai đoạn trước/sau công việc. Không tự ghi nhận người dùng đã chốt chỉ từ JSON hay sự im lặng. **CONTENT_POLICY** vẫn ở `docs/novel2anima/CONTENT_POLICY.md`; skill này không tự tạo quy tắc mới. V6 kết thúc tại prompt export; không tự gửi ảnh tới renderer.

V6 dùng migration `011_studio_process.sql` (additive), CLI `database/src/n2a_studio.py` và manifest `studio.manifest.json`. Mọi Stage artifact/decision append-only, approval pin revision+SHA256; Story đã vào Studio phải có `PROMPTS` approved mới export, kể cả gọi CLI legacy. Không ghi render jobs/ảnh hoặc sửa migration 001–010.


## V5 database migration và CLI

Đọc `docs/novel2anima/NARRATIVE_CONTINUITY.md`. Chạy init áp migration 009; backup DB trước upgrade. Scene/Bible locked tags ở storyboard JSON bất biến, dynamic blocks trong ShotSpec revision, moment_json trong continuity_snapshots. Chỉ dùng `compile-prompt --shot-id SHOT_ID --save` cho V5 sau snapshot; seal kiểm tra exact compiled text, dependency/moment và shot_checks. Không tự nâng version storyboard cũ hoặc thay seal lịch sử; tạo revision V5 có duyệt. Không lưu renderer, image, GPU, seed.

> Đọc `docs/novel2anima/CONTENT_POLICY.md`, `docs/novel2anima/DATABASE_CONTRACT.md` và `docs/novel2anima/DATABASE_OPERATIONS.md`.

## Khi dùng

Khởi tạo/migrate DB, kiểm tra integrity, truy vấn catalog, lưu Story/Act/Beat/Event/Shot/Continuity, lưu natural prompt revisions, QA trước export.

Truy vấn concept để chọn cho Shot: `python database/src/concept_imports.py query --category SEX_ACT --limit 20`; quy trình chọn và ngân sách: `docs/novel2anima/CONCEPT_SELECTION.md`. Concept trang phục đã bị loại khỏi DB; outfit do người dùng quyết định.

## Thực thi

1. Chỉ sử dụng repo và DB Novel2Anima, không phụ thuộc project khác.
2. `python database/src/n2m_db.py init`: áp dụng migration 001–008. Migration 008 bổ sung storyboard/bible/coverage/dependency/seal, không sửa migration cũ hoặc dữ liệu lịch sử.
3. `python database/src/n2m_db.py seed`: seed vocabulary và đăng ký các nguồn catalog; **không** thêm layout templates và không tải dataset ngoài mạng.
4. `PRAGMA integrity_check; PRAGMA foreign_key_check;` và kiểm tra lịch sử revision trước/sau ghi.
5. Lưu ShotSpec qua `n2m_workflow.py save-shot`, continuity qua `save-continuity`; lưu natural prompt text qua `save-natural-prompt` (idempotent, append-only khi đổi nội dung).
6. V4: `save-storyboard`, `get-storyboard`, `compare-storyboards` theo `docs/novel2anima/VISUAL_STORYTELLING.md`. Giữ snapshot plan và context hash. Lưu QA `PROMPT` trước `seal-storyboard`; export cả Story chỉ từ seal hiện hành. V3 chưa có storyboard vẫn tương thích.
7. DB dừng tại `natural.prompt.txt` + sidecar. Không ghi render job, seed, checkpoint, ảnh, hậu render QA.

## Nguyên tắc

Không sửa migrations cũ hoặc layout lịch sử. Không tự chuyển bbox cũ sang prompt mới để thay thế ShotSpec. Mọi dữ liệu có nguồn rõ ràng; transaction/foreign key/sha256/revision phải chính xác. Không tuyên bố `PASS` khi chỉ mới chạy kiểm tra cấu trúc.

## Album pipeline (bắt buộc từ nay)

Không tạo script Python tạm cho từng album. Dùng `database/src/n2a_album.py` với manifest `sources/<album>/album.json`, `shots.data.json`, `qa_rules.json`:
- `shots`, `qa`, `seal` có `--dry-run` trước khi ghi DB.
- `board` mặc định chỉ ghi draft; chỉ lưu khi có `--evidence` + `--user-confirmed`.
- Gate `submit`/`approve` vẫn tách riêng.
- Nếu cần thao tác mới, bổ sung vào `n2a_album.py` hoặc module `database/src`, không tạo file rời.
- Chi tiết: `docs/novel2anima/ALBUM_PIPELINE.md`.

### Vận hành album (bắt buộc)

Đọc **"Vận hành & khôi phục"** trong `docs/novel2anima/ALBUM_PIPELINE.md`. Những điểm phải nhớ khi ghi DB:

- Revision là append-only: sau `seal`, muốn đổi shot/prompt phải tạo revision board mới (`board --evidence --user-confirmed`) rồi `shots → qa → seal`; không sửa bản đã seal.
- Gate dùng revision hiện hành: `DECISION_ALREADY_RECORDED_SUBMIT_NEW_REVISION` / `Storyboard seal not found` / `PROMPTS_APPROVAL_REQUIRED_OR_STALE` = cần revision mới + duyệt lại stage.
- `database is locked` do `concept_imports.py derive`, `n2m_db.py import-*` hoặc tiến trình ghi DB khác giữ write lock. Retry vòng lặp (10s/lần), không kill tiến trình người dùng, không báo PASS khi chuỗi shot/QA còn thiếu.
- `n2a_album.py qa` đã tự chạy concept validation cho từng shot (`CONCEPT:<SEVERITY>:` trong `FAILED`); `scripts/concept_validate.py exports/<album>/<rev>` vẫn là cổng kiểm tra độc lập trên bản export, chỉ xong khi in `CLEAN`.
- `materialize` tái tạo Act/Beat/Event idempotent khi text không đổi; đổi nội dung Act cần xoá state sinh tự động và archive story cũ.
