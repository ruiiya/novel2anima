---
name: novel2anima-anima-prompt
description: "Skill canonical: biên soạn positive prompt Anima (tag block + prose block) trực tiếp từ ShotSpec, character catalog, casting và continuity; tag đặt tên, câu văn gán thuộc tính cho đúng người và vị trí; không đi qua JSON Layout/bbox."
---
# Novel2Anima — Anima Prompt (canonical)
## Studio V6 — áp dụng khi Story được quản lý theo quy trình Studio

Đọc `docs/novel2anima/STUDIO_V6.md` và dùng `novel2anima-studio-process` để kiểm tra giai đoạn trước/sau công việc. Không tự ghi nhận người dùng đã chốt chỉ từ JSON hay sự im lặng. **CONTENT_POLICY** vẫn ở `docs/novel2anima/CONTENT_POLICY.md`; skill này không tự tạo quy tắc mới. V6 kết thúc tại prompt export; không tự gửi ảnh tới renderer.

Chỉ tạo bộ prompt cuối sau `STORYBOARD` stage được duyệt. Một Shot một Anima prompt, đúng locked blocks và continuity; kiểm tra cú pháp, chạy semantic QA/sequence QA rồi seal. `PROMPTS` là gate cuối phải được user xác nhận trước **studio export**. Phản hồi sau người dùng render chỉ dẫn đến revision prompt/ShotSpec và diff, không tự thay Story hoặc ảnh.


## V5: Prompt Compiler (bắt buộc cho storyboard V5)

Đọc `docs/novel2anima/NARRATIVE_CONTINUITY.md`. Chọn block động theo contract Anima, lưu trong ShotSpec `prompt_blocks` (prefix, subjects, action, camera, prose). Sau khi lưu state đúng khoảnh khắc, chạy `python database/src/n2m_workflow.py compile-prompt --shot-id SHOT_ID --save`. Compiler ghép đúng khóa Bible/scene/moment/visibility và validate format; không tự sinh quyết định ngữ nghĩa. QA prompt đã compile theo source và predecessor; code không thay QA LLM/human. Không sửa tag đã khóa bằng prose, không ghi file prompt thủ công rồi bypass compiler; sửa ShotSpec revision và continuity khi cần. Các bước viết/lưu thủ công bên dưới chỉ áp dụng cho storyboard V4 hoặc legacy.

> **Policy:** Luôn đọc `docs/novel2anima/CONTENT_POLICY.md`. Quy tắc nội dung do policy trung tâm quyết định; skill này chỉ điều phối tính chính xác và định dạng.
>
> **Hợp đồng định dạng:** `docs/novel2anima/ANIMA_TAG_PROMPT.md`. Model đích: `Anima-Base-v1.0` (Qwen-3 0.6B text encoder, Qwen-Image VAE).
>
> **Nghiên cứu nền:** `docs/novel2anima/research/ANIMA_PROMPT_RESEARCH_2026-12.md` (blog + skill `rakshazi/anima-prompting` v1.0.1).

## Khi sử dụng

Sau khi Story/ShotSpec và Continuity đã có phiên bản rõ ràng, trước QA và export prompt. Áp dụng cho casting NON_BLIND. Đây là **prompt engine duy nhất** của Novel2Anima.

## Đầu vào

- ShotSpec/revision đã lưu (`shots`, `shot_participants`, `shot_interactions`), Story Event, vai trò actor/target.
- Profile nhân vật, outfit và casting **đang có hiệu lực tại revision**. Chưa có profile thì dùng mô tả vai trò có căn cứ, không tự bịa danh tính.
- `continuity_snapshots` của Shot; `catalog_tags`/`character_tags`/`outfit_tags` đã review — đây là **nguồn tag chính**, không tự đặt tag mới.
- Concept đã duyệt trong `concepts`/`concept_rules`: chọn theo `docs/novel2anima/CONCEPT_SELECTION.md` (actor → 1 primary act → REQUIRES → pose/mutex → expression → body/fluid → camera → environment; **12–18 concept/Shot**). Kiểm tra `CONFLICTS`/`actor_min/max`/`requires_penis`; chỉ rule `REVIEWED`/`VERIFIED` là điều kiện cứng. **Không dùng concept trang phục** — outfit lấy từ profile/người dùng.
- Style, camera, scene, visible-text và các ràng buộc đã chốt.
- V4: storyboard slot, purpose, context hash, Visual Bible, state đúng predecessor. Đọc `docs/novel2anima/VISUAL_STORYTELLING.md`.

## Nguyên tắc cốt lõi: tag đặt tên, prose đặt vị trí

Tag là nhãn dataset, không có ngữ pháp để nói “cô bên trái mặc váy trắng”. Vì vậy:

