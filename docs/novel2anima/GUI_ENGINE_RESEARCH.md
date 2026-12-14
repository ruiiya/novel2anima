# GUI & Engine quản lý Story / Character — nghiên cứu khả thi

Ngày: 2026-12-11. Phạm vi: Novel2Anima V6 (DB + CLI + album pipeline). Tài liệu này chỉ nghiên cứu, chưa triển khai.

## 1. Kết luận nhanh

- **Có thể làm GUI/engine mà không đổi schema DB.** Gần như mọi thao tác quản lý đã có CLI: story, casting, album, storyboard, shot, prompt, QA, seal, export, blind cast.
- **Write-path nên giữ nguyên CLI.** GUI chỉ nên gọi CLI/subprocess, không ghi trực tiếp các bảng có hash/revision/approval.
- **DB là read model; filesystem là nguồn của album.** `sources/<album>/*.json` + `pipeline.state.json` là state thực của album; DB giữ story/shot/prompt/QA/seal.
- **Phần lớn giá trị GUI nằm ở vận hành:** nhìn trạng thái stage, chạy pipeline có log, duyệt stage có evidence, tạo/bind blind, xem prompt/QA/export.
- **Không nên đưa vào GUI:** viết Story/prose, research visual, viết prompt (đây là việc của agent/AI), render ảnh (ngoài scope DB).

## 2. Hiện trạng hệ thống

### 2.1 Dữ liệu chính (DB hiện tại)

| Nhóm | Bảng | Số lượng hiện tại |
|---|---|---|
| Catalog | `characters`, `universes`, `catalog_tags`, `outfits`, `outfit_parts` | 180.319 char / 24.818 universe / 1.838.093 tag / 1.847 outfit |
| Concept | `concepts`, `concept_terms`, `concept_rules`, `concept_evidence` | 1.026 concept |
| Story | `stories`, `story_roles`, `story_castings`, `story_revisions`, `acts`, `beats`, `story_events` | 132 story / 159 role / 156 casting / 229 act / 800 beat / 800 event |
| Storyboard | `storyboards`, `storyboard_shots`, `storyboard_seals`, `shot_dependencies` | 262 board |
| Shot/Prompt | `shots`, `shot_participants`, `shot_prompts`, `continuity_snapshots`, `qa_reports` | 10.071 shot / 10.288 prompt / 9.440 QA |
| Studio | `studio_artifacts`, `studio_decisions`, `studio_feedback`, `studio_exports` | 231 artifact / 225 decision |
| Legacy | `layout_*`, `render_*` | giữ lịch sử, không dùng cho flow mới |

DB chính: `database/data/novel2anima.db` (~3.0 GB, WAL). Có nhiều bản backup/bench trong cùng thư mục.

### 2.2 CLI hiện có

| CLI | Nhóm lệnh | Dùng cho GUI |
|---|---|---|
| `database/src/n2a_studio.py` | `status`, `list-stories`, `submit-stage`, `decide-stage`, `export`, `report-feedback`, `resolve-feedback` | Duyệt stage, xem trạng thái, export |
| `database/src/n2a_album.py` | `init`, `materialize`, `board`, `shots`, `qa`, `seal`, `export`, `status`, `submit`, `approve` | Chạy pipeline album |
| `database/src/n2a_blind.py` | `create`, `show`, `status`, `bind`, `repair` | Tạo/bind blind, repair |
| `database/src/n2m_db.py` | `create-story`, `add-role`, `bind-role`, `search-characters`, `search-catalog`, `stats`, import... | Tạo story, search, bind role |
| `database/src/n2m_workflow.py` | `save-plan`, `add-act`, `add-beat`, `add-event`, `save-shot`, `save-continuity`, `compile-prompt`, `save-natural-prompt`, `save-qa`, `save-storyboard`, `seal-storyboard` | Ghi cấu trúc story / shot / prompt |
| `database/src/concept_imports.py` | `query`, `report`, import... | Tra concept |
| `database/src/collect_sources.py`, `civitai_collect.py` | fetch/import | Admin, ít dùng |

### 2.3 Artifact trên filesystem

```text
sources/<album>/
  album.json              # manifest
  story.md                # nguồn
  story_plan.json         # Act/Beat/Event
  research_visual.json    # Visual Bible + references
  shots.data.json         # board slot + ShotSpec
  qa_rules.json           # identity/outfit/forbidden
  pipeline.state.json     # story_id, board_id, revisions
  storyboard_v5*.json     # generated
  board_context.json      # generated
  shots/Sxx.shot.json
  shots/Sxx.cont.json
  shots/Sxx.prompt.txt
  shots/seal.json
exports/<album>/rXXX/
  prompts.all.jsonl
  prompt.all.txt
  studio.manifest.json
  bundles/...
reports/*.review.json     # review evidence cho stage
```

