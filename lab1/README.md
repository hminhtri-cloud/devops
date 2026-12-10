# NT548 — Bài thực hành 01

**Dùng Terraform và CloudFormation để quản lý và triển khai hạ tầng AWS.**

## Trạng thái hiện tại

**Đã triển khai thực tế cả hai bản ở `us-west-2` (Oregon): Terraform 23/23 PASS, CloudFormation 22/22 PASS**, gồm SSH public, SSH private qua bastion và HTTPS từ private trả về đúng NAT EIP. 3 test offline PASS; cả 4 template đã qua AWS `ValidateTemplate`.

Ban đầu `us-east-1` hết quota VPC nên đã chuyển bài mới sang `us-west-2`; không xóa tài nguyên lab cũ. Xem [minh chứng thực tế](docs/verification.md) và [JSON kết quả](docs/evidence/).

Hai NAT Gateway và bốn EC2 đang chạy để bạn chụp ảnh/demo. **Cleanup sau khi lưu minh chứng** bằng `terraform -chdir=terraform destroy` và `terraform -chdir=cloudformation/runner destroy`. Hai bucket staging cần dọn riêng theo verification.md.

## 1. Kiến trúc

```text
Máy quản trị (public IPv4 /32)
             | SSH 22
Internet -- Internet Gateway
             |
VPC 10.0.0.0/16 (một Availability Zone)
  |
  +-- Public subnet 10.0.1.0/24
  |     +-- Public EC2 (bastion, public IPv4)
  |     +-- NAT Gateway + Elastic IP
  |     Route: 0.0.0.0/0 -> IGW
  |
  +-- Private subnet 10.0.2.0/24
        +-- Private EC2 (không public IPv4)
        Route: 0.0.0.0/0 -> NAT

SSH: máy quản trị -> bastion -> private EC2
HTTPS từ private: private EC2 -> NAT -> IGW -> Internet
```

SG public chỉ cho phép TCP 22 từ `AdminCidr /32`. SG private chỉ cho phép TCP 22 từ SG public. Cả hai SG cho phép outbound để phục vụ Internet/SSH; SG là stateful. Không mở ingress Internet toàn bộ. NAT hỗ trợ kết nối đi ra, không cho phép Internet chủ động SSH vào private EC2.

EC2 dùng Amazon Linux 2023 x86_64 lấy qua SSM public parameter, `t3.micro`, EBS gp3 mã hóa, IMDSv2 bắt buộc, CPU credits standard. Không tạo IAM role, phù hợp giới hạn thường gặp của Academy. Một AZ/một NAT là thiết kế tiết kiệm cho lab, chưa có HA production.

**Default SG:** AWS tự tạo khi tạo VPC. Terraform nhận quản lý và xóa rule mặc định bằng `aws_default_security_group`. CloudFormation xuất ID nhóm mặc định, giữ rule do AWS tạo và không gắn nó vào EC2. CloudFormation thuần không có resource sửa trực tiếp toàn bộ rule của default SG; không thêm Lambda custom resource/IAM chỉ để làm việc này. Hai bản đều gắn đúng SG riêng cho EC2.

## 2. Cấu trúc source

```text
terraform/                 Root gọi ba module, outputs chung cho test
  modules/network/         VPC, subnets, IGW, EIP, NAT, routes, associations
  modules/security/        Default SG (Terraform), public/private SG và rules
  modules/compute/         Import public key và hai EC2
cloudformation/
  main.json                Root nested-stack orchestration
  templates/network.json   Module mạng
  templates/security.json  Module bảo mật
  templates/compute.json   Module EC2
  runner/                  Driver đã dùng để package/upload và tạo CloudFormation stack
scripts/prepare.py         Sinh SSH key local, cấu hình Terraform/CFN
scripts/package_cfn.py     Package offline với URL S3 khi đã upload child templates
scripts/ssh_config.py      Tạo SSH config hai hop dùng cùng private key local
scripts/build_report.py    Tạo Word từ docs/report.md, không cần thư viện ngoài
scripts/publish_evidence.py Xuất kết quả test thực tế và outputs để nộp kèm source
tests/test_templates.py    Kiểm tra hợp đồng nested stack và bất biến bảo mật
tests/check_infra.py       Test đọc AWS và SSH dùng chung cho hai cách triển khai
docs/report.md             Báo cáo có thể chỉnh sửa
docs/BaoCao-Lab1.docx       Bản Word sinh từ Markdown
docs/verification.md       Kết quả kiểm chứng thực tế, blocker và tài nguyên staging
.local/                    Private key, cấu hình và kết quả local; gitignored
```

CloudFormation hỗ trợ JSON và YAML; bài này dùng **JSON chuẩn AWS**, không cần đổi đuôi sang YAML. Nested stacks là cách chia module tương ứng ba module Terraform.

