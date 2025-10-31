# Facebook Token Flow (Python)

Chuyển đổi code PHP của bạn sang Python (Flask + requests). API nhận cookie Facebook và appid, chạy flow GraphQL để lấy access_token, sau đó đổi sang token theo app chỉ định thông qua `auth.getSessionforApp`.

## Cài đặt

- Yêu cầu Python 3.9+
- Cài dependencies:
  
  ```bash
  pip install -r requirements.txt
  ```

## Chạy ứng dụng

Ứng dụng hiện chỉ chạy ở chế độ HTTP server (đã bỏ chế độ CLI):

```bash
python app.py
```

- Biến môi trường tùy chọn:
  - HOST (mặc định: 0.0.0.0)
  - PORT (mặc định: 8000)

Ví dụ:

```bash
HOST=0.0.0.0 PORT=8000 python app.py
```

## Gọi API

- Endpoint: `POST /api/v1/token`
- Body: dạng form `application/x-www-form-urlencoded`
  - `cookie`: Chuỗi cookie dạng `k=v; a=b; ...` (yêu cầu chứa `c_user` và cookie hợp lệ khác như `xs`)
  - `appid`: App ID muốn đổi token sang

Ví dụ bằng curl (form-encoded):

```bash
curl -X POST http://localhost:8000/ \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "cookie=c_user=...; xs=...; datr=...;" \
  -d "appid=350685531728"
```

Ví dụ bằng Postman:
- Method: POST
- URL: `http://localhost:8000/`
- Body: `x-www-form-urlencoded`
  - Key: `cookie`, Value: `c_user=...; xs=...; datr=...;`
  - Key: `appid`, Value: ví dụ `350685531728`

Ví dụ bằng Python requests:

```python
import requests
resp = requests.post(
    "http://localhost:8000/",
    data={
        "cookie": "c_user=...; xs=...; datr=...;",
        "appid": "350685531728",
    },
    timeout=30,
)
print(resp.status_code)
print(resp.json())
```

Lưu ý:
- Hiện API không đọc JSON body. Hãy gửi dạng form như ví dụ.
- Các endpoint/flow của Facebook có thể thay đổi hoặc bị chặn (checkpoint, xác minh, CSRF, …). Nếu Facebook thay đổi markup, có thể cần cập nhật regex lấy `fb_dtsg` hoặc payload GraphQL.

## Bảng App ID và tiền tố token

| Tiền tố token | Mô tả                                         | Tên app                       | App ID |
|---|---|---|---|
| EAAAAU | Facebook Katana Android                | facebook_android            | 350685531728 |
| EAADo1 | Messenger Android                      | messenger_for_android       | 256002347743983 |
| EAAAAA | Facebook iPhone                        | facebook_iphone             | 6628568379 |
| EAADYP | Messenger iPhone                       | messenger_for_iphone        | 237759909591655 |
| (dev)  | Messenger iPhone Dev                   | messenger_for_iphone_dev    | 202805033077166 |
| EAAD6V7| Facebook Lite                          | facebook_lite               | 275254692598279 |
| EAAC2S | Messenger Lite                         | messenger_for_lite          | 200424423651082 |
| EAAGOf | Ads Manager Android                    | ads_manager_app_android     | 438142079694454 |
| EAAVBz | Ads Manager iOS                        | ads_manager_app_ios         | 1479723375646806 |
| EAACW5 | Page Facebook iOS                      | page_ios                    | 165907476854626 |
| EAABu2 | Page Facebook Android                  | page_android                | 121876164619130 |
| EAAQr1 | Page Facebook Windows                  | page_windows                | 1174099472704185 |
| EAAGNO | Business Manager                       | business_manager            | 436761779744620 |
| EAAHbH | Messenger Kids iOS                     | messenger_kids_ios          | 1348564698517390 |
| EAACng | Messenger House iOS                    | messenger_ios_house         | 184182168294603 |
| EAACeH | Facebook iPad                          | facebook_ipad               | 173847642670370 |
| (khác) | Instagram (tham khảo)                  | facebook_instagram          | 124024574287414 |

Ghi chú:
- Tiền tố token là phần đầu của access_token phổ biến với từng app/flow, dùng tham khảo để nhận diện loại token.
- `appid` bạn truyền vào API nên tương ứng với App ID ở bảng trên để đổi token sang đúng ứng dụng.

## Cấu trúc mã nguồn (ngắn gọn)
- `change_cookies_fb`: parse cookie chuỗi thành dict
- `get_fb_dtsg`: tải trang OAuth và trích `fb_dtsg`
- `run_flow`: gọi GraphQL flow, trích `access_token` từ fragment
- `change_token`: đổi token sang token của app được chỉ định, sau đó revoke token cũ
- Flask route `/`: nhận `cookie`, `appid`, trả JSON kết quả

## Gỡ lỗi thường gặp
- 400 "Thiếu tham số.": thiếu `cookie` hoặc `appid`
- 500 "Lỗi: Unable to fetch fb_dtsg token...": cookie không hợp lệ / bị checkpoint / Facebook thay đổi markup
- 500 "Lỗi: Unable to fetch access token.": flow GraphQL không trả về `uri` mong đợi
- 500 "Lỗi: Unable to change token...": API đổi token không trả về `access_token`

## Bảo mật
- Không log cookie/ token trong môi trường production
- Dùng HTTPS khi triển khai public
- Xem xét đặt rate-limit/ auth cho endpoint
