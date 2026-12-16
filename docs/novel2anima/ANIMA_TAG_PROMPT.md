# Novel2Anima — Hợp đồng Prompt Anima (tag block + prose)

> **Định dạng canonical duy nhất:** Mỗi Shot → **một tag block** (dòng 1, lowercase, cách nhau `, `) + **prose block** (dòng 2). Model nhận nguyên văn bản này ở **positive prompt**. Không tạo JSON, bbox, item array, field name, hay `Prompt:` đầu dòng.
>
> Prose bắt buộc khi Shot có ≥2 người hoặc cần vị trí/depth/tương tác; với một chủ thể đơn giản, tag block tự đủ vẫn hợp lệ. Prose không phải trang trí: **tag đặt tên thuộc tính, câu văn gán thuộc tính cho đúng người và vị trí**. Một chủ thể: tối đa 3 câu. Từ 2 người: **một câu cho mỗi người theo thứ tự đọc**, cộng tối đa một câu chung; tổng tối đa 4 câu.
>
> Hợp đồng **định dạng/kỹ thuật**, không quyết định nội dung được phép. Nội dung do `docs/novel2anima/CONTENT_POLICY.md` quyết định.

## Model đích

| Thành phần | File |
|---|---|
| diffusion model | `anima-base-v1.0.safetensors` (`models/diffusion_models/`) |
| text encoder | `qwen_3_06b_base.safetensors` (`models/text_encoders/`) |
| VAE | `qwen_image_vae.safetensors` (`models/vae/`) |

`Anima-Base-v1.0` là base thuần: không aesthetic finetune, không merge style LoRA, style mặc định trung tính. Vì vậy **quality tag có tác dụng thật** — prefix khuyến nghị chính thức là `masterpiece, best quality, score_7, safe, `. `Anima-Turbo-v1.1` chỉ dùng để iterate nhanh (CFG 1, 8–12 steps). `Anima-Aesthetic` không còn dùng trong project này.

> **Lưu ý từ nghiên cứu 2026-12:** trên Turbo v1.2, quality prefix là **style dial** và card khuyến nghị bỏ; `score_*` có thể đẩy ảnh sang “slop”. Project dùng Base v1.0 nên vẫn giữ prefix làm mặc định, nhưng phải coi nó là dial: bỏ prefix khi Shot yêu cầu phẳng, retro, in ấn hoặc painterly. Xem `docs/novel2anima/ANIMA_PROMPT_RESEARCH_2026-12.md`.

## Nguồn đối chiếu chính thức

- https://huggingface.co/circlestone-labs/Anima (model card: tag order, safety vocabulary, tag syntax)
- https://civitai.com/articles/35368/the-ultimate-anima-prompting-guidebook-all-you-need (cấu trúc block, camera/lighting/background, weighting)
- https://rakshazi.me/blog/anima-prompting-skill/ và https://github.com/rakshazi/anima-prompting (skill v1.0.1: tag/prose split, multi-character, trap tag, style dial)
- https://comfy.org (template `image_anima_base_v1.json`: baseline settings + negative)

## Cấu trúc bắt buộc

Bốn block, theo đúng thứ tự training của model card:

```
[1 quality/meta/year/safety] [2 count + character + series + @artist] [3 general tags] [4 prose]
```

1. **Quality/meta/year/safety** — `masterpiece, best quality, score_7`, meta tag (`highres`, `absurdres`, `anime screenshot`, `official art`), era tag (`year 2025`, `newest`, `recent`, `mid`, `early`, `old`), rồi **đúng một** safety tag.
2. **Count + character + series + artist** — `1girl`, `1boy`, `2girls`, `1girl, 1boy`…; tên nhân vật + series nếu có; `@artist` nếu có.
3. **General tags** — appearance anchors, clothing, expression, pose/action, camera, environment, lighting, props. Thứ tự trong block tự do.
4. **Prose** — vị trí từng người trong khung, ai mặc gì, ai chạm ai, depth/foreground/middle ground/background, hướng sáng. Không kể chuyện, không lời thoại, không lệnh “create/generate”.

Tag bắt buộc có mặt:

