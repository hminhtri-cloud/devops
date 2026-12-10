# BÁO CÁO THỰC HÀNH 01

## Dùng Terraform và CloudFormation để quản lý và triển khai hạ tầng AWS

TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN

KHOA MẠNG MÁY TÍNH VÀ TRUYỀN THÔNG

Môn học: Công nghệ DevOps và Ứng dụng — NT548

Giảng viên hướng dẫn: ThS. Lê Anh Tuấn

Lớp: [Điền mã lớp]

Nhóm: [Điền số nhóm]

Ngày thực hiện: 09/12/2026

Link GitHub: [Điền URL repository thực tế sau khi push]

### Thành viên thực hiện

| STT | Họ và tên | MSSV | Điểm tự đánh giá |
|---|---|---|---|
| 1 | [Điền] | [Điền] | [Điền] |
| 2 | [Điền nếu có] | [Điền] | [Điền] |
| 3 | [Điền nếu có] | [Điền] | [Điền] |

### Đánh giá khác

| Nội dung | Thông tin |
|---|---|
| Tổng thời gian thực hiện | [Điền theo thời gian thực tế của nhóm] |
| Phân chia công việc | [Điền người phụ trách Terraform, CloudFormation, test và báo cáo] |
| Khó khăn | us-east-1 hết quota VPC; SCP Academy deny GetBucketObjectLockConfiguration; timeout terminal khi tạo EC2 |
| Cách xử lý | Chuyển sang us-west-2; truyền bucket ngoài qua biến; import đúng 2 EC2 đã tạo vào state; kiểm thử lại thành công |

## B. BÁO CÁO CHI TIẾT

### 1. Mục tiêu và phạm vi

Bài thực hành xây dựng hạ tầng AWS theo Infrastructure as Code bằng hai công cụ Terraform và CloudFormation. Hạ tầng gồm VPC, public/private subnet, Internet Gateway, NAT Gateway, hai route table, hai EC2 và các Security Group kiểm soát SSH. Source được chia module và có test cases cho từng yêu cầu.

Trạng thái: đã hoàn thành source và triển khai cả hai bản tại us-west-2. Terraform đạt 23/23 kiểm tra thực tế; CloudFormation đạt 22/22, bao gồm SSH public/private và HTTPS private đi ra đúng NAT EIP. Có JSON kết quả trong docs/evidence/. Phần thông tin nhóm, URL GitHub và ảnh chụp Console cần người học bổ sung trước khi nộp.

### 2. Thiết kế hạ tầng

| Thành phần | Cấu hình |
|---|---|
| Region | us-west-2 (Oregon, AWS Academy) |
| VPC | 10.0.0.0/16, bật DNS support và DNS hostnames |
| Public subnet | 10.0.1.0/24, tự gán public IP |
| Private subnet | 10.0.2.0/24, không tự gán public IP |
| Public route | 0.0.0.0/0 qua Internet Gateway |
| Private route | 0.0.0.0/0 qua NAT Gateway |
| NAT Gateway | Public NAT, nằm trong public subnet, có Elastic IP |
| Public EC2 | Amazon Linux 2023 x86_64, t3.micro, có public IPv4 |
| Private EC2 | Amazon Linux 2023 x86_64, t3.micro, chỉ private IPv4 |
| SSH | Dùng OpenSSH public key import; private key giữ trên máy quản trị |
| Bảo vệ EC2 | IMDSv2 required, EBS gp3 encrypted, CPU credits standard |

Mô hình chọn một Availability Zone để tối giản chi phí thực hành. Hai subnet cùng AZ để tránh lưu lượng NAT liên AZ. Thiết kế chưa cung cấp dự phòng đa AZ; nếu áp dụng production cần xem xét nhiều AZ và NAT phù hợp.

Luồng SSH: máy quản trị → public IPv4 của bastion → private IPv4 của Private EC2. Bastion kết nối bằng địa chỉ private tới Private EC2 nên Security Group nguồn được kiểm tra bằng tham chiếu Public SG. Không cần sao chép private key lên bastion.

Luồng Internet từ private: Private EC2 → Private Route Table → NAT Gateway → Public Route Table → Internet Gateway → Internet. Phản hồi đi về theo trạng thái kết nối; NAT không cung cấp inbound SSH trực tiếp vào private host.

