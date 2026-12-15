# Nghiên cứu — Album erotic cho nhân vật idol (Anima)

**Ngày:** 2026-12-14  
**Trạng thái:** nghiên cứu, chưa tạo Story/Shot/prompt trong DB  
**Nhân vật:** `character:blind:e98ea9d6abb7` (Blind profile: 1girl, long hair, black/brown hair, green eyes, green halo, white shirt, pleated skirt, blue open jacket, long sleeves)  
**Mục tiêu:** hiểu cách viết prompt erotic cho Anima, thư viện tư thế/góc máy, kiến trúc một album NSFW cao; từ đó chọn concept phù hợp nhân vật idol.

> Tài liệu này là ghi chú nghiên cứu. Hợp đồng định dạng vẫn là `docs/novel2anima/ANIMA_TAG_PROMPT.md`; chọn concept theo `docs/novel2anima/CONCEPT_SELECTION.md`; quyết định nội dung theo `docs/novel2anima/CONTENT_POLICY.md`.

## 1. Kết luận nhanh

1. Prompt Anima không phải "mô tả ảnh" mà là **tag block + prose**: tag đặt tên thuộc tính, prose gán thuộc tính cho đúng người, đúng vị trí. Một Shot một prompt.
2. Một prompt erotic tốt có **1 primary act**, 1–2 pose, 1 framing + 1 angle, 4–6 body state, 1–2 expression; tổng 12–18 concept. Nhồi thêm làm loãng và dễ sinh tay/chân sai.
3. **Góc máy là ngôn ngữ kể chuyện**, không phải nhãn trang trí. Cùng một pose, đổi từ `from below` sang `from above` là đổi quyền lực, độ phô bày và cảm xúc.
4. Ảnh erotic ổn định nhất khi **khóa outfit + khóa scene** rồi leo thang theo level; mỗi level bắt đầu bằng trạng thái mới, không vẽ lại cảnh cởi từng món.
5. Với nhân vật idol, "sân khấu → hậu trường → phòng thay đồ" cho phản ứng ánh sáng mạnh nhất (spotlight, rim light, haze) và cho phép leo thang tự nhiên từ trình diễn sang riêng tư.
6. Nên chọn **solo** trước: 1 người ổn định nhất; thêm 1boy chỉ khi Beat thật sự cần, và phải có một câu riêng cho mỗi người.
7. Nhân vật đang là Blind với `age_status: UNKNOWN`. Trước khi đưa nội dung tình dục cụ thể vào prompt phải có người dùng xác nhận adult; nếu không, `PROMPT_DERIVATION = REVIEW_REQUIRED`. Nhãn NSFW/explicit không tự là lý do chặn.

## 2. Giải phẫu prompt erotic cho Anima

### 2.1 Bốn block

```text
[1 quality/meta/year/safety] [2 count + character + series + @artist] [3 general tags] [4 prose]
```

Ví dụ khung tối thiểu cho một Shot solo explicit:

```text
masterpiece, best quality, score_7, explicit, 1girl, solo, <identity packet>, <outfit/body state>, <pose>, <expression>, <camera>, <location>, <lighting>
<1–3 câu: vị trí trong khung, tay/chân mang trọng lượng, hướng sáng, depth>
```

### 2.2 Ngân sách concept (từ catalog 212k prompt: trung bình 13,77 concept/prompt)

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
| Camera | 1 framing + 1 angle | 2 |
| Environment + lighting | 2–3 | 5 |

### 2.3 Quy tắc riêng cho erotic

