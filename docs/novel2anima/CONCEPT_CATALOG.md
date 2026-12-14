# Novel2Anima — Concept Catalog từ prompt Civitai/Anima

Mục tiêu: thay việc chọn concept cảm tính (action, hand action, expression, foreplay, sex,
solo sexual, …) bằng **catalog có bằng chứng**: prompt thật của người dùng trên Civitai với
các checkpoint Anima, được trích xuất thành concept + điều kiện (tag phụ thuộc, tag liên
quan, conflict, actor/target) và lưu vào SQLite.

Phạm vi: **metadata-only**. Không tải ảnh, không lưu URL ảnh, không vượt Cloudflare/login.
DB chỉ phục vụ Story/Shot/Prompt; không chứa render job hay ảnh.

## 1. Nguồn dữ liệu

| Model | Model ID | Version dùng | Base | Ghi chú |
|---|---|---|---|---|
| Nova 3DCG AM | 2678095 | 3370060 (v3.0), 3096091 (v2.0), 3007078 (v1.0) | Anima | phong cách 3DCG/PVC |
| PornMaster Anima | 2505864 | 2964675 (Base_V1), 3187161, 2898873, 2816792 | Anima | prompt NSFW chi tiết, nhiều tag hành vi |
| WAI-ANIMA | 2544636 | 2983680 (v1.0), 2859702 (PW3) | Anima | lượng ảnh rất lớn (~60k+ ở v1.0) |

Prompt là nội dung do người dùng tạo; chỉ dùng để **học cấu trúc/khái niệm**, không sao chép
nguyên văn vào prompt cuối. Điều khoản Civitai và quyền của uploader vẫn áp dụng.

> **Trạng thái lần chạy (2026-12):** Nova + PornMaster đã walk đủ. WAI-ANIMA v1.0 dừng theo
> yêu cầu người dùng ở **204.527 ảnh / 1.023 trang**; catalog hiện chốt trên dữ liệu hiện có
> (partial WAI). Có thể resume bằng civitai_collect.py sau để bổ sung.

## 2. Civitai API (đã kiểm chứng)

| Endpoint | Dùng cho |
|---|---|
| `GET /api/v1/models/{id}` | metadata model + tất cả version |
| `GET /api/v1/model-versions/{id}` | metadata một version |
| `GET /api/v1/images` | ảnh + metadata của model/version |

Tham số quan trọng của `/images`:

- `modelVersionId` (khuyến nghị) hoặc `modelId`.
- `limit` tối đa **200**; `cursor` lấy từ `metadata.nextCursor`, truyền lại nguyên văn.
- `withMeta=true` mới trả `meta` (prompt, negativePrompt, sampler, steps, cfgScale, seed,
  resources/civitaiResources, comfy…). Thiếu cờ này `meta` thường `null`.
- `nsfw=X` để lấy mọi mức; mặc định chỉ PG. `browsingLevel` là bitmask chính xác hơn.
- `sort=Newest` cho walk ổn định; không đổi filter khi đang theo cursor.

Quy tắc cursor (từ tài liệu chính thức):

- `items` rỗng **không** có nghĩa là hết; phải tiếp tục khi còn `nextCursor`.
- Cursor gắn với filter; đổi `limit`/`sort`/`nsfw` giữa chừng có thể bị `400`.
- `503` kèm `Retry-After: 2` là tạm thời, retry cùng cursor.
- `400 cursor cannot be continued` → bắt đầu lại từ đầu (đã có dedupe theo image id).
- Cursor lặp lại → dừng và ghi cảnh báo (chống loop vô hạn).

## 3. Thu thập toàn bộ ảnh (không dừng ở 100)

`database/src/civitai_collect.py` walk **toàn bộ** cursor của từng version:

```powershell
# Tất cả version của một model
python database/src/civitai_collect.py --out database/imports/civitai model --model-id 2678095
python database/src/civitai_collect.py --out database/imports/civitai model --model-id 2505864
python database/src/civitai_collect.py --out database/imports/civitai model --model-id 2544636

# Một version cụ thể
python database/src/civitai_collect.py model --model-id 2544636 --version-id 2983680

# Tiến độ / resume
python database/src/civitai_collect.py status
```

