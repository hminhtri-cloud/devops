# NT548 — Bài thực hành 02 (câu 1, 2 và 3)

Triển khai hạ tầng AWS và microservices với Terraform, CloudFormation, GitHub Actions, CodePipeline và Jenkins.

**Theo yêu cầu của người học: chỉ làm source local, không tạo repository, không commit/push.** Thư mục này độc lập, không phụ thuộc đường dẫn sang `lab1/`; khi dùng GitHub sau này, đặt **nội dung `lab2/` tại root repository** để workflows tìm đúng đường dẫn.

## 0. Trạng thái đã kiểm chứng

| Nội dung | Kết quả thực tế |
|---|---|
| Terraform init backend=false, fmt, validate | PASS |
| Checkov 3.4.14 | 35 PASS, 0 FAIL, **7 ngoại lệ có giải thích**, 0 parsing errors |
| Test âm SSH mở Internet | Checkov từ chối với CKV_AWS_24 đúng mong đợi |
| cfn-lint 1.62.0 | PASS cả workload, pipeline và state-bootstrap templates, warnings cũng làm gate fail |
| Taskcat 0.9.58 `lint --strict` | PASS; **chưa chạy `test run` tạo/xóa stack** |
| Microservices | 8 test PASS; Docker build và HTTP end-to-end PASS |
| Kubernetes manifests | Kubeconform: 5 resources valid; **chưa deploy vì kubectl chưa có context** |
| Jenkins image và Jenkinsfile | Image build thành công; parser Declarative Jenkins thật trả “Jenkinsfile successfully validated” |
| GitHub Actions hosted | Chưa chạy theo lựa chọn chỉ source local |
| CodePipeline/CodeBuild hosted | Chưa chạy: Academy deny CreateRole/CreateRepository; LabRole không trust hai dịch vụ này |
| SonarQube analysis/quality gate end-to-end | Chưa chạy; cần cấu hình server/token/webhook trong Jenkins |

Xem [`reports/`](reports/) và [kết quả chi tiết](docs/verification.md). Các kiểm tra local không được dùng làm bằng chứng rằng pipeline hosted đã chạy thành công.

## 1. Cấu trúc

```text
.github/workflows/terraform.yml   Câu 1: check -> plan/apply/destroy
terraform/                       Root + network/security/compute modules
bootstrap/state.yaml             S3 remote state encrypted/versioned/TLS-only
cloudformation/infra.yaml        Câu 2: VPC, subnets, IGW/NAT/routes, SG và 2 EC2
pipeline/pipeline.yaml           CodeCommit + CodeBuild + CodePipeline + IAM/KMS/S3
buildspec.yml                    cfn-lint -> Taskcat thật -> build artifact
.taskcat.yml                     Mẫu cấu hình Taskcat (phải configure trước test run)
Jenkinsfile                      Câu 3: tests -> Sonar gate -> Docker -> Kubernetes
microservices/                   Catalog + Orders, tests, Dockerfiles, Compose, Sonar config
ci/                              Image Jenkins và Compose Jenkins/SonarQube
k8s/manifests.json               Namespace, 2 Deployments và 2 Services
scripts/                         Scan, configure, verify, render, smoke, report generators
tests/                           Regression contracts và fixture cố tình sai
reports/                         Minh chứng thực tế, không chứa private keys/credentials
docs/BaoCao-Lab2.docx             Báo cáo Word
docs/report.md                   Nguồn báo cáo có thể sửa
```

## 2. Chuẩn bị công cụ

Máy thực hiện: macOS arm64; Terraform 1.17.x; Docker Desktop; Node >=24; Python 3.12 cho công cụ CI. Tách venv vì Taskcat và Checkov có dependency ranges khác nhau.

```bash
uv venv --python 3.12 .venv-ci
uv pip install --python .venv-ci/bin/python -r requirements-ci.txt
uv venv --python 3.12 .venv-taskcat
uv pip install --python .venv-taskcat/bin/python -r requirements-taskcat.txt
terraform -chdir=terraform init -backend=false
.venv-ci/bin/python scripts/verify_local.py
```