1. **Safety** — đúng một trong `safe`, `sensitive`, `nsfw`, `explicit`. Chọn theo thứ rõ nhất thực sự nhìn thấy; **không** đưa `nsfw` vào negative.
2. **Subject count** — `1girl`, `1boy`, `1other`, `2girls`, `1girl, 1boy`…; thêm `solo` khi chỉ một người. Dùng `solo focus` khi một người phụ vẫn có trong khung nhưng không mang ảnh.
3. **Identity anchors** — tóc (màu + kiểu + độ dài), mắt, dấu nhận diện (halo, mole, tai thú), tỷ lệ cơ thể. Đây là thứ giữ identity qua nhiều Shot; chép từ Visual Bible/catalog, không diễn giải lại.
4. **Camera** — đúng một framing + một angle thật (xem danh sách đóng).
5. **Environment** — location noun + 1–2 anchor + thời điểm/thời tiết.
6. **Lighting** — 1–3 tag ánh sáng vật lý tương thích nhau, hoặc nêu nguồn sáng trong prose.

## Quy tắc cú pháp

- **Lowercase** cho mọi tag: `blue hair`, `upper body`, `looking at viewer`. Prose giữ hoa bình thường cho tên riêng.
- **Dùng space, không underscore**: `blue hair`, không `blue_hair`. Ngoại lệ: `score_*` và các emote tag như `>_<`, `:3`.
- **Có space sau dấu phẩy**: `1girl, solo, dark skin`. Không `1girl,solo,dark skin`.
- **Escape ngoặc thật** trong tag: `ask \(artist\)`, `amatsukaze \(kancolle\)`, `karin \(blue archive\)`. Ngoặc không escape bị parser hiểu là nhóm/weight. Weight hợp lệ vẫn dùng `(tag:1.5)`; weight artist đặt `@` **bên trong** ngoặc: `(@wlop:1.8)`.
- **Canonical spelling** giữ nguyên khi tag vốn có ký tự đặc biệt; không normalize `>_<`, `:3`.
- **Không tag mọi thứ nhìn thấy.** Model train với tag dropout; ưu tiên: count → identity/series → appearance định danh → outfit → action/pose → camera → environment → lighting. Tag thừa làm loãng, không làm chắc.
- **Không tag tự mâu thuẫn**: `short hair` + `very long hair`, `solo` + `2girls`, `closed mouth` + `shouting`, `close-up` + `full body`, `standing` + `lying`, `safe` + `explicit`, `simple background` + một căn phòng chi tiết.
- **Không dùng tag “kỳ vọng”**: `highly detailed`, `ultra detailed`, `ultra-detailed`, `intricate details`, `8k`, `4k`, `trending on artstation`, `worst quality`, `low quality`. Chúng không thêm chi tiết trong thử nghiệm và có thể làm mềm ảnh.
- **Weight** `(tag:1.5)` chỉ khi concept đã có nhưng yếu; thang 1.5 → 1.8 → 2.0; đổi một clause mỗi lần. Không weight tay/mặt/scene nhiều người. Mặc định **không** weight.
- **Artist tag** bắt buộc prefix `@`; một artist là đơn vị ổn định, hai artist chỉ khi muốn blend. `@wlop` có thể ký tên vào góc ảnh; thêm `no text` hoặc đổi artist nếu cần sạch chữ.

## Danh sách đóng

| Nhóm | Giá trị hợp lệ |
|---|---|
| safety | `safe`, `sensitive`, `nsfw`, `explicit` |
| quality (tuỳ chọn) | `masterpiece`, `best quality`, `good quality`, `normal quality`, `score_9`…`score_1` |
| meta (tuỳ chọn) | `highres`, `absurdres`, `anime screenshot`, `official art` |
| era (tuỳ chọn) | `year 2025`, `newest`, `recent`, `mid`, `early`, `old` |
| count | `1girl`, `1boy`, `1other`, `2girls`, `2boys`, `3girls`, `1girl, 1boy`, `multiple girls` (yếu hơn count chính xác) |
| framing | `close-up`, `upper body`, `cowboy shot`, `full body`, `wide shot` |
| angle (tag thật) | `from above`, `from below`, `from side`, `from behind`, `dutch angle` |
| angle (legacy / nên prose) | `eye level` → “seen from eye level”; `three-quarter view` → “turned three-quarters to the viewer” |
| lens/composition (tuỳ chọn) | `wide angle`, `telephoto`, `depth of field`, `blurry background`, `bokeh`, `foreshortening`, `perspective`, `panorama` |
| style (tuỳ chọn) | `anime coloring`, `clean lineart`, `flat colors`, `official art` |
| medium/dataset (tuỳ chọn, ngoài anime mặc định) | `watercolor \(medium\)`, `oil painting \(medium\)`, `digital painting`, `deviantart`, `ye-pop` |
| negative (renderer, không nằm trong file prompt) | `worst quality, low quality, score_1, score_2, score_3, artist name, blurry, jpeg artifacts, chromatic aberration` |

