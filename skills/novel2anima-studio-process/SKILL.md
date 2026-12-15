---
name: novel2anima-studio-process
description: "V6: quản lý chốt Story, approval theo revision/hash, status nhiều Story, review và prompt export; không tạo ảnh hoặc kết nối ComfyUI."
---
# Novel2Anima — Studio Process V6

## Mục tiêu

Là **process checker**, không thay kỹ năng sáng tác. Người dùng và AI đối thoại nhiều vòng để chốt toàn Story rồi người dùng xác nhận **từng stage** `STORY → RESEARCH_VISUAL → STORYBOARD → PROMPTS → export`. Người dùng tự render và phản hồi bằng mô tả văn bản. **Không tự duyệt thay người dùng.**

## Hợp đồng bắt buộc

Đọc `docs/novel2anima/STUDIO_V6.md` và `docs/novel2anima/CONTENT_POLICY.md`. Sử dụng `database/src/n2a_studio.py`; không dùng `save-plan` với `approval.status` làm thay xác nhận Stage. Chỉ chạy `decide-stage --user-confirmed` sau khi người dùng thật sự nói rõ duyệt/chốt artifact được trình bày; không tự tạo evidence phê duyệt từ suy đoán. Không tự chuyển stage.

- `submit-stage` cần review JSON với verdict PASS và bằng chứng rõ ràng, không ghi PASS cho QA chỉ chạy cú pháp.
- `status` và `list-stories` trả trạng thái từng Story, revision, stage tiếp theo; `STALE` buộc review/duyệt lại.
- Không thay đổi artifact đã duyệt; tạo version mới và chỉ invalidate downstream dựa trên dependency thực tế.
- `export` chỉ khi stage PROMPTS đã duyệt theo hash/revision, lấy đúng seal, prompt IDs và QA được pin.
- Khi user báo lỗi trang N: `report-feedback`, đối chiếu Story/Bible/Storyboard/Prompt, đề xuất diff và sửa tại tầng phù hợp; `resolve-feedback` không tự cấp approval mới.

## Không làm

Không quản lý ComfyUI, video, ảnh, candidate, GPU, seed, CFG, scheduler render hay LoRA. Không tách Album/Comic thành hai engine; Casting chỉ dùng NON_BLIND. Không đặt policy nội dung mới ngoài `CONTENT_POLICY.md`.

## Album pipeline (bắt buộc từ nay)

Không tạo script Python tạm cho từng album. Dùng `database/src/n2a_album.py` với manifest `sources/<album>/album.json`, `shots.data.json`, `qa_rules.json`:
- `shots`, `qa`, `seal` có `--dry-run` trước khi ghi DB.
- `board` mặc định chỉ ghi draft; chỉ lưu khi có `--evidence` + `--user-confirmed`.
- Gate `submit`/`approve --user-confirmed` vẫn tách riêng.
- Nếu cần thao tác mới, bổ sung vào `n2a_album.py` hoặc module `database/src`, không tạo file rời.
- Chi tiết: `docs/novel2anima/ALBUM_PIPELINE.md`.

### Vận hành revision (bắt buộc)

Đọc **"Vận hành & khôi phục"** trong `docs/novel2anima/ALBUM_PIPELINE.md`.

- Artifact append-only: sau khi `seal`, đổi nội dung phải tạo revision board mới trước khi submit lại STORYBOARD/PROMPTS.
- `DECISION_ALREADY_RECORDED_SUBMIT_NEW_REVISION`: stage đã có decision ở revision đó — tăng revision rồi mới submit.
- `Storyboard seal not found` khi submit PROMPTS: board revision hiện hành chưa được seal; chạy `board` → `shots` → `qa` → `seal` rồi duyệt lại STORYBOARD.
- `STUDIO_PROMPTS_APPROVAL_REQUIRED` / `PROMPTS_APPROVAL_REQUIRED_OR_STALE` khi export: PROMPTS chưa APPROVED ở revision hiện hành; `status` cho biết stage nào `STALE`.
- `database is locked`: GUI/derive đang ghi DB; retry, không kill tiến trình người dùng.
