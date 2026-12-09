---
name: novel2anima-fidelity-qa
description: "QA bảo toàn Story/ShotSpec khi chuyển thành prompt Anima (tag block + câu bổ trợ); kiểm tra actor/target, identity/outfit, continuity, camera tag và chữ trong ảnh, không làm QA render trong DB."
---
# Novel2Anima — Fidelity QA (Anima Prompt)
## Studio V6 — áp dụng khi Story được quản lý theo quy trình Studio

Đọc `docs/novel2anima/STUDIO_V6.md` và dùng `novel2anima-studio-process` để kiểm tra giai đoạn trước/sau công việc. Không tự ghi nhận người dùng đã chốt chỉ từ JSON hay sự im lặng. **CONTENT_POLICY** vẫn ở `docs/novel2anima/CONTENT_POLICY.md`; skill này không tự tạo quy tắc mới. V6 kết thúc tại prompt export; không tự gửi ảnh tới renderer.

Review toàn Story và chuỗi Page: fidelity nguồn, narrative pacing/immersion, cinematic staging, actor-target, outfit/prop, timeline, scene, coverage và các evidence per-shot. QA cú pháp không được tự nhận là semantic PASS. Kết quả cung cấp cho `submit-stage` nhưng không tự duyệt stage; kiểm tra policy và lưu bằng chứng.


## V5: cross-shot QA

Đọc `docs/novel2anima/NARRATIVE_CONTINUITY.md`. Kiểm tra toàn bộ chuỗi, không chỉ từng prompt. Mỗi slot kiểm tra continuity graph, before/at/after, role ngoài frame, outfit/prop ownership, hướng nhìn, camera, đúng nhân vật và actor→target; kiểm tra tag lock, loại tag thực sự không nhìn thấy theo frame, mâu thuẫn tag/prose và nhịp kể. Với shot độc lập chỉ kiểm tra thông tin chung đã khóa, không ép pose liên tục. Ghi `sequence_qa.shot_checks` mỗi slot verdict/evidence cụ thể và `sequence_qa` tổng thể. Chỉ seal khi đánh giá thật; sửa đúng tầng, kiểm tra lại descendant liên quan. Đây là QA prompt, không phải QA ảnh render.

> Đọc `docs/novel2anima/CONTENT_POLICY.md` và `docs/novel2anima/CONTENT_FIDELITY.md`, `docs/novel2anima/ANIMA_TAG_PROMPT.md`. Quy tắc phân loại thuộc duy nhất policy trung tâm.

## Công việc

- V4: đọc `docs/novel2anima/VISUAL_STORYTELLING.md`; đối chiếu mọi Event nguồn với coverage, mọi slot với ShotSpec, purpose/moment/camera, Visual Bible, thứ tự và predecessor đúng nhánh. Kiểm tra action/reaction không bị mất hoặc gộp sai thời điểm, location/prop không tự đổi; reverse shot không đảo actor/target.
- Mã lỗi bổ sung: SOURCE_COVERAGE_MISSING, STALE_VISUAL_CONTEXT, BRANCH_PREDECESSOR_MISMATCH, CONTINUITY_BREAK, SHOT_DIRECTION_MISMATCH. Không biến trạng thái unresolved/unsupported thành context-only để seal.
- QA prompt V4 phải có report.policy_decision xác định đúng shot_id, scope PROMPT_DERIVATION, decision, policy_version, evidence, policy_ref. Sequence QA PASS chỉ sau đối chiếu xuyên Shot; ghi evidence cụ thể trong seal.json. Chỉ kiểm tra cấu trúc không đủ chứng minh fidelity.