Prefix khuyến nghị cho Base: `masterpiece, best quality, score_7, ` — nhưng safety tag của dự án do `CONTENT_POLICY` quyết định (`sensitive`/`nsfw`/`explicit`), nên chỉ giữ `masterpiece, best quality, score_7` rồi tới safety tag thật. `highres`/`absurdres` là meta tag, dùng tự do. Chỉ một framing và một angle thật trong một prompt. `close-up` loại trừ `full body`; `from above` loại trừ `from below`.

### Style dial

- **Base v1.0:** giữ prefix mặc định; ảnh thiếu prefix dễ ra “plain”, desaturated, painterly.
- **Flat/traditional anime:** giữ safety + scene nouns, thêm `anime coloring`; có thể bỏ prefix nếu muốn phẳng hơn.
- **`cel shading`:** là trap tag — cho flat cel fill, viền đậm, poster colour; chỉ dùng khi thật muốn look đó. Ưu tiên `anime coloring` cho look anime phẳng.
- **Retro/print/painterly:** bỏ quality prefix; dùng `@artist`, medium tag, hoặc dataset route `deviantart` + caption. `year 1980s` chỉ là palette hint, không tự tạo era.
- **Aesthetic:** card nói không dùng `score_*`; project không dùng model này.

## Trap tag

| Tag | Tác dụng thật | Viết thay thế |
|---|---|---|
| `simple background` | Nếu là background instruction duy nhất → nền trắng rỗng; cạnh location cụ thể thường bị bỏ qua. | Nêu location + 1–2 anchor: `city street, shop signs, wet pavement`. |
| `high contrast` | Posterized punch, shadow tối hơn, saturation mạnh. | Nêu palette, hoặc giữ nếu muốn punch. |
| `line art` | Flat fill, outline đậm, ít colour modelling. | `lineart` nếu muốn line drawing; nếu không thì bỏ. |
| `wet` | Quần áo ướt/trong, giọt nước, da bóng. | `rain` cho thời tiết; `wet clothes` cho riêng quần áo. |
| `lace` | Trang phục thành ren hoặc thêm panel ren. | `lace trim` cho viền; hoặc nêu chất liệu. |
| `blurry` | Mép mờ nhẹ; nhân vật vẫn nét. | Nêu thứ ngoài focus; hoặc `depth of field`. |
| `cel shading` | Flat cel fill, viền đậm, poster colour. | `anime coloring` cho anime phẳng; bỏ cả hai nếu muốn soft shading. |

`simple background` chỉ đúng cho character design sheet hoặc ảnh tách nền có chủ đích. Với scene, luôn dùng location noun.

## Multi-character

| Số người | Kết quả |
|---|---|
| 1 | Ổn định. |
| 2 | Ổn định nếu mỗi người có một câu riêng và identity packet đầy đủ. |
| 3 | Làm được với 3 câu và 3 outfit khác silhouette. |
| 4+ | Vỡ khung: crop body, mất action, face clone. Tách frame hoặc dùng crowd tag có chủ đích. |

Quy tắc:

- Count tag đặt trước general tag. `2girls` + tag `silver hair, black hair, white dress, red dress` **không** gán được ai mặc gì; model có thể swap. Phải viết: “The girl on the left has short silver hair and a white dress. The girl on the right has long black hair and a red dress.”
- **Một câu mỗi người, theo thứ tự đọc left → right, top → bottom.** Lặp lại từ chỉ vị trí trong từng câu.
- **Identity packet cho mỗi người:** tóc (màu + độ dài + kiểu), mắt, build, outfit + một món nhận diện. Hai người cùng hair length + cùng dress colour sẽ merge/clone.
- **Bleed rule:** nếu mô tả một feature cho một người, mô tả nó cho mọi người. Nếu trái cười, nói rõ phải làm gì; nếu một người có ribbon, nói người kia có/không.
- **Interaction clause** đặt sau identity packet, nêu subject + verb + object: “the taller girl carries the shorter one”, “the left girl hugs the right girl from behind”. Không để tay/đồ thuộc về “ai đó”.
- `solo` + count >1 là lỗi; dùng `solo focus` khi cần.

