# Novel2Anima GUI

GUI local, stdlib only, không cần pip/Node.

## Chạy

```text
run_gui.bat
```

hoặc:

```powershell
python database/src/n2a_gui.py
```

Mở `http://127.0.0.1:8765/`.

> Nếu đang mở bản GUI cũ: `Ctrl+C` terminal cũ rồi chạy lại. Nếu port bận, dùng `--port 8766`.

## Ba màn hình chính

### 1. Stories — xem tình trạng

- Bảng story: title, updated, stage chips, next stage, album.
- Lọc: tìm theo title/id, mode BLIND/NON_BLIND, trạng thái Cần xử lý/Hoàn tất.
- Summary: tổng, BLIND, NON_BLIND, cần xử lý, hoàn tất.
- Click story → chi tiết:
  - Stage timeline + status + revision + evidence.
  - Story plan: act/beat/event, approval.
  - Cast: role → character (link).
  - Album + export dirs.

Read-only. Duyệt/pipeline vẫn dùng CLI.

### 2. Characters — tra cứu

- Search theo tên hoặc slug; hỗ trợ `karin blue archive`.
- Kết quả: name, universe, slug, age, review.
- Click character → chi tiết:
  - Identity JSON.
  - Tags theo role.
  - Outfits + parts.
  - Nút **Create blind from this character**.

### 3. Blind — quản lý + bind

- Nhập real character id (hoặc bấm từ character detail).
- Tạo xong hiện **result card**: blind id + Copy, tags, outfits.
- **Blind characters** list: blind id, status (PENDING/BOUND/UNBOUND), real id (Reveal), story, tags/outfits, created.
- Mỗi dòng có **View / Bind / Delete**.
- **View** mở profile + form **Bind lại real character**:
  - Album (không bắt buộc).
  - keep-blind (mặc định bật).
  - recompile / export (tuỳ chọn).
  - no-approve (mặc định bật để không tự duyệt).
- Bind chạy qua **job page** (log + quay lại). Bind nhanh nếu không recompile/export.
- **Delete** xoá blind character:
  - Nếu đã có mapping, castings được redirect sang real trước khi xoá.
  - Nếu còn casting mà chưa có mapping, CLI sẽ từ chối.
- Repair/recompile vẫn có thể chạy bằng CLI:

```powershell
python database/src/n2a_blind.py repair --album sources/<album> --recompile --export
```

## Nguyên tắc

- Read-only với DB; write duy nhất là `n2a_blind.py create`.
- Không auto-approve, không pipeline board, không job tray.
- Chỉ localhost.
- Dashboard dùng status gần đúng từ artifact/decision; story detail dùng `n2a_studio.get_status` đầy đủ.

## Troubleshooting

- **Không mở được character**: restart GUI để load code mới; link character dùng `character:...` trực tiếp, route decode `unquote`.
- **Port bận**: `python database/src/n2a_gui.py --port 8766`.
- **Search chậm/lệch**: dùng tên + universe, ví dụ `karin blue archive`.