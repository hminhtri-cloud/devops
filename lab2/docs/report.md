# BÁO CÁO THỰC HÀNH 02

## Quản lý và triển khai hạ tầng AWS và ứng dụng microservices với Terraform, CloudFormation, GitHub Actions, AWS CodePipeline và Jenkins

TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN

KHOA MẠNG MÁY TÍNH VÀ TRUYỀN THÔNG

Môn học: Công nghệ DevOps và Ứng dụng — NT548

Giảng viên hướng dẫn: ThS. Lê Anh Tuấn

Lớp: [Điền mã lớp]

Nhóm: [Điền số nhóm]

Ngày thực hiện: 10/12/2026 (giờ Việt Nam; timestamp logs dùng UTC)

Link GitHub: [Chưa tạo/push theo lựa chọn source local; điền URL thật khi nộp]

### Thành viên thực hiện

| STT | Họ và tên | MSSV | Điểm tự đánh giá |
|---|---|---|---|
| 1 | [Điền] | [Điền] | [Điền] |
| 2 | [Điền nếu có] | [Điền] | [Điền] |
| 3 | [Điền nếu có] | [Điền] | [Điền] |

### Đánh giá khác

| Nội dung | Thông tin |
|---|---|
| Tổng thời gian thực hiện | [Điền thời gian thực tế của nhóm] |
| Phân chia công việc | [Điền người phụ trách Terraform/GitHub Actions; CloudFormation/CodePipeline; Jenkins/microservices; kiểm thử/báo cáo] |
| Khó khăn | Academy không cho tạo IAM role/CodeCommit repo; kubectl chưa có context; cần cấu hình Sonar token và webhook |
| Xử lý | Hoàn thiện source local, kiểm thử gate/lint/contracts/Docker và parser Jenkins; ghi rõ giới hạn end-to-end |
| Đề xuất | Cấp môi trường AWS có quyền CI/CD, chuẩn bị cluster và SonarQube để chạy các stage còn lại |

## B. BÁO CÁO CHI TIẾT

### 1. Câu 1 — Terraform, GitHub Actions và Checkov

#### 1.1. Mục tiêu

Tái tạo mô hình Lab1 bằng Terraform và tự động hóa kiểm tra, lập kế hoạch, triển khai và dọn tài nguyên bằng GitHub Actions. Tích hợp Checkov làm gate bảo mật bắt buộc, có minh chứng kiểm tra âm.

#### 1.2. Thiết kế hạ tầng và module

| Thành phần | Cấu hình |
|---|---|
| Region/AZ | us-west-2 / us-west-2a, pin AZ rõ ràng |
| VPC | 10.0.0.0/16, bật DNS |
| Public subnet | 10.0.1.0/24, bastion và public NAT Gateway |
| Private subnet | 10.0.2.0/24, không tự gán public IPv4 |
| Public route table | Default route tới Internet Gateway |
| Private route table | Default route tới NAT Gateway |
| EC2 | Hai AL2023 x86_64 t3.micro, EBS encrypted, IMDSv2 required |
| SSH | Public chỉ từ IP quản trị /32; private chỉ từ Public SG |
| Egress | HTTPS Internet; bastion TCP22 tới private subnet |
| Default SG | Không ingress/egress, không gắn hai EC2 |

Source được chia module network, security và compute. Root nối VPC/subnet/SG IDs giữa các module. AMI lấy từ SSM public parameter; public key được đưa vào AWS, private key ở máy quản trị. Mô hình một AZ/một NAT phù hợp lab, chưa có HA production.

#### 1.3. Quy trình GitHub Actions

Workflow .github/workflows/terraform.yml chạy trên pull request, push main và workflow_dispatch. Job validate thực hiện fmt, init backend=false, validate, Checkov và contracts. Chỉ khi validate thành công, event không phải PR, branch main và ENABLE_AWS_DEPLOY=true thì job deploy nhận credentials AWS.

Credentials Academy có đủ access key/secret key/session token, lưu trong GitHub Secrets và cập nhật khi phiên hết hạn. Các public values như admin CIDR/SSH public key nằm trong repository Variables. Không lưu private key, token, state hoặc kế hoạch nhị phân trong source/artifact.

Job deploy dùng S3 backend versioned/encrypted và native lockfile. State key cố định nt548/lab2/terraform.tfstate. Workflow concurrency không hủy apply đang chạy. Plan/apply/destroy đều dùng cùng backend; apply thực thi saved plan vừa tạo. Manual plan chỉ lập kế hoạch; push main mặc định apply khi đã bật deploy.