- **Safety tag đúng một**: `nsfw` (gợi cảm, còn che) hoặc `explicit` (lộ bộ phận sinh dục/hành vi). Không đưa safety vào negative.
- **Một primary act**: `female_masturbation`, `presenting`, `paizuri`, `missionary`… Không trộn hai act loại trừ; muốn có hai thì tách Shot.
- **Pose hỗ trợ act, không kể lại act**: `spread legs` + `arm behind head` + `arched back` là đủ cho một khung; đừng thêm 5 pose nữa.
- **Body state chỉ những gì nhìn thấy**: `sweat`, `blush`, `thighs trembling`, `nipples`, `pussy`, `cum`. Không tag "cơ thể hoàn hảo".
- **Prose bắt buộc khi cần vị trí/tương tác**: ai ở đâu, tay nào làm gì, ánh sáng từ đâu, hậu cảnh nông hay sâu. Không kể chuyện, không lời thoại.
- **Không dùng tag kỳ vọng**: `highly detailed`, `8k`, `worst quality`, `low quality`. Chúng không thêm chi tiết.
- **Trap tag**: `simple background` (nền rỗng), `wet` (ướt/trong), `lace` (thành ren), `blurry`, `cel shading`. Thay bằng location + anchor cụ thể.
- **Base v1.0** cần prefix `masterpiece, best quality, score_7`; đây là dial, bỏ khi muốn phong cách phẳng/print.

## 2b. Bổ sung từ anima-prompting (render-tested, 2026-12)

Nguồn: `rakshazi/anima-prompting` — `references/adult.md` và `references/composition.md`, cùng skill mà `ANIMA_PROMPT_RESEARCH_2026-12.md` đã đối chiếu. Đây là kết quả render thật (Anima 2B, 768x1152, 10 steps, CFG 1.0), không phải suy đoán.

### 2b.1 Adult block chuẩn

```text
masterpiece, best quality, score_7, explicit, 1girl, solo, adult, <identity packet>, completely nude,
```

- `adult` là **register word** (0 post trên Danbooru, cố ý): đặt sau `solo`, trước identity. Nó đặt tông "người lớn" cho frame.
- `completely nude` là clothing clause; đổi theo level (L0 costume → L1 nửa cởi → L2 lingerie → L3 nude).
- **Act clause đứng sau block**; camera đi cùng act clause, không tách rời.

### 2b.2 Explicitness rule

Nêu **bộ phận + trạng thái + thứ chạm vào nó**. Euphemism bị model hiểu là "giữ khoảng cách":

| Prompt | Kết quả render |
|---|---|
| "clearly aroused and exposed" | reclining nude, hông quay đi, không lộ gì |
| `pussy spread, labia spread with fingers, lying, on back, from below` | đúng anatomy shot, tay làm điểm neo |

Viết danh từ cụ thể như đạo diễn, rồi đặt camera nhìn thấy danh từ đó.

### 2b.3 Rating là register

Cùng một frame: `safe` vẫn ra slip dress + cleavage; `explicit` lộ ngực; `nsfw` lại là frame lộ nhất trong bốn. Chọn rating theo **thứ lộ nhất thực sự nhìn thấy**, không theo nhãn truyện.

### 2b.4 Register (medium + light clause)

| Register | Clause | Kết quả |
|---|---|---|
| gravure | `nsfw, white lace lingerie, sitting on bed, soft focus, gravure` | mềm nhất, lingerie + soft light |
| erotic illustration | `erotic illustration, detailed shading, dramatic lighting` | shading dày, mặt anime giữ |
| hentai OVA | `hentai OVA screenshot, 1990s anime style, cel shading, film grain` | glossy + grain; era không ăn |
| eroge CG | `eroge CG, glossy shading, soft lighting` | gần default |
| doujinshi | `doujinshi, greyscale, monochrome, screentone, (monochrome:1.5)` | greyscale + screentone |

Retro/print/doujinshi phải **bỏ quality prefix + score** rồi mới thêm era tag.

### 2b.5 Solo act ăn cặp với camera

| Act | Clause render đúng | Camera |
|---|---|---|
| fingers | `masturbation, two fingers inside pussy, knuckles visible, lying, on back, spread legs` | `from below` |
| glass dildo | `glass dildo inside pussy, holding base` | `lying, on back, from side` |
| wand | `wand vibrator on clitoris, holding it` | `sitting, spread legs, from front` |
| anal plug | `anal plug inserted in ass` | `all fours, from behind, looking back` |
| pillow | `pillow between thighs, humping pillow` | **fail** — model coi gối là furniture |

