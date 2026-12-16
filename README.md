# Novel2Anima

**Story & Prompt Studio** chạy local: chốt Story → Research/Visual Bible → duyệt Storyboard →
sinh Anima Prompt + QA → duyệt → export. Chỉ sinh **prompt text** và kiểm soát revision/approval;
không gọi LLM, không gọi ComfyUI, không tạo/nhận/quản lý ảnh, seed, GPU hay queue render.

Mỗi Shot là một prompt Anima (tag block + prose, UTF-8) cho Anima-Base-v1.0: tag đặt tên thuộc
tính, prose gán thuộc tính cho đúng người/vị trí (mỗi chủ thể tối đa 3 câu; cảnh ≥2 người có một
câu mỗi người theo thứ tự đọc + tối đa một câu chung). Không dùng Layout JSON/bbox.

```text
Story → Act → Beat/Event → Visual Bible + Storyboard → ShotSpec → Continuity
      → Anima Prompt (mỗi Shot một .txt) → Fidelity/Sequence QA → Seal → Export
                                                                        └─ Renderer riêng, không nối DB
```

## Phạm vi

- **Có:** Story/Act/Beat/Event, role/casting, Visual Bible, storyboard, ShotSpec, continuity,
  prompt compiler, QA, seal, revision/approval, export prompt.
- **Không có:** GUI, render ảnh, LLM, upload dịch vụ ngoài.
- `cast_mode` (`BLIND` / `NON_BLIND`) chỉ là metadata của story/album; repo chỉ có pipeline
  Python/SQLite ở trên.

## Cài đặt

Yêu cầu Python 3.10+ (SQLite nằm trong stdlib), không cần thư viện ngoài.

```powershell
python database/src/n2m_db.py init
python database/src/n2m_db.py seed
python database/src/n2m_db.py stats --detailed
```

Tuỳ chọn cài vào thư mục khác: `python install.py --target D:\NGV\novel2anima --mode claude --upgrade`
(`--upgrade` sao lưu file cũ trước khi thay; giữ nguyên `CONTENT_POLICY.md`).

## Dataset (Hugging Face)

DB đầy đủ (catalog, story, album) được lưu trên Hugging Face:

- Dataset: **https://huggingface.co/datasets/Ruiiya/novel2anima** (private — cần quyền truy cập)
- File: `novel2anima.db` (~3.3 GB)
- Commit tham chiếu: `28f3995c4ca53f65c967997a1c227aa56ebea693`

```powershell
pip install -U huggingface_hub
huggingface-cli download Ruiiya/novel2anima novel2anima.db --repo-type dataset --local-dir database/data
```

Sau khi tải, đặt file tại `database/data/novel2anima.db` rồi chạy `python database/src/n2m_db.py stats --detailed` để kiểm tra.

DB mặc định: `database/data/novel2anima.db` (WAL). Album nằm trong `sources/<album>/`, export
trong `exports/<album>/rNNN/`. Có thể đổi DB bằng `--db` (các CLI đều nhận).

## Pipeline & CLI

| Giai đoạn | Lệnh chính | Tài liệu |
| --- | --- | --- |
| Khởi tạo story | `n2m_db.py create-story --title ... --mode BLIND\|NON_BLIND --text-file ...` (mặc định `NON_BLIND`), `add-role`, `bind-role` | `DATABASE_OPERATIONS.md` |
| Story plan | `n2m_workflow.py save-plan`, `add-act`, `add-beat`, `add-event` | `STUDIO_V6.md` |
| Album | `n2a_album.py init → materialize → board → shots → qa → seal → export` | `ALBUM_PIPELINE.md` |
| Storyboard / Shot | `n2m_workflow.py save-storyboard`, `save-shot`, `save-continuity`, `compile-prompt`, `save-qa` | `VISUAL_STORYTELLING.md`, `NARRATIVE_CONTINUITY.md` |
| Duyệt stage | `n2a_studio.py submit-stage`, `decide-stage --decision APPROVED\|CHANGES_REQUESTED --evidence ... --user-confirmed` | `STUDIO_V6.md` |
| Trạng thái / export | `n2a_studio.py status`, `list-stories`, `export --story-id ... --out-dir ...` | `STUDIO_V6.md` |
| Trạng thái album | `n2a_album.py status` | `ALBUM_PIPELINE.md` |
| Catalog / concept | `n2m_db.py import-*`, `search-characters`, `search-catalog`; `concept_imports.py`; `catalog_report.py` | `DATABASE_SOURCES.md`, `CONCEPT_CATALOG.md`, `CONCEPT_SELECTION.md` |

