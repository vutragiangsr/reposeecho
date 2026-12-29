# reposeecho

Xem trên máy: bấm đúp **preview.command**. Lần đầu cần có mạng để tải công cụ.

## Đăng ghi chú từ Study Notes
Trong app: **📤 Export → Web page (.html)**. Bỏ file vào `notes/`. Tên môn, tiêu đề và ngày được lấy tự động.

## Viết bài
Bấm đúp **write.command**. Trang viết bài mở trong trình duyệt: đặt tên, viết, kéo ảnh vào (nhận cả HEIC của iPhone), **Xem trước**, rồi **Đăng**.
Bài tự lưu trên máy dưới dạng nháp cho tới khi bạn bấm Đăng. Bản nháp không lên GitHub; thêm bài bằng tay thì dùng `git add -f posts/ten-bai`. Viết xong thì đóng cửa sổ Terminal.
**Ghi chú bài học:** trong Study Notes chọn **📤 Export → Web page**, rồi kéo file `.html` vào trang viết bài. HTML từ nơi khác cũng được.
**Lời nhắn:** duyệt, trả lời, xoá ngay trong trang viết bài. Lần đầu cần dán khoá, trang sẽ hướng dẫn.
**Cài đặt trang** (cuối cột trái): đổi tên trang, ảnh bìa, kiểu chữ, độ bo góc, chuyên mục và trang Who?.
Ngày của bài chọn tuỳ ý, kể cả trong quá khứ. Bài được xếp theo ngày này, trừ khi bạn tự sắp ở mục **Sắp xếp bài** (kéo thả, rồi bấm **Đăng thay đổi**). Nhóm các khoá và lời giới thiệu dưới tên mỗi môn cũng ở đó.
**Hashtag:** ô Hashtag có ở cả bài viết và ghi chú. Bấm vào một thẻ trên trang sẽ ra mọi bài cùng thẻ.
Nếu GitHub Desktop tự mở sau khi bấm Đăng, bấm **Push origin** để hoàn tất.
Bài đã xoá nằm trong thư mục ẩn `.trash`.

## Viết bài bằng tay
Tạo một thư mục trong `posts/`. Tên thư mục là địa chỉ của bài, viết không dấu, ví dụ `posts/ngay-mua/`:

- `vi.md` là bản tiếng Việt, `en.md` là bản tiếng Anh. Chỉ có một bản cũng được.
- Ảnh (JPG, PNG) để cùng thư mục. Mỗi lần chạy `preview.command`, vị trí chụp trong ảnh JPG ở đây bị xoá. Luôn chạy nó trước khi đưa lên GitHub.

```
---
title: Tên bài
date: 2026-12-29
category: thoughts
tags: [mưa, Đài-Loan]
cover: anh-bia.jpg
draft: true
---
Nội dung. ![mô tả ảnh](anh-khac.jpg)
```

Xoá dòng `draft` khi muốn đăng. `category` là một trong các mục ở `site.yaml`.

## Lượt đọc, thích, lời nhắn
Dữ liệu nằm trong một Google Sheet của bạn. Cài một lần:

1. Mở https://sheets.new, đặt tên bảng, rồi vào **Extensions → Apps Script**.
2. Xoá hết chữ có sẵn, dán toàn bộ `sheet/Code.gs` vào, bấm lưu.
3. Chọn hàm `setup`, bấm **Run** và cho phép.
4. **Deploy → New deployment → Web app**. *Execute as*: **Me**. *Who has access*: **Anyone**. Bấm **Deploy**.
5. Chép địa chỉ kết thúc bằng `/exec` vào dòng `api` trong `site.yaml`.

Duyệt lời nhắn: mở tab `thoughts`, tick ô `show`. Trả lời: gõ vào cột `reply` cùng dòng. Bỏ tick hoặc xoá dòng thì lời nhắn biến mất khỏi trang.
Người viết có thể để lại email để được báo khi bạn trả lời: mỗi lời nhắn một thư, gửi khi lời nhắn đã duyệt và có trả lời, xong thì địa chỉ tự xoá khỏi bảng. Thư đi từ Gmail của tài khoản chủ bảng nên người nhận thấy địa chỉ đó.
Khi `sheet/Code.gs` thay đổi: dán lại vào Apps Script, rồi **Deploy → Manage deployments → ✏️ → Version: New version → Deploy**. Địa chỉ giữ nguyên.
Để trang không đếm lượt của chính bạn: trang viết bài → **Cài đặt trang** → **Không tính trình duyệt này**, làm một lần trên mỗi trình duyệt.
Tên thư mục bài viết là khoá của số liệu, nên đổi tên thư mục thì số đếm bắt đầu lại từ 0.

## Sửa trang
- Tên trang, lời giới thiệu, chuyên mục: `site.yaml`
- Trang Về mình: `pages/`
- Ảnh bìa ngang: thay `banner.jpg` (nên rộng từ 2000px). Xoá file thì trang không có ảnh bìa.
- Màu và bố cục: `theme/style.css`

`out/` là kết quả, bị xoá và tạo lại mỗi lần chạy, nên đừng sửa trong đó.
