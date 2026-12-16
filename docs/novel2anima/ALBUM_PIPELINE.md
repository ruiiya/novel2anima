# Novel2Anima — Album Pipeline Wrapper

`database/src/n2a_album.py` gom các bước lặp lại của một album vào **một CLI**. Nó chỉ gọi các CLI hiện có (`n2m_db.py`, `n2m_workflow.py`, `n2a_studio.py`), không thay đổi schema, không gọi LLM hoặc renderer, và **không tự phê duyệt** stage.

## Vì sao

Trước đây mỗi album cần nhiều script tạm: materialize, build board, make shots, save, QA, seal, export. Các script đó không thuộc contract DB. Từ nay phần lặp lại nằm trong `n2a_album.py`; dữ liệu sáng tác của album nằm trong JSON.

## Cấu trúc một album

```text
sources/<album>/
  album.json              # manifest
  story.md                # nguồn bất biến
  story_plan.json         # Act/Beat/Event
  research_visual.json    # Visual Bible + references
  shots.data.json         # board slot + ShotSpec state/action/prose
  qa_rules.json           # identity/outfit/forbidden rules
  materialized_map.json   # generated
  storyboard_v5.json      # generated (hoặc draft)
  board_context.json      # generated
  prompt_manifest.json    # generated
  pipeline.state.json     # generated (story_id, board_id, revisions)
  shots/Sxx.shot.json     # generated
  shots/Sxx.cont.json     # generated
  shots/Sxx.prompt.txt    # generated
  shots/seal.json         # generated
```

`album.json` xem `examples/album.example.json`. `shots.data.json` xem `examples/shots.data.example.json`. `qa_rules.json` xem `examples/qa_rules.example.json`.

## Lệnh

Chạy từ repo root, `--db` mặc định là DB chuẩn:

```powershell
python database/src/n2a_album.py init sources/<album>
# submit/approve STORY qua n2a_studio.py hoặc n2a_album.py submit/approve

python database/src/n2a_album.py materialize sources/<album>
# submit/approve RESEARCH_VISUAL

# draft trước, chưa ghi DB
python database/src/n2a_album.py board sources/<album>
# sau khi user duyệt storyboard
python database/src/n2a_album.py board sources/<album> --evidence "User duyệt storyboard ..."
# submit/approve STORYBOARD

python database/src/n2a_album.py shots sources/<album> --dry-run
python database/src/n2a_album.py shots sources/<album>
python database/src/n2a_album.py qa sources/<album> --dry-run
python database/src/n2a_album.py qa sources/<album>
python database/src/n2a_album.py seal sources/<album> --dry-run
python database/src/n2a_album.py seal sources/<album>
# submit/approve PROMPTS

python database/src/n2a_album.py export sources/<album>
```

Các lệnh gate:

```powershell
python database/src/n2a_album.py submit sources/<album> --stage STORY --review reports/story.review.json
python database/src/n2a_album.py approve sources/<album> --stage STORY --evidence "User chốt ..."
```

`approve` từ chối nếu thiếu `--user-confirmed`; không có approval im lặng.

## Ghi chú

- `board` mặc định chỉ ghi `storyboard_v5.draft.json` và validate; muốn lưu phải có `--evidence` + `--user-confirmed`.
- `shots --dry-run`, `qa --dry-run`, `seal --dry-run` kiểm tra mà không ghi DB.
- `shots` tạo `Sxx.shot.json`/`Sxx.cont.json`, save shot/continuity, compile prompt và ghi `prompt_manifest.json`.
- `seal` kiểm tra chuỗi state, outfit trong `shots.data.json`, scene, rồi gọi `seal-storyboard`.
- `export` gọi `n2a_studio.py export` và tạo `prompt.all.txt` trong `out_dir` và thư mục album.
- Không sửa `CONTENT_POLICY`, `ANIMA_TAG_PROMPT`, DB schema hoặc validator.
- Album cũ vẫn dùng được các CLI cũ; wrapper là tuỳ chọn. `sources/glass_room_mika/` là ví dụ đã có `album.json`, `shots.data.json`, `qa_rules.json` để tham chiếu.

## Vận hành & khôi phục (bài học thực tế)

### Thứ tự gate chuẩn

```text
init → submit/approve STORY → materialize → submit/approve RESEARCH_VISUAL
→ board --evidence --user-confirmed → submit/approve STORYBOARD
→ shots → qa → seal → submit/approve PROMPTS → export
```

Stage sau chỉ hợp lệ khi stage trước **APPROVED ở revision hiện hành**; sửa bất kỳ Act/Beat/Shot/prose nào cũng làm các stage sau thành `STALE` và phải duyệt lại đúng thứ tự.

### Sửa nội dung sau khi đã seal

- `seal` trên board đã seal trả `SEALED_STORYBOARD_IMMUTABLE`. Không sửa seal cũ: chạy lại `board --evidence --user-confirmed` để tạo **revision board mới**, rồi `shots` → `qa` → `seal`.
- `submit --stage PROMPTS` sau khi stage đã có decision trả `DECISION_ALREADY_RECORDED_SUBMIT_NEW_REVISION` hoặc `Storyboard seal not found`. Nguyên nhân: stage STORYBOARD/PROMPTS đang trỏ revision cũ. Tạo revision board mới rồi duyệt lại STORYBOARD trước khi submit PROMPTS.
- `export` trả `STUDIO_PROMPTS_APPROVAL_REQUIRED` / `PROMPTS_APPROVAL_REQUIRED_OR_STALE` nghĩa là PROMPTS chưa APPROVED ở revision hiện hành — chạy `status` để xem stage nào `STALE`.
- Sửa prose/tag trong `shots.data.json` **không** tự đổi DB; phải chạy lại `shots` (tạo shot/prompt revision) rồi `qa` + `seal`.