- Tag block giữ identity, outfit, pose, camera, environment, lighting.
- Prose block gán thuộc tính cho đúng người, đúng vị trí, đúng tương tác.
- Một chủ thể: tối đa 3 câu. Từ 2 người: **một câu mỗi người theo thứ tự đọc left → right, top → bottom**, cộng tối đa một câu chung; tổng tối đa 4 câu.
- Không bao giờ liệt kê tag rồi để model tự đoán ai mặc gì.

## Dựng prompt theo 4 block

Dòng 1 — tag block, đúng thứ tự training của Anima:

1. **Quality/meta/year/safety:** `masterpiece, best quality, score_7` (Base cần; là style dial, bỏ khi muốn phẳng/retro), meta (`highres`, `anime screenshot`), era (`year 2025`, `newest`…), rồi **đúng một** `safe` / `sensitive` / `nsfw` / `explicit`. Không bao giờ đưa safety tag vào negative.
2. **Count + character + series + artist:** `1girl`, `solo` (hoặc `2girls`, `1girl, 1boy`…); tag nhân vật kèm biến thể trang phục nếu có (`karin \(bunny\) \(blue archive\)`), rồi series; `@artist` nếu có.
3. **General tags:** appearance anchors (tóc màu + kiểu + độ dài, mắt, halo/mole/tai thú, build), clothing + expression, pose/action, camera, environment, lighting, props.
4. **Prose:** vị trí trong khung, ai mặc gì, ai chạm ai, foreground/middle ground/background, hướng sáng. Chỉ chứa thứ tag không nói được. Không kể chuyện, không lời thoại, không lệnh “create/generate”.

## Multi-character (bắt buộc khi ≥2 người)

- Count tag đặt trước general tag. `2girls` + `silver hair, black hair, white dress, red dress` **không** gán được ai mặc gì; model có thể swap. Viết mỗi người một câu.
- **Identity packet mỗi người:** tóc (màu + độ dài + kiểu), mắt, build, outfit + một món nhận diện.
- **Bleed rule:** feature nào mô tả cho một người phải mô tả cho mọi người (biểu cảm, tay, phụ kiện, tóc). Nếu trái cười, nói rõ phải làm gì.
- **Reading order:** left → right, top → bottom; lặp lại từ chỉ vị trí trong từng câu.
- **Interaction clause** đặt sau identity packet, nêu subject + verb + object, cả hai body được gọi tên: “the left girl hugs the right girl from behind”.
- **Ceiling:** 1–2 người ổn định; 3 người làm được với 3 câu + 3 outfit khác silhouette; 4+ vỡ khung → tách shot hoặc dùng crowd tag có chủ đích.
- `solo` + count >1 là lỗi; dùng `solo focus` khi một người phụ vẫn có trong khung.

## Quy tắc bắt buộc

- Lowercase cho tag; **space không underscore** (`blue hair`, không `blue_hair`). Ngoại lệ: `score_*`, emote tag.
- Space sau dấu phẩy: `1girl, solo, dark skin`.
- **Escape ngoặc thật:** `ask \(artist\)`, `karin \(blue archive\)`. Weight hợp lệ `(tag:1.5)`; artist weight `(@wlop:1.8)`.
- **Quality tag hợp lệ với Base:** `masterpiece, best quality, good quality, normal quality`, `score_9`…`score_1` — prefix khuyến nghị `masterpiece, best quality, score_7, `. Cấm trong positive: `worst quality`, `low quality`, `ultra detailed`, `ultra-detailed`, `highly detailed`, `intricate details`, `8k`, `4k`, `trending on artstation`. `highres`, `absurdres`, `anime screenshot`, `official art`, `year 2025`/`newest` là meta/era tag hợp lệ.
- Không tag tự mâu thuẫn: hai framing, hai angle cùng trục, `short hair` + `very long hair`, `solo` + `2girls`, `standing` + `lying`, `safe` + `explicit`.
- **Lingerie theo level:** xác định level đó có mặc lingerie không rồi mới tag. Có → bắt buộc tag bra của đúng bộ (và panties nếu váy tốc), không đổi bộ giữa các level. Không nhưng áo còn che → không thêm bra. Không và áo đã mở → ghi rõ `no bra` / `bare breasts` thay vì để trống. `open clothes` / `dress open` mà không nói rõ sẽ render ngực trần và phá mạch level.
- **Trap tag:** `simple background` (nền rỗng), `high contrast` (posterized), `line art` (flat fill), `wet` (ướt/trong), `lace` (thành ren), `blurry`, `cel shading` (poster hoá). Xem bảng thay thế trong hợp đồng.
- **Style:** Base dùng quality prefix; `anime coloring` là lever phẳng; `cel shading` chỉ khi muốn poster look; bỏ prefix cho retro/painterly/print.
- Ngân sách: **≤ 320 từ** (~550 T5 token). Vượt ~600 token bắt đầu mất chi tiết vải/phụ kiện/cử động tay.
- Weight `(tag:1.5)` chỉ khi concept cần thiết lặp lại bị mất, thang 1.5 → 1.8 → 2.0. Không weight tay/mặt/scene nhiều người. Mặc định không weight.
- Artist tag nếu có phải prefix `@`; một artist mặc định, hai chỉ khi blend; không bịa tên artist. `@wlop` có thể ký tên vào góc.
- Mỗi Shot tự đủ ngữ cảnh: không “same woman as previous image”, không “continue the last scene”.
- Không chèn sidecar, field name, `Prompt:`, JSON, bbox hay tọa độ pixel.