#### 1.4. Checkov và các ngoại lệ

| Check | Resource-check pairs bỏ qua | Giải thích |
|---|---:|---|
| CKV_AWS_130 | 1 | Đề yêu cầu public subnet; private subnet vẫn không public IP |
| CKV_AWS_88 | 1 | Public bastion bắt buộc, giới hạn SSH /32 |
| CKV2_AWS_41 | 2 | SSH-only EC2 không cần AWS API credentials; Academy hạn chế tạo profile role |
| CKV2_AWS_11 | 1 | VPC Flow Logs chưa tạo được role/policy; là khoảng trống observability thực |
| CKV2_AWS_5 | 2 | Giới hạn suy luận đồ thị qua sibling modules; có regression check wiring và attachments |

Kết quả: Checkov3.4.14 có 35 PASS, 0 FAIL, 7 SKIPPED, 0 parsing errors. Không sử dụng soft-fail hoặc bỏ qua check toàn cục. Exception comments được ghi ngay tại resource và giải thích đầy đủ trong docs/security-exceptions.md.

Kiểm tra âm sử dụng fixture ngoài thư mục triển khai, cố tình mở SSH từ 0.0.0.0/0. Checkov trả exit code1 và phát hiện CKV_AWS_24, chứng minh gate từ chối lỗi thực chứ không chỉ trả success cố định.

#### 1.5. Kết quả và minh chứng

Terraform init backend=false/fmt/validate PASS; source workflow qua actionlint1.7.7 và state contracts PASS. Hosted GitHub Actions chưa chạy vì người học chọn chỉ source local, không tạo repo/commit/push. Chưa có Terraform apply của Lab2; minh chứng Lab1 không thay thế kết quả Lab2.

[Chèn ảnh workflow validate/deploy thực tế khi người học chạy hosted; hiện chưa có ảnh này.]

### 2. Câu 2 — CloudFormation, CodeBuild và CodePipeline

#### 2.1. Kiến trúc CI/CD

CodeCommit main → CodePipeline Source polling → CodeBuild cfn-lint và Taskcat → build artifact → CloudFormation CREATE_UPDATE workload stack nt548-lab2-cfn.

Template cloudformation/infra.yaml mô tả cùng loại tài nguyên Lab1: VPC, public/private subnet, IGW/NAT/EIP, route tables/associations, Security Groups và hai EC2. Pipeline và Taskcat đều sử dụng template này, không thay bằng template smoke ít tài nguyên hơn.

Template pipeline/pipeline.yaml khai báo pipeline V2 QUEUED; CodeCommit repository; CodeBuild project; S3 artifact bucket private/versioned, TLS-only; rotating KMS key; encrypted log group; ba service roles riêng cho CodeBuild, CodePipeline và CloudFormation executor.

IAM phân tách bucket/container actions và object actions, scope repository/project/stack và KMS key cụ thể. iam:PassRole chỉ tới CF execution role, condition PassedToService=cloudformation.amazonaws.com. Các Describe/Validate APIs yêu cầu Resource=* được tách riêng. Không chỉnh role do trường quản lý.

#### 2.2. Buildspec và artifacts

Buildspec sử dụng hai venv độc lập: requirements-ci.txt cho cfn-lint/Checkov/PyYAML và requirements-taskcat.txt cho Taskcat. Pin Taskcat0.9.58 cùng setuptools80.9.0 vì dependency pkg_resources.

Pre_build chạy cfn-lint trên workload/pipeline/state templates, regression contracts và sinh tham số từ public CIDR/key. Build phase chạy taskcat test run để tạo, theo dõi và xóa test stack thật. Post_build kiểm tra CODEBUILD_BUILD_SUCCEEDING vì phase này vẫn có thể chạy sau lỗi.

Artifact BuildOutput gồm infra.yaml, template-config.json và reports Taskcat. Deploy action đọc chính xác các paths này. Lỗi lint hoặc integration test chặn deploy; không dùng soft-fail, không giữ test stack bằng --no-delete trong pipeline.

#### 2.3. Kiểm tra local và giới hạn quyền

cfn-lint1.62.0 PASS cho cả ba templates; warning cũng làm gate thất bại. Taskcat lint --strict PASS cho template hạ tầng. Đã kiểm tra source/deploy artifact contracts và taskcat command bằng regression tests.

