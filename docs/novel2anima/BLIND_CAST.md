# Novel2Anima — Blind Cast (blind character + bind script)

Mục tiêu: story agent không bao giờ biết blind character được bind cho nhân vật thật nào. Bind agent chỉ chạy script, không đọc story.

## 1. Ba vai trò tách biệt

| Vai trò | Biết gì | Không được biết |
|---|---|---|
| **Blind agent** | Real character id; tags/outfits để copy | Story content |
| **Story agent** | Blind profile: id, display name trung tính, tags, outfits | Real id, universe, slug, identity, character_tag, mapping |
| **Bind agent** | Blind id + real id (qua mapping); script | Story content; chỉ chạy `n2a_blind.py bind` |

## 2. Blind character

Blind character là một `characters` row mới:

- `universe_id = NULL`
- `slug = blind_<random>` (không phải slug thật)
- `display_name = Blind Character <random>` (trung tính)
- `identity_json = '{}'`, `identity_description = NULL`, `identity_review = 'UNVERIFIED'`
- `character_tags`: copy toàn bộ tag appearance/outfit của real character, **trừ** tag identity/universe/character_tag.
- `outfits`/`outfit_parts`: copy với tên/slug trung tính (`Outfit 1`, `blind_outfit_1`); mô tả không chứa tên/universe thật.

Public profile trả cho story agent:

```json
{
  "blind_character_id": "character:blind:...",
  "display_name": "Blind Character ...",
  "age_status": "UNKNOWN",
  "tags": [{"name": "black_hair", "tag_role": "APPEARANCE_CANDIDATE"}],
  "outfits": [{"name": "Outfit 1", "parts": [{"slot": "top", "description": "black leotard"}]}],
  "warning": "Do not pass the real character id or universe to the story agent."
}
```

Không có real id/universe/slug/identity/character_tag.

## 3. Mapping bí mật

Mapping nằm ngoài project DB:

```text
~/.novel2anima/blind_bindings.db
```

Bảng:

```sql
blind_bindings(
  id, blind_character_id UNIQUE, real_character_id,
  story_id, role_key, status PENDING|BOUND,
  created_at, bound_at, note
)
```

Story agent không được đọc file này. Bind agent dùng `--blind-db` nếu muốn đường dẫn khác.

## 4. Lệnh

```powershell
# Blind agent: tạo blind character, không cần story
python database/src/n2a_blind.py create `
  --character-id <real_character_id> `
  --out sources/<album>/blind_profile.json

# Story agent chỉ dùng blind_profile.json / blind_character_id

# Bind agent: bind 1 blind id + recompile + export, không đọc story text
# --export tự duyệt lại các stage stale (STORY → ... → PROMPTS) rồi export
python database/src/n2a_blind.py bind `
  --blind-character-id <blind_character_id> `
  --recompile --export

# Muốn giữ gate thủ công, không auto-approve trước export
python database/src/n2a_blind.py bind `
  --blind-character-id <blind_character_id> `
  --recompile --export --no-approve

# Bind nhưng GIỮ blind character row (dùng lại cho story khác)
python database/src/n2a_blind.py bind `
  --blind-character-id <blind_character_id> `
  --album sources/<album> `
  --keep-blind --recompile --export

# Bind TẤT CẢ story đang PENDING của cùng 1 nhân vật thật (nhiều blind id)
python database/src/n2a_blind.py bind `
  --real-character-id <real_character_id> `
  --recompile --export

# Xem trước sẽ bind gì, không thay đổi dữ liệu
python database/src/n2a_blind.py bind `
  --real-character-id <real_character_id> --dry-run

# Nhân vật/blind row đã bị xoá, album còn blind id chết hoặc thiếu character_id
python database/src/n2a_blind.py repair --all --dry-run
python database/src/n2a_blind.py repair --all
# hoặc 1 album cụ thể
python database/src/n2a_blind.py repair --album sources/<album> --character-id <real_character_id>
# refresh lại DB board/shots/qa/seal sau khi repair
python database/src/n2a_blind.py repair --album sources/<album> --recompile --export

# Xoá blind character (castings redirect sang real nếu có mapping)
python database/src/n2a_blind.py delete --blind-character-id <blind_character_id>

# Xem public profile (không lộ real id)
python database/src/n2a_blind.py show --blind-character-id <blind_character_id>

# Bind agent xem mapping (có real id)
python database/src/n2a_blind.py status --reveal
```