Đặc điểm:

- `images.jsonl` ghi tăng dần; `seen.txt` + `state.json` cho phép resume sau khi đứt.
- Retry `429/5xx/503` theo `Retry-After`; backoff lũy thừa; lỗi cursor thì restart có kiểm soát.
- Bỏ `url`/`thumbnail` khỏi record để không thể tải ảnh ngoài ý muốn; giữ `id`, `hash`,
  kích thước, `nsfwLevel`, `stats`, `baseModel`, `modelVersionIds`, **toàn bộ `meta`**.
- Mặc định delay 1.5 s/trang; có thể giảm nhưng phải tôn trọng rate limit.
- WAI-ANIMA v1.0 có thể > 60.000 ảnh: walk mất hàng chục phút, chạy nền và resume.

Cấu trúc thư mục:

```text
database/imports/civitai/
  model-<model_id>/model.json
  model-<model_id>/version-<version_id>/images.jsonl
  model-<model_id>/version-<version_id>/state.json
  model-<model_id>/version-<version_id>/seen.txt
  model-<model_id>/version-<version_id>/manifest.json
```

## 4. Schema (migration 012)

| Bảng | Vai trò |
|---|---|
| `concept_categories` | 23 nhóm (không còn CLOTHING_STATE): POSE, ACTION, HAND_ACTION, EXPRESSION, GAZE, FOREPLAY, SEX_ACT, SOLO_SEXUAL, BODY_STATE, FLUID, TOY, RESTRAINT, CAMERA, LOCATION, SIZE, BODY_TYPE, BACKGROUND, LIGHTING, STYLE, EFFECT, SPECIES, OBJECT, RELATIONSHIP |
| `concepts` | concept canonical: key, category, nsfw_level, actor_min/max, requires_penis, mutex_group, review |
| `concept_terms` | term/alias/trigger/negative → concept, có `weight_hint` |
| `concept_patterns` | regex natural-language (câu mô tả concept mà tag không có) |
| `concept_rules` | REQUIRES, REQUIRES_ANY, CONFLICTS, IMPLIES, SUGGESTS, ENABLES; target `tag:<danbooru>` hoặc `concept:<key>`; severity; review |
| `prompt_corpus` | prompt gốc + negative + params + meta JSON + sha256; dedupe theo `(source_id, external_id)` |
| `concept_evidence` | concept xuất hiện trong prompt nào, bằng term nào, từ tag/natural/pattern, weight. Từ migration 013: **compact schema** — bỏ `id`/`context_json`/`created_at`, PK tự nhiên `(concept_id, corpus_id, matched_term, source)`, `WITHOUT ROWID`, chỉ còn index theo `corpus_id` |
| `concept_cooccurrence` | both/a/b count + lift cho từng cặp concept |
| `concept_candidates` | tag/cụm NL chưa map concept — hàng chờ duyệt (SUGGESTED/PROMOTED/REJECTED) |
| `concept_rule_stats` | rule đúng/sai bao nhiêu lần trên corpus (calibration) |
| `v_concept_support` | view support theo prompt_sha (không đếm trùng prompt) |

## 5. Điều kiện catalog

Mỗi concept có thể khai báo:

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| `REQUIRES` | bắt buộc có tag/concept | `paizuri → tag:penis`, `missionary → tag:sex` |
| `REQUIRES_ANY` | cần ít nhất một | `fingering → tag:pussy` hoặc `tag:anus` |
| `CONFLICTS` | không thể cùng đúng | `solo ↔ sex`, `nude ↔ clothed`, `from above ↔ from below` |
| `IMPLIES` | kéo theo logic | `completely nude → tag:nude` (nếu tag nguồn tách) |
| `SUGGESTS` | thường đi cùng, không bắt buộc | `ahegao → sex`, `squirt → pussy juice` |
| `ENABLES` | làm concept khác khả thi | `rope → bondage` |