Hiện có **33 album**, **16 thư mục export**, **137 thư mục trong `sources`** (gồm cả album không còn dùng).

### 2.4 Chưa có GUI

Không có file HTML/JS/TS/Vue/React trong repo. Toàn bộ vận hành qua CLI và agent.

## 3. Ma trận: hiện tại quản lý được gì

| Domain | Xem | Ghi / chạy | CLI | Ghi chú |
|---|---|---|---|---|
| Danh sách Story | Có | Có (tạo) | `n2a_studio list-stories`, `n2m_db create-story` | Cần index story ↔ album |
| Trạng thái stage | Có | Duyệt | `n2a_studio status/decide-stage`, `n2a_album status/approve` | Phải giữ `--user-confirmed` |
| Story plan | Có | Sửa JSON + save | `n2m_workflow save-plan` | GUI nên là JSON viewer/editor có validate |
| Act/Beat/Event | Có | Có | `n2m_workflow add-act/add-beat/add-event` | Có thể tree editor |
| Casting | Có | Bind | `n2m_db bind-role`, `n2a_blind bind` | Blind cần tách quyền xem real id |
| Character catalog | Có | Không (import-only) | `n2m_db search-characters/search-catalog` | 180k char, 1.8M tag → phải paginate |
| Identity / Outfit | Có | Tạo original/blind | `n2a_blind create`, `tools/origin_character.py` | Catalog không nên sửa tay |
| Blind | Có | Tạo/bind/repair/giữ row | `n2a_blind create/bind/repair` | Mapping ở `~/.novel2anima/blind_bindings.db` |
| Album manifest | Có | Sửa JSON | Không có CLI edit | GUI đọc/ghi file, validate schema |
| Pipeline album | Có | Chạy từng bước | `n2a_album board/shots/qa/seal/export` | Nên có dry-run + log |
| Storyboard | Có | Save/compare | `n2m_workflow save-storyboard/get-storyboard/compare-storyboards` | Dùng để xem diff |
| Shot/Continuity | Có | Save | `n2m_workflow save-shot/save-continuity` | Chủ yếu agent ghi |
| Prompt | Có | Compile/save | `n2m_workflow compile-prompt/save-natural-prompt` | GUI xem/sửa text cần CLI mới |
| QA | Có | Ghi QA | `n2m_workflow save-qa`, `n2a_album qa` | Hiển thị verdict/evidence |
| Seal | Có | Seal | `n2m_workflow seal-storyboard`, `n2a_album seal` | Không nên bypass |
| Export | Có | Chạy/tải | `n2a_album export`, `n2a_studio export` | Hiển thị manifest/hash |
| Concept | Có | Query | `concept_imports query` | Read-only |
| Feedback | Có | Report/resolve | `n2a_studio report-feedback/resolve-feedback` | Hữu ích cho sửa trang |
| Xoá story/purge | Có | Hạn chế | `tools/purge_stories.py` | Nên là admin action có xác nhận |

## 4. Những gì không nên đưa vào GUI (hoặc chỉ orchestrate)

- **Viết Story / Act / Beat / prose**: cần LLM/agent; GUI chỉ hiển thị, sửa JSON, chạy agent nếu sau này tích hợp.
- **Research visual / Visual Bible**: agent research; GUI duyệt và xem provenance.
- **Viết prompt Anima**: agent; GUI xem prompt, QA, diff revision.
- **Render ảnh / ComfyUI / seed / GPU**: ngoài scope DB theo `PROJECT_BOUNDARIES.md`.
- **Sửa catalog tag/character gốc**: dữ liệu import; chỉ tạo `character:custom:*` hoặc blind.
- **Duyệt stage tự động không có evidence**: phải là hành động người dùng.

## 5. Kiến trúc engine đề xuất

```text
┌──────────────── GUI (web/desktop) ────────────────┐
│ Dashboard | Story | Character | Blind | Album    │
│ Prompt/QA | Jobs | Settings                       │
└───────────────────────┬───────────────────────────┘
                        │ HTTP/JSON, SSE log
┌───────────────────────▼───────────────────────────┐
│ API layer (FastAPI)                               │
│  /api/stories /api/characters /api/albums         │
│  /api/blind /api/jobs /api/exports /api/settings  │
└───────────┬───────────────────────┬───────────────┘
            │                       │
┌───────────▼──────────┐  ┌─────────▼───────────────┐
│ Read services        │  │ Write/orchestration     │
│ SQLite read-only     │  │ subprocess CLI wrapper  │
│ (WAL, indexed query) │  │ (n2a_*, n2m_*)          │
└───────────┬──────────┘  └─────────┬───────────────┘
            │                       │
┌───────────▼───────────────────────▼───────────────┐
│ Filesystem: sources/, exports/, reports/          │
│ Job queue riêng (gui_jobs.db hoặc JSON)           │
└───────────────────────────────────────────────────┘
```