## 5. Bind làm gì

1. Tìm tất cả `story_castings` đang trỏ blind id. Nếu truyền `--album`, chỉ bind story sở hữu album đó (đọc `pipeline.state.json` + `album.json`), các story khác dùng chung blind id vẫn giữ nguyên. Với `--real-character-id`, script lấy mọi mapping PENDING của nhân vật đó rồi bind lần lượt; một album lỗi không chặn các album còn lại (xem `results[].status`).
2. Gọi `bind-role` sang real character; story revision tăng.
3. Tìm album có `album.json.character_id == blind_id`; cập nhật:
   - `album.json.character_id` → real id
   - `research_visual.json` / `storyboard_v5.json` / `board_context.json` / `shots/*.shot.json`: thay `character_id`, thêm real `display_name` (identity tag) vào `prompt_tags`.
4. Mặc định xoá blind character row + tags/outfits. Với `--keep-blind`, **giữ nguyên** row/tags/outfits và không redirect historical castings, để blind character tiếp tục dùng cho story khác.
5. Mapping → `BOUND`.
6. Nếu `--recompile`: chạy `board --evidence "Blind cast bound to <identity>" --user-confirmed`, rồi `shots`, `qa`, `seal` (board rebuild lại storyboard/board_context trong DB với identity thật).
7. Nếu `--export`: chạy `export`.

Vì real character row đã tồn tại và `UNIQUE(universe_id, slug)`, bind **redirect references sang real id** thay vì ghi đè slug/universe lên blind row. Đây là cách tương đương nhưng không tạo row trùng.

## 5b. Repair khi blind row đã bị xoá

Nếu album/story đã trỏ real character nhưng artifact còn `character:blind:<id>` đã bị xoá (thường trong `provenance`/`references`), hoặc `album.json.character_id` bị null:

```powershell
python database/src/n2a_blind.py repair --all --dry-run
python database/src/n2a_blind.py repair --all
```

- Không cần mapping DB; `repair` resolve real id theo thứ tự: `--character-id` → `album.json.character_id` (nếu còn tồn tại) → active casting của `pipeline.state.json.story_id` + `role_key` → story cùng title.
- Thay mọi `character:blind:<id>` đã chết bằng real id trong `album.json`, `research_visual.json`, `storyboard_v5*.json`, `board_context.json`, `shots/*.shot.json`.
- Chuẩn hoá `prompt_tags`: escape dấu ngoặc chưa escape (`koharu (blue archive)` → `koharu \(blue archive\)`) và bỏ tag trùng, để qua validator `INVALID_TAG_BLOCK`.
- Set `album.json.character_id` nếu null; set role character_id trong Visual Bible nếu null/chết.
- `--recompile` snapshot plan ở `current_revision` nếu thiếu (do bind làm tăng revision), rồi chạy `board/shots/qa/seal`.
- Nếu `board` trả `WAITING_FOR_STORY_APPROVAL`: Story chưa được duyệt; phải duyệt `STORY` trước rồi chạy lại `--recompile`.
- Với `--export`, các stage stale được tự duyệt lại bằng evidence của bind/repair rồi export. `--no-approve` giữ gate thủ công.

## 6. Sau bind

`--recompile` rebuild board trong DB với identity thật, evidence do bind agent cung cấp, rồi `shots`/`qa`/`seal`. Nếu có `--export`, script tự submit/approve các stage còn `STALE` theo thứ tự `STORY → RESEARCH_VISUAL → STORYBOARD → PROMPTS` với evidence của bind, rồi export — nên export sẽ thành công nếu QA/seal PASS. Dùng `--no-approve` để giữ gate thủ công (khi đó export có thể trả `PROMPTS_APPROVAL_REQUIRED_OR_STALE`).

## 7. Giới hạn

- `character_traits` không copy; chỉ copy `character_tags` + outfits. Nếu cần traits, bổ sung sau.
- Outfit names được trung tính hoá; identity tag chỉ thêm lúc bind.
- Mapping DB nằm ngoài workspace; phải backup riêng. Nếu mất mapping, blind character không bind được.
- Story agent vẫn có DB access; kỷ luật là không query mapping/real character. Nếu cần cô lập mạnh hơn, dùng user/OS permission riêng cho file mapping.