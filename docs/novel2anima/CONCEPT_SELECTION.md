# Novel2Anima — Chọn concept cho Story/Shot

Mục tiêu: chọn concept **có căn cứ, đúng actor, không xung đột, đủ ý** thay vì nhồi tag. Đây là quy trình bắt buộc khi ShotSpec/Storyboard/Anima Prompt dùng `concepts`/`concept_rules`.

## 1. Nguồn dữ liệu

- `concepts`: category, actor_min/max, requires_penis, mutex_group, review.
- `v_concept_support`: support theo prompt unique.
- `concept_rules`: REQUIRES / REQUIRES_ANY / CONFLICTS / IMPLIES / SUGGESTS.
- `concept_cooccurrence`: both_count + lift (gợi ý cặp tự nhiên).
- `prompt_corpus`: prompt gốc để kiểm chứng.
- Chỉ rule `REVIEWED`/`VERIFIED` là điều kiện cứng; `SUGGESTED` chỉ tham khảo.

## 2. Ngân sách concept

Dữ liệu 212k prompt: **13,77 concept/prompt**, median 12, P90 25, max 56.

| Nhóm | Mục tiêu | Trần |
|---|---:|---:|
| Actor/subject | 2–4 | 4 |
| Identity/appearance | 3–5 | 6 |
| Primary act | 1 | 1 |
| Secondary act | 0–1 | 1 |
| Pose/position | 1–2 | 2 |
| Expression | 1–2 | 2 |
| Body state | 4–6 | 8 |
| Fluid/toy/restraint | 0–2 | 3 |
| Camera | 2 (1 framing + 1 angle) | 2 |
| Environment + lighting | 2–3 | 5 |
| **Tổng** | **12–18** | **~30** |


> **Catalog 2026-12:** đã bổ sung nhóm LOCATION, EFFECT, OBJECT, STYLE, SPECIES (1.026 concept). Ngân sách **12–18 concept/Shot** không đổi; chỉ chọn thêm scene/object/style khi Beat thực sự cần, không nhồi.

> **Niche 2026-12:** catalog có thêm `guro`, `amputee`, `dullahan`, `headless`, `severed_head`, `body_horror`, `ryona`… (23 concept). Đây là nội dung extreme: chỉ chọn khi Beat yêu cầu và phải qua `CONTENT_POLICY` ở `PROMPT_DERIVATION`.

> **Creator batch 2026-12:** đã quét 2.636 LoRA của 23 creator, thêm 96 concept non-SPECIES; **toàn bộ SPECIES đã bị xoá** (species/identity do character profile quyết định). `dullahan` cũng bị xoá vì thuộc SPECIES.

## 3. Quy trình chọn

1. **Actor trước.** Đếm `1girl`/`1boy`/`solo`/`2girls`; lọc `actor_min/max`, `requires_penis`. `solo` không dùng để suy actor.
2. **Chọn đúng một primary act** từ Beat/Event (SEX_ACT/FOREPLAY/ACTION). Không chọn hai act loại trừ; nếu cần, tách Shot.
3. **Đóng dependency**: thêm `REQUIRES`/`REQUIRES_ANY` (ERROR/WARN) của primary act.
4. **Pose/position**: 1–2 concept hỗ trợ; kiểm tra `mutex_group` (posture, orientation, legs).
5. **Expression**: 1–2; ưu tiên cặp tự nhiên từ `SUGGESTS`/co-occurrence.
6. **Body/fluid/toy**: chỉ khi nhìn thấy hoặc cần cho hành động; giữ 4–6 body state.
7. **Camera**: đúng 1 framing + 1 angle; kiểm tra mutex/conflict.
8. **Environment/lighting**: 1 location + 1–2 prop + 1 lighting.
9. **Kiểm tra cuối**: CONFLICTS, mutex, trùng term, actor, requires; thiếu dữ kiện → `UNKNOWN`/`REVIEW_REQUIRED`.
10. **Ghi lại** concept đã chọn + evidence trong ShotSpec/notes để QA đối chiếu.

## 4. Rule/mutex bắt buộc

- `REQUIRES`/`REQUIRES_ANY`: phải có target trong tag block hoặc Shot mô tả.
- `CONFLICTS`: loại một trong hai; không cố dung hoà.
- `mutex_group`: chỉ một concept mỗi nhóm.
- `actor_min/max`, `requires_penis`: kiểm tra trước khi chọn.
- `IMPLIES`/`SUGGESTS`: dùng để gợi ý, không phải điều kiện cứng.

## 5. Bundle tự nhiên (gợi ý, không luật)

`hip_movement + thighs_trembling`; `bite_marks + hickeys + bruises`; `recording + viewfinder`; `nipple_play + nipple_tweak`; `dildo + dildo_riding + female_masturbation`; `full_nelson + lifting_person`; `head_out_of_frame + strap_on`; `microphone + stage_lights`.

## 6. Query mẫu

```sql
SELECT c.key, v.prompt_support, c.review
FROM v_concept_support v JOIN concepts c ON c.id=v.concept_id
WHERE c.category='SEX_ACT' AND c.review='REVIEWED'
ORDER BY v.prompt_support DESC LIMIT 20;

SELECT relation,target_kind,target_ref,severity,review,note
FROM concept_rules WHERE concept_id='concept_missionary';

SELECT b.key, o.both_count, o.lift
FROM concept_cooccurrence o
JOIN concepts a ON a.id=o.concept_a JOIN concepts b ON b.id=o.concept_b
WHERE a.key='paizuri' ORDER BY o.lift DESC LIMIT 10;
```

## 7. Trang phục

Concept `CLOTHING_STATE` **đã bị loại khỏi catalog/DB**: outfit do người dùng quyết định, không chọn theo concept. Vẫn có thể dùng tag trang phục do người dùng cung cấp trong prompt, nhưng không lấy từ concept catalog.

## 8. Anti-pattern

- Hai primary act loại trừ (`missionary` + `doggystyle`).
- Hai framing/angle; `close-up` + `full body`; `from above` + `from below`.
- 10+ body state hoặc 5+ expression.
- Chọn concept support thấp vì “nghe hay”.
- Copy bundle corpus kèm LoRA/quality/negative.
- Dùng `SUGGESTED` như luật cứng.

## 9. QA

- 0 CONFLICTS; 0 REQUIRES thiếu; đúng actor; 12–18 concept/Shot (trần ~30).
- Mỗi concept có lý do từ Beat/Shot, không chỉ từ tag phổ biến.
- Không dùng concept trang phục; outfit lấy từ profile/người dùng.