### 5.1 Nguyên tắc

1. **CLI là write-path duy nhất.** GUI không `INSERT/UPDATE` vào bảng story/shot/prompt/approval. Mọi thay đổi đi qua CLI để giữ hash, revision, seal, approval.
2. **Read model riêng.** API đọc SQLite bằng connection `mode=ro`, query có index; tổng hợp story ↔ album từ `sources/*/pipeline.state.json`.
3. **Job runner tách biệt.** Mỗi job là một subprocess CLI; queue tuần tự trên cùng DB để tránh SQLite lock. Log stream qua SSE/WebSocket.
4. **Filesystem-first cho album.** GUI đọc/ghi `album.json`, `shots.data.json`, `qa_rules.json`; validate trước khi chạy.
5. **Approval là attestation.** Nút duyệt phải mở modal evidence + checkbox "đã review"; gọi `--user-confirmed`. Không auto-approve mặc định.
6. **Blind secrecy.** API story/character không trả real id cho blind role; chỉ route bind (quyền riêng) mới thấy mapping/`--reveal`.

### 5.2 Module engine

```text
engine/
  db.py            # connect ro/rw, WAL, busy_timeout
  read_models.py   # story summary, stage status, album index
  catalog.py       # search character/tag/universe, pagination
  characters.py    # detail, tags, outfits, aliases, originals
  blind.py         # create/show/status/bind/repair wrappers
  stories.py       # plan, acts/beats/events, castings
  albums.py        # manifest, files, pipeline state
  prompts.py       # shot prompts, QA, diffs
  approvals.py     # submit/approve wrappers, evidence
  runner.py        # job queue, subprocess, log capture
  exports.py       # export history, files, manifest
  schemas.py       # Pydantic models
```

### 5.3 Read model gợi ý

`StorySummary`:

```json
{
  "id": "story_...",
  "title": "...",
  "cast_mode": "BLIND",
  "current_revision": 4,
  "stages": {"STORY": "APPROVED", "RESEARCH_VISUAL": "STALE", "...": "..."},
  "next_stage": "RESEARCH_VISUAL",
  "album": "plaza_head_altar",
  "export": {"latest": "r002", "prompts": 50}
}
```

`CharacterSummary`: id, display_name, universe, slug, age_status, identity_review, tag counts, outfit counts, original/blind flag.

`AlbumSummary`: album_id, mode, story_id, character_id (hoặc blind), board_id/revision, sealed, last_export.

### 5.4 Concurrency & hiệu năng

- DB 3 GB, WAL; chỉ một writer. **Serialize job ghi** theo DB; cho phép nhiều reader.
- Search catalog: bắt buộc `LIMIT` + index; không load toàn bộ tag. Có thể dùng `search-characters` CLI hoặc query `LIKE` có index.
- Story list: query nhẹ, không đọc `plan_json`/`artifact_json` nếu không cần; chỉ đọc khi mở detail.
- Prompt/QA: đọc theo `story_id`/`shot_id`, không quét toàn bảng.
- Cache read model 5–15 giây; invalidate sau mỗi job.

## 6. Màn hình GUI đề xuất

### 6.1 Dashboard
- Card/tổng hợp: tổng story, BLIND/NON_BLIND, stage đang chờ, story stale, job đang chạy, export gần nhất.
- Bảng story: title, mode, revision, stage badges, album, next action.
- Filter: mode, stage, stale, có album/không album.

### 6.2 Story detail
Tabs:
- **Overview**: title, mode, revision, policy, album link, export link.
- **Plan**: JSON viewer/diff `story_plan.json`; nút save-plan (nếu có quyền).
- **Cast**: roles, active casting, character card; blind role chỉ hiện blind profile.
- **Structure**: tree Act → Beat → Event.
- **Studio**: timeline 4 stage, artifact revision/hash, decision/evidence, nút submit/approve.
- **History**: revisions, stale cascade.

### 6.3 Characters
- Search box + filters (universe, có identity, original/blind).
- Kết quả paginated: display_name, universe, slug, tag count, outfit count.
- Detail: identity_json, tags theo `tag_role`, outfits/parts, aliases, provenance.
- Actions: bind vào story role; tạo original; tạo blind.

### 6.4 Blind
- **Create**: chọn real character → preview public profile (tags/outfits, không real id) → ghi `blind_profile.json`; copy blind id.
- **Mappings**: list PENDING/BOUND; cột real id ẩn sau nút Reveal (quyền bind).
- **Bind**: chọn album/story/role; checkbox Keep blind, Recompile, Export, Auto-approve; chạy job.
- **Repair**: dry-run danh sách file sẽ sửa, chạy repair.