Prop chỉ đọc được khi **cả prop và bàn tay cầm nó** ở trong khung. Contact verb đặt đúng chỗ; depth adverb dễ trôi.

### 2b.6 Expression render đúng

| State | Clause |
|---|---|
| moan | `moaning, mouth open, half-lidded eyes, blush` |
| ahegao | `ahegao, tongue out, eyes rolled back, blush` (tamer hơn tag gợi ý) |
| afterglow | `post-orgasm, dazed, flushed, sweat, half-lidded` |
| overstimulated | `overstimulated, tears, crying, blush, open mouth` |
| climax | `eyes squeezed shut, brows drawn together, mouth open` |

Mặt phải không bị che; profile/quay đi làm mềm biểu cảm.

### 2b.7 Composition render đúng

| Tag | Kết quả thật |
|---|---|
| `from above` | high angle, mặt ngước lên camera |
| `from below` | low angle, chân ở foreground, **váy bị nâng bởi perspective** |
| `wide shot` | người nhỏ, môi trường có chỗ |
| `close-up` | **mặt chiếm khung**, mắt/miệng dẫn ảnh |
| `dutch angle` | khung nghiêng, thân chạy chéo |
| `from behind` | lưng quay camera, đầu hơi nghiêng |

- `close-up` + `from above` = face-led frame; `wide shot` + `from below` = environment-led frame.
- Wide hơn 4:3 phải có prose đặt vị trí ("on the left third, facing right").
- `lying, on back` và `all fours` cần clause thứ hai (tay đỡ / mặt nhìn): nếu không, khớp tay chân dính nhau.
- 1 pose tag + prose cho limb chịu lực; không chồng 3–4 pose tag.

### 2b.8 Background và light

- Background: **location noun → 1–2 anchor → depth prose** (foreground / middle ground / background).
- Light: nêu nguồn + hướng bằng noun của scene trước ("a window on the left", "the vanity bulbs behind her"), rồi mới thêm lighting tag cho mood.

### 2b.9 Canonical form cần nhớ

| Viết trong reference | Canonical Danbooru |
|---|---|
| `lying on back` | `lying, on back` (2 tag) |
| `legs spread` | `spread legs` |
| `all fours` | `all fours` |
| `hand on hip` | `hand on own hip` |
| `two fingers inside pussy` | `fingering` (hoặc giữ cụm mô tả nếu cần contact rõ) |
| `adult` | giữ có chủ đích (register word) |

## 3. Thư viện tư thế (tag + bằng chứng catalog)

Số trong ngoặc là số prompt unique có concept (catalog hiện có 4.051.209 evidence row).

### 3.1 Đứng — khoe dáng, quyền lực, trình diễn

| Tag | Dùng khi | Ghi chú |
|---|---|---|
| `standing` (30.825) | mở Act, establishing | cần prose nói trọng lượng dồn chân nào |
| `contrapposto` (2.279) | S-curve, eo hông rõ | hợp costume bó |
| `hand on hip` (5.476) | tạo khoảng trống dưới eo | tránh tay dính thân |
| `arms up` (8.179) | kéo dài thân, hở nách/ngực | hợp `from below` |
| `leaning back` (3.464) | ưỡn ngực, tự tin | cần điểm tựa (tường, cột) |
| `arched back` (3.553) | climax pose | đi cặp `head back` |
| `one leg up` (2.437) | giày/cổ chân, leo bậc | giữ thăng bằng bằng tường |
| `tiptoe` (1.300) | căng cơ chân, mảnh mai | hợp `from side` |

### 3.2 Ngồi — đối thoại trực diện, dễ kiểm soát tay chân