Nếu chưa có `uv`, có thể tạo venv bằng Python 3.12 đã cài và dùng `<venv>/bin/python -m pip install ...`. `setuptools==80.9.0` được pin vì Taskcat còn import `pkg_resources`; bản setuptools mới hơn bỏ API này.

Trên thư mục Documents đồng bộ của macOS, import hàng nghìn module có thể rất chậm. Phiên kiểm tra đã dùng thêm venv CI trong thư mục tạm không đồng bộ. `verify_local.py` hỗ trợ `CI_PYTHON` và `TASKCAT_BIN` để chỉ định đường dẫn công cụ; buildspec Linux vẫn dùng venv trong project.

Các lệnh deploy AWS bên dưới dành cho lúc có quyền/môi trường phù hợp, **chưa được chạy trong phiên source-local này**. Với Academy phải Start Lab và cập nhật đủ access key, secret key, session token khi phiên hết hạn. Region mặc định của bài là `us-west-2`.

## 3. Câu 1 — Terraform + GitHub Actions + Checkov (3 điểm)

### 3.1. Kiến trúc

VPC `10.0.0.0/16`; public subnet `10.0.1.0/24`; private subnet `10.0.2.0/24`; pin AZ `us-west-2a`. Public route `0.0.0.0/0 -> IGW`; private route `0.0.0.0/0 -> NAT` đặt ở public subnet. Hai EC2 Amazon Linux 2023, `t3.micro`, EBS encrypted, IMDSv2 required. Public SG chỉ SSH từ admin `/32`; private SG chỉ SSH từ Public SG. Outbound Internet chỉ TCP443; bastion được TCP22 tới private subnet. DNS dùng VPC resolver.

Khi đổi region phải đổi cả `availability_zone`/`TF_VAR_availability_zone`. Ba module độc lập ở `terraform/modules/`. Checkov hiện nhận diện **18 tài nguyên** trong source; chưa có kết quả apply Lab2 để khẳng định hạ tầng đã chạy.

### 3.2. Gate bảo mật

```bash
.venv-ci/bin/python scripts/scan_terraform.py
```

Script lưu JSON tại `reports/checkov.json`, trả nguyên exit code lỗi. `--skip-download` chỉ tắt download metadata/platform policies bên ngoài, không bỏ các built-in checks. Ngoại lệ resource-level ở [security-exceptions.md](docs/security-exceptions.md), không dùng soft-fail. Fixture sai `tests/fixtures/insecure.tf` chỉ dùng để chứng minh gate bắt lỗi; không nằm trong thư mục deploy.

### 3.3. Remote state cho runner

Runner GitHub không giữ local state giữa các lần chạy. Tạo bucket riêng bằng template bootstrap bằng quyền phù hợp:

```bash
aws cloudformation deploy --region us-west-2 \
  --stack-name nt548-lab2-state \
  --template-file bootstrap/state.yaml \
  --parameter-overrides BucketName=YOUR-GLOBALLY-UNIQUE-STATE-BUCKET
```

Bucket private, versioned, SSE-S3, deny HTTP và Retain. Terraform >=1.10 dùng **native S3 lockfile** (`use_lockfile=true`), không cần DynamoDB. State key cố định `nt548/lab2/terraform.tfstate`, dùng chung cho plan/apply/destroy, không chứa run ID.

Quyền backend cần: ListBucket trên bucket; GetObject/PutObject trên state và `.tflock`; DeleteObject trên `.tflock` để nhả khóa. Không xóa state khi còn tài nguyên. Giữ `terraform/.terraform.lock.hcl` trong source khi push sau này.

### 3.4. Cấu hình repository GitHub khi muốn chạy hosted

Repository root là nội dung thư mục `lab2/`.