AWS Academy cho liệt kê services nhưng từ chối iam:CreateRole và codecommit:CreateRepository khi gọi trực tiếp. LabRole có CloudFormation trong trust policy nhưng không có CodeBuild/CodePipeline. Vì vậy chưa có project/pipeline execution thực tế. Khả năng đọc policy là PARTIAL do explicit-deny với một số IAM reads; không khẳng định đã đánh giá mọi policy/SCP.

Taskcat lint không tương đương Taskcat test run. Báo cáo chưa có kết quả tạo/xóa test stack hoặc deploy workload Lab2. Cần môi trường có quyền CI/CD phù hợp và đủ quota VPC trước khi chạy.

[Chèn ảnh CodeCommit main, CodePipeline stages, CodeBuild cfn-lint/Taskcat và stack CREATE_COMPLETE sau khi có quyền.]

### 3. Câu 3 — Jenkins, Docker/Kubernetes và SonarQube

#### 3.1. Ứng dụng microservices

| Service | API và trách nhiệm |
|---|---|
| Catalog | GET /products và GET /products/p1, cung cấp giá tiền integer cents |
| Orders | POST /orders, kiểm tra productId/quantity, gọi Catalog qua HTTP và tính tổng |
| Cả hai | GET /health và /ready cho monitoring/probes |

Ứng dụng dùng Node.js built-in HTTP, không có runtime npm dependency ngoài. Đây là demo stateless phục vụ CI/CD, chưa lưu order lâu dài. Orders giới hạn body16KiB, chỉ chấp nhận JSON, quantity integer1..100, ID dạng p-số, timeout upstream3s, không cho chọn URL tùy ý và không lộ chi tiết lỗi nội bộ.

Test dùng node:test và HTTP thật giữa hai server. Kiểm tra danh mục, tổng tiền, product không tồn tại, quantity không hợp lệ, malformed JSON/null/body lớn, path/URL injection, health/routes/methods và lỗi upstream/pricing. Kết quả 8/8 PASS, Node line coverage94.44%, branch coverage96.49%. Coverage này chưa phải kết quả SonarQube.

#### 3.2. Docker

Mỗi service có Dockerfile riêng dùng Node24 Alpine, chạy user node. Compose cấu hình read-only filesystem, drop capabilities, no-new-privileges và healthcheck. Orders chờ Catalog healthy trước khi chạy. Ports chỉ bind loopback18080/18081.

Đã build hai image và chạy hai containers healthy trên Docker Desktop arm64. HTTP smoke nhận health200 và POST orders201, p1 quantity2 trả totalCents10000. JSON thực tế tại reports/docker-smoke.json.

[Chèn ảnh docker compose ps và response HTTP của hai services đang chạy.]

#### 3.3. Jenkins và SonarQube

Image Jenkins gồm JDK21, Node/npm, Docker CLI/buildx, kubectl1.36.0, Python và plugins Pipeline/Git/Credentials/Sonar/JUnit. Image đã build thành công. Compose CI có Jenkins, SonarQube, named volumes và network riêng.

Jenkinsfile hỗ trợ LOCAL_SOURCE=true, copy source từ read-only mount vào workspace mà không cần Git repository; bỏ venv/.local/state/reports khỏi bản copy. Khi có SCM có thể chuyển sang checkout scm.

Các stages: Source → Unit/service tests với LCOV và JUnit → SonarQube analysis → Quality gate → Build Docker images → Push nếu dùng remote registry → Apply Kubernetes → Wait rollout → HTTP smoke.

Quality gate dùng waitForQualityGate abortPipeline:true, đứng trước build/push/deploy. Token lưu Jenkins Credentials và Sonar server cấu hình tên sonarqube; webhook http://jenkins:8080/sonarqube-webhook/ thông báo kết quả. Scanner chuyển source qua docker cp để tránh sai bind path giữa Jenkins container và Docker daemon bên ngoài.

Jenkinsfile đã được parser Declarative của Jenkins thật xác nhận hợp lệ trong container tạm và container đã dọn. Chưa cấu hình Sonar server/token/webhook nên chưa chạy analysis/quality gate thật hoặc toàn bộ pipeline; không đồng nhất parser PASS với pipeline SUCCESS.