Ngoài ra:

- `actor_min` / `actor_max`: số người tối thiểu/tối đa (paizuri=2, threesome=3, masturbation≤1).
- `requires_penis`: hành vi cần penis hiện diện.
- `mutex_group`: nhóm loại trừ (posture, orientation, framing, angle, coverage, gaze, …).
- `review`: `UNVERIFIED < REVIEWED < VERIFIED`. Rule sinh tự động luôn `SUGGESTED` cho tới khi
  người dùng duyệt; không được dùng như luật cứng trước khi review.

## 6. Trích xuất

`database/src/anima_prompt_parse.py`:

1. Tách segment theo phẩy/xuống dòng **tôn trọng ngoặc** (tag `(x:1.2)` không bị cắt).
2. Bỏ `<lora:...>` (ghi riêng tên/weight), `@artist` (ghi riêng), tag quality/meta
   (`score_*`, `masterpiece`, `best quality`, `year 2025`, `very absurdres`, …).
3. Chuẩn hoá: lowercase, `_` → space, bỏ weight/ngoặc, giữ `score_N` đúng dạng.
4. Phân biệt **tag** và **câu natural language** (đại từ + trợ động từ, độ dài, dấu câu).
5. Match concept theo 3 đường:
   - tag: exact match (nhanh);
   - câu: multi-word term (index theo từ đầu);
   - câu: `nl_patterns` regex cho cách diễn đạt không có tag.
6. Đếm subject (`1girl`, `1boy`, `2girls`, `multiple boys`, `solo`) để kiểm tra điều kiện actor.

Số liệu mẫu 1.200 prompt: 865 prompt unique, 203/267 concept khớp, 971 hit từ natural
language + 2.985 hit từ tag — natural language chiếm ~25% evidence, nên không thể chỉ đọc tag.

## 6b. Dữ liệu thực tế (mẫu 795 prompt, 9 version)

| Hiện tượng | Số liệu | Hệ quả cho pipeline |
|---|---|---|
| Prompt có metadata | 98,0% (97,9% có prompt) | record không prompt bị skip, có đếm |
| Chỉ có tag block | 96,9% | tag là nguồn chính; NL chỉ ~3% |
| Có đoạn giống câu | 36,4% | vẫn phải parse câu để bắt concept |
| Có `<lora:...>` | 41,5% | phải bóc trước khi match |
| Có `@artist` | 20,5% | bóc riêng, không thành concept |
| Có weight `(x:1.2)` | 29,3% | parse weight, không cắt sai tag |
| Có underscore | 68,8% | chuẩn hoá `_` → space (trừ `score_*`) |
| Không có subject count | 20,3% | không suy actor từ `solo` |
| Có cả `solo` + `1boy` | 46 prompt | `solo` là framing, không phải số người |
| Có safety tag | 2,8% (11 ảnh X ghi `safe`) | safety lấy từ `nsfwLevel` + CONTENT_POLICY |
| Spam 1 uploader | 100 ảnh / 9 prompt distinct | thống kê theo prompt_sha, không theo ảnh |

Alias Danbooru là bắt buộc: snapshot local có ~72.9k alias và ~64.9k implication.
Ví dụ: `boob_fuck → titfuck`, `paizuri → titfuck`, `facial → cum_on_face`,
`creampie → cum_inside`, `pov → first_person_view`. Pipeline chuẩn hoá alias trước khi
match concept; implication dùng để kiểm tra điều kiện `REQUIRES` (ví dụ `fellatio` implies
`oral`, `sex`).

## 7. Sinh rule từ bằng chứng

`derive` tính:

- support = số prompt unique chứa concept.
- df = tần suất tag toàn corpus.
- lift = P(tag|concept) / P(tag) cho tag; P(a,b)/(P(a)P(b)) cho cặp concept.

Ngưỡng sinh rule `SUGGESTED` (không tự thành luật cứng):

- REQUIRES: support ≥ max(min_support, 10), tag count ≥ max(min_support, 8), ratio ≥ 90%,
  df ≤ 25%, lift ≥ 4, tối đa 3 rule/concept; loại meta/appearance/clothing/character.
