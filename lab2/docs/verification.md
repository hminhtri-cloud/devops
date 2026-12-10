# Kết quả thực tế Lab 2

Phiên thực hiện: 10/12/2026 giờ Việt Nam; một số timestamp trong reports là 09/12 UTC. Người học chọn **chỉ source local, không tạo repo/commit/push**, cho phép cài các công cụ kiểm tra vào venv.

## Câu 1

- Terraform fmt và validate PASS; init dùng backend=false để kiểm tra mà không cần tạo remote bucket.
- AWS provider 6.75.0 được lock tại terraform/.terraform.lock.hcl.
- Checkov 3.4.14: **35 PASS, 0 FAIL, 7 SKIPPED, 0 parsing errors**, 18 resource source-level. JSON và lý do skip ở reports/checkov.json và docs/security-exceptions.md.
- Fixture cố tình mở SSH Internet bị bắt CKV_AWS_24 và exit code1: reports/checkov-negative.json.
- GitHub Actions source có PR checks, push main auto-deploy khi ENABLE_AWS_DEPLOY=true, manual plan/apply/destroy; backend S3 key cố định và native lockfile.
- **Chưa có hosted workflow run hay Terraform apply của Lab2**. Kết quả Lab1 không được dùng thay cho minh chứng Lab2.

## Câu 2

- cfn-lint 1.62.0 PASS cho 3 templates: cloudformation/infra.yaml, pipeline/pipeline.yaml, bootstrap/state.yaml.
- Taskcat 0.9.58 **lint --strict PASS** với template workload thật.
- Bộ contracts kiểm tra source CodeCommit, stage ordering, artifact names/path, Taskcat test command và post_build fail-closed.
- Đã đọc role/service inventory và gọi API CreateRole/CreateRepository thật. Cả hai bị từ chối (NO cho hai quyền tạo; khả năng đọc policy tổng thể chỉ PARTIAL vì có explicit deny).
- LabRole trust CloudFormation nhưng không trust CodeBuild/CodePipeline. Không chỉnh role do trường quản lý hoặc gán role sai dịch vụ.
- **Chưa có CodeBuild run, CodePipeline execution hoặc Taskcat test create/delete**. reports/aws-preflight.json ghi chính xác giới hạn này.

## Câu 3

- Node test runner: **8/8 PASS**, line coverage **94.44%**, branch coverage **96.49%** tại lần chạy đã lưu. Đây là coverage từ Node, không phải kết quả SonarQube.
- Đã build hai images nt548-lab2/catalog:dev và nt548-lab2/orders:dev trên Docker Desktop arm64.
- Docker Compose: cả hai containers healthy; HTTP smoke health200 và POST orders201, quantity2 của p1 trả totalCents10000. Timestamp/result trong reports/docker-smoke.json.
- Image nt548-lab2-ci-jenkins:latest build thành công với Node/npm, Docker CLI/buildx, kubectl1.36.0, Python và các plugins cần thiết.
- Jenkinsfile được gửi đến **Declarative parser của Jenkins thật** trong container tạm: “Jenkinsfile successfully validated.” Container validator đã dọn sau kiểm tra; không tắt bảo mật của Jenkins service chính.
- Kubeconform0.7.0 strict: **5/5 resources valid**.
- kubectl chưa có current-context nên **chưa apply/rollout Kubernetes**.
- Chưa cấu hình SonarQube token/server/webhook, nên **chưa chạy Sonar analysis/quality gate end-to-end hoặc toàn bộ Jenkins pipeline**. Không coi parser PASS là pipeline SUCCESS.

## Tài nguyên local còn lại

- Hai app containers đang chạy ở 127.0.0.1:18080 (orders) và 18081 (catalog) để người học kiểm tra.
- Đã build image Jenkins, nhưng chưa khởi động CI Compose services Jenkins/SonarQube.
- Không tạo AWS Lab2 resource thành công trong phiên này; hai Create API thử đều bị deny. Không xóa/chỉnh source, state hoặc tài nguyên Lab1.
- Các venv và cache/image Docker là công cụ local; không nằm trong source nộp.

## Tập minh chứng

| File | Nội dung |
|---|---|
| reports/local-verification.json | 12 nhóm kiểm tra local và đường dẫn logs |
| reports/checkov.json | Built-in checks, lỗi parsing và ngoại lệ resource-level |
| reports/checkov-negative.json | Gate từ chối SSH Internet |
| reports/cfn-lint.log | Kết quả lint của templates |
| reports/actionlint.log | GitHub Actions workflow qua actionlint thật |
| reports/taskcat-lint.log | Taskcat lint PASS |
| reports/contracts.log | 6 tests về contracts/bảo mật source |
| reports/microservices.log | 8 tests, Node coverage |
| reports/docker-smoke.json | HTTP end-to-end giữa hai containers |
| reports/jenkins-validation.json | Kết quả Declarative parser thật |
| reports/kubernetes-schema.json | Schema5/5; chưa deploy runtime |
| reports/aws-preflight.json | Quyền AWS và các phần hosted chưa chạy |

Sau khi sửa source, chạy lại các kiểm tra liên quan; chỉ cập nhật trạng thái hosted khi có execution ID/logs thực tế. Báo cáo còn ô điền tên nhóm/MSSV/lớp/phân công, URL GitHub và ảnh minh chứng theo đúng lần chạy.
