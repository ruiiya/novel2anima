# Nghiên cứu — Prompt phô dâm mức cao nhất (exhibitionism) cho Anima

**Ngày:** 2026-12-14
**Phạm vi:** cách viết prompt để đạt mức phô dâm cao nhất trong bối cảnh đông người, dùng cho các album Blind.
**Trạng thái:** nghiên cứu; hợp đồng định dạng vẫn là `ANIMA_TAG_PROMPT.md`, chọn concept theo `CONCEPT_SELECTION.md`, nội dung theo `CONTENT_POLICY.md`.

## 1. Nguồn và mức kiểm chứng

| Nguồn | Dùng cho | Trạng thái |
|---|---|---|
| `prompt_corpus` nội bộ (212k prompt, concept_evidence 4.05M) | tần suất tag, cụm tag thật của prompt có `exhibitionism` | **bằng chứng chính** |
| `concept_cooccurrence` | lift giữa exhibitionism và tag khác | bằng chứng chính |
| `rakshazi/anima-prompting` `references/adult.md`, `composition.md` | render-tested: explicitness rule, `solo focus`, camera | render-tested |
| Danbooru wiki `exhibitionism`, `public_indecency` | định nghĩa tag | **BLOCKED** — Cloudflare bot wall, dừng theo `WEB_RESEARCH.md`, không lách |
| Gelbooru wiki (qua search) | định nghĩa tham khảo | snippet, không dùng làm bằng chứng cứng |

Ghi chú: Danbooru/Gelbooru định nghĩa exhibitionism là "phơi bày cơ thể hoặc hành vi tình dục nơi công cộng, người tham gia **tự nguyện** và thường **cố ý gây chú ý** cho người xem". Điều này khớp với cách dựng Story: cô chủ động, đám đông chỉ là người xem.

## 2. Cụm tag thật của prompt exhibitionism (từ corpus)

1.174 prompt có `exhibitionism`; 128 prompt là `1girl` (solo-ish). Tần suất trong nhóm đó:

| Nhóm | Tag | Số prompt |
|---|---|---:|
| Register công cộng | `public nudity` | 105 |
| | `exhibitionism` | 123 |
| | `public indecency` | 77 (nhóm public masturbation: 35/37) |
| | `public exposure` | 30/37 trong nhóm public masturbation |
| Hành vi | `masturbation` | 80 |
| | `public masturbation` | 30 |
| | `outdoor masturbation` | 28 |
| Người xem | `crowd` | 28 |
| | `being watched` | 28 |
| | `caught` | 77 |
| Cơ thể | `completely nude` | 96 |
| | `nipples`, `breasts`, `ass`, `pussy`, `navel` | 107 / 105 / 93 / 60 / 85 |
| | `spread legs` | 82 |
| | `sweat` | 94 |
| Biểu cảm | `blush` | 113 |
| | `looking at viewer` | 111 |
| | `open mouth`, `tongue out`, `parted lips` | 64 / 29 / 78 |
| Bố cục | `depth of field` | 81 |
| | `blurry background` | 81 |
| | `motion blur` | 79 |
| | `solo focus` | 98 |

Co-occurrence với `exhibitionism` (lift): `public sex` 111.85 (có partner — **không dùng cho solo**), `faceless male` 23.18 (partner), `sky` 16.44, `outdoors` 8.9, `public masturbation`, `pussy` 3.99, `spread legs` 2.53.

## 3. Công thức prompt cho mức cao nhất

### 3.1 Thứ tự tag

```text
masterpiece, best quality, score_7, <safety>,
1girl, solo focus,
<identity packet>,
<outfit/body state>,
public indecency, public nudity, exhibitionism, public exposure, crowd,
<act>, <body state>, <expression>,
<camera>,
<location>, <lighting>, depth of field, blurry background
<prose: vị trí trong đám đông, tay làm gì, đám đông mờ và không chạm>
```

### 3.2 Quy tắc bắt buộc

- **`solo focus`, không `solo`.** `solo` phủ định người thứ hai; khi có `crowd` phải dùng `solo focus` (render-tested: `solo focus` cho phép body khác trong khung trong khi một người mang ảnh). Corpus cũng dùng `solo focus` 98 lần trong nhóm này.
- **Bộ ba register:** `public indecency` + `public nudity` + `exhibitionism`; thêm `public exposure` khi hành vi là self-touch. Đây là cụm xuất hiện cùng nhau trong prompt thật, không phải suy đoán.
- **`crowd` một mình** không thêm subject count; **không** dùng `multiple girls`, `1boy`, `male`, `public sex`, `faceless male` (các tag này kéo partner vào khung).
- **`caught` / `being watched`** chỉ dùng khi Beat muốn phản ứng "bị bắt gặp"; `caught` làm đám đông phản ứng mạnh hơn.
- **Không `voyeur`** — tag này lật camera thành kẻ nhìn trộm, mất tương tác mắt với người xem.
- **Prose bắt buộc** nêu: cô ở đâu trong đám đông, tay nào làm gì, đám đông mờ và **không chạm**, hướng nhìn vào ống kính.
- **`depth of field` + `blurry background`** là cặp chuẩn để giữ crowd là nền (81/81 prompt).
- **`motion blur`** cho shot hành động/self-touch; `motion lines` + `shaking` cho climax.

### 3.3 Thang biểu cảm tối đa

`smug` → `blush` + `parted lips` → `tongue out` + `half-closed eyes` → `ahegao` + `rolling eyes` + `drooling` → `overstimulated` + `tears` + `crying` → `torogao` + `dazed`.

Luôn kèm `looking at viewer` — đây là tag giữ tính "phô dâm" (111/128 prompt), khác với `voyeur`.

### 3.4 Camera cho đám đông

