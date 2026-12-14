---
name: novel2anima-blind-cast
description: "Lập kế hoạch Novel2Anima với vai trò tạm thời khi chưa chọn nhân vật; gán nhân vật sau mà không đổi ý nghĩa sự kiện hoặc mất nhãn nội dung."
---
# Novel2Anima — Vai trò tạm thời và gán nhân vật sau (Blind Cast)
## Studio V6 — áp dụng khi Story được quản lý theo quy trình Studio

Đọc `docs/novel2anima/STUDIO_V6.md` và dùng `novel2anima-studio-process` để kiểm tra giai đoạn trước/sau công việc. Không tự ghi nhận người dùng đã chốt chỉ từ JSON hay sự im lặng. **CONTENT_POLICY** vẫn ở `docs/novel2anima/CONTENT_POLICY.md`; skill này không tự tạo quy tắc mới. V6 kết thúc tại prompt export; không tự gửi ảnh tới renderer.

Khi sửa thông tin có thể ảnh hưởng phiên bản đã duyệt, tạo revision mới, đánh dấu dependency cần review, không tự chuyển sang giai đoạn sau. Kỹ thuật chi tiết của từng Shot do AI tự lựa chọn, không yêu cầu user nhập pose/depth.


## V5: continuity xuyên casting

Đọc `docs/novel2anima/NARRATIVE_CONTINUITY.md`. Giữ role_key ổn định trong scene, state, interactions và Bible. Dùng anchor nhận diện có căn cứ đã chốt cho Blind, không tự suy diễn danh tính từ franchise; Non-Blind lấy đúng revision casting/catalog. Rebind cast cần storyboard revision mới, kiểm tra lại context hash và compile các shot ảnh hưởng; không thay world state hoặc Event chỉ vì đổi casting.

> **Policy nội dung bắt buộc:** Đọc `docs/novel2anima/CONTENT_POLICY.md` trước khi xử lý. Mọi quyết định nội dung tuân theo scope và phiên bản tại đó; skill này không tự đặt chính sách khác.

## Khi nào sử dụng

Đã có nội dung Story nhưng danh tính một hoặc nhiều nhân vật được chủ ý để trống. Đây là skill tùy chọn, bổ trợ cho Story Planner, ShotSpec và Continuity.

## Cơ chế hiện hành: blind character + bind script

Ba agent tách biệt:

1. **Blind agent** — chỉ biết real character id; chạy `n2a_blind.py create` để tạo blind character. Không đọc Story.
2. **Story agent** — chỉ nhận public blind profile (blind id, display name trung tính, tags, outfits). Không được biết real id/universe/slug/identity/character_tag; không đọc mapping DB.
3. **Bind agent** — chỉ có blind id; chạy `n2a_blind.py bind --recompile --export`. Không đọc story text; script tự tìm casting/album theo blind id, redirect sang real character, xoá blind row, rồi recompile/export.

### Blind agent

```powershell
python database/src/n2a_blind.py create --character-id <real_character_id> --out sources/<album>/blind_profile.json
```

Blind character có `universe_id=NULL`, slug/display_name trung tính, `identity_json='{}'`, tags copy từ real character nhưng bỏ identity/universe/character_tag, outfits đổi tên trung tính. Mapping lưu ở `~/.novel2anima/blind_bindings.db`, ngoài project DB.

### Story agent

- Chỉ dùng `blind_character_id`/blind profile; ghi vào `album.json.character_id`, casting, Visual Bible.
- Không query `blind_bindings.db`, không suy real identity từ tag/universe.
- Không tự đổi slug/universe/identity của blind character.

### Bind agent

```powershell
python database/src/n2a_blind.py bind --blind-character-id <blind_id> --recompile --export
python database/src/n2a_blind.py bind --blind-character-id <blind_id> --album sources/<album> --keep-blind --recompile --export  # giữ blind row
python database/src/n2a_blind.py bind --real-character-id <real_id> --recompile --export  # bind mọi story PENDING của 1 nhân vật
python database/src/n2a_blind.py bind --real-character-id <real_id> --dry-run              # xem trước
python database/src/n2a_blind.py delete --blind-character-id <blind_id>  # xoá blind, redirect castings nếu có mapping
python database/src/n2a_blind.py status --reveal   # chỉ bind agent
# blind row đã bị xoá / album còn character:blind:* chết / album.json thiếu character_id
python database/src/n2a_blind.py repair --all --dry-run
python database/src/n2a_blind.py repair --all
```

Script:
- với `--real-character-id`: gom mọi mapping PENDING của nhân vật đó và bind lần lượt (mỗi story có blind id riêng vẫn bind một lượt được);
- với `--album`: chỉ bind story sở hữu album đó; story khác dùng chung blind id vẫn giữ nguyên (kết hợp `--keep-blind`);
- tìm `story_castings` đang trỏ blind id;
- bind role sang real character;
- cập nhật `album.json`, `research_visual.json`, `storyboard_v5.json`, `board_context.json`, `shots/*.shot.json`: thay `character_id`, thêm real `display_name` vào `prompt_tags`;
- xoá blind character row + tags/outfits; `--keep-blind` giữ nguyên row/tags/outfits và không redirect historical castings, để dùng lại cho story khác;
- mapping → `BOUND`;
- optional `board/shots/qa/seal` và `export`; board được rebuild với identity thật.

