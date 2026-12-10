# Các ngoại lệ Checkov của câu 1

Checkov quét toàn bộ thư mục `terraform/`, không dùng `--soft-fail`, không tắt một danh sách check toàn cục. Mỗi ngoại lệ được khai báo tại resource liên quan bằng `#checkov:skip=...:lý do` và xuất hiện trong `reports/checkov.json`.

| Check | Số resource | Lý do và biện pháp bù |
|---|---:|---|
| CKV_AWS_130 | 1 | Public subnet là yêu cầu đề để có bastion và public NAT; private subnet vẫn không tự gán public IP. |
| CKV_AWS_88 | 1 | Chỉ bastion được gán public IP; SSH ingress bị giới hạn ở IPv4 quản trị /32. |
| CKV2_AWS_41 | 2 | EC2 chỉ dùng SSH, không thực hiện AWS API nên không cần credentials trong máy; Academy không cho tạo instance-profile role mới. |
| CKV2_AWS_11 | 1 | VPC Flow Logs cần role/policy mà quyền Academy hiện không cho tạo. Đây là khoảng trống observability thực, không phải false positive. Khi môi trường cho phép phải bổ sung Flow Logs và bỏ ngoại lệ. |
| CKV2_AWS_5 | 2 | Checkov không nối được SG-to-instance qua sibling modules trong source này. `tests/test_contracts.py` đối chiếu root truyền đúng SG ID và từng EC2 gắn đúng biến SG. Không dùng ngoại lệ này để cho phép SG không gắn tài nguyên. |

Tổng: **7 skipped resource-check pairs**, 35 PASS, 0 FAIL, 0 parsing errors trong phiên đã kiểm tra. Không mô tả kết quả là “không có ngoại lệ” hoặc “đạt mọi chuẩn bảo mật”.

Các thay đổi đã sửa trực tiếp thay vì bỏ qua: IMDSv2 bắt buộc; EBS encrypted; bật detailed monitoring/EBS optimization; default SG không có rule; chỉ HTTPS egress ra Internet và TCP22 từ bastion vào private subnet; pin AZ; private host không public IP.

Fixture cố tình sai tại `tests/fixtures/insecure.tf` nằm ngoài thư mục triển khai. Kiểm thử âm xác nhận Checkov trả exit code 1 và bắt CKV_AWS_24 khi SSH mở `0.0.0.0/0`. JSON minh chứng tại `reports/checkov-negative.json`.

CI sử dụng credentials tạm thời Academy ở GitHub Secrets, đủ cả session token. Workflow không cung cấp credentials cho pull request. State nằm trên S3 private có versioning/encryption, khóa bằng native S3 lockfile; không lưu tfstate hoặc plan thành GitHub artifact.
