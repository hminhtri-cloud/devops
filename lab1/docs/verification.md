# Kết quả kiểm tra thực tế — 09/12/2026

**Đã triển khai cả Terraform và CloudFormation tại `us-west-2`, AWS Academy.**

| Kiểm tra | Kết quả |
|---|---|
| AWS STS GetCallerIdentity | Thành công, role `voclabs` |
| Terraform init/fmt/validate/plan | Thành công, AWS provider 6.75.0, 22 tài nguyên |
| Terraform triển khai | Thành công; đã nhận quản lý lại 2 EC2 sau timeout công cụ terminal |
| CloudFormation root và nested stacks | CREATE_COMPLETE, root `nt548-lab1-cfn` |
| Terraform integration + SSH + private HTTPS/NAT | **23/23 PASS**, 2026-12-09T16:28:06Z |
| CloudFormation integration + SSH + private HTTPS/NAT | **22/22 PASS**, 2026-12-09T16:29:57Z |
| Offline CloudFormation contract/security/route tests | **3/3 PASS** |
| Plan cuối cho Terraform và CloudFormation runner | **No changes**, cả hai khớp cấu hình sau khi phục hồi state |
| SSH config ProxyJump tạo sẵn | Đã đăng nhập private host thành công bằng cả hai file config |
| AWS ValidateTemplate | Thành công cả 3 child và root đã package (kiểm tra ở us-east-1) |
| Word | Đã tạo DOCX và kiểm tra OOXML; macOS textutil nhận dạng được nội dung |
| cfn-lint | Chưa chạy, máy chưa cài công cụ |
| cfn-guard | Chưa chạy, máy chưa cài công cụ/binding; chưa đánh giá compliance bằng Guard |

JSON minh chứng thực tế lưu trong [evidence/](evidence/). Số test Terraform nhiều hơn một vì kiểm tra thêm default SG đã xóa toàn bộ rules. Không suy luận kết quả Guard/cfn-lint từ ValidateTemplate hoặc integration test.

## Tài nguyên đang hoạt động để chụp minh chứng

| Thành phần | Terraform | CloudFormation |
|---|---|---|
| Region | us-west-2 | us-west-2 |
| VPC | vpc-0b2da180f71e64b1f | vpc-07bfcb65cf4b84f26 |
| Public EC2 | i-056b2134fa1a7fa1d | i-02558266a1ef8e20e |
| Public IP | 35.90.250.57 | 35.94.58.98 |
| Private EC2 | i-0310fa90bd5b6aa6e | i-0c04341b8efbf513f |
| Private IP | 10.0.2.192 | 10.0.2.199 |
| NAT Gateway | nat-0a699611e46e36e4d | nat-0f67e4082195cf502 |
| NAT EIP / private HTTPS egress | 32.190.22.199 | 44.225.227.23 |

Hai VPC có cùng CIDR nhưng độc lập, không peering; SSH configs dùng ProxyJump riêng cho từng VPC.

SSH private key chỉ ở `.local/lab1`, không đưa lên GitHub. Hai NAT và bốn EC2 hiện được giữ để người học chụp ảnh/demo. Chúng tiếp tục tiêu thụ budget Academy cho đến khi destroy/terminate. Lệnh cleanup đúng theo trạng thái hiện tại:

```bash
terraform -chdir=terraform destroy
terraform -chdir=cloudformation/runner destroy
```

Runner thứ hai xóa root stack và các tài nguyên stack, template objects và bucket settings; **không xóa bucket** do bucket được tạo bên ngoài runner để tránh quyền SCP bị deny. Dọn bucket bằng S3 Console (Empty cả versions rồi Delete) khi không còn stack sử dụng.

Buckets staging của bài:

- `nt548-lab1-cfn-884159967574-20261209` ở us-east-1: 4 templates phục vụ ValidateTemplate ban đầu.
- `nt548-lab1-cfn-152f354f2dde37c469b30bf967` ở us-west-2: 3 nested templates đang phục vụ stack.
- Cả hai bật Block Public Access, SSE-S3, versioning; không chứa private key/credentials.

## Sự cố và cách xử lý đã thực hiện

1. **VpcLimitExceeded ở us-east-1:** region này đã có 5 VPC của bài lab khác. Không xóa tài nguyên cũ. Đã giải phóng EIP do lần apply thất bại tạo ra; chuyển bài mới sang us-west-2 có slot trống và truy cập được AMI.
2. **Terminal timeout trong lần apply us-west-2:** AWS đã tạo hai EC2 nhưng Terraform chưa ghi chúng vào state trước khi công cụ dừng. Đã đối chiếu tag/SG/subnet/KeyPair, import đúng hai EC2 bằng import blocks, apply lại rồi bỏ import blocks. Không tạo máy trùng.
3. **SCP deny s3:GetBucketObjectLockConfiguration:** provider không hoàn tất refresh resource bucket vừa tạo. Đã bỏ bucket này khỏi Terraform state của runner (không xóa bucket), truyền tên bucket qua biến; runner chỉ quản lý các settings và objects được phép.
4. **CloudFormation triển khai:** runner package đúng các JSON templates và gọi CloudFormation tạo root; AWS CloudFormation thực sự tạo network/security/compute qua ba nested stacks. Bộ test đọc bằng DescribeStacks/EC2 và kiểm tra SSH thực tế, không chỉ kiểm tra wrapper.

## Việc còn lại trước khi nộp

1. Mở Console tại **Oregon — us-west-2**, chụp các tài nguyên đang chạy theo danh sách README.
2. Điền tên nhóm/MSSV/lớp/phân công và thời gian thực tế trong `docs/report.md`.
3. Tạo/push repository GitHub rồi điền URL thực tế; hiện chưa có URL repository.
4. Sinh lại Word bằng `python3 scripts/build_report.py`, chèn ảnh cuối cùng trong Word.
5. Cleanup sau khi đủ minh chứng.