- CONFLICTS concept: chỉ trong cùng `mutex_group`, cả hai support ≥ 10 và chưa từng đồng
  xuất hiện (tối đa 60).
- CONFLICTS tag: chỉ với `solo/clothed/sex/penis/pussy/cum`, ratio ≤ 2%, df ≥ 20% (tối đa 2).
- SUGGESTS: lift ≥ 4, both ≥ max(min_support, 5), tối đa 300 toàn cục.

Rule lexicon đã duyệt giữ `REVIEWED`; `derive` xoá và sinh lại toàn bộ `SUGGESTED` mỗi lần
chạy để tránh tích tụ rác.

## 8. Candidate — concept chưa nghĩ tới

Hai nguồn:

- **TAG**: tag chưa map concept, có tín hiệu hành vi/sex/body (`CANDIDATE_HINT_RE`), lặp ≥
  `min_support`; loại character/artist (`catalog_tags.category ∈ 1,3,4`), meta, màu tóc/mắt,
  quần áo, tag có số.
- **NL_PHRASE**: cụm quanh động từ + bộ phận cơ thể trong câu ("spread legs spit",
  "sucking the lactating breasts"). Đây là cách phát hiện concept mới chỉ có trong văn xuôi.

Tất cả vào `concept_candidates` với `SUGGESTED`; muốn dùng phải thêm vào lexicon rồi
`import-lexicon` lại. Không tự động gán category hay review.

## 9. Lệnh vận hành

```powershell
# 1) Thu metadata (walk toàn bộ, chạy nền được)
python database/src/civitai_collect.py --out database/imports/civitai model --model-id 2505864

# 2) Nạp lexicon đã duyệt
python database/src/concept_imports.py import-lexicon

# 3) Nạp toàn bộ prompt đã thu (không giới hạn = tất cả)
python database/src/concept_imports.py import-corpus --dir database/imports/civitai

# 4) Trích xuất + sinh evidence/rules/candidates
python database/src/concept_imports.py derive --min-support 5 --workers 4

# 4b) Tính lại rule stats + mutex conflicts (không match lại prompt)
python database/src/concept_imports.py refresh-stats

# 5) Báo cáo
python database/src/concept_imports.py report

# 6) Tra concept + rule để chọn cho Shot
python database/src/concept_imports.py query --category FOREPLAY --limit 20
python database/src/concept_imports.py query --key paizuri

# Chạy một lần toàn bộ (lexicon + corpus + derive + report)
python database/src/concept_imports.py all --min-support 5
```

`import-corpus` idempotent theo `(source_id, external_id)`; `derive` idempotent theo
`(concept_id, corpus_id, term, source)`.

## 10. Dùng trong tạo Story/Shot

Quy trình chọn concept + ngân sách + conflict/mutex: `docs/novel2anima/CONCEPT_SELECTION.md`.

Khi chọn concept cho một Shot:

1. Query concept + rule đã `REVIEWED`/`VERIFIED`:
   - `SELECT * FROM v_concept_support ORDER BY prompt_support DESC` để xem concept phổ biến.
   - `SELECT * FROM concept_rules WHERE concept_id=?` để lấy điều kiện.
2. Kiểm tra actor: `actor_min/max` với số người trong Shot; `requires_penis` với cast.
3. Kiểm tra conflict: không chọn hai concept cùng `mutex_group` hoặc có rule CONFLICTS.
4. Kiểm tra tag phụ thuộc: REQUIRES/REQUIRES_ANY phải có trong tag block hoặc được Shot mô tả.
5. Rule `SUGGESTED` chỉ là gợi ý; phải review trước khi dùng làm điều kiện cứng.

Ví dụ:

