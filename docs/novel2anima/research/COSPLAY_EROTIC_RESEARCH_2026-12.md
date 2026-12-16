# Nghiên cứu — Erotic album và Erotic cosplay album

**Ngày:** 2026-12-15
**Mục tiêu:** phân biệt hai loại album, xác định luật giữ costume cho cosplay, thư viện pose, công thức prompt và lỗi thường gặp.
**Liên quan:** `EROTIC_ALBUM_RESEARCH_2026-12.md` (cấu trúc album, level, camera), `EXHIBITIONISM_PROMPT_RESEARCH_2026-12.md` (crowd/phô dâm), `POSE_LIBRARY_RESEARCH_2026-12.md` (pose).

## 1. Hai loại album

| | Erotic album | Erotic cosplay album |
|---|---|---|
| Nhân vật | người thật/OC, trang phục do người dùng thiết kế | nhân vật có sẵn + **costume canon** |
| Ràng buộc chính | outfit lock theo level | outfit lock **và costume fidelity** (không được drift) |
| Thứ phải giữ đến cuối | lingerie/đồ lót đúng bộ | **signature items**: wig, tai, sừng, halo, tail, phụ kiện, màu costume |
| Rủi ro | sai level, thiếu bra | sai màu tóc, mất phụ kiện, costume biến thành đồ khác |
| Prompt | identity + outfit + pose | identity + **character tag + costume tag** + pose |

## 2. Luật costume fidelity (cosplay)

1. **Costume anchor**: mỗi bộ phải có 2–4 món định hình silhouette (ví dụ: bunny suit + tai thỏ + cổ tay trắng; hoặc armor + cape + khiên). Các món này lặp nguyên văn ở mọi shot cùng level.
2. **Wig lock**: màu + kiểu tóc là identity, không đổi theo level. Nếu nhân vật có ahoge/halo/tai, giữ ở **mọi** shot kể cả L3.
3. **Accessory retention**: khi lên L3, chỉ bỏ quần áo; giữ phụ kiện nhận diện (tai, sừng, halo, dây chuyền, găng). Đây là thứ phân biệt "nude" với "cosplay nude".
4. **Color lock**: costume và lingerie phải tương phản có chủ đích; không tự đổi màu giữa level.
5. **Hard cut**: không vẽ cảnh cởi; mỗi level bắt đầu ở trạng thái mới.
6. **Không dùng tag `cosplay`**: catalog nội bộ không có concept clothing/cosplay (đã bị loại), nên costume lấy từ `character_tags`/outfit lock của người dùng, không lấy từ concept.

## 3. Level ladder cho cosplay

| Level | Nội dung | Ví dụ bunny suit |
|---|---|---|
| L0 | costume đầy đủ | bunny suit, tai thỏ, cổ tay, pantyhose, heels |
| L1 | costume mở nhưng chưa bỏ | kéo khóa trước, vai trượt, cổ tay tuột |
| L2 | bỏ một nửa, còn món signature + lingerie | suit tuột tới eo, tai thỏ vẫn đội, lingerie lộ |
| L3 | nude + signature items | nude, tai thỏ + cổ tay + halo vẫn còn |

## 4. Pose cho cosplay

Từ hướng dẫn cosplay posing (Senpai Cosplay Blog):

- Tay chống hông (tự tin), khoanh tay (uy lực), tay sau đầu (khoe dáng).
- Ngồi bệt, tay trên gối; ngồi chân duỗi, nhìn sang hướng khác.
- Tay trên gối + đổ người tới (khoe thân).
- Quay lưng nhìn lại; cằm trên tay; tay trên mặt.
- Action pose: chạy, vung vũ khí, nhảy.
- Dùng prop: kiếm, gậy, nón, quạt, ly.
- Tận dụng bối cảnh: bậc thang, lan can, cửa.

Kết hợp với thư viện pose ở `POSE_LIBRARY_RESEARCH_2026-12.md` (contrapposto, kneeling one leg, on side, squatting…).

## 5. Công thức prompt cosplay