Nguyên tắc:
- Story đã đăng ký Studio phải có `PROMPTS` được duyệt trước khi export; mỗi stage chỉ có một
  quyết định trên artifact hiện tại, đổi nguồn tạo revision mới.
- Duyệt `PROMPTS` hay yêu cầu export không đồng nghĩa với thay đổi casting; casting chỉ đổi qua
  `bind-role` khi có nguồn/revision mới.

## Nâng cấp & migration

- `007_natural_prompts`: bổ sung `shot_prompts` + QA `PROMPT` (không sửa dữ liệu Layout cũ).
- `008_visual_storytelling`: storyboard, coverage, Visual Bible, seal (V4).
- `009_narrative_continuity`: moment/dependency, storyboard `schema_version: 5`.
- `011_studio_process`: studio artifacts/decisions/feedback (V6).
- `012_concept_catalog`, `013_evidence_compact`: concept catalog và nén evidence.
- `014_perf_indexes`: index hiệu năng cho continuity snapshots và QA reports.

Upgrade: backup DB → `install.py --upgrade` → `python database/src/n2m_db.py init`. Story cũ
không tự thành storyboard đã duyệt; muốn dùng V5 phải lập storyboard, QA và seal lại.

## Dữ liệu chính

- `stories`, `story_revisions`, `acts`, `beats`, `story_events`, `story_roles`, `story_castings`
- `characters`, `universes`, `character_tags`, `catalog_tags`, `outfits`, `outfit_parts`
- `storyboards`, `storyboard_shots`, `storyboard_seals`, `shots`, `shot_participants`, `shot_prompts`
- `qa_reports`, `studio_artifacts`, `studio_decisions`, `studio_feedback`
- `sources/<album>/` (album.json, shots data, board_context, research_visual, storyboard_v5,
  shots/*.shot.json|cont.json|prompt.txt, qa rules), `exports/<album>/rNNN/`
- Hợp đồng chi tiết: `docs/novel2anima/DATABASE_CONTRACT.md`, `DATABASE_OPERATIONS.md`.

## 12 skill

| Skill | Vai trò |
| --- | --- |
| `novel2anima-orchestrator` | Điều phối pipeline, dừng chờ duyệt Story trước khi commit |
| `novel2anima-story-planner` | Story/Act/Beat/Event |
| `novel2anima-storyboard-planner` | Nhịp kể, Shot purpose/order/branch, Visual Bible, coverage, seal |
| `novel2anima-character-profile` | Identity và Outfit có provenance |
| `novel2anima-shot-spec` | Shot, actor→target, scene, camera |
| `novel2anima-continuity` | Before/delta/after xuyên Shot |
| `novel2anima-anima-prompt` | Sinh positive prompt Anima (tag block + prose) |
| `novel2anima-fidelity-qa` | Kiểm tra fidelity trước export |
| `novel2anima-database` | Migration, revision, transaction, QA/export |
| `novel2anima-catalog-ingest` | Import catalog có nguồn |
| `novel2anima-render-adapter` | Bàn giao prompt ra ngoài DB |
| `novel2anima-studio-process` | Story status, approval, feedback, export (V6) |

## Kiểm thử

```powershell
python -m unittest discover -s tests -q
```

Bộ test chạy trên DB tạm (migrations đầy đủ), không đụng DB thật.

## Tài liệu

- `docs/novel2anima/STUDIO_V6.md` — quy trình duyệt và trạng thái Studio.
- `docs/novel2anima/ALBUM_PIPELINE.md`, `DATABASE_CONTRACT.md`, `DATABASE_OPERATIONS.md`.
- `docs/novel2anima/VISUAL_STORYTELLING.md`, `NARRATIVE_CONTINUITY.md`, `ANIMA_TAG_PROMPT.md`.
- `docs/novel2anima/CONTENT_POLICY.md` — chính sách nội dung trung tâm (nguồn quyết định duy nhất).
- `docs/novel2anima/DATABASE_SOURCES.md`, `CONCEPT_CATALOG.md`, `CONCEPT_SELECTION.md`.
- `docs/novel2anima/research/` — ghi chú nghiên cứu prompt/pose (tham chiếu, không phải gate).