### 3. Triển khai bằng Terraform

Root module nằm ở terraform/. Provider AWS dùng region được cấu hình qua biến; phiên kiểm tra khóa AWS provider 6.75.0 trong .terraform.lock.hcl. AMI không hardcode theo region mà lấy từ SSM public parameter của Amazon Linux 2023.

| Module | Đầu vào chính | Tài nguyên và đầu ra |
|---|---|---|
| network | name, availability_zone | VPC, 2 subnet, IGW, EIP, NAT, 2 route table, 2 default route, 2 association; xuất các ID |
| security | name, vpc_id, admin_cidr | Quản lý default SG và hai SG EC2; xuất public_sg_id/private_sg_id |
| compute | AMI, instance type, key công khai, subnet IDs và SG IDs | Import Key Pair, tạo 2 EC2; xuất IDs và IP |

Root truyền đầu ra module network sang security/compute, rồi truyền SG IDs sang compute. Compute phụ thuộc hoàn tất module network để tránh tạo máy trước khi đường mạng sẵn sàng. EIP phụ thuộc tạo VPC thành công để hạn chế tạo tài nguyên dở dang khi quota VPC đầy.

Nhóm mặc định của VPC được Terraform nhận quản lý bằng aws_default_security_group và không có rule ingress/egress. Hai EC2 chỉ dùng SG riêng.

Quy trình chạy từ thư mục lab1:

```bash
python3 scripts/prepare.py
terraform -chdir=terraform init
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out=lab1.tfplan
terraform -chdir=terraform apply lab1.tfplan
```

Chi tiết cấu hình biến, SSH, test và destroy nằm trong README.md. Private key, tfstate, plan và tfvars thực được loại khỏi Git bằng .gitignore. Public key có thể lưu trong Terraform state; private key không được đưa vào Terraform.

### 4. Triển khai bằng CloudFormation

CloudFormation dùng định dạng JSON chính thức. Root template cloudformation/main.json gọi ba nested stacks Network, Security và Compute. Các nested templates nằm trong cloudformation/templates/. Đây là cấu trúc module tái sử dụng tương ứng với Terraform.

Network xuất VPC ID và subnet IDs. Security nhận VPC ID, admin CIDR và xuất hai SG IDs. Compute nhận subnet/SG IDs, AMI, instance type và public key. Root tập hợp outputs để sử dụng chung bộ integration test với Terraform. Không hardcode ID tài nguyên từ lần triển khai khác.

Child templates được package lên S3 private bằng aws cloudformation package trước khi tạo stack. Bucket staging bật Block Public Access, SSE-S3 và versioning. Bucket không lưu private key hoặc AWS credentials.

Trong phiên thực tế đã dùng driver cloudformation/runner để upload đúng các JSON templates và gọi API CloudFormation tạo root stack. AWS CloudFormation tạo hạ tầng trong ba nested stacks; driver không định nghĩa EC2/VPC thay cho CloudFormation. README cũng có quy trình package/create bằng AWS CLI độc lập. Bucket được tạo ngoài runner để tránh SCP deny thao tác đọc object-lock configuration của provider.

VPC tự tạo default SG. CloudFormation xuất DefaultSecurityGroup của VPC và không gắn nhóm này vào hai EC2; khác Terraform, bản này không sửa rule mặc định. Hai SG riêng mới là cơ chế bảo vệ EC2. Không thêm custom resource Lambda yêu cầu tạo IAM role trong môi trường Academy chỉ để thay đổi default SG.

Quy trình package/create/wait và cleanup đầy đủ ở README. Root template đã qua AWS ValidateTemplate; kết quả yêu cầu capability flags CAPABILITY_NAMED_IAM và CAPABILITY_AUTO_EXPAND cho nested stacks. Templates không khai báo tài nguyên IAM.

### 5. Thiết lập bảo mật