## Camera và background

- Một framing + một angle thật. `eye level` và `three-quarter view` không có tag ổn định: viết “seen from eye level” / “turned three-quarters to the viewer” trong prose, hoặc dùng `from side` / `from behind`.
- Wide frame (rộng hơn 4:3) cần prose đặt người: “on the left third, facing right”, “in the centre, the street opening to the right”.
- Pose tag chỉ chọn một; prose nói chi tiết limb mang trọng lượng. `lying, on back` và `all fours` cần thêm clause cho tay/face.
- Background construction, đúng thứ tự:
  1. **Location noun:** `city street`, `bedroom`, `forest`, `classroom`.
  2. **1–2 anchor:** `shop signs`, `a bench`, `a window`, `wet pavement`.
  3. **Depth trong prose:** “tall buildings fade into the distance behind her”.
  4. **Time/weather:** `night`, `rain`, `sunset`, `fog`.
- Light: nêu nguồn và hướng (“a window on the left”, “sun behind the trees”), rồi mới thêm tag mood (`backlighting`, `golden hour`, `neon lights`). “Beautiful lighting” cho ảnh phẳng.

## Identity packet

Với nhân vật canon: tag tên + series + visible appearance; prose giữ tên và vị trí. Với original character, dùng cùng bốn field và **lặp nguyên văn** qua các frame:

- hair: màu, độ dài, kiểu
- eyes: màu
- build: một phrase
- outfit: garment + màu + một món nhận diện

Character LoRA là route ổn định hơn khi cần identity qua nhiều frame; Base không merge style LoRA, character LoRA weight 0.7–0.9.

## Ngân sách token (không phải gợi ý)

Anima tokenize hai lần (Qwen-3 0.6B + T5); ngưỡng quan sát thực tế: **≤ 320 từ / ~550 T5 token**. Vượt ~600 token bắt đầu mất chi tiết (chất liệu vải, phụ kiện, cử động tay); ~1000 token thì mặt/tay/chân vỡ. Prompt chuẩn của dự án ~45–80 tag + prose ⇒ 130–230 từ. Validator chặn ở 320 từ.

## Ví dụ hợp lệ

```
masterpiece, best quality, score_7, sensitive, 1girl, solo, karin \(blue archive\), dark skin, black hair, very long hair, ponytail, yellow eyes, large breasts, rabbit tail, halo, bunny suit, black leotard, blue bow, wrist cuffs, fake animal ears, fishnet pantyhose, high heels, standing, arms crossed, from side, full body, looking away, backstage, green room, closed door, bright lighting, anime coloring
Karin stands sideways in the left third of the frame with her arms folded under her chest. The empty green room recedes behind her, and flat daylight from the ceiling keeps every surface evenly lit.
```

Ví dụ hai người:

```
masterpiece, best quality, score_7, safe, 2girls, school uniform, serafuku, blazer, transparent umbrella, rain, night, city street, neon lights, wet pavement, puddle, reflection, walking, cowboy shot
Two schoolgirls share one transparent umbrella on a rainy city street at night. The girl on the left holds the handle in both hands, short black hair stuck to her cheek, grey eyes, a navy blazer and a red scarf, laughing at something ahead. The girl on the right walks close under the same umbrella, long blonde hair tied in a low ponytail, brown eyes, a beige cardigan and a satchel at her hip, one hand curled around the left girl's elbow.
```

- Dòng 1 là tag block; dòng 2 là prose. Với một người: tối đa **3 câu**. Với ≥2 người: **một câu mỗi người + tối đa một câu chung**, tổng tối đa **4 câu**.
- Prose **không** được thêm/bớt người, đổi trang phục, đổi actor→target hay đổi mức nội dung.
- Prompt thuần natural language (không dùng ở đây) cần **tối thiểu 2 câu** theo model card.

## Lưu trữ và xuất file