| Tag | Tác dụng |
|---|---|
| `from below` | đám đông cao hơn cô, cô nhỏ lại giữa người |
| `from above` | đám đông thành biển đầu vai, cô nổi bật ở giữa |
| `from behind` + `looking back` | lưng/mông hướng crowd, mặt quay lại lens |
| `wide shot` | cần prose đặt vị trí ("in the centre, the crowd closing in") |
| `over shoulder` | qua vai người xem, tạo cảm giác đứng trong đám |

## 4. Ba mẫu đã validate (PASS)

### L0 — tease trong đám đông
```text
masterpiece, best quality, score_7, sensitive, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, large breasts, white blouse, black blazer, black pencil skirt, black pantyhose, black heels, public indecency, exhibitionism, crowd, standing, hand on chest, looking at viewer, smug, blush, cowboy shot, from below, open-plan office, fluorescent lighting, depth of field, blurry background
She stands in the middle of the office floor at six, one hand at her chest, chin down, eyes up at the lens. The crowd of coworkers stays out of focus around her and nobody touches her.
```

### L2 — self-touch công khai
```text
masterpiece, best quality, score_7, explicit, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, large breasts, black lace bra, black lace panties, black pantyhose, black heels, public indecency, public nudity, exhibitionism, public exposure, crowd, self fingering, spread legs, blush, ahegao, rolling eyes, drooling, looking at viewer, cowboy shot, from below, open-plan office, fluorescent lighting, depth of field, blurry background
She sits on the edge of the desk with her legs apart, fingers working between her thighs, mouth open. The crowd stays out of focus and never touches her.
```

### L3 — climax giữa đám đông
```text
masterpiece, best quality, score_7, explicit, 1girl, solo focus, black hair, very long hair, ponytail, purple eyes, large breasts, completely nude, barefoot, nipples, navel, pussy, public indecency, public nudity, exhibitionism, public exposure, crowd, arched back, self fingering, head back, ahegao, rolling eyes, drooling, looking at viewer, cowboy shot, from above, open-plan office, fluorescent lighting, depth of field, blurry background, motion lines, shaking
She arches back over the desk and comes, one hand between her thighs, the other braced on the desk. The crowd is a blurred ring of shoulders that never touches her.
```

## 4b. Quy tắc bra theo level (bắt buộc)

Trước khi thêm tag lingerie, phải xác định **level đó có mặc lingerie hay không** theo outfit lock. Không phải level mở áo nào cũng mặc bra.

| Level có lingerie? | Prompt phải có | Prompt phải tránh |
|---|---|---|
| **Có** (level mở áo nhưng vẫn mặc bộ) | tag bra của bộ + panties nếu váy tốc; áo mở vẫn giữ tag áo | `open clothes` trần không bra; bra khác màu/bộ |
| **Không, nhưng áo còn che** (váy dạ hội xẻ, áo còn kín) | tag áo + `high slit`/`bare shoulders` tuỳ thiết kế | thêm bra khi bra không nhìn thấy; `topless` |
| **Không, áo đã mở và cố ý không mặc** | `open shirt` + `no bra` (hoặc `bare breasts`) để model biết đây là trạng thái có chủ đích | im lặng không tag gì — model sẽ tự đoán và có thể vẽ sai level |
| **L3 nude** | `completely nude`, không tag đồ | còn sót tag áo/bra/panties |

Hệ quả cho QA:

- Level có lingerie: `qa_rules.outfits[level]` phải chứa đúng tag bra/panties; `forbidden_by_outfit[level]` **không** được cấm chính bộ đó, nhưng phải cấm bộ của level khác, `nipples`, `topless`, `no bra`, `completely nude`.
- Level không có lingerie: `outfits[level]` không chứa bra; `forbidden_by_outfit[level]` phải cấm bra/panties của level khác. Nếu áo đã mở, thêm `no bra` vào danh sách bắt buộc thay vì để trống.
- Kiểm tra chéo: tag bra trong prompt phải khớp đúng màu/bộ đã khai ở level, không được đổi bộ giữa L1 và L2 (ví dụ `sports bra` ở L1 rồi `lace bra` ở L2 là sai).

## 5. Lỗi cần tránh

| Lỗi | Hệ quả | Cách đúng |
|---|---|---|
| `solo` + `crowd` | model bỏ crowd hoặc nhân đôi người | `solo focus` |
| `public sex`, `faceless male` | kéo partner vào khung, phá solo | chỉ dùng khi Story có partner |
| `voyeur` | mất eye contact, thành ảnh bị rình | `looking at viewer` |
| `multiple girls` / `1boy` | thêm subject count, phá `solo focus` | `crowd` |
| `simple background` | nền rỗng, mất crowd | location noun + `crowd` + `blurry background` |
| Không có prose | model tự đoán ai đứng đâu, đám đông có thể chạm | prose 2–3 câu: vị trí, tay, crowd mờ/không chạm |
| `caught` ở mọi shot | đám đông lúc nào cũng phản ứng, mất nhịp leo thang | chỉ dùng ở shot "bị bắt gặp" |

## 6. Áp dụng cho 4 album tiếp theo

- **Gym (teal):** `crowd` là người tập; `from below` máy tập; `sweat` + `depth of field`.
- **Work (black):** `crowd` là đồng nghiệp; `from above` cubicle; `fluorescent lighting`.
- **Maid (white):** `crowd` là khách; `from behind` bàn; `warm lighting`; giữ `cat ears`.
- **Formal (gold):** `crowd` là khách dạ hội; `from below` đèn chùm; `gold` + `chandelier`.

Mỗi album dùng đúng bộ ba register + `solo focus` + prose crowd, biểu cảm leo tới `ahegao`/`torogao` ở Act cuối.
