# Self-correcting Creative Pipeline — MVP Vita Dream

Hệ thống thử nghiệm để đánh giá ảnh quảng cáo trong bộ dữ liệu Vita Dream, tạo hướng dẫn sửa lỗi và đánh giá lại ảnh sau khi người dùng chỉnh sửa qua **ChatGPT đã kết nối Vita Dream MCP**. Quy trình hiện tại là **bán tự động**: Python xử lý đánh giá, lưu lịch sử và chuẩn bị prompt; người dùng gửi prompt trong ChatGPT và tải ảnh kết quả về.

> Trạng thái kết nối: Python MCP Client đã truy cập được endpoint và đọc OAuth Discovery, nhưng đăng ký OAuth client trực tiếp bị từ chối. Vì vậy MVP chưa gọi Dream MCP từ Python. Việc ChatGPT đã kết nối Dream không cấp quyền truy cập tương ứng cho ứng dụng Python.

## Mục lục

1. [Vì sao chọn kiến trúc này](#vì-sao-chọn-kiến-trúc-này)
2. [Sơ đồ luồng hệ thống](#sơ-đồ-luồng-hệ-thống)
3. [Thành phần và khả năng hiện có](#thành-phần-và-khả-năng-hiện-có)
4. [Chuẩn bị và cài đặt trên Windows](#chuẩn-bị-và-cài-đặt-trên-windows)
5. [Chạy ứng dụng](#chạy-ứng-dụng)
6. [Hướng dẫn demo từng bước](#hướng-dẫn-demo-từng-bước)
7. [Đọc kết quả đánh giá](#đọc-kết-quả-đánh-giá)
8. [API, dữ liệu và kết quả xuất](#api-dữ-liệu-và-kết-quả-xuất)
9. [Kiểm thử và xử lý lỗi thường gặp](#kiểm-thử-và-xử-lý-lỗi-thường-gặp)
10. [Giới hạn hiện tại](#giới-hạn-hiện-tại)

## Vì sao chọn kiến trúc này

Kết quả kiểm tra kết nối trực tiếp với Dream cho thấy DNS, HTTPS và OAuth Discovery hoạt động, nhưng MCP endpoint trả HTTP 401 khi chưa xác thực. Bước Dynamic Client Registration bị từ chối, nên Python chưa thể hoàn tất OAuth, MCP initialize hoặc lấy danh sách công cụ. Không thể dùng token/cookie của ChatGPT để thay thế OAuth client riêng của ứng dụng.

Do ChatGPT của người dùng đã kết nối Dream MCP, **ChatGPT Handoff** là cách khả thi để thử nghiệm luồng sửa ảnh mà vẫn giữ đúng ranh giới quyền truy cập. Hệ thống tạo prompt có Run ID, Test ID, Asset ID, Request ID, artifact URL, brief và lỗi được phát hiện. Người dùng tự gửi prompt trong ChatGPT, tải ảnh kết quả về và upload để Python đánh giá lại. ChatGPT Handoff không đồng nghĩa với tích hợp API tự động hoặc đảm bảo Dream có công cụ chỉnh sửa ảnh; prompt yêu cầu Dream báo rõ nếu không hỗ trợ.

Các lựa chọn còn lại phục vụ khả năng kiểm chứng của MVP:

| Thành phần | Lý do chọn | Vai trò thực tế |
| --- | --- | --- |
| Excel + Pandas/Openpyxl | Tận dụng dataset có sẵn, không sửa file gốc | Đọc brief, Test ID, ID tham chiếu, tỷ lệ mong đợi; loại các request render lỗi 429 |
| Pillow rule evaluator | Kiểm tra được định dạng, kích thước và tỷ lệ bằng dữ liệu ảnh | Phát hiện E06 và ảnh không hợp lệ |
| Tesseract OCR | Đọc văn bản trên ảnh khi máy có Tesseract và dữ liệu ngôn ngữ | Trích xuất chữ, kiểm tra một số dòng bắt buộc được ghi rõ trong brief |
| OpenAI Vision qua API cấu hình riêng | Đánh giá các lỗi thị giác khó xử lý bằng luật, như logo, sản phẩm, bố cục | Trả lỗi E01–E10 có bằng chứng; kết quả AI cần người xem xét khi có nghi vấn |
| SQLite | Lưu trạng thái và lịch sử giữa các lần tải lại trang | Run, lần đánh giá, prompt handoff, lượt sửa |
| Streamlit | Giao diện demo nhanh cho upload, review, handoff và so sánh | Có thể chạy độc lập với FastAPI |
| FastAPI | Cho phép tích hợp hệ thống khác sau này | Cung cấp endpoint cho case, run, upload và benchmark |

Các nhãn lỗi cũ trong Excel **không được đưa vào evaluator** và không tự động được xem là ground truth. Precision, Recall và F1 chỉ có ý nghĩa khi có nhãn được con người xác nhận.

## Sơ đồ luồng hệ thống

![Sơ đồ luồng Self-correcting Creative Pipeline](docs/system_flow.svg)

Ảnh SVG ở trên có thể mở trực tiếp từ file [docs/system_flow.svg](docs/system_flow.svg). Tóm tắt nhánh xử lý:

~~~mermaid
flowchart TD
    A[Excel / ảnh upload] --> B[Quality Evaluator: Rule + OCR + Vision]
    B --> C{Kết quả}
    C -->|PASS| D[COMPLETED]
    C -->|NEEDS_REVIEW hoặc NOT_EVALUATED| E[HUMAN_REVIEW]
    C -->|FAIL| F[Correction Engine tạo prompt]
    F --> G[AWAITING_CORRECTION trong SQLite]
    G --> H[Người dùng copy prompt sang ChatGPT + Vita Dream MCP]
    H --> I[Người dùng tải và upload ảnh đã sửa]
    I --> J[Đánh giá lại toàn bộ tiêu chí]
    J --> K[So sánh lỗi đã sửa / còn lại / mới]
    K -->|PASS| D
    K -->|FAIL, còn lượt| F
    K -->|Hết 3 lượt hoặc không đánh giá đủ| E
~~~

**Ranh giới quan trọng:** mũi tên từ dashboard sang ChatGPT và từ Dream về dashboard là thao tác của người dùng. Ứng dụng Python không tự điều khiển trang ChatGPT, không đọc cookie và không gọi công cụ Dream trực tiếp.

## Thành phần và khả năng hiện có

- <code>app/services/dataset_service.py</code>: đọc workbook, kiểm tra các cột cần thiết, loại request lỗi 429. Với dataset hiện tại có **20 bản ghi, 18 case đủ điều kiện đánh giá ảnh và 2 request 429 bị loại**.
- <code>app/services/image_service.py</code>: kiểm tra nội dung ảnh thật và phần mở rộng; lưu ảnh gốc trong <code>images/original/</code>, ảnh sửa trong <code>images/corrected/</code>. Upload mới không ghi đè file đang có.
- <code>app/evaluators/</code>: kết hợp Rule, OCR và Vision. Lỗi gồm E01 thương hiệu/logo, E02 chữ, E03 màu thương hiệu, E04 CTA/thông tin bắt buộc, E05 sản phẩm/nội dung, E06 tỷ lệ/kích thước, E07 biến dạng, E08 bố cục/cắt che, E09 vị trí/nhất quán vật thể, E10 nội dung không phù hợp hoặc tuyên bố ngoài brief.
- <code>app/correction/</code> và <code>app/integrations/chatgpt_handoff.py</code>: tạo hướng dẫn sửa và prompt để người dùng chuyển sang ChatGPT. Lưu prompt theo Run ID.
- <code>app/pipeline/self_correcting_loop.py</code>: quản lý trạng thái và tối đa 3 lần nộp ảnh sửa cho một run; đánh giá lại cả 10 nhóm lỗi, không chỉ lỗi được yêu cầu sửa.
- <code>app/database.py</code>: lưu run, evaluation và correction vào SQLite.
- <code>dashboard.py</code>: 5 trang Dataset, Quality Evaluation, Correction Handoff, Before & After, Benchmark.
- <code>app/main.py</code>: API tương ứng, chạy riêng khi cần.

Trạng thái đánh giá ảnh (<code>PASS</code>, <code>FAIL</code>, <code>NEEDS_REVIEW</code>, <code>NOT_EVALUATED</code>) khác trạng thái quy trình (<code>AWAITING_CORRECTION</code>, <code>HUMAN_REVIEW</code>, <code>COMPLETED</code>...). Một ảnh chỉ được <code>PASS</code> tự động khi các evaluator đều hoàn thành và không phát hiện lỗi; thiếu OCR hoặc Vision có thể dẫn đến <code>NEEDS_REVIEW</code> nếu không có lỗi khác.

## Chuẩn bị và cài đặt trên Windows

Yêu cầu: Windows PowerShell, Python 3.12, file <code>Vita_Dream_Creative_Test_Dataset_final.xlsx</code> trong <code>F:\pipeline</code>. Chạy các lệnh dưới đây tại **PowerShell**, trong thư mục dự án:

~~~powershell
Set-Location F:\pipeline
py -3.12 --version
if (!(Test-Path .\.venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
if (!(Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
~~~

Không chạy lại lệnh sao chép nếu đã cấu hình <code>.env</code>; lệnh trên chỉ tạo file khi chưa tồn tại. Mở <code>.env</code> và điền cấu hình:

~~~env
VISION_PROVIDER=openai
VISION_API_KEY=<API key thuộc OpenAI API project của bạn>
VISION_MODEL=<model có quyền gọi Responses API và hỗ trợ ảnh>
CORRECTION_PROVIDER=chatgpt_handoff
DATABASE_URL=sqlite:///./pipeline.db
MAX_CORRECTION_ATTEMPTS=3
DATASET_PATH=Vita_Dream_Creative_Test_Dataset_final.xlsx
~~~

Cấu hình mẫu có trong <code>.env.example</code>. Không dán API key vào README, mã nguồn hoặc ảnh chụp màn hình. ChatGPT Plus và OpenAI API là hai hình thức truy cập khác nhau; kết nối Dream trong ChatGPT cũng không cung cấp API key Vision. Nếu chưa có key, có thể để trống ba biến Vision để chạy Rule/OCR; các tiêu chí Vision sẽ ghi <code>NOT_EVALUATED</code>. Model cần được kiểm tra bằng **Responses request thực tế**; việc model lookup trả HTTP 200 chưa đủ chứng minh model dùng được với project.

**OCR tùy chọn:** package <code>pytesseract</code> đã nằm trong requirements, nhưng còn cần cài chương trình Tesseract OCR trên Windows và dữ liệu ngôn ngữ <code>vie</code>, <code>eng</code>. Xác nhận bằng:

~~~powershell
tesseract --version
tesseract --list-langs
~~~

Nếu báo không tìm thấy lệnh hoặc thiếu <code>vie</code>, thêm thư mục chứa <code>tesseract.exe</code> vào PATH và cài dữ liệu ngôn ngữ tương ứng, sau đó mở PowerShell mới và chạy lại Streamlit. Chưa có OCR, hệ thống ghi lý do trong <code>evaluator_notes</code>; không tạo văn bản OCR giả.

## Chạy ứng dụng

### Cách nhanh nhất: chỉ chạy dashboard

Trong **PowerShell 1**:

~~~powershell
Set-Location F:\pipeline
.\.venv\Scripts\python.exe -m streamlit run .\dashboard.py
~~~

Mở địa chỉ Streamlit in ra terminal, thông thường **http://localhost:8501**. Dashboard truy cập dataset và SQLite trực tiếp nên **không cần bật FastAPI** để demo bằng giao diện. Giữ cửa sổ PowerShell này mở trong lúc dùng.

### Nếu muốn dùng API

Trong **PowerShell 2** riêng:

~~~powershell
Set-Location F:\pipeline
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
~~~

Mở **http://127.0.0.1:8000/docs** để xem và thử API; **http://127.0.0.1:8000/health** để kiểm tra ứng dụng. Trang **http://127.0.0.1:8000/** không phải dashboard. Khi sửa <code>.env</code>, khởi động lại tiến trình Streamlit và Uvicorn để cấu hình được đọc lại. Dừng từng tiến trình bằng <code>Ctrl+C</code> trong cửa sổ PowerShell tương ứng.

## Hướng dẫn demo từng bước

1. **Dataset:** chọn một Test ID, ví dụ <code>T01_V1</code>. Xem prompt/brief, Asset ID, artifact URL và tỷ lệ mong đợi. Nếu chưa có ảnh local, bấm **Open Original Dream Artifact**, tải ảnh bằng giao diện được cấp quyền rồi upload ảnh tại **Upload original image**. Artifact URL có thể là một trang Dream; chương trình không coi đó là URL ảnh trực tiếp.
2. Bấm **Evaluate**. Chương trình tạo Run ID mới, lưu ảnh và chạy Rule, OCR, Vision tùy cấu hình. Ghi lại Run ID để chọn đúng lần chạy về sau. Không nên bấm Evaluate lần nữa cho cùng lần thử nếu chỉ muốn xem lại kết quả; mỗi lần bấm sẽ tạo run mới.
3. **Quality Evaluation:** mở expander có Test ID/Run ID tương ứng. Xem <code>status</code>, <code>checks</code>, danh sách <code>defects</code>, <code>evidence</code>, <code>expected</code>, <code>actual</code> và <code>evaluator_notes</code>. Nếu có lỗi nghi là AI nhận sai, xác minh bằng mắt và brief trước khi gửi yêu cầu sửa.
4. Nếu kết quả là <code>FAIL</code>, run vào <code>AWAITING_CORRECTION</code> và prompt handoff đã được **tạo tự động**. Nút **Generate Correction Prompt** ở Quality Evaluation hiển thị lại prompt đã lưu; nó không gửi job Dream.
5. **Correction Handoff:** chọn đúng run, bấm **Copy Correction Prompt**, sau đó **Open ChatGPT**. Dán prompt vào cuộc hội thoại ChatGPT đã kết nối Vita Dream MCP; nếu Dream không truy cập được Asset ID hoặc artifact, đính kèm ảnh gốc theo cách được phép. Chỉ yêu cầu một job chỉnh sửa, không gửi lại job khi timeout; kiểm tra trạng thái bằng ID nếu có. Nếu Dream không hỗ trợ sửa trực tiếp, quyết định có tạo lại ảnh hay không trước khi tiếp tục.
6. Tải ảnh đã sửa thực sự từ ChatGPT/Dream, upload vào **Upload corrected image returned by Dream**. Điền Asset ID và Request ID mới nếu Dream trả về; để trống nếu không có. Bấm **Re-evaluate corrected image**. Ảnh sẽ được lưu với số attempt và được đánh giá lại.
7. **Before & After:** chọn đúng run để xem ảnh gốc/ảnh mới nhất và các mã lỗi **Resolved**, **Remaining**, **New**, số lượt sửa và trạng thái cuối. Nếu run vào <code>HUMAN_REVIEW</code>, người đánh giá có thể chọn **Approve after human review** hoặc **Reject after human review**. Quyết định này là đánh giá của con người, không phải AI tự chứng minh ảnh đạt.
8. **Benchmark:** xem chỉ số từ các run đã lưu. Bấm **Export result files** nếu cần file Excel/JSON. Dữ liệu đã nhập vẫn ở SQLite khi tải lại dashboard.

Nếu lần đầu đã đạt <code>PASS</code>, run vào <code>COMPLETED</code> và không cần handoff. Nếu còn lỗi và còn lượt sửa, hệ thống tạo handoff tiếp theo; tối đa **3 ảnh sửa** mỗi run. Nếu không đủ căn cứ đánh giá hoặc đã hết lượt, cần người xem xét.

## Đọc kết quả đánh giá

| Trường | Ý nghĩa |
| --- | --- |
| <code>status</code> | <code>FAIL</code> khi có lỗi được báo; <code>PASS</code> khi mọi evaluator hoàn thành và không báo lỗi; <code>NEEDS_REVIEW</code> khi chưa phát hiện lỗi nhưng thiếu phép kiểm tra; <code>NOT_EVALUATED</code> khi đánh giá không thực hiện được |
| <code>defects</code> | Lỗi được phát hiện kèm mã, mô tả, mức độ, bằng chứng và đề xuất; danh sách rỗng **không chứng minh ảnh đạt** nếu còn evaluator chưa chạy |
| <code>checks</code> | Trạng thái riêng của <code>rule</code>, <code>ocr</code>, <code>vision</code> |
| <code>evaluator_notes</code> | Lý do OCR/Vision không chạy hoặc thông báo từ API |
| <code>width</code>, <code>height</code>, <code>aspect_ratio</code> | Kích thước/tỷ lệ đo trực tiếp từ ảnh |
| <code>latency_ms</code> | Thời gian chạy evaluator, không bao gồm thời gian người dùng chờ ChatGPT/Dream |
| <code>cost</code> | Để trống khi chưa có dữ liệu chi phí thực tế |

Vision LLM có thể báo lỗi chưa chính xác. Ví dụ, nếu brief cho phép ghi “Tiệm Bánh HOÀNG TỬ BÉ” thì việc có chữ “Tiệm Bánh” chưa chắc là E01; bố cục không che sản phẩm thì chưa đủ bằng chứng cho E08. Xem ảnh và brief trước khi chuyển prompt sửa.

## API, dữ liệu và kết quả xuất

Các endpoint hiện có: <code>GET /health</code>, <code>GET /cases</code>, <code>GET /runs</code>, <code>GET /runs/{run_id}</code>, <code>GET /runs/{run_id}/handoff</code>, <code>GET /benchmark</code>; <code>POST /runs</code> (form <code>test_id</code> và ảnh tùy chọn), <code>POST /runs/{run_id}/corrected</code> (ảnh cùng Asset/Request ID tùy chọn), <code>POST /runs/{run_id}/review</code> và <code>POST /exports</code>. Danh sách run rút gọn từ <code>GET /runs</code> không chứa evaluations; dùng <code>GET /runs/{run_id}</code> để lấy chi tiết.

| Đường dẫn | Nội dung |
| --- | --- |
| <code>Vita_Dream_Creative_Test_Dataset_final.xlsx</code> | Dataset gốc, ứng dụng chỉ đọc |
| <code>.env</code> | Cấu hình cục bộ và API key, không đưa vào Git |
| <code>pipeline.db</code> | SQLite: run, kết quả đánh giá, prompt, lượt sửa, trạng thái |
| <code>images/original/</code> | Ảnh gốc đã upload |
| <code>images/corrected/</code> | Ảnh đã sửa, tên có attempt |
| <code>results/evaluation_results.xlsx</code> | Các lần đánh giá đã lưu, tạo khi bấm Export |
| <code>results/correction_results.xlsx</code> | Lịch sử handoff/lượt sửa, tạo khi bấm Export |
| <code>results/benchmark_report.json</code> | Chỉ số và tổng hợp run, tạo khi bấm Export |

Benchmark hiện tính trên **run/evaluation đã lưu**, không phải báo cáo hiệu quả sản xuất toàn bộ dataset. “Evaluated images” trong dashboard đếm số bản ghi evaluation, bao gồm các lần đánh giá lại. Precision/Recall/F1 là N/A vì chưa có ground truth được con người xác nhận. Thời gian chờ handoff thủ công được tách khỏi evaluator latency; không suy diễn đó là Dream render latency. Chi phí cũng để trống khi không có dữ liệu thật.

## Kiểm thử và xử lý lỗi thường gặp

Chạy unit test trong **PowerShell**:

~~~powershell
Set-Location F:\pipeline
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest_tmp
~~~

Các Test ID dự kiến cho demo: <code>T01_V1</code>, <code>T02_V1</code>, <code>T05_V1</code>, <code>T06_V2</code>, <code>T08_V1</code>, <code>T10_V2</code>. Cần có **ảnh thật** cho từng case; workbook không chứa bytes ảnh.

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Uvicorn báo chạy ở cổng 8000 nhưng không thấy dashboard | Mở <code>http://localhost:8501</code> sau khi chạy lệnh Streamlit; cổng 8000 chỉ phục vụ API/docs |
| <code>OCR unavailable: TesseractNotFoundError</code> | Cài Tesseract executable, đưa vào PATH, kiểm tra <code>vie</code>/<code>eng</code>, mở lại terminal |
| Vision báo <code>model_not_found</code> hoặc HTTP 404 | Kiểm tra model, API project và quyền gọi Responses API; có thể dùng <code>check_vision_access.py --model TEN_MODEL --test-responses</code> để thử request tối thiểu; không chỉ dựa vào model lookup |
| <code>NEEDS_REVIEW</code> với <code>defects: []</code> | Xem <code>checks</code> và <code>evaluator_notes</code>; chưa đủ evaluator để tự động kết luận PASS |
| Không thấy run ở Correction Handoff | Trang này chỉ hiện các run đang <code>AWAITING_CORRECTION</code>; PASS hoặc HUMAN_REVIEW không cần prompt sửa tự động |
| Trước/sau chưa hiện ảnh mới | Chỉ có ảnh mới sau khi upload và bấm **Re-evaluate corrected image** cho đúng run |

## Giới hạn hiện tại

- Đây là MVP **bán tự động**. <code>DreamMCPProvider</code> là adapter chưa kích hoạt vì chưa có OAuth client/ủy quyền phù hợp; không có tính năng gửi job Dream tự động.
- Chưa có cơ chế duyệt lại từng lỗi AI ngay trong dashboard trước khi tạo handoff. Người dùng cần đối chiếu lỗi với brief và ảnh.
- OCR đang dựa trên Tesseract và kiểm tra bảo thủ các nhãn bắt buộc được ghi rõ; không phải hệ thống xác minh toàn bộ nội dung chữ tiếng Việt.
- Vision phụ thuộc API key và model mà người dùng được phép gọi; thiếu cấu hình thì các tiêu chí Vision là <code>NOT_EVALUATED</code>.
- Chưa có ground truth do người xác nhận nên không công bố Precision/Recall/F1. Không có phép đo chi phí hoặc render latency của Dream nếu Dream không cung cấp.
- Chưa tự động tải ảnh từ artifact URL. Người dùng truy cập artifact theo quyền của mình và upload ảnh thật vào ứng dụng.