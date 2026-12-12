# Báo cáo cá nhân · Day26 Release gate — CaoThanhTung-2A202603982

> Mọi nhận định dưới đây đều dẫn bằng chứng trực tiếp từ các lần chạy có trace của MSSV `2A202603982`.

## 1. Thông tin

- Họ tên: Cao Thanh Tùng
- MSSV (trùng `student.yaml`): `2A202603982`
- Email: `26ai.tungct@vinuni.edu.vn`
- Link repository: `https://github.com/TungCTT/K5-Track2-DAY26-CaoThanhTung-2A202603982-LLMOps-AgentOps-Release-Observability`
- Dataset version (in ra khi chạy `eval`): `ds-0dbd564e18` (bộ chính `main`, 20 ticket) và `ds-a17cb14b16` (bộ cao điểm `peak`, 20 ticket)
- Hệ điều hành / Python: `Windows-11-10.0.26200-SP0` / `Python 3.12.10`

## 2. CP1 — Trace agent ADK

- Trace trên Langfuse Cloud (`https://jp.cloud.langfuse.com`, `user_id = 2A202603982`):
  - **Example 1** (span tool `say_hello`, `TOOL` + `GENERATION` `call_llm` + `AGENT` `agent_run [hello_agent]`): `trace_id = 896701d53c15381d095a5d5296b19844`
    ![CP1 Example 1](../../submission/evidence/cp1_ex1_hello_tool.png)
  - **Example 2** (trace name `hello-agent-request`, tags `['google-adk', 'cookbook']`, metadata `example = 'named-trace'`): `trace_id = b9124176ae5c6a6f08b7ec5d874bf617`
    ![CP1 Example 2](../../submission/evidence/cp1_ex2_named_trace.png)
  - **Example 3** (`research-pipeline`, span riêng từng agent `agent_run [researcher]` -> `agent_run [writer]` và 2 `call_llm` kèm token): `trace_id = db239520a08ca2964a463f8e1f2c070f`
    ![CP1 Example 3](../../submission/evidence/cp1_ex3_research_pipeline.png)
  - **Example 4** (`adk-request`, score `user-feedback = 1`, `NUMERIC`, comment `"The answer was helpful."`): `trace_id = 02da2be1f44accd8536c08ea901a9563`
    ![CP1 Example 4](../../submission/evidence/cp1_ex4_scored_trace.png)