| Concept | Điều kiện chính | Gợi ý |
|---|---|---|
| `paizuri` | actor ≥ 2, penis, không solo | cum on breasts, nipples |
| `fellatio` | actor ≥ 2, penis | saliva, blush, open mouth |
| `handjob` | actor ≥ 2, penis | precum, eye contact |
| `missionary` | sex + on back | spread legs, eye contact |
| `doggystyle` | sex + all fours | from behind, arched back |
| `masturbation` | actor ≤ 1, solo, conflict sex | dildo/vibrator, squirt |
| `creampie` | cum + pussy + sex | after sex, trembling |
| `bondage` | rope/bound | blindfold, collar |

## 11. Kiểm chứng & giới hạn

- API công khai không cần token cho các endpoint trên; nếu bị giới hạn, đặt
  `CIVITAI_API_TOKEN` (Bearer).
- Metadata không đầy đủ: nhiều ảnh `meta=null` hoặc prompt cụt ("bwc worship"); collector
  giữ tất cả, importer bỏ record không có prompt và ghi `skipped`.
- Prompt trùng lặp nhiều (cùng prompt nhiều ảnh): thống kê tính theo `prompt_sha256`, không
  theo số ảnh.
- Prompt trộn model/LoRA: `meta.models`, `civitaiResources` được giữ để lọc sau.
- Không dùng số đếm/lượt thích làm độ tin cậy ngữ nghĩa; chỉ dùng làm trọng số phụ.
- Corpus lớn (212k prompt): `derive` đã tối ưu bằng **suffix index**, **anchor index cho NL pattern** (thay vì 245-alternation), **staging evidence không index** rồi build index một lần, batch evidence 20.000, `PRAGMA synchronous=NORMAL/cache_size`, và **multiprocessing** (`--workers N`, mỗi worker build matcher một lần, trả evidence + summary về main). Benchmark 5k prompt: 127s → 17,8s (1 worker) → **6,9s (4 worker)**. Log theo phase: `match/pairs/rules/candidates/stats`.
- Không tự `VERIFIED`: mọi rule/candidate mới đều `SUGGESTED`/`UNREVIEWED`.

## 11a. Lưu trữ & tối ưu dung lượng evidence

`concept_evidence` là **derived cache**, có thể xoá và rebuild bằng `derive`.

- Migration **013_evidence_compact** chuyển sang bảng compact:
  - bỏ `id` (không consumer), `context_json` (subjects lặp lại mỗi evidence), `created_at` (thời gian nằm ở `import_runs`);
  - PK tự nhiên `(concept_id, corpus_id, matched_term, source)`, `WITHOUT ROWID`;
  - chỉ giữ index `corpus_id`; index theo concept dùng prefix của PK.
- Sau migrate chạy `VACUUM` để thu hồi freelist.
- `derive` tạo bảng compact trực tiếp từ staging; staging có `id/context_json/created_at` chỉ là tạm và bị drop.
- Nếu cần subjects/actor context, đọc từ `prompt_corpus`/tính lại từ prompt; không nhân bản vào từng evidence.
## 11b. Kết quả chốt (2026-12)

| Hạng mục | Số liệu |
|---|---|
| Prompt corpus | **212.003** record; **184.531** prompt unique; **2.405** author |
| Concept | **796** (đã bỏ 140 CLOTHING_STATE), **1.623** term, **246** NL pattern, **23** category |
| Evidence | **2.900.073** (compact schema 013) |
| Rule | **748** |
| Candidate | **2.336** |
| DB | **~2,81 GB** (sau compact + VACUUM; trước đó ~4,64 GB) |

<!-- WAVE12:START -->
### Mở rộng catalog 2026-12-09 (Wave 1 + Wave 2)

| Hạng mục | Trước | Sau |
|---|---:|---:|
| Concept | 796 | **1.026** |
| Term | 1.623 | **2.459** |
| NL pattern | 246 | **357** |
| Rule | 748 | **1.002** |
| Evidence | 2.900.073 | **3.255.843** |
| Candidate | 2.336 | **2.221** |
| Concept có evidence | — | **1.007 / 1.026** |
| Co-occurrence pair | — | **241.735** |
| DB | ~2,81 GB | **~2,81 GB** (freelist 0) |