## 3. Chuẩn bị

Yêu cầu: Terraform >=1.7,<2, AWS CLI v2, Python >=3.10, OpenSSH. Đã kiểm tra trên macOS arm64. Dùng profile mặc định hoặc `export AWS_PROFILE=ten-profile` cho CLI/Terraform; truyền `--profile` tương ứng cho integration test.

1. AWS Academy -> Start Lab -> AWS Details: chép đủ ba trường vào profile trong `~/.aws/credentials`. Khi token hết hạn, cập nhật lại ba trường; không đưa credentials vào source.
2. Kiểm tra tài khoản; bài hoàn chỉnh này sử dụng us-west-2:

```bash
aws sts get-caller-identity
aws configure get region
export AWS_DEFAULT_REGION=us-west-2
```

3. Từ thư mục gốc `lab1`, chạy:

```bash
python3 scripts/prepare.py
```

Script phát hiện public IPv4, tạo `.local/lab1` và `.local/lab1.pub`, ghi `terraform/terraform.tfvars` nếu chưa có và tạo `.local/cfn-parameters.json`. Chỉ public key được import vào AWS. Có thể chỉ định IP: `python3 scripts/prepare.py --ip 203.0.113.10` (thay bằng IP thật).

Nếu IP Internet thay đổi, cập nhật `admin_cidr` trong tfvars; chạy lại prepare để cập nhật CFN parameters. Script giữ tfvars có sẵn để tránh ghi đè tùy chỉnh.

## 4. Terraform

Đứng tại thư mục gốc `lab1`. Cấu hình mặc định sử dụng us-west-2; phiên hiện tại đã deploy nên apply lại chỉ nên có thay đổi khi sửa source:

```bash
terraform -chdir=terraform init
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out=lab1.tfplan
terraform -chdir=terraform apply lab1.tfplan
terraform -chdir=terraform output -json lab > .local/tf-outputs.json
```

Plan ban đầu dự kiến **22 tài nguyên**. Khóa provider được lưu ở `terraform/.terraform.lock.hcl` và cần đưa lên GitHub. State, tfvars thật và plan không commit. Sau một lần apply thất bại hoặc thay đổi source, luôn tạo plan mới; không dùng plan cũ.

Tạo SSH config và truy cập:

```bash
python3 scripts/ssh_config.py .local/tf-outputs.json --name tf
ssh -F .local/ssh-tf.config lab1-tf-public
ssh -F .local/ssh-tf.config lab1-tf-private
```

Chạy từng lệnh SSH rồi `exit` để quay về máy Mac. Không chép private key lên bastion. SSH config đặt key cho cả hai hop, tránh lỗi ProxyJump không biết key ở hop đầu.

## 5. Test Terraform