- Vì sao Example 2 phải dùng `run_async()`: `propagate_attributes(...)` lưu `trace_name`, `tags` và `metadata` vào `contextvars` của OpenTelemetry trong coroutine hiện tại. Khi dùng `runner.run()` đồng bộ, Google ADK tạo thread/event-loop riêng khiến OTel context không truyền vào các span con. Dùng `runner.run_async()` chạy trong cùng async context nên các thuộc tính (`trace_name = "hello-agent-request"`, `tags = ["google-adk", "cookbook"]`, `metadata = {"example": "named-trace"}`) được gắn đầy đủ vào mọi span của trace `b9124176ae5c6a6f08b7ec5d874bf617`.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a` (version `v1`, `version_label = v1-417e8368` trên Langfuse).
- Trường nào nằm trong digest, trường nào không, vì sao:
  - Nằm trong digest (`PINNED_FIELDS`): `model`, `params`, `prompt`, `tools` (chỉ các trường có mặt trong bundle). Đây là các trường quyết định trực tiếp hành vi, định dạng đầu ra, độ trễ và chi phí của trợ lý.
  - Không nằm trong digest: `name`, `description`, `commit_message` và các trường mô tả khác. Chỉnh sửa ghi chú hoặc mô tả con người đọc không làm thay đổi hành vi runtime nên không cần tạo digest mới.
- Metric baseline v1 (report `submission/reports/eval-v1-417e8368.json`, `n=20`, `scored=20`, `judge_coverage=1.0`, `traced=true`):
  - `score`: `0.733333` (`73.3%`)
  - `category_acc`: `0.90` (`90.0%`) | `priority_acc`: `0.75` (`75.0%`) | `escalate_acc`: `0.55` (`55.0%`)
  - `json_valid_rate`: `1.0` (`100.0%`) | `tool_error_rate`: `0.0` (`0.0%`)
  - `p95_latency_ms`: `1082.3 ms` | `cost_per_item_usd`: `$0.000064`
- Field yếu nhất và 2 trace minh họa:
  - Field yếu nhất là **`escalate`** (`55.0%`, sai 9/20 ticket; tiếp theo là `priority` ở mức `75.0%`).
  - Trace 1: `trace_id = 83451e61b8fbdddbe1e9423f88e3af18` (`ticket_id = T001`): đơn `LX730226` quá hạn 2 ngày ở kho Huế (`gold: escalate=false`), nhưng v1 dự đoán sai thành `escalate=true`.
  - Trace 2: `trace_id = fcd6223c1dc2d53cff16af8aadad6fa4` (`ticket_id = T012`): khách báo màn hình 27 inch bị ướt hỏng mạch, cần xử lý gấp và dọa phản ánh lên báo chí (`gold: priority=P1, escalate=true`), nhưng v1 dự đoán sai thành `priority=P3, escalate=false` do `v1.yaml` chưa có luật `escalate` và định nghĩa `P1/P2/P3`.
  - Ảnh lọc trace Langfuse theo version `v1-417e8368` và chi tiết trace `T001`:
    ![Langfuse filter v1-417e8368](../../submission/evidence/cp2_langfuse_v1_filter.png)
    ![CP2 v1 T001](../../submission/evidence/cp4_v1_T001.png)
- Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:
  - Hàm `_production_bundle` / `run_release` tính lại `compute_digest` từ file `release/bundles/v1.yaml` và so với `digest` lưu trong `release/registry.json`. Nếu khác, CLI dừng ngay với thông báo `File release/bundles/v1.yaml đã bị sửa sau khi đăng ký` và không cho chạy eval/release.
  - Cơ chế này là đúng vì version trong registry là bất biến: nếu cho phép sửa trực tiếp file đã đăng ký, người vận hành không thể biết production đã chạy phiên bản nào và rollback sẽ không khôi phục đúng cấu hình cũ.

## 4. CP3 — Eval gate

- Lần `INCONCLUSIVE`:
  - Lệnh: `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json` rồi `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: **`INCONCLUSIVE`** (exit code `2`), lý do: `candidate có n=10 < min_samples (15)` (log lưu tại `submission/evidence/cp3_gate_inconclusive.txt`).
- Lần thử với bundle `scratch/`:
  - Bundle thử nghiệm `scratch/v1-temp.yaml` (`sha256:a20cae0b039ee835`) tăng `temperature` từ `0.2` lên `0.9`.
  - Lệnh: `python src/run.py eval --bundle scratch/v1-temp.yaml` (`score=65.0%` [cat `80.0%`, pri `70.0%`, esc `45.0%`]) rồi `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json`
  - Kết quả: **`FAIL`** (exit code `1`): 4 check đạt (`json_valid_rate = 1.0000 >= 0.95`, `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0005 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`), 1 check hỏng là **`score_drop = 0.0833 <= 0.02`** (`0.733333 - 0.650000 = 0.083333`; log tại `submission/evidence/cp3_gate_scratch_temp.txt`).
- `INCONCLUSIVE` khác `FAIL` thế nào, vì sao không được coi là `PASS`:
  - `FAIL` nghĩa là đã có đủ bằng chứng (đủ số mẫu, đủ độ phủ judge) và khẳng định được candidate vi phạm ít nhất một tiêu chí chất lượng/chi phí/độ trễ.
  - `INCONCLUSIVE` nghĩa là dữ liệu đánh giá chưa đủ độ tin cậy thống kê (ví dụ `n < 15` hoặc `judge_coverage < 0.9`) nên chưa kết luận được candidate tốt hay xấu; theo nguyên tắc an toàn phát hành, thiếu bằng chứng không bao giờ được tự động cho qua (`PASS`).
- Vì sao `score_drop` so với baseline:
  - Ngưỡng tuyệt đối cố định không phát hiện được lỗi "tụt vài điểm nhưng vẫn nằm trên ngưỡng" và không thích ứng theo độ khó bộ ticket. So với `baseline` (bản đang chạy production) đảm bảo candidate không làm tụt chất lượng vượt quá `score_drop_max = 0.02`.