**Secrets:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` (credentials Academy tạm thời, đủ cả ba).

**Variables:**

| Variable | Giá trị |
|---|---|
| AWS_REGION | us-west-2 |
| AVAILABILITY_ZONE | us-west-2a (phải tương ứng AWS_REGION) |
| ADMIN_CIDR | Public IPv4 máy quản trị `/32` |
| SSH_PUBLIC_KEY | Một dòng public key ssh-ed25519; tuyệt đối không phải private key |
| TF_STATE_BUCKET | Bucket state đã bootstrap |
| ENABLE_AWS_DEPLOY | true để bật deploy; false/không đặt chỉ chạy kiểm tra |

Workflow chạy trên push/PR vào main và manual dispatch. PR chỉ chạy fmt/validate/Checkov/contracts, **không nhận AWS credentials**. Push main tự apply nếu biến bật deploy. Manual dispatch có `plan`, `apply`, `destroy`; cả apply/destroy dùng saved plan của cùng job. Concurrency cố định theo state, không cancel apply đang chạy. Không upload state/plan thành artifacts.

### 3.5. Chạy Terraform local khi có quyền

Tạo SSH key riêng, lấy public IP, copy examples sang file thật rồi chỉnh giá trị:

```bash
mkdir -p .local
ssh-keygen -t ed25519 -N '' -f .local/lab2
export TF_VAR_public_key="$(ssh-keygen -y -f .local/lab2)"
export TF_VAR_admin_cidr="$(curl -fsS https://checkip.amazonaws.com)/32"
terraform -chdir=terraform init -reconfigure -backend-config=backend.hcl
terraform -chdir=terraform plan -out=lab2.tfplan
terraform -chdir=terraform apply lab2.tfplan
```

Trước lệnh init, tạo `terraform/backend.hcl` từ example và thay tên bucket. Không tạo key mới ghi đè key đã dùng. Sau khi đủ minh chứng, dùng cùng backend để `terraform -chdir=terraform destroy` hoặc chạy operation destroy trong workflow. Lab1 state/source không được import hay chỉnh bởi Lab2.

## 4. Câu 2 — CloudFormation + CodeCommit/CodeBuild/CodePipeline (3 điểm)

### 4.1. Luồng pipeline

```text
CodeCommit main (polling)
   -> CodeBuild
        -> cfn-lint (error hoặc warning làm fail)
        -> regression contracts
        -> configure Taskcat public parameters
        -> Taskcat test run: CREATE temporary stack -> validate completion -> DELETE
        -> dist/infra.yaml + dist/template-config.json + report Taskcat
   -> CloudFormation CREATE_UPDATE stack nt548-lab2-cfn
```

Pipeline V2, QUEUED để không deploy chồng. Taskcat và deploy dùng **cùng `cloudformation/infra.yaml`**, không thay bằng template smoke rút gọn. Build artifact tên `BuildOutput`; action deploy đọc `BuildOutput::infra.yaml` và `BuildOutput::template-config.json`. `post_build` kiểm tra `CODEBUILD_BUILD_SUCCEEDING` vì CodeBuild vẫn chạy phase này sau lỗi; không cho artifact lỗi đi tới deploy.

`pipeline/pipeline.yaml` khai báo repository CodeCommit, private versioned S3 artifact bucket (KMS), rotating KMS key, encrypted log group, project CodeBuild, ba service roles riêng và pipeline. CodeBuild dùng managed network, không gắn vào public subnet vốn không cấp được public IP cho build ENI. Các role scope artifact/repository/project/stack names; `iam:PassRole` chỉ cho CF execution role và cloudformation.amazonaws.com. Những Describe/Validate APIs bắt buộc Resource `*` được tách riêng.

### 4.2. Giới hạn thực tế Academy

Đã gọi trực tiếp và nhận:

- `iam:CreateRole` -> AccessDenied.
- `codecommit:CreateRepository` -> AccessDeniedException.
- LabRole hiện không trust `codebuild.amazonaws.com` và `codepipeline.amazonaws.com`.

Chi tiết [reports/aws-preflight.json](reports/aws-preflight.json). Không gán LabRole sai dịch vụ và không sửa trust policy của role do trường quản lý. Cần quản trị viên/giảng viên cung cấp môi trường có quyền tạo các resource của pipeline. Không thể coi list services thành công là đủ quyền deploy.

### 4.3. Lint và cấu hình Taskcat

```bash
.venv-ci/bin/cfn-lint --non-zero-exit-code warning \
  -t cloudformation/infra.yaml pipeline/pipeline.yaml bootstrap/state.yaml
