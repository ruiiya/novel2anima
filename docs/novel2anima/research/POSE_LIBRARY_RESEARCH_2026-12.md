# Nghiên cứu — Thư viện tư thế cho album (Anima)

**Ngày:** 2026-12-15
**Mục tiêu:** thay các pose sơ sài (`standing`, `sitting`, `lying`) bằng thư viện tư thế có cơ chế rõ ràng, khớp tag Anima và khớp bối cảnh từng album.
**Nguồn web:** ExpertPhotography (bikini poses), Dollhouse Bikinis (10 bikini poses), note.com (gravure composition), pole dance move lists (club). Danbooru wiki bị Cloudflare → **BLOCKED**, không dùng làm bằng chứng.
**Nguồn nội bộ:** `concepts`/`concept_evidence` (tần suất tag POSE thật).

## 1. Nguyên tắc

- **Một pose tag mỗi shot** + prose nói chi tiết limb nào chịu lực. Chồng 3–4 pose tag làm model rối và dính khớp.
- Pose phải **đổi theo Act**, không lặp quá 2 shot liên tiếp cùng họ.
- Mỗi Act nên có đủ: đứng (uy lực/khoe dáng), quỳ/ngồi (đối thoại trực diện), nằm (chiều sâu), động tác (năng lượng).
- Tay luôn có việc: `hand on hip`, `arm behind head`, `fingers in hair`, `hand on neck`, hoặc tay ngoài khung.
- Giữ khoảng trống giữa tay và thân (nguồn ảnh: arm flat against torso làm thân bè ra, trông cứng).

## 2. Thư viện tư thế theo họ (kèm tần suất catalog)

### 2.1 Đứng

| Pose | Tần suất | Cơ chế / dùng khi |
|---|---:|---|
| `standing` | 30.825 | nền tảng; prose nói trọng lượng dồn chân nào |
| `contrapposto` | 2.279 | hip pop: dồn lực chân sau, hông trước đẩy về lens |
| `hand on hip` | 5.476 | tay chống hông, khuỷu mở ra ngoài |
| `arm behind head` / `hands behind head` | 2.248 / 1.752 | mở nách, kéo dài thân |
| `arms up` | 8.179 | hai tay cao, lệch một tay để đường nét không đối xứng |
| `leaning back` / `leaning forward` | 3.464 / 8.828 | ưỡn ngực hoặc đổ người về lens |
| `one leg up` / `standing on one leg` | 2.437 / 1.300 | chân co, tạo nhịp |
| `tiptoe` | 577 | căng bắp chân |
| `twisting torso` / `hip twist` | 279 / 328 | vặn thân 45°, thu hẹp bề ngang |

**Mẹo từ nguồn:** ba-quarter turn (xoay 45° so với lens) đáng tin hơn đứng thẳng; tay không áp sát thân.

### 2.2 Quỳ

| Pose | Tần suất | Cơ chế |
|---|---:|---|
| `kneeling` | 5.305 | quỳ hai gối, thân thẳng |
| `kneeling one leg` | 46 | một gối xuống, một chân chống — "kneel and half-rise" |
| `wariza` | 1.608 | ngồi kiểu Nhật, gối gấp sang một bên |
| `seiza` | 699 | quỳ ngồi trên gót, trang nghiêm |
| `hands on knees` | 957 | tay đặt gối, thân hơi đổ tới |

### 2.3 Ngồi

| Pose | Tần suất | Cơ chế |
|---|---:|---|
| `sitting` | 17.644 | nền tảng |
| `crossed legs` | 2.727 | bắt chéo, kín đáo/quyền lực |
| `spread legs` | 21.314 | mở, cần framing thấy rõ |
| `knees up` / `knee up` | 1.216 | gối co, tay vòng qua gối |
| `sitting cross legged` | 74 | ngồi xếp bằng trên sàn |
| `seated on floor` | 306 | ngồi sàn, chân thả |
| `legs together` | 931 | kín, đối lập `spread legs` |

### 2.4 Nằm

| Pose | Tần suất | Cơ chế |
|---|---:|---|
| `lying on back` | 16.645 | lưng xuống, gối co, bàn chân phẳng |
| `on side` | 3.361 | nằm nghiêng, chân trên duỗi dài (kéo silhouette) |
| `lying on stomach` | 3.450 | nằm sấp, chống khuỷu, nhấn mông/lưng |
| `knees to chest` | 2.287 | co tròn, vulnerable |
| `legs up` | 2.669 | chân dựng, cần góc thấy rõ |
| `spread eagle` | 449 | mở hoàn toàn, cần wide frame |

**Mẹo từ nguồn:** nằm nghiêng + chân trên duỗi; nằm ngửa + gối co + bàn chân phẳng.

### 2.5 Động tác / trình diễn