## Các bước

1. **Đối chiếu nguồn:** tải đúng revision, ghi source_refs, không tự gán thông tin thiếu thành canon.
2. **Visual checklist nội bộ:** số người, identity anchors, outfit, actor/target, tay/cử chỉ, phản ứng, framing, background, light, chữ thật sự nhìn thấy. Checklist chỉ để QA, không vào prompt.
3. **Tra tag:** lấy tag appearance/clothing/pose từ catalog và Visual Bible; chỉ tạo tag mới khi catalog thiếu, và ghi lý do.
4. **Viết tag block** theo 4 block; **rồi** viết prose. Với ≥2 người, viết một câu mỗi người trước, interaction clause sau.
5. **Validate:** `tools/novel2anima/validate_anima_prompt.py` phải PASS (cú pháp, safety tag, framing, mâu thuẫn camera, escape ngoặc, count/solo, ngân sách từ, cấu trúc prose).
6. **QA:** gọi `novel2anima-fidelity-qa`; chỉ ghi `PASS` khi thực sự đã đối chiếu ShotSpec.
7. **Lưu:** `n2m_workflow.py save-natural-prompt --shot-id SHOT_ID --file drafts/S01.txt`, rồi `save-qa --kind PROMPT`.
8. **Bàn giao:** `n2m_db.py export-bundle` hoặc `export-story-prompts` sau khi seal storyboard; kèm `prompts.all.txt` = các prompt nối bằng **một dòng trống**, không header/nhãn. Sửa cục bộ thì tạo revision mới và QA lại.

## Casting NON_BLIND

- Kiểm tra character/universe/identity tags/outfit **đã xác minh**; nếu nhân vật có nhiều biến thể, dùng đúng tag biến thể đang cast.
- Đổi casting/outfit ⇒ prompt revision mới + QA lại, không tái dùng mô tả cũ làm canon.

## Lệnh mẫu

```powershell
python tools/novel2anima/validate_anima_prompt.py drafts/S01.txt
python database/src/n2m_workflow.py save-natural-prompt --shot-id SHOT_ID --file drafts/S01.txt
python database/src/n2m_workflow.py save-qa --kind PROMPT --subject-id PROMPT_ID --verdict PASS --file reports/S01.qa.json
python database/src/n2m_db.py export-bundle --prompt-id PROMPT_ID --out-dir exports/STORY_ID/S01/1
```

## Điều không được làm

- Không convert prompt MOSS natural-language cũ thành tag block bằng máy rồi coi là source of truth — phải viết lại từ ShotSpec.
- Không dùng JSON Layout/bbox (Anima không có layout conditioning).
- Không dùng tag “kỳ vọng” như `highly detailed`, `intricate details`, `8k`, `4k`; chúng không thêm chi tiết.
- Không để `simple background` thay cho location thật.
- Base không merge style LoRA: chỉ thêm style LoRA khi thật cần và ghi lại; character LoRA weight 0.7–0.9.
- Không đưa render job/ảnh/model state vào Novel2Anima DB.

**Đầu ra:** Một file `.txt` Anima prompt cho mỗi Shot; JSON manifest/QA là sidecar **không gửi cho model**.

## Album pipeline (bắt buộc từ nay)

Không tạo script Python tạm cho từng album. Dùng `database/src/n2a_album.py` với manifest `sources/<album>/album.json`, `shots.data.json`, `qa_rules.json`:
- `shots`, `qa`, `seal` có `--dry-run` trước khi ghi DB.
- `board` mặc định chỉ ghi draft; chỉ lưu khi có `--evidence` + `--user-confirmed`.
- Gate `submit`/`approve --user-confirmed` vẫn tách riêng.
- Nếu cần thao tác mới, bổ sung vào `n2a_album.py` hoặc module `database/src`, không tạo file rời.
- Chi tiết: `docs/novel2anima/ALBUM_PIPELINE.md`.
