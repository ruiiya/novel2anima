# Nghiên cứu prompt Anima — 2026-12

Tài liệu này ghi lại các kết luận đã đối chiếu từ blog và skill chính thức, cùng quyết định áp dụng vào Novel2Anima. Đây là **ghi chú nghiên cứu**, không thay thế hợp đồng canonical `ANIMA_TAG_PROMPT.md` và không quyết định nội dung; nội dung vẫn do `CONTENT_POLICY.md` quyết định.

## Nguồn

- Blog: <https://rakshazi.me/blog/anima-prompting-skill/> (2026-12-02).
- Skill được blog công bố: <https://github.com/rakshazi/anima-prompting> (v1.0.1 tại thời điểm đối chiếu).
- Skill tham chiếu trực tiếp: `SKILL.md`, `references/core.md`, `references/multi-character.md`, `references/composition.md`, `references/styles.md`.
- Model card: <https://huggingface.co/circlestone-labs/Anima>.
- Hợp đồng nội bộ: `docs/novel2anima/ANIMA_TAG_PROMPT.md`.

Blog chủ yếu kể quá trình xây skill; các kết luận có thể kiểm chứng nằm trong repo. Skill tự ghi rõ mọi tuyên bố đến từ render thật trên ComfyUI 0.47.0 với `anima-turbo-v1.2`, `anima-turbo-v1.2b`, `anima-base-v1.0` và các LoRA chính thức; mức kiểm chứng là seed sweep n=3–5. Đây là bằng chứng thực nghiệm, không phải spec của model card.

## Kết luận áp dụng

| Kết luận từ skill | Áp dụng vào Novel2Anima |
|---|---|
| **Tags name things, prose places them.** Tag chỉ đặt tên thuộc tính; câu văn mới gán thuộc tính cho đúng người và vị trí. | Giữ mô hình hybrid tag block + prose. Prose không còn là “tuỳ chọn cho đẹp”: cảnh ≥2 người phải có **một câu cho mỗi người**, theo thứ tự đọc, lặp lại từ chỉ vị trí trong từng câu. |
| **Bleed rule.** Thuộc tính không được mô tả cho một người sẽ bị người khác “mượn” hoặc biến mất. | Mỗi người phải có đủ identity packet: tóc (màu + kiểu + độ dài), mắt, build, outfit + một món nhận diện; nếu một người cười thì nói rõ người kia làm gì. |
| **Ceiling.** 1 người ổn định; 2 người ổn định nếu có câu riêng; 3 người làm được; 4+ bắt đầu vỡ khung. | Validator chặn count chính xác >3. Storyboard nhiều hơn 3 người phải tách shot hoặc dùng `6+girls` cho crowd có chủ đích, không coi là scene tương tác. |
| **`solo` vs `solo focus`.** `solo` huỷ người thứ hai; `solo focus` cho phép một người phụ trong khung. | Thêm kiểm tra `SOLO_COUNT_CONFLICT`; tài liệu hoá `solo focus`. |
| **Escaped parentheses.** Tag có ngoặc thật phải escape: `ask \(artist\)`, `amatsukaze \(kancolle\)`. Ngoặc không escape bị parser hiểu là weight/nhóm. | Thêm kiểm tra `TAG_UNESCAPED_PAREN`; cập nhật tag nhân vật trong pipeline/examples. Weight `(tag:1.5)` vẫn hợp lệ. |
| **Quality prefix là style dial.** Base v1.0 cần prefix; Turbo 1.2 khuyến nghị bỏ prefix, `score_*` có thể đẩy ảnh sang “slop”; bỏ prefix cho flat/retro/print. | Project dùng Base v1.0 nên vẫn giữ `masterpiece, best quality, score_7` làm mặc định, nhưng ghi rõ đây là **dial**, không phải luật bất biến. Bỏ prefix khi Shot yêu cầu phẳng/retro. |
| **`anime coloring` là lever phẳng trên 1.2; `cel shading` là trap tag** (poster hoá, viền đậm). | Đổi khuyến nghị style sang `anime coloring` (+ `clean lineart` nếu cần). Không cấm `cel shading`, nhưng không dùng mặc định; ghi rõ tác dụng phụ. |
| **Trap tags:** `simple background`, `high contrast`, `line art`, `wet`, `lace`, `blurry`, `cel shading` bị hiểu theo nghĩa dataset, không theo nghĩa tiếng Anh. | Thêm bảng trap tag vào hợp đồng; cảnh có location phải nêu location + 1–2 anchor + depth, không dùng `simple background` thay location. |
| **Aspirational detail words vô dụng:** `highly detailed`, `ultra-detailed`, `intricate details` không thêm chi tiết và làm mềm ảnh. | Mở rộng danh sách tag bị cấm trong positive; validator chặn. |
| **Artist `@` là style switch; một artist là đơn vị ổn định; hai artist có thể blend; `@wlop` có thể ký tên vào ảnh.** | Giữ `@artist`; thêm quy tắc một artist mặc định, hai chỉ khi muốn blend, kiểm tra góc ảnh nếu cần sạch chữ. Weight đúng cú pháp `(@wlop:1.8)`. |
| **Camera:** `eye level` và `three-quarter view` không có tag Danbooru ổn định; nên viết bằng prose. `from side`, `from behind`, `dutch angle`, `from above`, `from below` là tag thật. | Danh sách đóng ưu tiên tag thật; `eye level`/`three-quarter view` giữ để tương thích dữ liệu cũ nhưng tài liệu mới khuyến nghị prose. |
| **Background construction:** location noun → 1–2 anchor → depth trong prose → time/weather. | Cập nhật checklist environment; prose phải nói middle ground/background nếu cần depth. |
| **Weight band 1.5–2.0; weight làm hại tay/mặt/multi-person.** | Giữ thang 1.5 → 2.0; thêm cảnh báo không dùng weight để vá scene nhiều người. |
| **Dataset routes `deviantart`, `ye-pop`** cho non-anime/painterly. | Ghi nhận là tuỳ chọn cho style ngoài anime; không mặc định vì project là anime-first. |
| **Negative chết ở CFG 1.** | Giữ nguyên: negative chỉ có tác dụng khi CFG > 1; Turbo CFG 1 sửa bằng positive. |

## Khác biệt có chủ đích

- **Base v1.0, không phải Turbo v1.2.** Project vẫn dùng `anima-base-v1.0` làm model chuẩn, nên quality prefix có tác dụng thật. Không bê nguyên khuyến nghị “bỏ quality tag” của 1.2 sang Base.
- **Không mang renderer/ComfyUI vào DB.** Các kết luận về settings chỉ nằm trong tài liệu prompt; DB vẫn kết thúc ở prompt text.
- **Không tự động convert prompt cũ.** Prompt legacy MOSS/natural-language vẫn chỉ đọc; muốn dùng tag block phải viết lại từ ShotSpec và QA lại.

## Việc đã cập nhật trong repo

- `docs/novel2anima/ANIMA_TAG_PROMPT.md`: hợp đồng canonical.
- `skills/novel2anima-anima-prompt/SKILL.md`: hướng dẫn viết prompt.
- `tools/novel2anima/validate_anima_prompt.py`: kiểm tra mới.
- `database/src/n2m_continuity.py`: tag Bible không được chứa ngoặc chưa escape.
- `examples/`, `tests/`, các pipeline prompt mẫu: đồng bộ cú pháp escape và style.