| Tag | Dùng khi |
|---|---|
| `sitting` (17.644) | ghế, bàn trang điểm, bậc sân khấu |
| `crossed legs` (2.727) | kín đáo, quyền lực |
| `spread legs` (21.314) | hành vi chính; cần framing thấy rõ |
| `knees up` | ngồi bó gối hoặc mở |
| `wariza` (1.608) | ngồi kiểu Nhật, gối gấp |
| `seiza` | quỳ ngồi, trang nghiêm |
| `presenting` (1.401) | chổng mông, mời gọi; cần `from behind` |

### 3.3 Nằm — chiều sâu, đường cong, ánh sáng trượt

| Tag | Dùng khi |
|---|---|
| `lying on back` (16.645) | `from above`/`top-down`, ngực và bụng |
| `lying on stomach` (3.450) | nhấn mông/lưng, `from behind` |
| `on side` (3.361) | S-curve, phòng chật |
| `knees to chest` (2.287) | co tròn, vulnerable |
| `legs up` (2.669) | `from side`/`from below` |
| `spread eagle` | mở hoàn toàn, cần wide frame |

### 3.4 Quỳ / bốn điểm tựa — hành động rõ

| Tag | Dùng khi |
|---|---|
| `kneeling` (5.305) | dâng hiến, chờ đợi |
| `on all fours` (4.309) | động tác, tóc xõa |
| `presenting` (1.401) | mông hướng camera |
| `arm support` (2.979) | nâng thân, tay chịu lực |

### 3.5 Tự chạm / solo sexual

| Tag | Bằng chứng | Ghi chú |
|---|---:|---|
| `female masturbation` | 1.410 | primary act phổ biến nhất cho solo |
| `masturbation` | 2.524 | dùng chung, không nói rõ giới |
| `self fingering` | 132 | rõ hành động tay |
| `clit rubbing` | 13 | rất hẹp, chỉ khi Beat cần |
| `nipple play` | 613 | foreplay một mình |
| `masturbation through clothes` | 5 | tease trước khi lột |
| `orgasm` | 4.813 | cần pose `arched back`, `head back`, `thighs trembling` |
| `squirting` | 823 | fluid; cần `pussy` + `spread legs` |

### 3.6 Biểu cảm theo nhịp

`seductive` (10.905) → `half-closed eyes` (12.508) + `parted lips` (9.979) → `blush` (76.753) → `moaning` (3.789) / `panting` (5.488) → `torogao` (4.985) / `ahegao` (6.707) → `closed eyes` (10.596) cho afterglow.

Quy tắc: 1–2 expression/Shot; đổi biểu cảm theo level, không nhảy từ `smile` sang `ahegao` trong cùng một nhịp.

## 4. Góc máy và bố cục

### 4.1 Framing (chọn đúng một)

| Tag | Bằng chứng | Hiệu ứng erotic |
|---|---:|---|
| `cowboy shot` | 70.026 | phổ biến nhất trong catalog; thấy hông + đùi, giữ được biểu cảm |
| `full body` | 28.522 | khoe dáng, pose, giày; hợp establishing |
| `upper body` | 24.940 | nhấn ngực, vai, collarbone |
| `close-up` | 7.509 | chi tiết da, môi, mắt, vải |
| `wide shot` | 1.641 | không gian, sân khấu, sự nhỏ bé |

### 4.2 Angle thật (chọn đúng một)

| Tag | Bằng chứng | Hiệu ứng | Cảnh báo |
|---|---:|---|---|
| `from below` | 10.466 | chân dài, uy lực, anh hùng | mặt dễ to; đừng dùng cho close-up mặt |
| `from above` | 10.167 | mặt nhỏ, dễ thương, phục tùng | ngực trông nhỏ hơn |
| `from behind` | 11.308 | lưng/mông, "quay lại nhìn" | cần `looking back` nếu muốn mặt |
| `from side` | 16.470 | S-curve, profile | mất tương tác mắt |
| `dutch angle` | 10.533 | bất an, tension | dùng tiết chế, 1–2 Shot/Act |
| `pov` | 10.864 | nhập vai người xem | không hợp scene có 2 người rõ mặt |
| `bird eye` | — | nằm, tự do | dễ mất mặt nếu tóc che |