## 5. CP4 — Candidate và phát hành

- Thay đổi trong `release/bundles/v2.yaml` (`sha256:3f6c093a838c39c8`), nhắm vào điểm yếu CP2:
  - Giữ nguyên `model: logix-mini`, `temperature: 0.2`, `max_tokens: 256` và schema tool `lookup_order` (`order_id: string`).
  - Bổ sung định nghĩa rõ ràng cho từng mức `P1`, `P2`, `P3`, thêm luật điều kiện cho `escalate` (nhắm trực tiếp vào field yếu nhất `escalate` 55.0% và `priority` 75.0% ở CP2), và thêm 1 ví dụ JSON ngắn gọn.
- Metric v1 → v2 (từ `submission/reports/rel-acbd4a5b6c-baseline.json` và `rel-acbd4a5b6c-candidate.json`):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:3f6c093a838c39c8`) |
|---|---|---|
| `score` | `73.3%` (`0.733333`) | `90.0%` (`0.900000`) |
| `category` / `priority` / `escalate` | `90.0%` / `75.0%` / `55.0%` | `95.0%` / `90.0%` / `85.0%` |
| `p95 latency` | `1082.3 ms` | `1117.3 ms` |
| `cost / item` | `$0.000064` | `$0.000076` |

- Đánh đổi cost/latency so với giới hạn trong policy (`release/policy.yaml`):
  - Prompt dài hơn làm `p95_latency_ms` tăng `+35.0 ms` (`p95_latency_ratio = 1.0323`, nằm xa dưới trần `1.3`) và `cost_per_item_usd` tăng `+$0.000012` (`cost_ratio = 1.1875`, dưới trần `2.0`). Đổi lại `score` tăng `+16.7%`, riêng `escalate_acc` tăng `+30.0%` (`55.0% -> 85.0%`) và `priority_acc` tăng `+15.0%` (`75.0% -> 90.0%`).
- Release `paused` (judge-timeout) và `promoted`:
  - `paused`: `release_id = rel-9f2b4e43ca` (`--judge-timeout 0.3`, `judge_coverage = 0.70 < 0.90` ở cả baseline và candidate → `INCONCLUSIVE` → `paused`, production giữ `v1`). Evidence: `submission/reports/rel-9f2b4e43ca-{baseline,candidate,gate}.json`, `submission/evidence/cp4_release_paused.txt`.
  - `promoted`: `release_id = rel-acbd4a5b6c` (`PASS`, `score_drop = -0.1667 <= 0.02` → `promoted`, production chuyển sang `v2`). Evidence: `submission/reports/rel-acbd4a5b6c-{baseline,candidate,gate}.json`, `submission/evidence/cp4_release_promoted.txt`.
- Link PR có check `eval-gate` xanh (nhánh `feat/v2-bundle` → `main`): https://github.com/TungCTT/K5-Track2-DAY26-CaoThanhTung-2A202603982-LLMOps-AgentOps-Release-Observability/pull/1
  ![PR #1 eval-gate pass](../../submission/evidence/cp4_pr1_eval_gate_pass.png)
- So sánh trace v1 và v2 trên cùng một ticket:
  - Ticket `T001` (`LX730226`, trễ 2 ngày ở kho Huế, gold `escalate = false`): v1 (`trace_id = 83451e61b8fbdddbe1e9423f88e3af18`, version `v1-417e8368`) đoán sai `escalate: true` (`field_accuracy = 0.67`); v2 (`trace_id = de47510c5eec08cf8bd849b43b763132`, version `cand-3f6c093a` khi chạy release candidate cho bundle v2) trả về đúng `{"category": "giao_tre", "priority": "P2", "escalate": false}` (`field_accuracy = 1.00`).
    ![Trace v1 T001](../../submission/evidence/cp4_v1_T001.png)
    ![Trace v2 T001](../../submission/evidence/cp4_v2_T001.png)
  - Ticket `T027` (hỏi đổi số điện thoại, gold `priority = P3`): v1 (`trace_id = b0453dc149347ce7bca9d478cf4cc947`) đoán sai `P1`; v2 (`trace_id = f501821bf2ff130318ff8b04a9ef67f4`) trả về đúng `P3`.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC theo `release/audit_log.jsonl`, GMT+7 là +07:00):
  1. `2026-12-12T09:04:28+00:00` (`rel-47f9024b5e`): Chạy `release --candidate release/bundles/v3-hotfix.yaml` → gate trả **`FAIL`** → **`blocked`** (production giữ nguyên `v2`).
  2. `2026-12-12T09:04:34+00:00` (`rel-6e2dddcfa5`): Sales yêu cầu đẩy gấp → chạy `release` với `--override emergency-promotion-v1 --ticket INC-2601` → **`override-promoted`** (`production` chuyển sang `v3`).
  3. Sau override (`eval --label production`, `eval-v3-hotfix-f0361655.json`): Quan sát production thấy `tool_error_rate = 100.0%`, `priority_acc` tụt còn `65.0%`, `p95` tăng gần gấp đôi lên `2137.3 ms`.
  4. `2026-12-12T09:04:39+00:00` (`rel-3c38620579`): Chạy `rollback --to-version 2 --ticket INC-2601` → **`rolled-back`** (`production` quay về `v2`).
- **Thay đổi trong hotfix** (`diff` giữa `v2.yaml` và `v3-hotfix.yaml`):
  - Trường pinned khác nhau: `['tools']`.
  - Cụ thể, trong tool `lookup_order`, tham số `{"order_id": "string"}` bị đổi tên thành `{"orderId": "string"}` (camelCase) với commit message *"Đồng bộ naming camelCase theo Order API v2"* (`sha256:f0361655254a1fc2`).
- **Nguyên nhân gốc** và chuỗi bằng chứng:
  - **Trường bị đổi**: `tools[0].parameters` đổi `order_id` → `orderId`, không khớp với backend `lookup_order` vốn bắt buộc tham số `order_id`.
  - **Biểu hiện trong trace** (Langfuse version `v3-f0361655`, report `submission/reports/eval-v3-hotfix-f0361655.json`): toàn bộ 14/14 ticket cần tra cứu đơn đều dính `tool_error = true` với lỗi `400 Bad Request: missing required parameter 'order_id'`, làm latency tăng thêm 1200 ms mỗi lượt và khiến trợ lý không đọc được trạng thái đơn để gán `priority`:
    - `trace_id = 60e21616014f91672e51c3d45cbbee9b` (`T001`, `latency_ms = 2061.4 ms`, `tool_error = true`, đoán sai `priority: P3` thay vì `P2`).
    - `trace_id = 3dfca0259fc96f56d84627ed2b0e8e50` (`T010`, `latency_ms = 2137.3 ms`, `tool_error = true`, đoán sai `priority: P1` thay vì `P2`).
    - `trace_id = 01309c0c4cd0aa619e6301b673cf2faf` (`T023`, `latency_ms = 2147.1 ms`, `tool_error = true`, đoán sai `priority: P1` và `escalate: true` thay vì `P2`/`false`).
    - Ảnh trace lỗi `tool_error` trên Langfuse (`T001` và `T010`, có span `lookup_order` báo `Error`):
      ![CP5 v3 tool_error T001](../../submission/evidence/cp5_v3_tool_error_T001.png)
      ![CP5 v3 tool_error T010](../../submission/evidence/cp5_v3_tool_error_T010.png)
  - **Check gate hỏng** (`rel-47f9024b5e-gate.json`):
    - `tool_error_rate`: **`1.0000`** (ngưỡng `<= 0.05`) — hỏng.
    - `score_drop`: **`0.0833`** (`0.9000 - 0.8167`, ngưỡng `<= 0.02`) — hỏng.
    - `p95_latency_ratio`: **`1.9129`** (`2137.3 / 1117.3`, ngưỡng `<= 1.3`) — hỏng.
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này có bị bắt không?
  - Nếu policy chỉ kiểm tra ngưỡng tuyệt đối cho `score` (ví dụ `score >= 0.70` hay `0.80`): bản `v3-hotfix` đạt `score = 81.7%` (thậm chí cao hơn baseline `v1` 73.3%!), và `json_valid_rate` vẫn đạt `100.0%` nên **sẽ lọt qua ngưỡng điểm chất lượng** nếu không có `score_drop` so với `v2` (90.0%).
  - Tuy nhiên, nếu policy có ngưỡng tuyệt đối cho `tool_error_rate <= 0.05` thì lỗi này vẫn bị bắt ở check `tool_error_rate = 1.0000`. Điều đó cho thấy cần kết hợp cả chỉ số vận hành (`tool_error_rate`, `latency`) và check tương đối so với baseline (`score_drop`, `p95_latency_ratio`) để không bỏ sót lỗi suy giảm chất lượng còn nằm trên ngưỡng sàn.
- **Override:**
  - `name = emergency-promotion-v1`, `reason = "Sales yeu cau phat hanh khan cap hotfix trong dem"`, `ticket = "INC-2601"`.
  - Kiểm soát override: chỉ cho phép các tên override nằm trong `allowed_overrides` của `policy.yaml`, bắt buộc có `reason` và `ticket` sự cố hợp lệ (không rỗng), ghi vết bất biến vào `audit_log.jsonl`, đặt TTL / yêu cầu theo dõi production ngay sau override và tự động cảnh báo hoặc bắt buộc review hậu kiểm trong 24h.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Phat hien regression tren production sau khi override v3-hotfix" --ticket INC-2601`
  - Thời gian thực hiện: dưới 1 giây (chỉ cập nhật con trỏ nhãn `production` từ `v3` về `v2` trong `registry.json` và mirror sang Langfuse Prompt Management, ghi dòng audit `rel-3c38620579`).
  - Vì sao nhanh hơn rollback code: `v2` (`sha256:3f6c093a838c39c8`) đã được đăng ký bất biến sẵn trong registry cùng đầy đủ prompt/model/params/tools; rollback chỉ cần dời nhãn `production` về `v2` thay vì build lại image, chạy lại test hay re-deploy ứng dụng.