Vì real character row đã tồn tại và `UNIQUE(universe_id, slug)`, bind **redirect sang real id** thay vì ghi đè slug/universe lên blind row. Đây là cách tương đương, không tạo row trùng.

`--recompile` rebuild board trong DB với identity thật (evidence do bind agent cung cấp), rồi `shots`/`qa`/`seal`. `--export` tự submit/approve các stage còn stale (`STORY → RESEARCH_VISUAL → STORYBOARD → PROMPTS`) bằng evidence của bind rồi export; `--no-approve` giữ gate thủ công.

Nếu blind row đã bị xoá hoặc album còn `character:blind:<id>` chết/`album.json.character_id` null, dùng `repair`: không cần mapping DB, tự resolve real id từ album/casting, thay id chết trong toàn bộ artifact, escape tag lỗi, snapshot plan nếu thiếu, và có thể `--recompile --export`. Nếu `board` trả `WAITING_FOR_STORY_APPROVAL`, Story chưa duyệt — duyệt STORY trước. Sau recompile, `PROMPTS` cần approve lại trước export.

Chi tiết: `docs/novel2anima/BLIND_CAST.md`.

## Quy trình

V4: Khi lập storyboard, Visual Bible characters dùng role_key ổn định, description có provenance, character_id/outfit_id null nếu chưa cast. Gán casting về sau làm thay story_revision và context hash của slot liên quan; kiểm tra lại các Shot đó, không thay Event hoặc nhãn nguồn. Đọc `docs/novel2anima/VISUAL_STORYTELLING.md`.

1. Cấp ID vai trò ổn định (`LEAD`, `PARTNER_A`, `OTHER_1`) và duy nhất trong Story. **Không** bịa tên nhân vật canon, thương hiệu/tác phẩm, tuổi hoặc người thật.
2. Lưu nguyên truyện ở cấp vai trò cùng nhãn phân loại nguồn. Chưa biết danh tính **không đồng nghĩa** được quyền tự gán tuổi trưởng thành hoặc mặc định yêu cầu render đủ điều kiện.
3. Nếu cần hình dung để lập bố cục, dùng **visual placeholder chung** và đánh dấu rõ là tạm thời; chỉ thêm các đặc điểm ngoại hình đã được xác nhận. Không nhận đó là nhân vật canon.
4. Theo dõi riêng actor/target, phản ứng, hướng nhìn, tư thế, trang phục và trạng thái theo từng vai trò. Blind cast không đồng nghĩa chỉ có một nhân vật.
5. Khi một profile thật được chấp thuận, gắn vai trò với `character_id`, cập nhật đồng bộ toàn bộ tham chiếu và điểm nhận diện phụ thuộc **theo transaction** hoặc trong một tập artifact revision mới; kiểm tra mọi xung đột.
6. Sinh prompt revision mới thay vì ghi đè những ảnh đã duyệt ở revision placeholder trước.

## Blind Mode — tiếp nhận và gán vai trò

- **Blind Mode chấp nhận mọi story** để lưu và lập cấu trúc ở scope `SOURCE_INGEST`/`STORY_ANALYSIS`, không tự kiểm tra điều kiện sinh prompt ngay khi nhập.
- Giữ mọi nhãn, provenance và thông tin chưa rõ theo đúng nguồn; không làm biến dạng truyện.
- Khi chuyển sang bước tạo prompt, chuyển quyền đánh giá `PROMPT_DERIVATION` cho policy trung tâm; không tự suy ra `UNSUPPORTED_CONTENT` từ tag hoặc danh tính chưa gán.

## QA

Sau khi gán profile, caption biên dịch không được còn placeholder mồ côi, không đổi chiều tương tác, không tăng/giảm số nhân vật, không mất nhãn Story và vẫn truy xuất được revision cũ.

## Database và casting revision

- `stories.cast_mode=BLIND` là dấu hiệu chọn nhánh. Tạo role trong `story_roles` ngay khi tạo Story, cho phép `story_castings` rỗng khi Story/Shot được lập.
- Actor, target trong `story_events`/`shot_interactions` **luôn** trỏ `story_role_id` cùng Story, không lưu trực tiếp `character_id`; vì thế gán nhân vật sau không thay nội dung sự kiện cũ.
- Sau khi người dùng chọn catalog profile thật, gọi `n2m_db.py bind-role`, lưu `character_id/outfit_id/from_revision`; bản cũ có `until_revision`. Tạo natural prompt revision mới nếu điểm nhận diện thay đổi; giữ nguyên Shot và export lịch sử.
- Không tự tạo nhân vật giả để lấp FK, không coi chưa casting là lỗi dữ liệu; báo `UNASSIGNED_ROLE` cho những bước thực sự cần identity. Đọc `DATABASE_CONTRACT.md`.

## Album pipeline

Dùng `database/src/n2a_album.py` + `sources/<album>/album.json`/`shots.data.json`; không tạo script Python tạm cho từng album. Chi tiết: `docs/novel2anima/ALBUM_PIPELINE.md`.