### 6.5 Albums
- List album: mode, story, cid/blind, board/seal, last export.
- Detail:
  - Manifest editor (`album.json`, `shots.data.json`, `qa_rules.json`) có validate JSON.
  - Pipeline stepper: `init → materialize → board → shots → qa → seal → export`; mỗi bước có Dry-run, Run, Log, Status.
  - Artifacts: storyboard draft, board_context, prompt_manifest, seal.
  - Export history + download.

### 6.6 Prompts / QA
- Grid shot: key, camera, outfit, prompt preview, QA verdict, continuity.
- Prompt detail: full text, revision, hash, QA findings, diff với revision trước.
- Export bundle links.

### 6.7 Jobs / Logs
- Queue, running, history; stdout/stderr; exit code; retry; cancel.
- Cảnh báo lock DB / job trùng album.

### 6.8 Settings / Admin
- DB path, sources root, exports root, blind DB path, reports root.
- Default approval mode (strict vs auto-approve on bind export).
- Backup DB, integrity check.
- User/permission (nếu multi-user).

## 7. Blind cast trong GUI

```text
[Character] chọn real char
      ↓
[Blind Create] preview public profile
      ↓  (chỉ blind id được đưa sang Story UI)
[Story/Album] dùng blind id
      ↓
[Bind] chọn album/story → keep/delete → recompile/export
      ↓
[Export] prompt có identity thật
```

Quy tắc:
- Story/Character route **không** trả `real_character_id`, universe, slug, identity của blind role.
- Route `/blind` (quyền bind) mới thấy mapping; `Reveal` cần xác nhận.
- `--keep-blind` hiển thị rõ: giữ row để dùng lại; mặc định xoá.
- `--export` auto-approve stage (đã implement) là lựa chọn có cảnh báo; `--no-approve` cho strict.

## 8. Stack đề xuất

### Option A — MVP nhanh, ít dependency (khuyến nghị)
- **FastAPI + Jinja2 + HTMX + Alpine.js**
- Không cần Node build; chạy local `uvicorn`.
- SSE cho log job.
- Phù hợp tool nội bộ một người.

### Option B — SPA đầy đủ
- **FastAPI + React/Vite + TanStack Query**
- UI mượt hơn, codebase frontend riêng, cần Node.
- Phù hợp nếu muốn mở rộng nhiều người dùng.

### Option C — Desktop app
- **pywebview + FastAPI** hoặc Tauri.
- Đóng gói `.exe`, không cần mở browser.
- Nặng hơn khi build/CI.

Khuyến nghị: **A cho MVP**, nâng lên B nếu cần.

## 9. Roadmap

### Phase 0 — Read-only (1–2 tuần)
- Dashboard story + stage status.
- Character search/detail.
- Album list + artifact viewer.
- Prompt/QA viewer.
- Không ghi DB.

### Phase 1 — Vận hành (2–3 tuần)
- Job runner + log.
- Approve/reject stage có evidence.
- Chạy pipeline album (dry-run + run).
- Blind create/bind/repair.
- Export + download.

### Phase 2 — Editing (2–3 tuần)
- Manifest JSON editor + validate.
- Plan/shot/prompt viewer diff.
- Tạo story/role/casting qua form.
- Feedback report/resolve.

### Phase 3 — AI integration (sau)
- Gọi agent story planner/research/prompt từ GUI.
- So sánh revision, gợi ý sửa.
- Vẫn giữ approval người dùng.

## 10. Rủi ro & quyết định cần chốt

| Rủi ro | Giảm thiểu |
|---|---|
| GUI ghi thẳng DB làm sai hash/revision | Chỉ gọi CLI; cấm ORM write vào bảng core |
| SQLite lock khi chạy song song | Serialize job ghi; busy_timeout; queue |
| Blind lộ real id | Tách route/quyền; không trả real id cho story view |
| Auto-approve bị lạm dụng | Mặc định strict; auto chỉ khi user chọn rõ |
| Catalog 1.8M tag làm chậm | Pagination + index + cache |
| File JSON album bị sửa tay sai | Validate schema trước khi chạy; backup |
| Mất mapping blind | Backup `~/.novel2anima/blind_bindings.db` |
| DB 3GB backup chậm | Backup định kỳ, WAL checkpoint |

### Cần bạn chốt
1. GUI **local một người** hay **multi-user**?
2. Stack **A (FastAPI + HTMX)** hay **B (React)**?
3. Có cần **editor JSON** hay chỉ viewer + chạy CLI?
4. Có tích hợp **AI agent** trong GUI ngay từ đầu không?
5. Có cần quản lý **render/ảnh** không? (mặc định: không, ngoài scope)
6. Chính sách approval: strict hay cho phép auto-approve khi bind/export?