`eye level` và `three-quarter view` không có tag ổn định: viết trong prose ("seen from eye level", "turned three-quarters to the viewer") hoặc dùng `from side`.

### 4.3 Bố cục (gravure)

- **Rule of thirds**: đặt mắt/hông ở giao điểm; ổn định, "đẹp".
- **Center (hinomaru)**: cover, main cut, impact cao.
- **Negative space**: nhấn không khí, sân khấu trống, hành lang.
- **Frame trong frame**: khung cửa, gương, rèm, cột → dẫn mắt + depth.
- **Reflection**: gương/glass → sang trọng, ám ảnh; cẩn thận nhân đôi cơ thể/chữ.
- **Foreshortening / wide angle**: chi tay chân về phía lens; mạnh nhưng dễ méo mặt.

### 4.4 Nhịp camera mặc định cho một Act (5–8 Shot)

`full body / wide (establish)` → `cowboy shot (hành động)` → `upper body (biểu cảm)` → `close-up (chi tiết)` → `cowboy shot (phản ứng)` → `full body (aftermath)`.

Đổi angle mỗi 2–3 Shot; không lặp cùng cặp framing+angle 3 lần liên tiếp.

## 5. Ánh sáng

| Nhóm | Tag chính | Dùng cho |
|---|---|---|
| Sân khấu | `stage lights`, `spotlight`, `rim lighting`, `haze` | silhouette, tách khỏi nền tối |
| Phòng thay đồ | `warm lighting`, `dim lighting`, `light bulbs` (prose) | da ấm, gương, khép kín |
| Cửa sổ / giờ vàng | `sunlight`, `sunset`, `backlighting`, `lens flare` | photobook, da trong, tóc viền |
| Đêm / neon | `neon lights`, `moonlight`, `chiaroscuro` | tương phản, bí mật |
| Da | `sweat`, `steam`, `subsurface scattering` | sau vận động, hơi thở |

Quy tắc: nêu **nguồn sáng + hướng** trong prose trước, rồi mới thêm tag mood. "Beautiful lighting" không có tác dụng.

## 6. Kiến trúc một album erotic (28–36 Shot)

### 6.1 Trục leo thang

| Level | Trạng thái | Vai trò |
|---|---|---|
| L0 | Costume/uniform đầy đủ | establishing, tease, khóa identity |
| L1 | Nửa cởi (jacket off, shirt open, skirt up) | hé lộ, giữ quần áo làm khung |
| L2 | Lingerie/bodysuit khóa cứng | hình thể, self-touch qua vải |
| L3 | Nude hoàn toàn | explicit, climax, afterglow |

Mỗi level **bắt đầu ở trạng thái mới**; không vẽ chuỗi cởi từng món (dễ sai tay, sai nút áo). Outfit do người dùng khóa, không lấy từ concept catalog.

### 6.2 Cấu trúc Act

- **A01 — Trình diễn**: L0 → L1; sân khấu; camera rộng và từ dưới; mục tiêu khóa dáng, khóa ánh sáng, khóa costume.
- **A02 — Hậu trường**: L1 → L2; hành lang/phòng chờ; camera từ sau, over-shoulder, dutch; mục tiêu chuyển từ "được nhìn" sang "tự nhìn".
- **A03 — Riêng tư**: L2 → L3; phòng thay đồ/sofa; camera gần, từ trên, top-down; explicit + climax.
- **A04 — Dư âm**: L3; afterglow, sweat, closed eyes, wide/negative space; 3–5 Shot.

Tỉ lệ gợi ý: 30% tease, 45% explicit, 25% afterglow/không khí. Không dồn 20 Shot explicit liên tiếp — mắt người xem và model đều "chai".

### 6.3 Continuity bắt buộc