.venv-taskcat/bin/taskcat lint --input-file .taskcat.yml --project-root . --strict
```

Hai lệnh trên đã PASS và không tạo workload. Trước `test run`, sinh config runtime từ **public values thật**:

```bash
export ADMIN_CIDR="$(curl -fsS https://checkip.amazonaws.com)/32"
export PUBLIC_KEY="$(ssh-keygen -y -f .local/lab2)"
export LAB_REGION=us-west-2
export TASKCAT_BUCKET=YOUR-EXISTING-ARTIFACT-BUCKET-us-west-2
.venv-ci/bin/python scripts/configure.py
```

Script kiểm tra `/32`, encoding ed25519 và không nhận private key; sinh `.local/taskcat.yml`, `.local/parameters.json`, `.local/template-config.json`. Trong CodeBuild các biến được template pipeline truyền vào; `CFN_ROLE_ARN` được chuyển thành Taskcat role_name đúng cả trường hợp IAM path.

Tên bucket phải có hậu tố `-us-west-2` tương ứng region (artifact bucket do pipeline tạo đã đúng). Script bỏ hậu tố khi điền s3_bucket và bật s3_regional_buckets=true vì Taskcat tự nối region; không dùng legacy mode vốn mặc định staging ở us-east-1. Nhờ đó Taskcat dùng đúng bucket có sẵn, không tự tạo hoặc sửa bucket policy.

Chạy integration sau khi đã có quyền/bucket/quota:

```bash
.venv-taskcat/bin/taskcat test run --input-file .local/taskcat.yml \
  --project-root . --output-directory taskcat_outputs --minimal-output
```

Taskcat tạo tài nguyên thật (VPC, 2 EC2, NAT) và xóa sau test. `lint` PASS không tương đương `test run` PASS. Không dùng `--no-delete`/`--keep-failed` trong buildspec. Nếu test bị ngắt, kiểm tra và dọn đúng test stack có prefix `tcat-nt548-lab2-`.

### 4.4. Bootstrap và nạp source khi có môi trường phù hợp

```bash
aws cloudformation deploy --region us-west-2 \
  --stack-name nt548-lab2-pipeline \
  --template-file pipeline/pipeline.yaml \
  --parameter-overrides AdminCidr="$ADMIN_CIDR" PublicKey="$PUBLIC_KEY" \
  --capabilities CAPABILITY_IAM

aws cloudformation describe-stacks --region us-west-2 \
  --stack-name nt548-lab2-pipeline --query 'Stacks[0].Outputs'
```

Đưa nội dung root `lab2/` lên branch main của CodeCommit repository từ `RepositoryCloneUrl`. Đây là thao tác push source khi người học sẵn sàng thực hiện, **chưa được agent chạy**. Pipeline source stage có thể fail lần đầu vì repo còn rỗng; sau khi có main và source, polling tự kích hoạt. Theo dõi CodePipeline execution, CodeBuild phase logs, Taskcat report và workload stack; cần đủ cả bốn để chứng minh câu 2 hoàn tất end-to-end.

Quota: hiện Lab1 đã dùng VPC riêng tại us-west-2. Nếu đồng thời deploy Terraform Lab2, phải đảm bảo còn ít nhất một slot VPC cho Taskcat; dọn Terraform Lab2 sau minh chứng trước khi chạy câu 2 nếu quota không đủ. Không xóa bài cũ tự động.

### 4.5. Cleanup AWS

Dừng nguồn kích hoạt pipeline trước khi dọn. Xóa **workload stack `nt548-lab2-cfn` trước**, rồi mới xóa pipeline bootstrap để CF execution role còn tồn tại khi xóa workload. S3 artifact bucket, CodeCommit repo và KMS key có Retain để giữ source/minh chứng; dọn riêng sau khi đã lưu dữ liệu. State bucket phải giữ cho tới khi Terraform destroy thành công. Đừng xóa pipeline stack rồi cho rằng workload stack riêng cũng tự biến mất.

## 5. Câu 3 — Jenkins + Docker/Kubernetes + SonarQube (4 điểm)

### 5.1. Microservices và kiểm thử

- **Catalog:** `GET /products`, `GET /products/p1`, health/readiness.
- **Orders:** `POST /orders`, gọi Catalog qua HTTP, kiểm tra product/quantity rồi trả quotation/order response với số tiền integer cents.
- Đây là demo stateless cho CI/CD, không lưu order lâu dài. Không có dependency npm runtime bên ngoài.
- Test dùng `node:test`, có HTTP thật giữa hai server, kiểm tra totals, validation, JSON lỗi/body quá lớn, chống URL/path injection và xử lý upstream failure.

```bash
npm --prefix microservices ci
npm --prefix microservices run test:coverage
docker compose -f microservices/compose.yaml up --build -d --wait
node scripts/smoke.mjs
```

Ứng dụng hiện đã chạy local:

- Catalog: http://127.0.0.1:18081/products
- Orders health: http://127.0.0.1:18080/health

```bash
curl -fsS http://127.0.0.1:18080/orders -H 'Content-Type: application/json' \
  -d '{"productId":"p1","quantity":2}'