- Kiểm tra từ `story_sources` → Plan/Act/Beat/Event → `shots`/ShotSpec → `continuity_snapshots` → `shot_prompts` và bản `.txt` sắp export.
- So sánh **số người**, tên/đặc điểm nhân vật, outfit và màu, tay/cử chỉ/đạo cụ, vai trò actor→target, biểu cảm/phản ứng, bối cảnh, vị trí tương đối, camera, ánh sáng, state before/delta/after, và chữ cần xuất hiện nguyên văn.
- Cảnh phải **độc lập khi render**; báo lỗi khi prompt chỉ nói “as before”, “the same outfit” mà không có chi tiết cần thiết hoặc dùng tên không rõ danh tính.
- Kiểm tra prompt đúng **hợp đồng Anima**: dòng 1 là tag block lowercase, space không underscore, cách nhau `, `; có **safety tag** và **subject count**; quality/meta tag hợp lệ với Base v1.0; không có tag negative-quality (`worst quality`, `low quality`) hay từ “kỳ vọng” (`highly detailed`, `intricate details`, `8k`, `4k`); ngoặc thật phải escape; không JSON/layout/bbox/code fence/metadata. Thiếu identity anchor bắt buộc (tóc/mắt/dấu nhận diện khi nhân vật đã cast) → finding, không `PASS`. Cấu trúc `PASS` không đủ để kết luận ngữ nghĩa `PASS`.
- Với shot ≥2 người: kiểm tra **một câu mỗi người** theo thứ tự đọc, mỗi câu có vị trí + identity packet, outfit được gán đúng người, bleed rule và interaction clause. Prompt chỉ liệt kê tag rồi để model tự gán outfit → `MULTI_CHARACTER_BINDING_MISSING`, không `PASS`.
- Kiểm tra camera: đúng **một** framing tag + **một** angle thật trong danh sách đóng, khớp ShotSpec, không trộn hai trục góc; `eye level`/`three-quarter view` ưu tiên viết trong prose; lệch hoặc mâu thuẫn → `CAMERA_CONTRADICTION`, không `PASS`. Validator trả `CAMERA_CONFLICT`/`FRAMING_TAG_MISSING`/`TAG_UPPERCASE`/`TAG_UNESCAPED_PAREN`/`SOLO_COUNT_CONFLICT`/`SUBJECT_COUNT_EXCEEDED`/`QUALITY_TAG_FORBIDDEN`/`TOKEN_BUDGET_EXCEEDED`/`PLACEMENT_PROSE_MISSING`/`PLACEMENT_PROSE_INCOMPLETE` thì sửa prompt hoặc tạo revision.
- Kiểm tra ngân sách: prompt ≤ 320 từ; vượt ngưỡng thì tag chi tiết sẽ bị mất khi render → cắt tag ưu tiên thấp, không cắt identity anchor.
- Kiểm tra quyết định `PROMPT_DERIVATION` và `policy_version` đã có; không tự kết luận từ nhãn NSFW, không đổi Story để tránh kết quả kiểm tra.

## Phát hiện

Mỗi finding: `{shot_id, rule, status, source_pointer, target_pointer, evidence, suggestion, autofix:false}`. Các mã điển hình: `ACTOR_TARGET_MISMATCH`, `PARTICIPANT_LOSS`, `WARDROBE_COLOR_CHANGED`, `STATE_RESET_UNEXPLAINED`, `VISIBLE_TEXT_CHANGED`, `SCENE_MISMATCH`, `CAMERA_CONTRADICTION`, `FRAMING_TAG_MISSING`, `SAFETY_TAG_MISSING`, `TAG_GRAMMAR_INVALID`, `TAG_UNESCAPED_PAREN`, `MULTI_CHARACTER_BINDING_MISSING`, `QUALITY_TAG_FORBIDDEN`, `IDENTITY_ANCHOR_MISSING`, `PROMPT_OVER_BUDGET`, `PROVENANCE_MISSING`.

- `PASS`: Đã kiểm tra và không phát hiện sai lệch theo phạm vi được nêu; không bảo đảm model vẽ đúng.
- `WARN`: Cần người duyệt thêm chi tiết không chắc chắn.
- `BLOCKED`: Có mâu thuẫn nguồn/prompt hoặc lỗi nghiêm trọng đã xác nhận.
- `SKIP`: Chưa chạy một kiểm tra bắt buộc; **không** mặc định PASS.

## Ghi DB

```powershell
python database/src/n2m_workflow.py save-qa --kind PROMPT --subject-id PROMPT_ID --verdict PASS --file report.json
```

`qa_reports` append-only, không sửa bản cũ. Các record `LAYOUT` cũ chỉ là lịch sử trước migration 007; lệnh ghi mới chỉ nhận `STORY/SHOT/PROMPT`. Image/render QA là downstream độc lập, không ghi DB Novel2Anima.

## Album pipeline (bắt buộc từ nay)

Không tạo script Python tạm cho từng album. Dùng `database/src/n2a_album.py` với manifest `sources/<album>/album.json`, `shots.data.json`, `qa_rules.json`:
- `shots`, `qa`, `seal` có `--dry-run` trước khi ghi DB.
- `board` mặc định chỉ ghi draft; chỉ lưu khi có `--evidence` + `--user-confirmed`.
- Gate `submit`/`approve --user-confirmed` vẫn tách riêng.
- Nếu cần thao tác mới, bổ sung vào `n2a_album.py` hoặc module `database/src`, không tạo file rời.
- Chi tiết: `docs/novel2anima/ALBUM_PIPELINE.md`.