- Scene lock: 1 location/Act, 1 bộ lighting tag, 1 style.
- Outfit lock: mỗi level một bộ tag cố định, lặp nguyên văn.
- Identity packet lặp nguyên văn: tóc (màu + dài + kiểu), mắt, halo, build.
- State ngoài khung không reset: giày, micro, điện thoại, quần áo vứt ở đâu.
- `story_time` tăng theo Act; `SAME_MOMENT` chỉ khi đổi góc trong cùng khoảnh khắc.

## 7. Bốn concept gợi ý cho nhân vật idol

Nhân vật: tóc đen/nâu dài, mắt xanh lá, halo xanh, sơ mi trắng, chân váy xếp ly, jacket xanh mở — đọc là **school idol / academy idol**. Cả bốn concept giữ `solo`, adult, và dùng đúng identity packet này (không suy identity thật khi còn Blind).

### Concept A — "Encore" (khuyến nghị)

**Premise:** Concert kết thúc, khán giả về hết, đèn còn nóng. Cô ở lại sân khấu một mình; buổi diễn thứ hai chỉ dành cho camera. Solo, explicit.

- **A01 Sân khấu (10 Shot, L0→L1):** silhouette trong spotlight, micro stand, mồ hôi, cúi chào, jacket tuột vai, sơ mi mở.
- **A02 Cánh gà (10 Shot, L1→L2):** hành lang tối, monitor, gương, váy tốc lên, self-touch qua vải.
- **A03 Phòng thay đồ (12 Shot, L2→L3):** sofa, bóng đèn gương, nude, climax, afterglow.
- **Camera spine:** wide `from below` (sân khấu) → `close-up` mồ hôi/micro → `from behind` over-shoulder → `dutch angle` hành lang → `from above`/`top-down` sofa.
- **Tag seeds:** `stage`, `stage lights`, `spotlight`, `haze`, `microphone`, `sweat`, `idol costume`, `pleated skirt`, `white shirt`, `thighhighs`, `from below`, `from behind`, `rim lighting`.
- **Vì sao hợp idol:** sân khấu cho ánh sáng mạnh nhất, micro là prop nhận diện, leo thang "trình diễn → riêng tư" rất tự nhiên.
- **Rủi ro:** `crowd`/khán giả dễ thành nhiều người → giữ ngoài khung hoặc silhouette rõ ràng; `from below` + close-up mặt dễ méo.

### Concept B — "Dressing Room 00:00"

**Premise:** Sau buổi fan-sign, phòng thay đồ khóa trái, đèn gương bật. Cô tự quay mình bằng điện thoại — buổi diễn riêng cho một khán giả duy nhất. Solo.

- **A01 Gương (10 Shot, L0):** ngồi bàn trang điểm, cởi jacket, cởi tất, nhìn gương; `mirror_selfie`, `phone camera`.
- **A02 Ghế (10 Shot, L1→L2):** lingerie, chân gác thành ghế, self-touch qua vải.
- **A03 Sàn/sofa (10–12 Shot, L3):** nude, `top-down`, `from above`, climax.
- **Camera spine:** `eye level` (prose) + mirror framing → `close-up` tay/khoá kéo → `from above` toàn thân → `dutch angle` lúc mất bình tĩnh.
- **Tag seeds:** `dressing room`, `mirror`, `chair`, `phone camera`, `recording`, `viewfinder`, `lingerie`, `from above`, `close-up`, `warm lighting`.
- **Vì sao hợp:** không gian chật = cường độ cao, "tự quay" thêm tầng exhibitionism; ít phụ thuộc bối cảnh lớn.
- **Rủi ro:** gương có thể nhân đôi người/chữ; nếu render lỗi, bỏ `mirror` và dùng `reflection` trong prose hoặc bỏ hẳn.

### Concept C — "Photobook: Giờ vàng"

**Premise:** Buổi chụp photobook trên rooftop/pool; sau trang cuối, cô tiếp tục tạo dáng cho riêng ống kính. Gravure → nude. Solo, POV nhẹ.