- **Wave 1:** +41 concept P0 (sex/foreplay/fluid, body/pose/expression, lighting/location/effect), +170 alias, +32 `nl_patterns` cho concept cũ.
- **Wave 2:** +189 concept P1/P2 (scene/action/object/style/species).
- Sửa bug anchor matcher (`\b`/stem + prefix probing): 5 pattern chết hoàn toàn, 31 pattern chết một nhánh; evidence tăng **+6,3%** ngay Wave 1.
- Không thêm appearance/identity, clothing, meta/quality, actor/character/artist, meme pose.
- `derive` Wave 2: **212.003** prompt, **1.007** concept match, **241.735** cặp, **522** suggested rule.
<!-- WAVE12:END -->

<!-- NICHE12:START -->
### Niche batch 2026-12-11 (guro / amputee / dullahan / headless / body horror)

| Hạng mục | Giá trị |
|---|---:|
| Concept thêm | **23** |
| Prompt niche import | **8.371** (từ 32 LoRA Illustrious/Pony) |
| Prompt corpus | **220.374** |
| Concept tổng | **1.049** |
| Term | **2.606** |
| NL pattern | **380** |
| Rule | **1.033** |
| Evidence | **3.385.795** |
| Candidate | **2.389** |
| Concept có evidence | **1.030/1.049** |
| DB | **~2,81 GB** (freelist 0) |

- Nguồn: Civitai metadata của 32 LoRA/version Illustrious/Pony cho guro, amputee, dullahan, headless, severed head, body horror, ryona.
- 23 concept: `guro`, `gore`, `amputee`, `quadruple_amputee`, `amputee_stump`, `severed_head`, `headless`, `dullahan`, `holding_severed_head`, `severed_limb`, `exposed_bone`, `stitches`, `patchwork_skin`, `skinsuit`, `body_horror`, `parasite`, `corpse`, `zombie_pose`, `ryona`, `torture`, `prosthetic_limb`, `decapitation`, `wound`.
- `guro` dùng trigger `gms`; `dullahan` IMPLIES `headless`; `quadruple_amputee`/`amputee_stump` IMPLIES `amputee`.
- Metadata-only, không tải ảnh. Báo cáo chi tiết: `reports/niche_concept_research.md`.
- **Bổ sung 2026-12-11:** neck_penetration (SEX_ACT) — xâm nhập qua cổ/neck stump thay vì miệng; REQUIRES severed_head/headless; corpus có penis in neck 33, cervical penetration 25, neck stump 11, neckjob 4, neck penetration 2.
<!-- NICHE12:END -->

<!-- CREATOR12:START -->
### Creator concept batch 2026-12-11 (không SPECIES)

| Hạng mục | Giá trị |
|---|---:|
| Creator | **23** |
| LoRA đã quét | **2.636** |
| Concept LoRA | **793** |
| Ứng viên | **380** |
| Concept non-SPECIES giữ lại | **96** |
| SPECIES đã xoá | **225** (189 mới + 36 cũ) |
| Concept tổng | **1.107** |
| Prompt corpus | **249.234** |
| Evidence | **4.034.962** |
| Candidate | **2.989** |
| Concept có evidence | **1.092/1.107** |
| Co-occurrence pair | **296.659** |
| DB | **~3,07 GB** |

- Quét 23 creator của batch niche; 2.636 LoRA Illustrious/Pony; 793 model concept; 380 ứng viên chưa có trong DB.
- Thêm 96 concept non-SPECIES (sex/relationship/body/effect/object/camera/location/pose) + 28.860 prompt.
- **Xoá toàn bộ SPECIES** theo yêu cầu: 189 species mới + 36 species cũ. Species/identity do character profile quyết định.
- `dullahan` cũng bị xoá vì thuộc SPECIES; có thể chuyển sang BODY_STATE nếu cần.
- Báo cáo: `reports/creator_concept_research.md`.
<!-- CREATOR12:END -->

<!-- DEEP12:START -->
### Deep-read niche batch 2026-12-11