```

Mong đợi HTTP201, totalCents=10000. `reports/docker-smoke.json` lưu kết quả thực tế đã chạy. Docker containers chạy user node, filesystem read-only, drop capabilities, không publish port ra mọi interface.

### 5.2. Jenkins và SonarQube local

Image Jenkins đã build gồm Node24/npm, Docker CLI/buildx, kubectl, Python và plugins Pipeline/Git/Credentials/Sonar/JUnit. Có thể build lại và khởi động:

```bash
docker compose -f ci/compose.yaml up --build -d
```

- Jenkins: http://127.0.0.1:18090
- SonarQube: http://127.0.0.1:19000
- CI services cùng network `nt548-lab2-ci`; Jenkins gọi Sonar qua `http://sonarqube:9000`.
- Trên macOS Docker socket thường thuộc GID0 (mặc định compose). Linux cần đặt `DOCKER_GID` bằng group của docker.sock để user jenkins gọi daemon được.

Lần đầu mở Jenkins, lấy initial admin password từ container trong Terminal của bạn, tạo tài khoản quản trị và hoàn tất wizard. Không đưa password/token vào báo cáo. Mở SonarQube, thiết lập tài khoản, tạo project key `nt548-lab2-microservices`, tạo token dùng phân tích.

Trong Jenkins:

1. Credentials -> Secret text: lưu Sonar token (ví dụ ID `sonarqube-token`).
2. System -> SonarQube servers: name **`sonarqube`**, URL `http://sonarqube:9000`, chọn credential token vừa tạo.
3. Trong SonarQube tạo webhook tới **`http://jenkins:8080/sonarqube-webhook/`** (có dấu `/` cuối). Quality gate dùng `waitForQualityGate abortPipeline: true`, không được bỏ qua.
4. Tạo job loại Pipeline. Với chế độ local, chọn Pipeline script và dán nội dung `Jenkinsfile`; `LOCAL_SOURCE=true` copy source từ mount `/lab-source` sang workspace, loại `.local`, venv, state và reports. Không cần tạo GitHub repository. Khi có SCM sau này, có thể dùng Pipeline from SCM và `LOCAL_SOURCE=false`.
5. Nếu deploy Kubernetes, thêm credential loại Secret file ID **`kubeconfig-lab2`**. Nếu push registry, thêm Username/password ID **`docker-registry`**; password nên là registry access token.

Pipeline: Source -> unit/service tests + LCOV/JUnit -> Sonar analysis -> **quality gate** -> build images theo tag `BUILD_NUMBER-commit/local` -> push nếu bật -> apply Kubernetes -> rollout -> HTTP smoke. Reports được archive kể cả khi job fail. Scanner dùng `docker cp` để chuyển source, tránh lỗi bind workspace path khi Docker daemon nằm ngoài container Jenkins.

`python3 scripts/validate_jenkins.py` đã gọi parser thật trong container Jenkins tạm, trả PASS và dọn container đó. Đây là kiểm tra cú pháp/model, **không thay thế việc chạy analysis/quality gate trên SonarQube đã cấu hình**.