- **A01 Rooftop (10 Shot, L0):** sundress/sơ mi trắng, gió, tóc, `full body`, rule of thirds, negative space.
- **A02 Pool edge (10 Shot, L1):** swimsuit, ướt, ngồi thành hồ, `from side`, `close-up` nước trên da.
- **A03 Last light (10–12 Shot, L2→L3):** nude, `pov`/`taking picture pov`, `from above`, hoàng hôn tắt dần.
- **Camera spine:** `full body` eye level → `upper body` → `close-up` → `pov` → `from above` → wide negative space.
- **Tag seeds:** `rooftop`, `cityscape`, `sunset`, `golden hour`, `lens flare`, `sundress`, `swimsuit`, `wet` (cẩn thận trap), `pov`, `from above`.
- **Vì sao hợp:** "album photobook" đúng nghĩa; ánh sáng đẹp, ít đạo cụ, dễ giữ identity.
- **Rủi ro:** `wet` là trap tag (ướt quần áo/da bóng) — dùng `water drops`/`wet skin` trong prose; `pov` dễ biến thành first-person toàn ảnh.

### Concept D — "Fan Sign After Hours"

**Premise:** Bàn fan-sign, banner, bút, poster. Khách cuối rời đi; cô ở lại một mình và tiếp tục "phục vụ" theo cách khác. Solo (hoặc 1boy nếu người dùng muốn).

- **A01 Bàn (8–10 Shot, L0):** ngồi sau bàn, cúi người ký, `from above`, `close-up` tay/bút.
- **A02 Dưới bàn (8–10 Shot, L1):** tốc váy, hở đùi, `from below`, `upskirt_pantyshot` (sensitive).
- **A03 Hội trường trống (10–12 Shot, L2→L3):** nude trên bàn, đèn hội trường, `wide shot` + negative space.
- **Tag seeds:** `table`, `chair`, `banner`, `pen`, `pleated skirt`, `from below`, `wide shot`, `fluorescent lighting`.
- **Vì sao hợp:** taboo/public-ish rõ, tương phản "dễ thương → explicit" mạnh.
- **Rủi ro:** chữ trên banner/poster (model hay vẽ sai) — thêm `no text` hoặc tránh banner; `upskirt` dễ thành pantyshot thô nếu không có prose.

### Bảng so sánh

| | A Encore | B Dressing Room | C Photobook | D Fan Sign |
|---|---|---|---|---|
| Ánh sáng | rất mạnh | ấm, chật | đẹp, tự nhiên | phẳng, huỳnh quang |
| Leo thang | rất mượt | mượt | mượt | gắt |
| Rủi ro render | trung bình | gương | `wet`/`pov` | chữ/banner |
| "Idol" rõ nhất | ✔ | ✔ | ✔ (gravure) | ✔ |
| Đề xuất | **chọn A** | chọn nếu muốn intimate | chọn nếu muốn nhẹ | chọn nếu muốn taboo |

## 8. Mẫu prompt (đã validate cú pháp)

### 8.1 A01 — sân khấu, mồ hôi, close-up

```text
masterpiece, best quality, score_7, nsfw, 1girl, solo, adult, long black hair, green eyes, green halo, sweat, idol costume, white shirt, open jacket, pleated skirt, upper body, from below, stage, stage lights, spotlight, haze, microphone, night, rim lighting
She tilts her chin down toward the lens, sweat running from her temple to her jaw, the microphone loose in her right hand. The spotlight cuts a hard rim along her shoulder while the dark stage falls away behind her.
```

### 8.2 B03 — phòng thay đồ, nude, from behind

```text
masterpiece, best quality, score_7, explicit, 1girl, solo, adult, long black hair, green eyes, green halo, completely nude, sweat, standing, arched back, hand on own hip, looking back, half-closed eyes, blush, from behind, full body, dressing room, mirror, light bulbs, costume rack, warm lighting, rim lighting
She stands with her back to the lens, hips shifted, one hand on her hip, turning her face back over her shoulder. The bulb frame glows along the mirror on the left while the costume rack sinks into the dark on the right.
```

