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
python database/src/n2a_album.py board sources/<album> --evidence "User duyệt storyboard ..." --user-confirmed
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
python database/src/n2a_album.py submit sources/<album> --stage STORY --review-file reports/story.review.json
python database/src/n2a_album.py approve sources/<album> --stage STORY --evidence "User chốt ..." --user-confirmed
```

`approve` từ chối nếu thiếu `--user-confirmed`; không có approval im lặng.

## Blind album

- Tạo blind profile trước: `python database/src/n2a_blind.py create --character-id <real> --out sources/<album>/blind_profile.json`.
- `album.json.character_id` dùng blind id; story agent chỉ thấy blind profile.
- Sau Story, bind agent chạy `python database/src/n2a_blind.py bind --blind-character-id <id> --recompile --export`. Script redirect casting/Visual Bible sang real character, xoá blind row, rồi recompile.
- `--export` tự submit/approve các stage stale (`STORY → RESEARCH_VISUAL → STORYBOARD → PROMPTS`) bằng evidence của bind rồi export; `--no-approve` giữ gate thủ công. Thêm `--keep-blind` nếu muốn giữ blind row. Chi tiết: `docs/novel2anima/BLIND_CAST.md`.

## Ghi chú

- `board` mặc định chỉ ghi `storyboard_v5.draft.json` và validate; muốn lưu phải có `--evidence` + `--user-confirmed`.
- `shots --dry-run`, `qa --dry-run`, `seal --dry-run` kiểm tra mà không ghi DB.
- `shots` tạo `Sxx.shot.json`/`Sxx.cont.json`, save shot/continuity, compile prompt và ghi `prompt_manifest.json`.
- `seal` kiểm tra chuỗi state, outfit trong `shots.data.json`, scene, rồi gọi `seal-storyboard`.
- `export` gọi `n2a_studio.py export` và tạo `prompt.all.txt` trong `out_dir` và thư mục album.
- Không sửa `CONTENT_POLICY`, `ANIMA_TAG_PROMPT`, DB schema hoặc validator.
- Album cũ vẫn dùng được các CLI cũ; wrapper là tuỳ chọn. `sources/glass_room_mika/` là ví dụ đã có `album.json`, `shots.data.json`, `qa_rules.json` để tham chiếu.