- DB: `shot_prompts` (`shot_id`, `revision`, `language`, `prompt_text`, hash, SHA của ShotSpec). Append-only.
- Tạo: `n2m_workflow.py save-natural-prompt --shot-id ... --file ...` (tên lệnh và bảng giữ nguyên để không phá bundle cũ; nội dung là prompt Anima).
- V5: `n2m_workflow.py compile-prompt --shot-id ... --save` ghép `prompt_blocks` + Bible + moment; không viết tay file rồi bypass compiler.
- Kiểm tra: `tools/novel2anima/validate_anima_prompt.py` chỉ xác nhận **định dạng** (tag line, lowercase, safety tag, framing tag, mâu thuẫn camera, escape ngoặc, count/solo, ngân sách từ, cấu trúc prose, hash). Không chứng minh fidelity — phải QA đối chiếu ShotSpec.
- QA: `n2m_workflow.py save-qa --kind PROMPT --subject-id PROMPT_ID`.
- Export: `n2m_db.py export-bundle` tạo `natural.prompt.txt` (tên file giữ nguyên), `prompt.manifest.json` với `format: anima-tag-v1`, `fidelity_report.json`.
- Xuất cả Story: `n2m_db.py export-story-prompts` tạo bundle, `prompts.all.jsonl`, `prompts/A01.jsonl`, `prompts.all.txt`. Trường `prompt` là **Anima prompt string**, không phải JSON/JSONL gửi model.

## Renderer (ngoài DB)

| Tham số | Anima-Base v1.0 (chuẩn) | Anima-Turbo v1.1 (iterate) |
|---|---|---|
| steps | 30–50 | 8–12 |
| CFG | 4–5 | 1 |
| sampler / scheduler | `er_sde` / `simple` (mặc định), hoặc `euler_a`, `dpmpp_2m_sde_gpu`, `euler` | `euler`, hoặc sampler đã test với Turbo |
| resolution | 896×1152 portrait, 1024×1024 vuông; 1–1.5 MP; bội số 16 (dải chính thức 512–1536) | |
| negative | `worst quality, low quality, score_1, score_2, score_3, artist name, blurry, jpeg artifacts, chromatic aberration` | CFG 1 làm negative gần như vô hiệu — sửa positive trước |

Base có style mặc định trung tính: thiếu artist/quality tag thì ảnh ra "plain". Vì vậy quality prefix + `anime coloring, clean lineart` là mặc định thực tế; `cel shading` chỉ dùng khi muốn poster look. Character LoRA (nếu có) weight 0.7–0.9. Muốn so sánh công bằng phải cố định seed, model, sampler, CFG, resolution, steps — đổi đúng một block mỗi lần.

Workflow API mẫu của dự án: `pipeline/workflows/anima_base_v10.json` (9 node, không LoRA, không quality tag trong file — prompt đã mang quality prefix). Seed, checkpoint, sampler, negative, ảnh ra thuộc renderer — không thuộc DB.

## QA trước export

- So khớp số nhân vật (tag count), identity anchors, outfit, màu, framing/angle, sự kiện đang thể hiện, chiều actor→target.
- Với ≥2 người: kiểm tra từng câu có đúng người, đúng vị trí, đúng outfit; kiểm tra bleed rule và interaction clause.
- So khớp continuity: anchor nào giữ nguyên, delta nào có chủ đích.
- Chữ cần hiển thị: Anima render chữ kém; đặt trong ngoặc kép ở prose, và chấp nhận phải lettering hậu kỳ nếu là chữ dài.
- `PASS` định dạng **không** đồng nghĩa QA ngữ nghĩa `PASS` hay ảnh render đúng.
- Không tuyên bố cấu hình inference “tốt nhất” khi chưa benchmark trên workflow thực tế.

## Migration từ MOSS natural-language

- Prompt MOSS cũ (văn xuôi liền mạch, mô tả outfit bằng câu, camera bằng “shot at 85mm…”) **không** tự convert: viết lại từ ShotSpec + profile + continuity, QA lại, rồi lưu revision mới.
- `shot_layouts`, `layout_exports`, `qa_reports` lịch sử vẫn chỉ đọc.
- Không dùng `summary`, `items`, `bbox`, `bbox_format` hay các script layout cũ — MOSS layout không có tương đương trong Anima; bố cục do tag + câu vị trí quyết định.