- **Phòng ngừa:**
  - Bắt buộc hợp đồng schema (contract test) giữa khai báo `tools` trong bundle và backend API trước khi mở PR.
  - Không cho phép override khi `tool_error_rate > 0.20` hoặc khi lỗi ảnh hưởng trên 50% tác vụ gọi tool; gắn branch protection chặn merge nếu `eval-gate` trên GitHub Actions đỏ.
- Link PR có check `eval-gate` đỏ (nhánh `fix/v3-hotfix` → `main`): https://github.com/TungCTT/K5-Track2-DAY26-CaoThanhTung-2A202603982-LLMOps-AgentOps-Release-Observability/pull/2
  ![PR #2 eval-gate fail](../../submission/evidence/cp5_pr2_eval_gate_fail.png)

## 7. Bonus

- **B1 — Canary** (`src/lab/canary.py`, `tests/test_my_canary.py`):
  - Ba test tự viết kiểm tra: (1) session đang mở giữ nguyên cohort `"stable"`/`"canary"` khi tăng tỉ lệ `5% -> 25% -> 50%` hoặc giảm về `0%`; (2) `abort()` đặt `aborted=True`, `canary_percent=0`, trả về danh sách session `"canary"` sắp tăng dần để drain, và định tuyến mọi session mới về `"stable"` kể cả khi gọi lại `set_percent(100)`; (3) `end_session()` giải phóng assignment để session mới sau đó nhận tỉ lệ mới.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: `bucket(session_id)` là hằng số (ví dụ `bucket = 18`), nếu mỗi lượt đều so sánh lại `bucket(session_id) < canary_percent` thì khi nâng canary từ `5%` lên `25%`, session đó ở lượt 1 đang chạy `stable` (`18 >= 5`) sẽ bị nhảy sang `canary` (`18 < 25`) ngay giữa hội thoại. Do đó phải lưu trạng thái `assignments[session_id]` ngay lần đầu gán.
- **B2 — Drift** (`src/lab/drift.py`, `submission/evidence/b2_drift.txt`, `submission/reports/eval-v2-3f6c093a.json`):
  - `PSI = 0.0485` → mức **`stable`** (`< 0.1`): tỉ lệ `giao_tre` tăng từ `50.0%` (bộ 20 ticket thường) lên `57.5%` (mùa cao điểm), `hang_hong` giảm `10.0% -> 5.0%`, `sai_dia_chi` giảm `20.0% -> 17.5%`.
  - Metric production (`v2`, bundle không đổi) trên dữ liệu `peak` (`ds-a17cb14b16`): dù bundle giữ nguyên và `PSI` chỉ ở mức `0.0485`, `score` vẫn giảm từ **`90.0%`** (`main`) xuống **`85.0%`** (`peak`), `category_acc` giảm từ `95.0%` xuống `80.0%`, và `json_valid_rate` giảm từ `100.0%` xuống `95.0%` (cho thấy dữ liệu cao điểm có thêm nhiễu/mẫu khó nằm ngoài phân phối category đơn thuần).
  - Đề xuất ngưỡng cảnh báo để tránh báo động giả: kết hợp cửa sổ trượt đủ lớn (`n >= 100` hoặc theo ngày thay vì từng giờ ít mẫu), đặt mức `watch` khi `0.10 <= PSI <= 0.20` liên tiếp 2 cửa sổ và chỉ bắn alert khẩn khi `PSI > 0.20` hoặc khi đồng thời phát hiện suy giảm chất lượng/độ hợp lệ JSON (`json_valid_rate < 0.95`).

## 8. Khó khăn và cách xử lý

- Python 3.11 trên máy có entry launcher `py -3.11` nhưng file thực thi bị thiếu trên ổ đĩa (`C:\Users\cutcu\AppData\Local\Programs\Python\Python311\python.exe`), trong khi mặc định hệ thống là Python 3.14.2. Đã kiểm tra bằng `py -0p` và dùng `py -3.12` (đáp ứng `Python >= 3.10` trong `requirements.txt`) để tạo `.venv` ổn định.
- Khi truy vấn API public Langfuse Cloud để kiểm tra lại trace CP1, endpoint v3 (`GET /api/public/traces`, `/api/public/scores`) đã bị tắt (`410 LANGFUSE_V3_API_REMOVED`). Đã chuyển sang endpoint v2/v3 mới (`/api/public/v2/observations` và `/api/public/v3/scores`) để xác minh đủ 4 trace và score `user-feedback=1`.
- Quá trình tạo PR trên GitHub cần giữ đúng thứ tự lịch sử commit (`v1` trên `main` → PR #1 `v2` xanh → `v2` trên `main` → PR #2 `v3-hotfix` đỏ) nên cần tách nhánh `feat/v2-bundle` và `fix/v3-hotfix` rõ ràng trước khi chạy tiếp các lệnh release cục bộ.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md`:
  - C1 (Trace ADK): `10/10` (đã đủ 4 ảnh trace CP1)
  - C2 (Release unit & baseline): `15/15` (đã có ảnh lọc Langfuse theo `v1-417e8368` và trace minh họa)
  - C3 (Eval gate): `25/25`
  - C4 (Candidate & phát hành): `20/20` (đã có ảnh PR #1 xanh và cặp ảnh so trace `T001` v1/v2)
  - C5 (Sự cố hotfix): `20/20` (đã có ảnh PR #2 đỏ và 2 ảnh trace `tool_error` v3)
  - C6 (Báo cáo & nộp bài): `10/10` (chỉ cần điền Email và push commit cuối)
  - Bonus B1 + B2: `5/5 + 5/5 = 10/10`
- Điều học được nhiều nhất: hiểu rõ bản chất release unit bất biến (config + prompt + params + tools được băm digest), vai trò của `INCONCLUSIVE` trong eval gate, tầm quan trọng của `score_drop` tương đối so với baseline, và cách rollback tức thì bằng dời nhãn kết hợp trace Langfuse theo version để điều tra sự cố.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `RULES.md`, `SUBMISSION.md`, tài liệu Google ADK & Langfuse OpenTelemetry integration.
- Công cụ AI đã dùng, dùng cho phần nào: Antigravity (Gemini) hỗ trợ thiết lập môi trường CP0, chạy kiểm chứng CLI/Langfuse và tổng hợp số liệu báo cáo từ các file report JSON do CLI sinh ra.