| Nhóm / tài nguyên | Quy tắc |
|---|---|
| Public SG ingress | TCP 22 từ đúng public IPv4 /32 của máy quản trị |
| Private SG ingress | TCP 22 với SourceSecurityGroupId là Public SG |
| Public/Private SG egress | Cho phép outbound phục vụ Internet/SSH theo yêu cầu lab |
| Private EC2 | Không public IPv4, không gắn default SG |
| SSH private key | Chỉ ở .local/lab1 trên máy quản trị, quyền 0600 |
| EBS | Mã hóa root volume, tự xóa khi terminate |
| Metadata EC2 | HttpTokens required (IMDSv2) |

Biến admin_cidr của Terraform và tham số AdminCidr của CloudFormation chỉ chấp nhận IPv4 /32. Không dùng 0.0.0.0/0 cho SSH ingress. Nếu mạng máy quản trị đổi IP thì phải cập nhật CIDR trước khi kiểm tra SSH.

### 6. Test cases và tiêu chí đánh giá

Bộ tests/check_infra.py sử dụng boto3 đọc cấu hình thực tế và OpenSSH kiểm tra kết nối. Script dùng chung outputs cho cả Terraform và CloudFormation; không chỉ kiểm tra tên tài nguyên. Script chờ EC2 status checks, lưu JSON timestamp, trạng thái từng test và dữ liệu quan sát. Test có lỗi trả mã thoát khác 0.

| ID | Nội dung | Kết quả mong đợi | Trạng thái thực tế |
|---|---|---|---|
| TC01 | VPC | Available, đúng CIDR | PASS cả 2 bản |
| TC02 | Hai subnet | Đúng VPC/CIDR/public-IP setting | PASS cả 2 bản |
| TC03 | IGW | Attached đúng VPC | PASS cả 2 bản |
| TC04 | Default SG | Có trong VPC, không gắn EC2 | PASS cả 2 bản |
| TC05 | Public RT | Default route active tới IGW, association đúng | PASS cả 2 bản |
| TC06 | Private RT | Default route active tới NAT, association đúng | PASS cả 2 bản |
| TC07 | NAT | Available trong public subnet, có EIP | PASS cả 2 bản |
| TC08 | Hai EC2 | Running, status OK, đúng subnet/SG | PASS cả 2 bản |
| TC09 | Public SG | Chỉ SSH từ admin /32 | PASS cả 2 bản |
| TC10 | Private SG | Chỉ SSH từ Public SG | PASS cả 2 bản |
| TC11 | Public SSH | Đăng nhập thành công từ máy quản trị | PASS cả 2 bản |
| TC12 | Private SSH | Đăng nhập qua bastion thành công | PASS cả 2 bản |
| TC13 | Private Internet | HTTPS thành công, IP egress bằng NAT EIP | PASS cả 2 bản |
| TC14 | EC2 hardening | IMDSv2 bắt buộc, tất cả EBS encrypted | PASS cả 2 bản |

Lệnh test sau khi triển khai thành công và cài requirements vào venv:

```bash
.venv/bin/python tests/check_infra.py --terraform --ssh --output .local/terraform-tests.json
.venv/bin/python tests/check_infra.py --stack nt548-lab1-cfn --ssh --output .local/cloudformation-tests.json
```

Không dùng ping timeout tới địa chỉ private từ Internet làm bằng chứng duy nhất cho tính cách ly. Test đối chiếu không có public IP và rule SG chính xác, đồng thời xác nhận SSH qua bastion thành công. Các rule ingress IPv6/prefix-list ngoài dự kiến cũng khiến test SG thất bại.

### 7. Kết quả đã kiểm chứng

| Kiểm tra | Kết quả |
|---|---|
| AWS STS và SSM public parameter | Thành công, sử dụng role voclabs |
| Terraform init / fmt / validate | Thành công |
| Terraform plan | 22 add, 0 change, 0 destroy |
| Terraform apply | Thành công tại us-west-2, 22 tài nguyên được quản lý |
| Lần thử ban đầu us-east-1 | VpcLimitExceeded; đã dọn EIP tạo dở, chuyển region |
| Test offline contracts/security/routes | PASS 3/3 |
| AWS ValidateTemplate cả 3 child templates và root đã package | Thành công |
| cfn-lint / cfn-guard | Chưa chạy, công cụ chưa được cài |
| CloudFormation deploy | CREATE_COMPLETE, root nt548-lab1-cfn và 3 nested stacks |
| Terraform integration + SSH | 23/23 PASS lúc 16:28:06 UTC ngày 09/12/2026 |
| CloudFormation integration + SSH | 22/22 PASS lúc 16:29:57 UTC ngày 09/12/2026 |