| Pose | Tần suất | Dùng cho |
|---|---:|---|
| `dynamic pose` | 15.468 | nhảy, xoay, nhào |
| `arched back` | 3.553 | ưỡn lưng khi climax |
| `squatting` | 4.303 | ngồi xổm, gần mặt đất |
| `on all fours` | 4.309 | chống bốn điểm |
| `presenting` | 1.401 | chổng mông về lens |
| `ass up` | 716 | mông cao, mặt thấp |
| `midair` | 963 | bật nhảy |
| `standing split` | 276 | chân dọc, cần diễn giải |

### 2.6 Pole / club (bổ sung cho album club)

Từ danh sách pole dance: `fireman spin`, `chair spin`, `pole sit`, `basic climb`, `body roll`, `hip roll`, `mermaid`, `snake`. Trong Anima, các động tác này **không có tag ổn định** → dùng `dynamic pose` / `squatting` / `kneeling` + prose mô tả (ví dụ: "one thigh hooked around the pole, body rolled back").

## 3. Áp dụng cho 4 album micro bikini

| Album | Đứng | Quỳ/ngồi | Nằm | Động tác |
|---|---|---|---|---|
| Water park | `contrapposto` ở hàng chờ, `arms up` trên ống trượt | `kneeling one leg` ở mép bể | `on side` trên ghế lounger | `dynamic pose` lúc trượt, `midair` |
| Club | `contrapposto` trên podium | `squatting` cạnh lồng | — | `arched back`, body roll, hip roll |
| Festival | `standing` trên bậc thềm, `looking back` | `seiza`/`wariza` ở quầy hàng | — | `twisting torso` chen đám đông |
| Beach bar | `hand on hip` ở quầy | `sitting` trên counter, `crossed legs` | `on side` trên cát | `walking` dọc bờ, `hip twist` |

Quy tắc chọn: mỗi 5 shot phải đổi họ pose ít nhất một lần; Act cuối (L3) dùng pose mở (`spread legs`, `arched back`, `knees to chest`) thay vì đứng.

## 4. Prompt mẫu đã validate

```text
masterpiece, best quality, nsfw, 1girl, solo focus, pink hair, very long hair, low twintails, heterochromia, blue eyes, yellow eyes, ahoge, fang, halo, small breasts, white string micro bikini, no bra, no panties, kneeling one leg, arm behind head, looking at viewer, blush, public indecency, exhibitionism, crowd, blurred background, cowboy shot, from below, outdoors, water park, wet, day, sunlight, depth of field
She kneels on one knee at the edge of the pool with one arm behind her head. A hand enters from outside the frame and rests on her thigh. The crowd blurs behind the water and never touches her.
```

```text
masterpiece, best quality, explicit, 1girl, solo focus, black hair, absurdly long hair, blue eyes, one side up, halo, completely nude, barefoot, nipples, navel, pussy, on side, one leg up, hand on ass, ass, torogao, looking at viewer, public exposure, public nudity, crowd, sunset, beach, sand, cowboy shot, from behind, depth of field, blurry background
She lies on her side on the sand with the top leg extended. A hand enters from outside the frame and closes over her ass. The crowd is a soft blur down the beach.
```

```text
masterpiece, best quality, nsfw, 1girl, solo focus, white hair, very long hair, demon horns, demon wings, purple eyes, small breasts, black sling micro bikini, top untied, underboob, no bra, no panties, squatting, body roll, hand on neck, looking at viewer, ahegao, public exposure, exhibitionism, crowd, neon lights, smoke, nightclub, cowboy shot, from below, depth of field, blurry background
She squats at the base of the pole and rolls her body up against it, one hand at her neck. The crowd at the rail stays out of focus and never touches her.
```

## 5. Lỗi cần tránh

| Lỗi | Hệ quả |
|---|---|
| Chỉ dùng `standing`/`sitting`/`lying` cả album | ảnh lặp, thiếu nhịp |
| Chồng `lying on back` + `on side` | khớp và thân dính nhau |
| `close-up` cho pose toàn thân | mất pose, chỉ còn mặt |
| Pose không có prose cho limb chịu lực | chân/tay lơ lửng, sai giải phẫu |
| Pose động mà thiếu `motion blur` | ảnh như tượng |

## 6. Nguồn

| Nguồn | Dùng cho | URL |
|---|---|---|
| ExpertPhotography — 13 Bikini Poses | hip pop, arms up, kneel, side-lying, hands | https://expertphotography.com/bikini-poses |
| Dollhouse Bikinis — 10 Bikini Poses | three-quarter turn, over-shoulder, walk, knees tucked | https://dollhousebikinis.com/blogs/news/bikini-photo-poses |
| note.com — Gravure Composition | standing/sitting/lying patterns, angle | https://note.com/nice_shark3355/n/ncd06a2d518a3 |
| Pole move lists | club poses | https://coquet.app/blog/pole-dance-moves-list |
| Catalog nội bộ | tần suất tag POSE | `concepts` |