Test offline không cần tài khoản hay thư viện ngoài:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Test thực tế cần boto3. Cài vào venv của project:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tests/check_infra.py --terraform --ssh --output .local/terraform-tests.json
```

Script chờ status checks EC2 (tối đa khoảng 10 phút), kiểm tra control plane và SSH. Với HTTPS từ private, IP trả về phải trùng EIP của NAT (không chỉ kiểm tra HTTP thành công). Exit code: 0=PASS toàn bộ test đã chạy; 1=có test FAIL; 2=bị chặn/lỗi cấu hình. Bỏ `--ssh` chỉ kiểm tra AWS control plane, không chứng minh truy cập SSH/Internet.

Chụp ảnh và lưu kết quả trước khi dọn Terraform. Khi quota ít, có thể làm tuần tự hai bản để chỉ dùng một slot VPC:

```bash
terraform -chdir=terraform destroy
terraform -chdir=terraform state list
```

`state list` phải trống sau destroy thành công. NAT xóa có thể mất vài phút. Giữ `.local/lab1` để dùng cho phần CloudFormation.

## 6. CloudFormation

### 6.0. Cách đã triển khai trong phiên này

Root stack `nt548-lab1-cfn` hiện **CREATE_COMPLETE** ở us-west-2, được tạo bằng driver `cloudformation/runner/`. Driver dùng Terraform chỉ để upload 3 templates và gọi API CloudFormation; VPC, NAT, SG và EC2 của bản này do **CloudFormation nested stacks** tạo và quản lý từ JSON templates. Đây là stack CloudFormation thật, xem được trong Console.

Driver được dùng để chạy toàn bộ quy trình bằng IaC. Bucket truyền qua biến vì Academy SCP deny `GetBucketObjectLockConfiguration` mà resource bucket của AWS provider tự đọc. Bucket phải được tạo trước và cùng region; file tfvars thật đã có ở máy này (gitignored). Khi clone, copy `terraform.tfvars.example`, thay tên bucket riêng.

```bash
terraform -chdir=cloudformation/runner init
terraform -chdir=cloudformation/runner validate
terraform -chdir=cloudformation/runner plan
terraform -chdir=cloudformation/runner apply
terraform -chdir=cloudformation/runner output -json lab > .local/cfn-outputs.json
```

**Với stack hiện tại, cập nhật/dọn bằng runner này.** Sau khi chụp minh chứng:

```bash
terraform -chdir=cloudformation/runner destroy
```

Runner xóa root stack (kèm nested resources), objects và bucket settings, không xóa bucket tạo bên ngoài. Giữ state runner local đến khi cleanup xong. Các bước CLI bên dưới dành cho triển khai mới bằng AWS CLI sau khi đã dọn stack cùng tên; không tạo trùng hoặc để hai công cụ cùng quản lý stack.

### 6.1. Bucket chứa nested templates

Phiên làm bài hiện tại đã có bucket staging sau (chi tiết trong verification.md):

```bash
export AWS_DEFAULT_REGION=us-west-2
export BUCKET=nt548-lab1-cfn-152f354f2dde37c469b30bf967
```

Khi clone bằng tài khoản khác, thay bằng bucket riêng cùng region. Ví dụ tạo bucket mới tại us-west-2 (tên phải duy nhất toàn cầu):

```bash
export BUCKET="nt548-lab1-cfn-$(aws sts get-caller-identity --query Account --output text)-$(date +%s)"
aws s3api create-bucket --bucket "$BUCKET" --region us-west-2 --create-bucket-configuration LocationConstraint=us-west-2
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration '{"BlockPublicAcls":true,"IgnorePublicAcls":true,"BlockPublicPolicy":true,"RestrictPublicBuckets":true}'
aws s3api put-bucket-encryption --bucket "$BUCKET" --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
```

Không chạy create-bucket nếu dùng bucket staging đã có. Bucket chỉ chứa templates công khai về mặt nội dung; giữ bucket private. Không upload `.local` hoặc cả thư mục project.

### 6.2. Package, validate và deploy

```bash
aws cloudformation package \
  --template-file cloudformation/main.json \
  --s3-bucket "$BUCKET" \
  --s3-prefix lab1-packaged \
  --output-template-file cloudformation/packaged.json \
  --use-json

aws cloudformation validate-template \
  --template-body file://cloudformation/packaged.json

aws cloudformation create-stack \
  --stack-name nt548-lab1-cfn \
  --template-body file://cloudformation/packaged.json \
  --parameters file://.local/cfn-parameters.json \
  --capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
  --tags Key=Project,Value=nt548-lab1-cfn Key=Course,Value=NT548

aws cloudformation wait stack-create-complete --stack-name nt548-lab1-cfn

aws cloudformation describe-stacks --stack-name nt548-lab1-cfn \
  --query 'Stacks[0].Outputs' --output json > .local/cfn-outputs.json