### 8.3 C03 — rooftop, POV, explicit

```text
masterpiece, best quality, score_7, explicit, 1girl, solo, adult, long black hair, green eyes, green halo, completely nude, lying, on back, knees up, spread legs, arm behind head, parted lips, blush, pov, cowboy shot, rooftop, cityscape, sunset, golden hour, lens flare
She lies back on the rooftop ledge, one arm behind her head, knees raised and apart, looking up into the lens. The low sun burns along the city skyline behind her and the sky fills the upper half of the frame.
```

## 9. Ghi chú policy và Blind

- **Age:** Blind profile trả `UNKNOWN`. Cần người dùng xác nhận adult trước khi viết prompt explicit; nếu không, mỗi Shot explicit là `REVIEW_REQUIRED`.
- **Nhãn:** `nsfw`/`explicit` không tự chặn; quyết định ở `PROMPT_DERIVATION` dựa trên nội dung Shot cụ thể.
- **Blind:** story agent chỉ dùng blind profile (không biết real id/universe/identity). Không suy "idol" thành tên franchise; chỉ dùng mô tả vai trò + tag appearance có trong profile.
- **Halo:** là identity anchor, giữ trong mọi Shot kể cả nude; nếu concept muốn bỏ halo phải có lý do trong Story, không tự bỏ.
- **Outfit:** người dùng khóa (costume/lingerie) — không lấy từ concept catalog (CLOTHING_STATE đã bị loại).
- **Không render trong DB:** nghiên cứu này dừng ở prompt; không lưu ảnh/seed/model.

## 10. Nguồn

Truy cập 2026-12-14 qua Obscura MCP (metadata-only, không tải ảnh).

| Nguồn | Dùng cho | URL |
|---|---|---|
| Black Lace Boudoir — Best Camera Angles | eye level / high / aerial / low angle | https://blacklaceboudoir.com/best-camera-angles-to-use-in-boudoir-photography |
| note.com — Gravure Composition Patterns | framing theo khoảng cách, angle, rule of thirds/center/negative space/frame/reflection | https://note.com/nice_shark3355/n/ncd06a2d518a3 |
| ExpertPhotography — 33 Boudoir Poses | pose nền, hướng dẫn tay/gaze, lighting cửa sổ | https://expertphotography.com/ten-posing-tips-for-your-next-boudoir-photography-session |
| Tokyo Girls Update — 8 Gravure Poses | pose prone/side, gaze, chi tiết idol | https://tokyogirlsupdate.com/8-popular-gravure-poses-20160796881.html |
| Anima model card (HF) | thứ tự tag, prefix, negative | https://huggingface.co/circlestone-labs/Anima |
| Civitai — Ultimate Anima Prompting Guidebook | cấu trúc block, camera/lighting/background | https://civitai.com/articles/35368/the-ultimate-anima-prompting-guidebook-all-you-need |
| anima-prompting — adult.md | render-tested: adult block, explicitness rule, act+camera, register | https://github.com/rakshazi/anima-prompting/blob/main/references/adult.md |
| anima-prompting — composition.md | render-tested: from above/below, close-up, pose, background | https://github.com/rakshazi/anima-prompting/blob/main/references/composition.md |
| Catalog nội bộ `concepts`/`concept_evidence` | tần suất tag, co-occurrence | `database/data/novel2anima.db` |

## 11. Việc tiếp theo (cần người dùng chốt)

1. Xác nhận nhân vật là **adult** (bắt buộc cho explicit).
2. Chọn concept (A/B/C/D) và solo hay có 1boy.
3. Chốt outfit ladder (costume → lingerie → nude) + màu sắc.
4. Chốt độ dài (28–36 Shot) và tỉ lệ tease/explicit.
5. Sau đó mới tạo Story Brief, chờ duyệt `STORY`, rồi RESEARCH_VISUAL/STORYBOARD.