| Hạng mục | Giá trị |
|---|---:|
| Prompt niche đã đọc | **6.021** unique |
| Concept bổ sung | **20** |
| Concept tổng | **1.128** |
| Term | **3.027** |
| NL pattern | **383** |
| Rule | **1.035** |
| Evidence | **4.051.209** |
| Candidate | **2.984** |
| Prompt corpus | **249.234** |
| Concept có evidence | **1.113/1.128** |
| Co-occurrence pair | **306.069** |
| DB | **~3.07 GB** |

- 20 concept: `twitching`, `transformation`, `floating`, `mind_control`, `parasitic_sex`, `forced_sex`, `autofellatio`, `detached_head_fellatio`, `model_kit`, `torso_only`, `object_through_head`, `dimples_of_venus`, `cameltoe`, `stool`, `futon`, `tatami_room`, `motherly`, `temptation`, `impossible_fit`, `mechanical_joints`.
- Tất cả 20/20 có evidence; top: `torso_only` 3.010, `cameltoe` 2.211, `floating` 2.307, `transformation` 1.128, `twitching` 928.
- Báo cáo: `reports/niche_deep_read.md`.
<!-- DEEP12:END -->

### Yield theo model (100 prompt/nhóm)

| Nhóm | Concept/prompt | Tag map/prompt | Tag dư/prompt |
|---|---:|---:|---:|
| **WAI** | **17,85** | **21,08** | 10,64 |
| Nova | 14,43 | 15,06 | 10,78 |
| PornMaster | 14,01 | 13,87 | 8,28 |

→ Ưu tiên lấy mẫu từ **WAI** (150 WAI / 75 Nova / 75 PornMaster).

### Audit 1.000 prompt cố định

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Tag map concept | 12.488 | **16.897** |
| Tag dư | 12.309 | **7.835** |
| Term dư duy nhất | 6.473 | **4.797** |
| Term dư ≥10 | 125 | **28** |
| Term dư ≥5 | 481 | **232** |
| Prompt <3 evidence | 137 | **70** |

> **Bộ 1.000 prompt mới** (khác bộ cũ): **16.130** tag map, **7.262** dư, **4.642** unique, **172** term dư ≥5, **568** ≥3, **80** prompt <3 evidence. Chênh lệch với bộ cũ chủ yếu do mẫu ngẫu nhiên.

> **Sau khi xoá clothing (1.000 prompt mới):** 12.448 tag map, 10.911 dư, 5.543 unique, 327 term dư ≥5, 795 ≥3. Residual tăng ở nhóm trang phục là chủ ý (không còn concept clothing).

> **Đã loại bỏ toàn bộ concept CLOTHING_STATE (140 concept) khỏi DB/lexicon.** Outfit do người dùng quyết định, không dựa theo concept. Vì vậy residual ở nhóm trang phục tăng là **chủ ý**; core concept vẫn giữ 796.

### Audit 300 prompt trọng số WAI

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Tag map concept | 4.697 | **5.122** |
| Tag dư | 3.079 | **2.732** |
| Term dư duy nhất | 2.467 | **2.308** |
| Term dư ≥5 | 33 | **7** |
| Term dư ≥3 | 123 | **86** |

Phần dư còn lại là đuôi dài: muscle/anatomy (WAI), compound clothing, expression/camera, prop/scene, style/effect và noise artist/character. Không còn core sex/action lớn bị thiếu.

## 12. Checklist QA

- [ ] Walk đủ: `state.done=true` cho mọi version, `manifest.count` khớp số dòng JSONL.
- [ ] `import-corpus` không tăng khi chạy lại (idempotent).
- [ ] `import-lexicon` không tạo concept trùng; rule target tồn tại.
- [ ] `derive` có evidence từ cả tag và natural language.
- [ ] Candidate không chứa `score_*`, quality, artist, character, màu tóc/mắt.
- [ ] Rule `SUGGESTED` có `concept_rule_stats` để biết tỉ lệ đúng.
- [ ] Không có ảnh/URL ảnh trong DB hoặc file import.
- [ ] Concept dùng trong prompt cuối đã `REVIEWED` và qua kiểm tra conflict/actor.