### 5.3. Kubernetes

Máy hiện có kubectl nhưng **chưa có current-context**. Cần bật Kubernetes trong Docker Desktop hoặc chuẩn bị cluster trước. Với Docker Desktop, images local và cluster phải cùng engine/kiến trúc; remote cluster cần `PUSH_IMAGES=true`, `IMAGE_PREFIX` trỏ registry/namespace có quyền pull. Private registry cần cấu hình imagePullSecrets trước khi deploy.

Manifest gồm Namespace, hai Deployments (mỗi service 2 replicas), hai ClusterIP Services; CPU/memory requests/limits, readiness/liveness probes, non-root UID1000, read-only filesystem, drop capabilities, không mount service-account token. Chỉ dùng Pod Security restricted; chưa khai báo NetworkPolicy hay HA database.

```bash
kubectl config current-context
python3 scripts/render_k8s.py --image-prefix nt548-lab2 --tag dev
kubectl apply -f reports/k8s-rendered.json
kubectl -n nt548-lab2 rollout status deployment/catalog --timeout=180s
kubectl -n nt548-lab2 rollout status deployment/orders --timeout=180s
kubectl -n nt548-lab2 port-forward service/orders 18082:8080
```

Trong Terminal khác, test tunnel (18082 để không đụng Docker Compose ở 18080):

```bash
APP_URL=http://127.0.0.1:18082 SMOKE_REPORT=reports/k8s-smoke.json node scripts/smoke.mjs
```

Đưa kubeconfig có endpoint truy cập được **từ container Jenkins** vào credential. Không dùng endpoint 127.0.0.1 của máy Mac trong container và không tắt TLS validation để chữa lỗi. Kubernetes Docker Desktop thường dùng hostname `kubernetes.docker.internal`; kiểm tra đúng cấu hình cluster của bạn. Dùng kubectl có version phù hợp cluster (image Jenkins mặc định 1.36.0).

Schema đã kiểm tra bằng:

```bash
docker run --rm -v "$PWD/k8s:/manifests:ro" ghcr.io/yannh/kubeconform:v0.7.0 \
  -strict -summary /manifests/manifests.json
```

Kubeconform PASS chỉ xác nhận schema, không chứng minh Pod Running/rollout thành công. Trivy/Snyk là tùy chọn của đề, chưa tích hợp trong bản này.

### 5.4. Cleanup local

```bash
docker compose -f microservices/compose.yaml down
docker compose -f ci/compose.yaml down
kubectl delete namespace nt548-lab2
```

Lệnh kubectl chỉ chạy khi đúng context và namespace của bài. Compose down giữ volumes Jenkins/Sonar để không mất cấu hình; chỉ dùng `down -v` khi thật sự muốn xóa dữ liệu local đó. Không dùng docker system prune vì có thể ảnh hưởng project khác.

## 6. Báo cáo và nộp bài

Sửa `docs/report.md`, điền lớp/nhóm/MSSV/phân công/thời gian thực tế. Tạo lại Word bằng `python3 scripts/build_report.py`, rồi chèn ảnh thực tế trong Word sau lần sinh cuối (sinh lại sẽ ghi đè chỉnh sửa trực tiếp). Hiện chưa có URL GitHub vì lựa chọn chỉ source local; không có link hoặc ảnh pipeline giả.

Minh chứng cần bổ sung khi chạy đầy đủ:

1. Câu1: workflow checks/Checkov, deploy success, Terraform state và tài nguyên AWS.
2. Câu2: CodeCommit main, execution CodePipeline, CodeBuild lint + Taskcat create/delete report, workload stack CREATE_COMPLETE.
3. Câu3: Jenkins stage view, JUnit/coverage, Sonar analysis và quality gate, images theo build tag, Kubernetes rollout/Pods/Services, smoke order response.

Source `.local`, private keys, AWS credentials, kubeconfig, tfstate và kế hoạch nhị phân đều bị loại khỏi Git. Nộp source, README, Word và các reports đã rà soát; không gọi kết quả source-local là pipeline end-to-end thành công.