```

Hai capability flags đáp ứng kết quả ValidateTemplate của root nested-stack; templates không khai báo IAM resources. Chờ CREATE_COMPLETE trước khi test. Nếu tạo stack lỗi, đọc Events trên Console để sửa nguyên nhân; không lặp create-stack cùng tên khi còn stack ROLLBACK_COMPLETE. Xóa stack thất bại đã xác nhận rồi mới tạo lại. Khi cập nhật stack thành công trước đó, dùng change set/update-stack thay vì create-stack.

Có thể chạy thêm `cfn-lint cloudformation/main.json cloudformation/templates/*.json` nếu đã cài cfn-lint. Trong phiên hiện tại chưa cài cfn-lint/cfn-guard; ValidateTemplate và test offline không thay thế các lớp kiểm tra đó.

### 6.3. Test và SSH

```bash
.venv/bin/python tests/check_infra.py \
  --stack nt548-lab1-cfn --ssh --output .local/cloudformation-tests.json

python3 scripts/ssh_config.py .local/cfn-outputs.json --name cfn
ssh -F .local/ssh-cfn.config lab1-cfn-private
```

Nếu triển khai bằng quy trình CLI, sau khi lưu kết quả/ảnh, xóa **root stack** (AWS tự xóa nested stacks theo phụ thuộc). Stack hiện tại do runner quản lý nên dùng lệnh destroy ở mục 6.0:

```bash
aws cloudformation delete-stack --stack-name nt548-lab1-cfn
aws cloudformation wait stack-delete-complete --stack-name nt548-lab1-cfn
```

Không xóa từng nested stack bằng tay khi root còn quản lý. Bucket staging nằm ngoài stack. Sau khi xóa stack, muốn dọn bucket versioned thì vào S3 Console -> chọn đúng bucket -> Empty (cả versions/delete markers) -> Delete. `aws s3 rb --force` đơn thuần không dọn hết versions.

## 7. Danh sách test theo yêu cầu chấm điểm

| ID | Dịch vụ / yêu cầu | Tiêu chí PASS | Cách kiểm tra |
|---|---|---|---|
| TC01 | VPC (3đ cùng subnet/IGW/default SG) | Available, 10.0.0.0/16 | describe_vpcs |
| TC02 | Public/private subnet | Đúng CIDR, VPC; private không auto public IP | describe_subnets |
| TC03 | Internet Gateway | Attached vào VPC | describe_internet_gateways |
| TC04 | Default SG | Có nhóm default thuộc VPC; không gắn EC2 | describe_security_groups + instances |
| TC05 | Public route table (2đ cùng private RT) | Default route active -> đúng IGW; association đúng | describe_route_tables |
| TC06 | Private route table | Default route active -> đúng NAT; association đúng | describe_route_tables |
| TC07 | NAT (1đ) | Available, public subnet, có EIP | describe_nat_gateways |
| TC08 | EC2 (2đ) | Running, status checks OK, đúng subnet và SG | describe_instances/status |
| TC09 | Public SG (2đ cùng private SG) | Chỉ TCP 22 từ admin /32 | describe_security_groups |
| TC10 | Private SG | Chỉ TCP 22 từ Public SG, không CIDR ingress | describe_security_groups |
| TC11 | Public SSH | Đăng nhập từ máy quản trị | SSH thực tế |
| TC12 | Private SSH | Đăng nhập qua bastion, không public IP | SSH ProxyCommand/ProxyJump |
| TC13 | Private Internet | HTTPS thành công, source IP = NAT EIP | curl qua SSH private |
| TC14 | EC2 hardening | EBS encrypted, IMDSv2 required | describe_volumes/instances |

Các kiểm tra SG exact-match loại cả ingress IPv6/prefix list ngoài ý muốn. "Private không truy cập trực tiếp từ Internet" được đối chiếu bởi không public IP + SG chỉ tham chiếu bastion; không coi ping timeout đến địa chỉ RFC1918 là bằng chứng đủ.

## 8. Báo cáo Word và ảnh

Sửa [docs/report.md](docs/report.md), điền thông tin nhóm, phân công, thời gian và link GitHub; thêm kết quả thực tế sau khi deploy được. Sinh lại Word:

```bash
python3 scripts/build_report.py
```

Mở `docs/BaoCao-Lab1.docx` bằng Word, chèn ảnh vào mục minh chứng và rà soát trước khi nộp. Script hỗ trợ headings, bảng và code text; không tự chụp ảnh AWS hoặc tạo bằng chứng giả. Sinh lại file sẽ ghi đè thay đổi đã chỉnh trực tiếp trong Word, nên chèn ảnh sau lần sinh cuối.

Ảnh cần có cho **mỗi cách triển khai**: plan/stack complete; VPC/subnets; IGW attachment; NAT available + EIP; public/private route associations; rules của hai SG; hai EC2 và IP; SSH public; SSH private + HTTPS trả NAT EIP; kết quả integration tests; cleanup.

## 9. GitHub

Tạo repository của nhóm và push source thường xuyên theo yêu cầu đề. Giữ `.gitignore`; chỉ stage file dự định nộp. Không đưa private key, AWS credentials, tfstate, tfvars thật hay plan lên GitHub. `terraform.tfvars.example` dùng IP minh họa; khi chạy phải thay bằng IP thật.

Sau khi push, điền URL repository vào báo cáo. Hiện chưa có repository/URL do chủ tài khoản cung cấp, nên báo cáo để ô điền thay vì tạo link giả.

## 10. Lỗi thường gặp

| Lỗi | Xử lý |
|---|---|
| VpcLimitExceeded | Dọn lab cũ được xác nhận hoặc dùng region Academy cho phép; không chỉnh Terraform để dùng VPC cũ vì đề yêu cầu tạo VPC |
| ExpiredToken | Start Lab, lấy credentials mới đủ cả session token |
| UnauthorizedOperation | Xem quyền Academy/loại instance/region; không tự tạo IAM admin policy |
| AddressLimitExceeded | Kiểm tra quota Elastic IP, dọn EIP cũ đã xác nhận |
| SSH timeout | Kiểm tra IP /32 hiện tại, routes, public IP, SG và trạng thái boot |
| Permission denied (publickey) | User ec2-user, đúng key .local/lab1; cả hop bastion và private dùng cùng key |
| Private curl thất bại | NAT available; public RT -> IGW; private RT -> NAT; egress SG và DNS |
| Bucket region khác | Tạo bucket cùng region; ngoài us-east-1 cần LocationConstraint khi create-bucket |

NAT Gateway tính phí khi tồn tại, kể cả ít traffic; EC2/EBS/public IPv4 cũng có thể tính phí. Dọn tài nguyên sau khi lưu minh chứng để tránh dùng hết budget Academy.