Tại thời điểm ban đầu us-east-1 có 5 VPC thuộc các bài lab trước. Đã chuyển bài mới sang us-west-2 còn quota mà không xóa hoặc tái sử dụng tài nguyên cũ. Một lần công cụ terminal timeout sau khi EC2 đã tạo được xử lý bằng import đúng hai instance về state, tránh tạo máy trùng. Chi tiết sự cố và tài nguyên staging nằm trong docs/verification.md.

Terraform VPC: vpc-0b2da180f71e64b1f; Public EC2: 35.90.250.57; Private EC2: 10.0.2.192; private HTTPS trả về NAT EIP 32.190.22.199.

CloudFormation VPC: vpc-07bfcb65cf4b84f26; Public EC2: 35.94.58.98; Private EC2: 10.0.2.199; private HTTPS trả về NAT EIP 44.225.227.23.

ValidateTemplate không thay thế kiểm tra schema sâu bằng cfn-lint. Báo cáo chưa xác nhận compliance bằng cfn-guard. JSON integration test là minh chứng dữ liệu thực; cần bổ sung ảnh Console/Terminal để trình bày báo cáo.

### 8. Minh chứng và ảnh trình bày

1. [Chèn ảnh Terraform plan và apply hoàn tất]
2. [Chèn ảnh VPC, public/private subnet, IGW attachment]
3. [Chèn ảnh NAT Available và Elastic IP]
4. [Chèn ảnh public/private route table và subnet associations]
5. [Chèn ảnh ingress của hai Security Groups]
6. [Chèn ảnh EC2 Running và phân biệt public/private IPv4]
7. [Chèn ảnh SSH public và SSH private qua bastion]
8. [Chèn ảnh curl private trả về đúng NAT EIP]
9. [Chèn kết quả integration test Terraform]
10. [Chèn ảnh CloudFormation root/nested stacks CREATE_COMPLETE và kết quả integration test tương ứng]
11. [Chèn ảnh cleanup Terraform và CloudFormation]

Chỉ thay ô chèn bằng ảnh thực tế của lần triển khai. Lưu JSON kết quả test trước khi destroy. Không đưa credentials, session token hay nội dung private key vào hình minh chứng.

### 9. So sánh hai công cụ

| Tiêu chí | Terraform | CloudFormation |
|---|---|---|
| Ngôn ngữ | HCL | JSON/YAML |
| Module trong bài | Thư mục module network/security/compute | Nested stacks tương ứng |
| Quản lý trạng thái | Terraform state local | AWS quản lý stack state |
| Xem thay đổi | terraform plan | Change sets |
| Dọn hạ tầng | terraform destroy | Delete root stack |
| Xử lý default SG | Nhận quản lý và xóa rule mặc định | Xuất nhóm AWS tự tạo, không gắn vào EC2 |
| Phạm vi | Đa provider | AWS-native |

### 10. Kết luận và hướng hoàn tất

Đã triển khai và kiểm thử mô hình VPC/public-private subnet/IGW/NAT/EC2/SG thành công bằng cả Terraform và CloudFormation. Tổng cộng 45 kiểm tra integration/SSH/NAT đều PASS; ba test offline cũng PASS. Mã nguồn được chia module và có README tái lập quy trình.

Trước khi nộp cần điền thông tin nhóm, URL GitHub và chèn ảnh thực tế. Hạ tầng hiện được giữ để chụp minh chứng. Sau khi đủ minh chứng, chạy terraform -chdir=terraform destroy và terraform -chdir=cloudformation/runner destroy; dọn riêng hai bucket staging versioned theo README để hạn chế tiêu thụ budget Academy.

### 11. Tài liệu tham khảo

- Đề NT548-BaiTapThucHanh-01.pdf, trang 2–4.
- Terraform AWS provider: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- Terraform modules: https://developer.hashicorp.com/terraform/language/modules
- CloudFormation nested stacks: https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-nested-stacks.html
- Amazon VPC NAT gateways: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html
- EC2 security groups: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-security-groups.html