### Database bị lock

`concept_imports.py derive`, `n2m_db.py import-*` hoặc tiến trình ghi DB khác đang giữ write lock. Không tắt tiến trình của người dùng; chạy lại lệnh khi gặp `database is locked`:

```powershell
for($i=0;$i -lt 12;$i++){
  $o = python database/src/n2a_album.py qa sources/<album> --keep-going 2>&1 | Out-String
  if($o -notmatch 'database is locked'){ break }
  Start-Sleep -Seconds 10
}
```

`qa` có thể trả exit 0 dù từng shot FAIL, và có thể dừng giữa chuỗi khi bị lock — luôn đọc dòng `Sxx QA PASS/FAIL` và chạy lại cho tới khi đủ số shot.

### Cổng kiểm tra concept trước khi export

```powershell
python scripts/concept_validate.py exports/<album>/<rev>
```

`python database/src/n2a_album.py qa sources/<album>` đã tự động chạy concept validation cho từng shot: catalog được load một lần cho cả album, lỗi concept được thêm vào danh sách `FAILED` với tiền tố `CONCEPT:<SEVERITY>:` và ghi vào `checks.concept_issues` của QA report. Lệnh dưới đây vẫn dùng để kiểm tra độc lập trên thư mục export.

Script chỉ đọc DB và kiểm tra:
- mutex group + rule REVIEWED (`REQUIRES` / `REQUIRES_ANY` / `IMPLIES` / `CONFLICTS`, kể cả `REQUIRES_ANY` dạng nhiều concept `a|b`). Mặc định bỏ rule `SUGGESTED`; thêm `--include-suggested` nếu muốn thử rule tự derive. `--min-severity {error,warn,info}` lọc severity rule (mặc định `warn`).
- metadata concept: `actor_min` / `actor_max` theo tag actor (`1girl`, `1boy`, `multiple ...`), `requires_penis`, `nsfw_level` (prompt `safe` không chứa concept non-safe; concept sex act `explicit` cần safety `explicit`).
- prose chống lưng tag thuộc `POSE` / `SEX_ACT` / `FOREPLAY` / `HAND_ACTION` / `ACTION` / `SOLO_SEXUAL` bằng match token + stem (có word-boundary, không substring). Tag mode/state (`rough sex`, `penis`, `pussy`, `sex`, `group sex`, `oral`, `fellatio`, `breasts`, `nipples`) và context (`public sex`, visual state `assisted_exposure`) được miễn.
- chiều ngược: prose chứa từ rõ ràng (`cock`, `creampie`, `cum`, `pussy`, `spitroast`, `wheelbarrow`, `spank`, `deepthroat`) phải có tag tương ứng.

In `shots N` rồi `CLEAN` + exit 0 nếu sạch; nếu có lỗi in `[count] [SEVERITY] CODE:... album/rev:Sxx` và exit 1. Chỉ coi là xong khi in `CLEAN`.

Cách sửa phổ biến:
- `REQUIRES ... tag X`: thêm tag còn thiếu vào `action` (ví dụ `detached_head_fellatio` cần `horny`, `soft lighting`; `neck_penetration` cần `penis`).
- `REQ_ANY:...`: thêm một trong các tag/concept thay thế (ví dụ `pet_play` cần `collar` hoặc `leash`).
- `PROSE_MISSING:<tag>`: câu prose phải nói rõ hành vi/tư thế. Ví dụ `anal`/`anus` cần "ass"; `deepthroat` cần "throat"/"deep"/"gag"; `creampie` cần "creampie"/"cum"; `spanking` cần "spank"; `pulling hair` cần "hair"/"braid".
- `PROSE_TAG_MISSING:<tag>`: prose kể hành vi rõ nhưng thiếu tag tương ứng.
- `ACTOR_MIN` / `ACTOR_MAX` / `REQUIRES_PENIS` / `NSFW_LEVEL`: sửa tag actor, thêm tag `penis`/`cock`, hoặc chỉnh safety tag cho khớp concept.

### Nhân bản một album (giữ nguyên nội dung, story mới)

Khi user muốn "story mới hoàn toàn nhưng y hệt nội dung":

1. Đổi `album.json.out_dir` sang revision mới (`r00X`).
2. Archive story cũ: `update stories set status='ARCHIVED' where id=?`.
3. Xoá state sinh tự động trong `sources/<album>/`: `pipeline.state.json`, `materialized_map.json`, `storyboard_v5*.json`, `board_context.json`, `prompt_manifest.json`, thư mục `shots/` và `qa/`.
4. `init` → `materialize` → chạy lại toàn bộ gate như album mới.
5. Giữ nguyên `story.md`, `story_plan.json`, `event_0*.json`, `research_visual.json`, `shots.data.json`, `qa_rules.json` — `materialize` tái tạo Act/Beat/Event dưới story_id mới.

### Outfit

Mỗi outfit key trong Visual Bible phải có `prompt_tags` khác rỗng; `none` bị từ chối (`Invalid outfit: none`). Album chỉ còn đầu dùng outfit `stump` = `["bandaged neck stump"]`; album đầu + thân dùng `ruined`.

### Dọn dẹp

Xoá file tạm `_tmp_*.py`, `_a*.json`, `_v1*.json` sau mỗi lần chạy; không để script một lần trong repo.