```text
masterpiece, best quality, score_7, <safety>,
1girl, solo focus,
<character identity tag> \\(<series>\\), <hair/eyes/ears/halo anchors>,
<costume anchor tags>, <level tags>,
<pose>, <hand action>, <expression>,
<camera>, <location>, <lighting>, crowd, depth of field, blurry background
<prose: vị trí, costume đang ở trạng thái nào, tay nào làm gì, crowd mờ>
```

Với album không crowd, bỏ `crowd` + `solo focus` → dùng `solo`.

## 6. Lỗi thường gặp

| Lỗi | Hệ quả | Cách đúng |
|---|---|---|
| Đổi màu tóc giữa shot | mất identity | lặp wig tag nguyên văn |
| Mất tai/sừng/halo ở L3 | thành nude thường, mất cosplay | liệt kê signature item trong outfit L3 |
| Costume drift sang đồ khác | sai nhân vật | 2–4 costume anchor + prose nhắc lại |
| Lingerie trùng màu costume | mất tương phản | chọn màu lingerie theo bảng màu nhân vật |
| Vẽ cảnh cởi | sai continuity, dễ lỗi tay | hard cut |
| Prop có chữ | chữ méo | prop không chữ hoặc `no text` |
| Dùng `cosplay` như tag concept | không có trong catalog, dễ bị bỏ qua | dùng tag trang phục cụ thể |

## 7. Prompt mẫu (đã validate)

**L0 — bunny suit trong arcade đông**
```text
masterpiece, best quality, nsfw, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, black bunny suit, rabbit ears, white cuffs, black pantyhose, black heels, standing, hand on hip, looking at viewer, smug, crowd, public indecency, exhibitionism, cowboy shot, from below, arcade, neon lights, night, depth of field, blurry background
She stands between the cabinets in the black bunny suit, one hand on her hip. The crowd of players blurs behind the machines and nobody touches her.
```

**L2 — suit kéo xuống eo, tai thỏ vẫn đội**
```text
masterpiece, best quality, explicit, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, black bunny suit, suit pulled down, rabbit ears, white cuffs, black lace bra, black lace panties, black pantyhose, black heels, kneeling one leg, hand on chest, breasts, blush, ahegao, crowd, public indecency, public nudity, exhibitionism, public exposure, upper body, from front, arcade, neon lights, night, depth of field, blurry background
She kneels on one knee with the suit pooled at her waist, one hand pressed to her chest. A hand enters from outside the frame and closes over her breast while the crowd stays out of focus.
```

**L3 — nude giữ tai thỏ và cổ tay**
```text
masterpiece, best quality, explicit, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, completely nude, barefoot, rabbit ears, white cuffs, nipples, navel, pussy, on side, one leg up, hand on ass, ass, torogao, crowd, public nudity, public exposure, exhibitionism, cowboy shot, from behind, arcade, neon lights, night, depth of field, blurry background
She lies on her side on the arcade floor with the rabbit ears still on, the top leg extended. A hand enters from outside the frame and closes over her ass while the crowd blurs around her.
```

## 8. Nguồn

| Nguồn | Dùng cho | Trạng thái |
|---|---|---|
| Senpai Cosplay Blog — Cosplay Photography Posing | danh sách pose cosplay, góc máy, prop | đọc được |
| ExpertPhotography — 13 Bikini Poses | pose cơ thể, tay, chân | đọc được |
| Dollhouse Bikinis — 10 Bikini Poses | three-quarter turn, over-shoulder, walk | đọc được |
| note.com — Gravure Composition | bố cục, góc | đọc được |
| Bentbox — nude cosplay boudoir | ý tưởng set | **403 Forbidden** |
| CosplayAdvice — 100 pose / checklist | pose, chuẩn bị costume | **CAPTCHA (BLOCKED)** |
| Velombrance — cosplay lingerie boudoir | lingerie dưới cosplay | **timeout** |
| Catalog nội bộ | tần suất pose; xác nhận không có concept clothing/cosplay | dùng được |