[Chèn ảnh Jenkins stage view, Sonar quality gate và archived JUnit/coverage sau khi cấu hình và chạy.]

#### 3.4. Kubernetes

Manifest gồm Namespace nt548-lab2, hai Deployments mỗi loại2 replicas và hai ClusterIP Services. Đã khai báo resource requests/limits, liveness/readiness, non-root UID1000, seccomp RuntimeDefault, drop ALL capabilities, read-only filesystem và automountServiceAccountToken=false. Namespace áp dụng Pod Security restricted.

Script render_k8s.py thay image tag bằng build tag duy nhất mà không sửa manifest tracked. Pipeline dùng kubectl apply, rollout status có timeout và smoke qua port-forward. Docker Desktop có thể sử dụng images cùng engine; remote cluster cần push registry và quyền pull thích hợp.

Kubeconform0.7.0 strict xác nhận 5/5 resources hợp lệ. Máy có kubectl nhưng chưa có current-context, nên chưa apply/rollout và chưa xác nhận Pods Running. Cần cluster/kubeconfig có endpoint truy cập được từ Jenkins container. Trivy/Snyk là tùy chọn của đề, chưa tích hợp.

[Chèn ảnh rollout, Pods/Services và HTTP smoke trên Kubernetes khi cluster sẵn sàng.]

### 4. Tổng hợp kết quả kiểm thử

| Mã | Nội dung | Kết quả thực tế |
|---|---|---|
| T01 | Terraform fmt/validate | PASS |
| T02 | Checkov gate | 35 PASS, 0 FAIL, 7 ngoại lệ |
| T03 | Checkov fixture SSH không an toàn | Bị từ chối đúng CKV_AWS_24 |
| T04 | cfn-lint 3 templates | PASS |
| T05 | Taskcat lint strict | PASS, chưa create/delete integration |
| T06 | Contracts bảo mật và artifacts | 6/6 PASS |
| T07 | Unit/service HTTP tests | 8/8 PASS |
| T08 | Docker HTTP end-to-end | PASS |
| T09 | Kubernetes schema | 5/5 valid |
| T10 | Jenkins image build | PASS |
| T11 | Jenkins Declarative parser | PASS |
| T12 | GitHub Actions hosted | Chưa chạy theo source-local scope |
| T13 | CodePipeline/CodeBuild hosted | BLOCKED bởi quyền Academy |
| T14 | Sonar analysis/quality gate | Chưa cấu hình/chạy |
| T15 | Kubernetes runtime | Chưa có context/cluster |

Minh chứng ở reports/local-verification.json và các logs/JSON liên quan. Báo cáo phân biệt rõ kiểm tra source/schema/parser với execution end-to-end. Không lấy kết quả Lab1 làm bằng chứng deployment Lab2.

### 5. Cleanup và hoàn thiện bài nộp

Hai app containers hiện được giữ để chụp ảnh, dọn bằng docker compose -f microservices/compose.yaml down. CI Compose chưa chạy; nếu khởi động sau này, compose down giữ volumes cấu hình. Chỉ xóa volumes khi chủ dữ liệu muốn reset.

Kubernetes cleanup chỉ xóa namespace nt548-lab2 ở đúng context. AWS workload CloudFormation stack được pipeline tạo là stack riêng, cần xóa trước bootstrap pipeline; source/artifact/key được Retain cần dọn riêng khi đã lưu đủ minh chứng. Terraform destroy phải dùng cùng S3 state, không xóa state trước tài nguyên.

Source local cho cả ba câu đã hoàn thiện cùng tài liệu và test. Trước khi nộp cần điền thông tin nhóm, push repository khi sẵn sàng, điền URL thật và bổ sung ảnh/execution logs các phần hosted chưa chạy. Các giới hạn quyền và cấu hình còn thiếu không được ghi thành PASS.

### 6. Tài liệu tham khảo

- Đề NT548-BaiTapThucHanh-02.pdf, trang2–4.
- Terraform S3 backend: https://developer.hashicorp.com/terraform/language/backend/s3
- Checkov: https://www.checkov.io/
- AWS CloudFormation/CodePipeline/CodeBuild documentation: https://docs.aws.amazon.com/
- Taskcat: https://aws-ia.github.io/taskcat/
- Jenkins Pipeline: https://www.jenkins.io/doc/book/pipeline/
- SonarQube: https://docs.sonarsource.com/
- Kubernetes: https://kubernetes.io/docs/
