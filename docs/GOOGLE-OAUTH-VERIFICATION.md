# Hướng dẫn xác minh Google OAuth cho GenSEO AI

Tài liệu nội bộ Mắt Bão. Người đọc: nhân viên marketing (không cần biết lập trình).
Tra nguồn Google ngày 2026-10-13. Giao diện Google đổi thường xuyên: nếu thấy tên nút khác, dựa vào nguồn ở cuối bài và ghi lại chỗ lệch.

Quy ước: **Tên nút/menu** viết đúng tiếng Anh như trên Google Cloud Console, kèm giải thích tiếng Việt. Mỗi bước có dòng "Xong khi thấy...".
Chỗ nào ghi **[CẦN KIỂM LẠI]** nghĩa là nguồn Google chưa xác nhận rõ hoặc hai nguồn nói khác nhau. Không tự đoán.

---

## 0. Tóm tắt, thời gian, chi phí

**Mục tiêu:** khách bấm "Kết nối Google" trong GenSEO AI, cấp quyền đọc Search Console và Google Analytics 4 mà không thấy màn hình "Google hasn't verified this app" (Google chưa xác minh ứng dụng này).

**Phải làm 2 việc, theo đúng thứ tự:**
1. **Brand verification** (xác minh thương hiệu): tên app, logo, trang chủ, chính sách bảo mật, tên miền.
2. **Data access verification** (xác minh quyền truy cập dữ liệu): giải trình từng scope + video demo.

Google nói rõ phải **publish branding trước** rồi mới xin xác minh data access. [S4][S5]

**Hai scope của app và mức độ nhạy cảm:**

| Scope | Dùng cho | Mức độ |
|---|---|---|
| `https://www.googleapis.com/auth/webmasters.readonly` | Search Console | **[CẦN KIỂM LẠI]** |
| `https://www.googleapis.com/auth/analytics.readonly` | GA4 (Data API + Admin API) | **[CẦN KIỂM LẠI]** |
| `openid`, `email`, `profile` | Đăng nhập, nhận diện tài khoản | Non-sensitive (không cần xác minh riêng) |

Ghi chú về phân loại:
- Trang danh sách scope của Google chỉ ghi mô tả (`webmasters.readonly`: "View Search Console data for your verified sites"; `analytics.readonly`: "See and download your Google Analytics data") và **không in nhãn sensitive/restricted** trong phần đã tra được. [S3]
- Trang "Restricted Scopes" của Google liệt kê nhóm Gmail, Drive, Fit, Chat, Data Portability, Photos Ambient, Health. Trong phần đọc được **không có** scope Analytics hay Search Console, nhưng trang bị cắt ở cuối nên chưa khẳng định chắc. [S6]
- Hệ quả (theo nguồn Google): security assessment (CASA) chỉ bắt buộc khi có scope **restricted**; "bạn không cần security assessment cho dự án không có restricted scope". [S7][S8]
- **Việc cần làm:** sau khi khai scope ở mục 6, xem cột/nhãn phân loại ngay trên trang **Data Access** (Google tự gắn nhãn Non-sensitive / Sensitive / Restricted). Kết quả ở đó là sự thật. Chụp màn hình lưu vào hồ sơ. Nếu hiện **Restricted** thì dừng lại và báo dev + quản lý, vì phải làm thêm CASA (có chi phí do bên đánh giá tự thỏa thuận, Google không thu phí). [S7]

**Thời gian (Google tự nói là ước tính, không đảm bảo):**
- Brand verification tự động: thường vài phút; nếu cần xét tay thì thường 2-3 ngày làm việc. [S2]
- Sensitive scope: trang hướng dẫn nói "thường 3-5 ngày làm việc" [S5], còn trang FAQ ước tính 10 ngày làm việc [S7]. **[CẦN KIỂM LẠI]** hai con số khác nhau; lên kế hoạch tối thiểu 2 tuần và cộng thêm thời gian trả lời email.
- Restricted scope: FAQ ước tính 6 tuần [S7] (chỉ để tham khảo nếu rơi vào trường hợp restricted).

**Chi phí:** Trang hướng dẫn nộp xác minh không nêu phí xác minh [S9]. Google nêu rõ không thu phí security assessment [S7]. Cần có domain, hosting cho trang web, và có thể bị yêu cầu bật billing khi bật một số API [S9] (**[CẦN KIỂM LẠI]** với 3 API ở mục 3).

**Vì sao không thể ở mãi chế độ Testing:**
- Testing tối đa **100 test users**. [S10]
- Với người thử, quyền cấp (kể cả refresh token) **hết hạn sau 7 ngày** kể từ lúc đồng ý. Khách phải bấm kết nối lại mỗi tuần. [S10]
- Khi đã publish mà chưa xác minh, app bị giới hạn **100 người dùng mới** trong cả vòng đời dự án, không reset được, và khách thấy cảnh báo chưa xác minh. [S7]
- Kết luận: muốn bán cho khách thật thì bắt buộc publish + xác minh.

---

## 1. Chuẩn bị trước (checklist)

Làm xong checklist này rồi mới mở Cloud Console. Thiếu món nào thì bị Google từ chối.

- [ ] **Tên miền chính thức** của GenSEO AI do **Mắt Bão sở hữu** (chưa chốt: dùng `<ten-mien-genseo>` làm chỗ giữ chỗ). Không dùng `*.dev.matbao.ai` nội bộ: Google yêu cầu domain thuộc quyền sở hữu của bạn và xác minh qua Search Console; domain dùng chung/nội bộ không đáp ứng được. [S2][S11]
- [ ] **Trang chủ công khai** trên tên miền đó. Không chỉ là trang đăng nhập; phải giới thiệu app và chức năng; phải có link tới Chính sách bảo mật. Không chấp nhận trang Google Play hay Facebook. [S2][S12]
- [ ] **Trang Chính sách bảo mật** (Privacy Policy) cùng tên miền với trang chủ (mục 9).
- [ ] **Trang Điều khoản dịch vụ** (Terms of Service). Với app External chạy production thì **bắt buộc**, thiếu là không nộp được. [S12]
- [ ] **Logo**: vuông, 120x120 px là đẹp nhất, tối đa 1 MB, định dạng JPG/PNG/BMP, đúng logo của app. [S12]
- [ ] **Email hỗ trợ** (User support email): hộp thư có người đọc, là tài khoản Google hợp lệ hoặc Google Group do bạn quản lý. Gợi ý dùng Google Group dạng `support@...` để không phụ thuộc một người. [S12]
- [ ] **Email liên hệ nhà phát triển** (Developer contact information): ít nhất 1 email, nên 2. Google gửi thông báo xác minh vào đây. [S12][S9]
- [ ] **Tài khoản công ty làm Owner**: tối thiểu 2 người (xem mục 2). Mọi email xét duyệt gửi cho owner/editor của project. [S9]
- [ ] **Bản chạy thật của app** để quay video demo, hiển thị bằng tiếng Anh (mục 10).
- [ ] Danh sách tài khoản test (tối đa 100) trong giai đoạn Testing (mục 5).

**Xong khi:** mỗi ô trên đã tích, và bạn mở được trang chủ + trang Privacy + trang Terms từ trình duyệt ẩn danh (không đăng nhập).

---

## 2. Tạo project (và organization)

### Vì sao không dùng project `mat-bao-marketing`
Project đó đang ở "No organization" (thuộc tài khoản cá nhân) và dùng chung cho BigQuery, Cloud SQL, Dataplex, Cloud Storage. Gắn OAuth consent screen của một sản phẩm bán cho khách vào đó thì: màn hình đồng ý, email xét duyệt và quyền sở hữu đều dính vào một tài khoản cá nhân, và đổi cấu hình có thể ảnh hưởng dự án khác. **Tạo project riêng `genseo-ai`.**

### Nhánh A: Mắt Bão CÓ Google Workspace hoặc Cloud Identity cho `matbao.com` (khuyến nghị)
1. Nhờ admin (namlt@matbao.com) đăng nhập Google Cloud Console bằng tài khoản `@matbao.com`. Organization tự động được tạo khi super admin của Workspace/Cloud Identity đăng nhập console (nếu mới dùng Google Cloud) hoặc khi tạo project/billing account đầu tiên (nếu đã dùng trước đó). Super admin tự có vai trò **Organization Administrator**; Google khuyên giao vai trò này cho người/nhóm khác để tách quyền. [S13]
2. Admin cấp cho người phụ trách (marketing lead + 1 người nữa) vai trò **Project Creator** trên organization.
3. Người phụ trách tạo project: **Select a project** (ô chọn project trên cùng) -> **New project** -> **Project name**: `GenSEO AI` -> Project ID đề nghị `genseo-ai` (ID không đổi được sau khi tạo; nếu bị trùng, Google gợi ý ID khác) -> **Location/Organization**: chọn `matbao.com` -> **Create**.
4. Vào **IAM & Admin > IAM**, thêm ít nhất 2 tài khoản `@matbao.com` với vai trò **Owner**.

**Xong khi:** thanh trên cùng hiện project `GenSEO AI`, và trong **IAM** có >= 2 owner là tài khoản công ty.

> Lưu ý: nếu dùng organization thì có thể chọn user type **Internal** cho nội bộ, nhưng GenSEO phục vụ khách bên ngoài nên **vẫn phải chọn External** (mục 5). [S10]

### Nhánh B: CHƯA có organization
1. Dùng tài khoản công ty (không dùng gmail cá nhân) tạo project `genseo-ai` như bước 3 ở trên; ô Organization sẽ hiện "No organization".
2. Vào **IAM & Admin > IAM**, thêm ít nhất **2 owner** là tài khoản công ty. Không để một người duy nhất giữ project: người đó nghỉ việc là mất quyền xem email xét duyệt và mất quyền chỉnh app. [S9]
3. Ghi vào hồ sơ: ai là owner, ngày tạo.

**Xong khi:** project có >= 2 owner công ty.

### Chuyển project vào organization sau này
Google cho phép chuyển project từ "No organization" vào organization, nhưng đây là việc của admin/dev, không phải marketing:
- Cần quyền như **Project IAM Admin** trên project, quyền tạo project (`resourcemanager.projects.create` / vai trò **Project Creator**) trên organization đích, và quyền `resourcemanager.projects.setIamPolicy` trên project không thuộc organization. Việc di chuyển bị hạn chế mặc định, phải bật org policy cho phép. [S14]
- Câu lệnh tham khảo: `gcloud beta projects move PROJECT_ID --organization ORGANIZATION_ID`. [S14]
- Chuyển xong **không đổi billing account**; quyền IAM và policy kế thừa sẽ lấy từ organization mới nên có thể làm hỏng dịch vụ nếu thiếu quyền. [S14][S15]
- **Không tự rollback** về "No organization": phải liên hệ Cloud Customer Care. [S14][S16]
- Các bước chi tiết cho riêng trường hợp "không có organization" nằm ở mục "Migrating projects with no organization resource" trong trang Handle special cases, trang này chưa đọc được nội dung: **[CẦN KIỂM LẠI]** trước khi thực hiện. [S16]
- **[CẦN KIỂM LẠI]** Sau khi chuyển, OAuth consent screen/client có giữ nguyên trạng thái đã xác minh hay không: nguồn tra được chưa nói. Vì vậy nên tạo project trong organization ngay từ đầu nếu có thể.

---

## 3. Bật API

Trong project `genseo-ai`: **APIs & Services > Library** (Thư viện API), tìm và bấm **Enable** cho từng API:

1. **Google Search Console API**
2. **Google Analytics Data API**
3. **Google Analytics Admin API**

Chọn nhầm tên (vd "Google Analytics API" bản cũ v3) là sai. [S3]

**Xong khi:** vào **APIs & Services > Enabled APIs & services** thấy đủ 3 API trong danh sách.

---

## 4. Branding (nhận diện app)

Menu: **Google Auth Platform > Branding**. Nếu lần đầu thấy nút **Get started**, bấm vào và làm theo cửa sổ hướng dẫn; điền các mục dưới đây. [S12]
(Đường dẫn trực tiếp theo Google: `console.developers.google.com/auth/branding`. [S5])

| Ô trên màn hình | Điền gì |
|---|---|
| **App name** | `GenSEO AI`. Tên phải thể hiện đúng thương hiệu, không giống/nhái tên Google hay tổ chức khác, không ghép tên sản phẩm Google với từ chung chung. Tên chỉ hiện trên màn hình đồng ý sau khi xác minh. [S12] |
| **User support email** | Email hỗ trợ đã chuẩn bị (mục 1). |
| **App logo** | File logo 120x120 px, <= 1 MB. [S12] |
| **Application home page** | `https://<ten-mien-genseo>/` |
| **Application privacy policy link** | `https://<ten-mien-genseo>/privacy` (cùng tên miền với trang chủ, cùng URL trên trang chủ và ở đây). [S12] |
| **Application terms of service link** | `https://<ten-mien-genseo>/terms` |
| **Authorized domains** | `<ten-mien-genseo>` (chỉ tên miền gốc, không có `https://`). Phải thêm **trước** khi nhập các URL ở trên và trước khi nhập redirect URI. Thêm domain gốc thì mọi subdomain cũng được phủ. [S12][S2] |
| **Developer contact information** | 1-2 email còn đang dùng. [S12] |

Bấm **Save**.

Sau đó (khi đã làm xong mục 8 xác minh tên miền, mục 9 trang privacy, và mục 6 khai scope) bấm **Verify Branding** (Xác minh thương hiệu). Quy trình tự động thường xong sau vài phút. Nếu đạt, trạng thái thành **Ready to publish**, bấm **Publish branding**. Kết quả đạt chỉ có hiệu lực **7 ngày**: publish sớm, nếu không phải xác minh lại (trạng thái "Need to re-verify"). Trong lúc đang xác minh không sửa được branding; muốn sửa phải hủy xác minh trước. [S2][S5][S12]

**Xong khi:** trang Branding hiện **Ready to publish** rồi sau khi bấm Publish thì hiện trạng thái đã publish.
**[CẦN KIỂM LẠI]** Tên đúng của các trạng thái trên giao diện hiện tại (vd "Draft", "Published") vì nguồn chỉ nêu một phần.

---

## 5. Audience (đối tượng) và test users

Menu: **Google Auth Platform > Audience**.

1. **User type** = **External** (mọi người có tài khoản Google đều dùng được). **Internal** chỉ cho thành viên organization, không phù hợp với khách. [S10]
2. **Publishing status** = **Testing** trong lúc chuẩn bị.
3. Mục **Test users** bấm **Add users**, thêm email các tài khoản thử (nhân viên Mắt Bão + khách thử nghiệm). **Tối đa 100**; mỗi người thêm vào là chiếm một suất trong hạn mức. [S10]
4. **Lưu ý 7 ngày:** ở Testing, quyền cấp bởi test user hết hạn sau 7 ngày, refresh token cũng hết hạn theo. Nếu thấy app "tự mất kết nối" sau một tuần thì đó là hành vi bình thường của Testing, không phải lỗi code. [S10]
5. **Chỉ chuyển sang In production (bấm Publish app) khi** branding đã sẵn sàng và bạn sẵn sàng nộp xác minh. Google nói app đang ở "development, testing or staging" thì không áp dụng xác minh. [S9] Thứ tự thực tế: Verify Branding -> Publish branding -> khai scope -> nộp data access. **[CẦN KIỂM LẠI]** Chính xác thời điểm bấm nút **Publish app** (trước hay sau khi nộp data access) trên giao diện hiện tại: nguồn [S9] ghi "publish the app to production" là một bước trước khi submit.

**Xong khi:** trang Audience hiện **External**, **Testing**, và danh sách test users đúng.

---

## 6. Data Access (scope) và lời giải trình

Menu: **Google Auth Platform > Data Access** (đường dẫn trực tiếp `console.developers.google.com/auth/scopes` [S5]).

### 6.1 Khai scope
1. Bấm **Add or remove scopes**.
2. Tick (hoặc dán vào ô **Manually add scopes**) đúng các scope sau, không thêm gì khác:
   - `openid`
   - `.../auth/userinfo.email`
   - `.../auth/userinfo.profile`
   - `https://www.googleapis.com/auth/webmasters.readonly`
   - `https://www.googleapis.com/auth/analytics.readonly`
3. Bấm **Update**, rồi **Save**.
4. **Chỉ xin quyền đọc (readonly)**: Google yêu cầu xin scope hẹp nhất cần thiết và yêu cầu giải thích "vì sao scope hẹp hơn không đủ". [S5][S9]
5. Nhìn nhãn phân loại của từng scope trên trang này (xem mục 0), chụp màn hình.

Tên nút chính xác (vd "Update", "Manually add scopes") **[CẦN KIỂM LẠI]**: nguồn tra được [S5][S9] chỉ nêu "Add or remove scopes".

### 6.2 Đoạn giải trình (dán vào ô scope justification, giữ tiếng Anh)

> **webmasters.readonly (Search Console API)**
> GenSEO AI is an SEO analytics tool for website owners. After the user signs in and grants access, we read their Search Console performance data (queries, pages, clicks, impressions, CTR, average position), the list of Search Console properties they own, their submitted sitemaps, and the index status of their own URLs, using read-only API calls (searchanalytics.query, sites.list, sitemaps.list and urlInspection.index.inspect). The data is shown to that user inside their own GenSEO AI dashboard to help them find SEO opportunities and track ranking changes. A narrower scope is not sufficient because there is no scope that grants read access to performance reports without access to the user's verified sites; we do not need, and do not request, the read/write `webmasters` scope because the app never modifies Search Console settings or sitemaps.
>
> **analytics.readonly (Google Analytics Data API and Google Analytics Admin API)**
> GenSEO AI lets the user connect their own GA4 property to see organic traffic, sessions, engagement and conversions next to their SEO data. We use the Admin API to list the accounts and properties the user can access (so the user can select one property), and the Data API (runReport) to read aggregated report data for that selected property. Access is read-only; the app never creates, edits, or deletes anything in Google Analytics. A narrower scope is not sufficient because the Admin API listing and Data API reporting both require this scope; we do not request the edit scope.
>
> **openid, email, profile**
> Used only to identify which Google account the user connected, display it in the UI, and keep the connection linked to the correct GenSEO AI user.

**Đã đối chiếu với code (13/10/2026, nhánh security/fix-high-c01-c06):**
- Search Console chỉ gọi `searchanalytics.query`, `sites.list`, `sitemaps.list` (qua OAuth) và `urlInspection.index.inspect` (hiện qua service account, sẽ chuyển sang OAuth của khách). Đều là đọc → bỏ được scope ghi `webmasters`.
- Code HIỆN TẠI vẫn xin cả `webmasters` (ghi) — dev phải bỏ trước khi nộp xác minh (thuộc kế hoạch SaaS).
- GA4 hiện dùng service account, **chưa** có OAuth `analytics.readonly` và **chưa** dùng Admin API để liệt kê property. Phải làm xong tính năng "chọn GA4 property" trước khi quay video (mục 10), nếu không lời giải trình không khớp app.
- Indexing API (`urlNotifications:publish`, scope `indexing`) chạy bằng service account riêng, KHÔNG xin qua màn hình đồng ý này.

Lời giải trình sai với thực tế là lý do bị từ chối thường gặp — dán khi các điểm trên đã xong.

### 6.3 Link tài liệu tính năng
Khi nộp, Google cho phép cung cấp tối đa 3 link tài liệu tính năng liên quan [S5]. Chuẩn bị 1-3 trang công khai mô tả tính năng "Kết nối Search Console" và "Kết nối GA4".

**Xong khi:** trang Data Access liệt kê đúng 5 scope và bạn đã chụp màn hình nhãn phân loại.

---

## 7. Clients (OAuth client)

Menu: **Google Auth Platform > Clients > Create client**. [S5]

1. **Application type**: **Web application** (ứng dụng web chạy ở server).
2. **Name**: `genseo-ai-web`.
3. **Authorized redirect URIs** > **Add URI**:
   `https://<ten-mien-genseo>/api/v1/gsc-command/oauth/callback`
   - Phải là tên miền **Mắt Bão sở hữu**, đã nằm trong Authorized domains (mục 4). Không dùng `*.dev.matbao.ai`, `localhost` hay tên miền nội bộ cho client dùng khi xác minh. [S12]
   - Phải khớp **từng ký tự** với redirect URI app gửi đi. Code backend hiện ghép đường dẫn này từ biến cấu hình `BACKEND_API_URL`; dev phải đặt biến đó thành `https://<ten-mien-genseo>` (kiểm tra bằng file cấu hình, không đoán). **[CẦN KIỂM LẠI]** với dev.
   - Nếu API chạy ở một subdomain khác với trang chủ (vd `api.<ten-mien-genseo>`), URI này phải dùng đúng subdomain đó; tên miền gốc vẫn là một và đã xác minh.
4. Bấm **Create**.
5. Google hiện **Client ID** và **Client secret**. **Tải file JSON** hoặc copy ngay.

### Nơi lưu Client ID / Client secret
- Đưa **trực tiếp cho dev** qua kênh bí mật của công ty (trình quản lý mật khẩu hoặc kho secret mà dev chỉ định). Dev đặt vào biến môi trường trên server.
- **TUYỆT ĐỐI không** dán Client secret vào chat, email, Zalo, ảnh chụp màn hình, tài liệu chung hay Git. Google yêu cầu lưu token đã mã hóa và không truyền token dạng thường. [S17]
- Nếu lỡ lộ: vào **Clients**, mở client, tạo secret mới và vô hiệu secret cũ, rồi báo dev.
- Chỉ giữ lại các client cần dùng thật; Google yêu cầu xóa client chưa sẵn sàng cho production trước khi xác minh. [S9]

**Xong khi:** trang Clients có 1 client loại Web application, đúng redirect URI, và dev xác nhận đã nhận secret qua kênh bí mật.

---

## 8. Xác minh quyền sở hữu tên miền

Google yêu cầu xác minh **tất cả** tên miền gắn với màn hình đồng ý và credentials, qua **Google Search Console**. Tài khoản Google dùng để xác minh phải có quyền **Owner** của domain **và là owner/editor của project** (mục 2). [S2][S9]

1. Đăng nhập https://search.google.com/search-console bằng **đúng tài khoản owner của project `genseo-ai`**.
2. **Add property** > chọn loại **Domain** (nhập `<ten-mien-genseo>`).
3. Google cho một bản ghi **TXT**. Nhờ người quản lý DNS thêm bản ghi này vào DNS của tên miền.
4. Quay lại bấm **Verify**. DNS có thể mất từ vài phút tới vài giờ để cập nhật.
5. Nếu API chạy ở subdomain khác, domain gốc đã bao phủ (xác minh domain gốc dạng Domain property).

**Xong khi:** Search Console báo "Ownership verified" cho `<ten-mien-genseo>`, và domain này đã có trong **Authorized domains** (mục 4).

Nguồn: [S2][S9]. Chi tiết các bước trong Search Console (tên nút) do Search Console có thể đổi: **[CẦN KIỂM LẠI]** theo hướng dẫn mới nhất của Search Console, vì phần này không tra từ trang xác minh OAuth.

---

## 9. Trang Chính sách bảo mật (dàn ý bắt buộc)

Yêu cầu của Google: [S2][S12][S18]
- Cùng tên miền với trang chủ; công khai, không cần đăng nhập; có link từ trang chủ và từ màn hình đồng ý, **cùng một URL** ở cả hai nơi.
- Nêu rõ app **truy cập, sử dụng, lưu trữ và chia sẻ** dữ liệu người dùng Google thế nào; việc dùng dữ liệu thực tế **không được vượt** những gì đã công bố. Đổi cách dùng dữ liệu thì phải báo và xin lại đồng ý. [S18]
- Phải tuân thủ **Google API Services User Data Policy**, gồm **Limited Use**. [S18]

### Dàn ý nên có (dev/pháp chế rà soát nội dung thật)
1. **Ai là chúng tôi:** tên pháp nhân Mắt Bão, địa chỉ, email liên hệ về quyền riêng tư.
2. **Dữ liệu Google chúng tôi truy cập**: liệt kê đúng từng loại: (a) email, tên, ảnh hồ sơ cơ bản; (b) dữ liệu hiệu suất Search Console của các site người dùng sở hữu; (c) dữ liệu báo cáo GA4 của property người dùng chọn. Chỉ đọc (read-only).
3. **Mục đích sử dụng:** chỉ để hiển thị và phân tích SEO trong tài khoản GenSEO AI của chính người dùng đó (tính năng nhìn thấy được trong giao diện).
4. **Lưu trữ và bảo vệ:** lưu ở đâu, bao lâu; token OAuth được mã hóa khi lưu; nhắc đúng với thực tế hệ thống (dev xác nhận). [S17]
5. **Chia sẻ/chuyển giao:** không bán, không chia sẻ dữ liệu Google cho bên thứ ba, trừ nhà cung cấp hạ tầng cần thiết (nêu tên loại) hoặc theo luật. **Đã kiểm code:** dữ liệu Search Console (từ khoá, trang, số liệu) CÓ được đưa vào prompt gửi Google Gemini để tạo gợi ý (vd content decay, keyword intelligence). Trang Privacy phải nêu rõ: dữ liệu được gửi tới Gemini API **bằng khoá API của chính khách** chỉ để tạo phân tích hiển thị cho khách đó, không dùng để huấn luyện mô hình AI chung. Limited Use chỉ cho chuyển dữ liệu khi cần cho tính năng người dùng thấy rõ trong giao diện [S18] — đối chiếu câu chữ với pháp chế trước khi đăng.
6. **Tuyên bố Limited Use** (dán nguyên văn tiếng Anh, vẫn có thể kèm bản dịch Việt):
   > GenSEO AI's use and transfer to any other app of information received from Google APIs will adhere to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements.

   **[CẦN KIỂM LẠI]** Trang chính sách của Google [S18] ghi các yêu cầu Limited Use nhưng tôi không trích được câu mẫu nguyên văn từ trang đó; câu trên là mẫu thường dùng, hãy đối chiếu với trang [S18] hiện hành trước khi đăng.
7. **Các điều Limited Use cần nêu rõ** (theo [S18]): (a) chỉ dùng dữ liệu để cung cấp/cải thiện tính năng hiển thị cho người dùng; (b) không chuyển dữ liệu cho bên khác, trừ ngoại lệ bảo mật, pháp luật, hoặc có đồng ý của người dùng; (c) không cho người đọc dữ liệu, trừ khi người dùng đồng ý rõ ràng, vì bảo mật, pháp luật, hoặc dữ liệu tổng hợp nội bộ; (d) không dùng cho quảng cáo, retargeting hay quảng cáo cá nhân hóa, không bán cho data broker, không dùng để đánh giá tín dụng. [S18]
8. **Quyền của người dùng:** cách ngắt kết nối và xóa dữ liệu: gỡ quyền tại https://myaccount.google.com/permissions và/hoặc nút Ngắt kết nối trong GenSEO AI; yêu cầu xóa dữ liệu qua email nào, trong bao lâu (dev xác nhận quy trình xóa thực tế).
9. **Cookie, liên hệ, ngày hiệu lực, cách thông báo khi đổi chính sách.**

**Xong khi:** trang `https://<ten-mien-genseo>/privacy` mở được khi không đăng nhập, có đủ 9 mục, có câu Limited Use, và URL khớp 100% với ô trong Branding.

---

## 10. Video demo (kịch bản quay)

Yêu cầu của Google: [S5]
- Phải thể hiện **toàn bộ luồng cấp quyền** bằng **tiếng Anh**: người dùng bắt đầu kết nối và đồng ý các scope.
- Màn hình đồng ý phải thấy **App name**, và thanh địa chỉ trình duyệt phải thấy **OAuth client ID**.
- Phải cho thấy **chức năng** mà từng scope nhạy cảm tạo ra, đủ chi tiết.
- Đăng lên YouTube, **Visibility = Unlisted** (không công khai), dán link vào form.

Chuẩn bị: giao diện trình duyệt đặt ngôn ngữ **English**; tài khoản Google thử đã nằm trong Test users; zoom đủ lớn đọc được thanh địa chỉ; dùng dữ liệu thật của site thử (không đưa dữ liệu khách).

### Kịch bản gợi ý (khoảng 3-5 phút, thời lượng cụ thể **[CẦN KIỂM LẠI]**: nguồn không nêu giới hạn)
1. (0:00) Giới thiệu bằng giọng nói/phụ đề: "This is GenSEO AI at https://<ten-mien-genseo>. It helps website owners analyze SEO data from Google Search Console and Google Analytics."
2. Mở trang chủ, cuộn qua mô tả chức năng, mở link Privacy Policy.
3. Đăng nhập GenSEO AI, vào mục kết nối, bấm **Connect Google** (nút "Kết nối Google").
4. Khi màn hình Google hiện ra: **dừng 5 giây**, phóng to thanh địa chỉ để thấy `client_id=...`, chỉ vào App name "GenSEO AI".
5. Cuộn qua màn hình đồng ý, đọc to các quyền (Search Console, Analytics), bấm **Allow/Continue**.
6. Quay lại app: chọn site Search Console -> hiển thị biểu đồ clicks/impressions/queries (giải thích: "this uses webmasters.readonly").
7. Chọn GA4 property -> hiển thị báo cáo traffic (giải thích: "this uses analytics.readonly, Admin API lists properties, Data API runs the report").
8. Cho thấy nút **Disconnect** và nói cách người dùng thu hồi quyền.
9. Kết thúc bằng câu: "The app only reads data and never modifies the user's Google accounts."

Đăng lên YouTube Studio -> **Visibility: Unlisted** -> copy link.

**Xong khi:** mở link ở cửa sổ ẩn danh xem được video, nghe rõ, thấy rõ App name và client ID trên thanh địa chỉ.

---

## 11. Gửi xác minh và trả lời email Google

Theo [S5][S9]:

1. Trang **Branding**: bấm **Verify Branding** -> khi **Ready to publish** -> **Publish branding** (mục 4).
2. Vào **Google Auth Platform > Verification Center** (`console.developers.google.com/auth/verification`) [S5].
3. Xem **Data access status**; bấm vào mục để **Prepare for verification** / khai scope (mục 6) / cung cấp link tài liệu / dán lời giải trình / dán link video YouTube.
4. Kiểm tra lần cuối: tên app, email hỗ trợ, link trang chủ, privacy, terms đều đúng. Bấm **Save and Continue**, rồi **Submit for Verification**. [S9]
5. Theo dõi: Verification Center và hộp thư của **mọi owner/editor và email Developer contact**. Google nói mọi trao đổi của nhóm xét duyệt qua email tới project owners/editors, nên phải giữ các vai trò này cập nhật. [S9][S5]
6. Khi Google hỏi thêm: trả lời **trong cùng chuỗi email**, thật cụ thể, trả đủ từng câu hỏi, đính kèm link/video cập nhật nếu được yêu cầu. Nếu họ yêu cầu sửa trang web/privacy/video thì sửa trước rồi mới trả lời "đã sửa", ghi rõ đã sửa gì và ở URL nào. Trang Branding/Verification Center cho biết đợt xét duyệt đang bị tạm dừng chờ bạn trả lời hay không. [S5]
7. Nếu bị từ chối: đọc lý do trong email, sửa đúng điểm đó, nộp lại (mục 12).
8. Sau khi được duyệt: thử luồng "Kết nối Google" bằng một tài khoản **không** nằm trong Test users. Màn hình đồng ý phải hiện tên GenSEO AI, không còn cảnh báo "chưa xác minh".

**Sau này:** thay đổi cấu hình (vd thêm scope, đổi tên miền, đổi tên/logo) có thể phải xác minh lại [S1]. Scope restricted thì phải xác minh lại hằng năm [S1] (không áp dụng nếu chỉ có sensitive, **[CẦN KIỂM LẠI]**). Không tự thêm scope mới nếu chưa qua dev + quản lý. Danh sách thay đổi gây xác minh lại: https://support.google.com/cloud/answer/13464018

**Xong khi:** Verification Center hiện trạng thái đã xác minh (verified), và thử kết nối bằng tài khoản ngoài không còn cảnh báo.

---

## 12. Lỗi hay gặp

| Triệu chứng / lý do bị từ chối | Cách xử lý |
|---|---|
| Domain chưa xác minh / không phải owner | Dùng đúng tài khoản owner project để xác minh trong Search Console; thêm domain vào Authorized domains (mục 4, 8). [S2] |
| Trang chủ chỉ có màn hình đăng nhập | Làm trang giới thiệu công khai mô tả chức năng, có link Privacy. [S2][S12] |
| Privacy khác domain trang chủ, hoặc URL trong console khác URL trên trang chủ | Cùng domain, cùng đúng một URL. [S12] |
| Privacy không nói rõ cách dùng dữ liệu Google, thiếu Limited Use | Bổ sung theo mục 9. [S18] |
| Không có Terms of Service | Thêm link; bắt buộc cho app External production. [S12] |
| Video không thấy client ID hoặc App name, không phải tiếng Anh, không đủ chức năng | Quay lại theo mục 10. [S5] |
| Video để Private hoặc Public | Đổi sang **Unlisted**. [S5] |
| Lời giải trình mơ hồ, không giải thích vì sao scope hẹp hơn không đủ | Viết lại theo mẫu mục 6.2. [S5] |
| Xin dư scope | Chỉ giữ đúng 5 scope ở mục 6.1. [S9] |
| Tên app giống Google hoặc thương hiệu khác | Đổi tên, xác minh lại branding. [S12] |
| Redirect URI không khớp (lỗi `redirect_uri_mismatch`) | So từng ký tự giữa client trong console và URL app gửi đi; kiểm tra `http` vs `https`, dấu `/` cuối. Nhờ dev. |
| Domain redirect chưa nằm trong Authorized domains | Thêm domain trước (mục 4). [S12] |
| Verify Branding đạt nhưng quá 7 ngày chưa publish | Phải xác minh lại. [S2] |
| Không sửa được branding | Đang xác minh: hủy xác minh trước khi sửa. [S2][S12] |
| Khách bị mất kết nối sau 7 ngày | App còn ở Testing. [S10] |
| Khách thấy "Google hasn't verified this app" | App chưa được duyệt data access, hoặc đã chạm giới hạn 100 người dùng mới. [S7] |
| Không nhận được email Google | Owner/editor đã nghỉ, hoặc email Developer contact sai. Cập nhật mục IAM và Branding. [S9][S5] |
| Scope hiện **Restricted** | Dừng, báo quản lý: cần security assessment (CASA), thời gian và chi phí do bên đánh giá. [S6][S7][S8] |

---

## Nguồn

Tra ngày 2026-10-13. Các mục nào ghi [CẦN KIỂM LẠI] ở trên là chỗ nguồn chưa nói hoặc chưa đọc được.

- [S1] OAuth App Verification Help Center: https://support.google.com/cloud/answer/13463073
- [S2] Brand verification (developers.google.com): https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification
- [S3] OAuth 2.0 Scopes for Google APIs: https://developers.google.com/identity/protocols/oauth2/scopes
- [S4] Trang hướng dẫn xác minh sensitive scope (thứ tự: branding trước data access): xem [S5]
- [S5] Sensitive scope verification: https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification
- [S6] Restricted Scopes (support.google.com): https://support.google.com/cloud/answer/13464325
- [S7] OAuth API Verification FAQ: https://support.google.com/cloud/answer/13463817
- [S8] Restricted scope verification (security assessment): https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification
- [S9] Submitting your app for verification: https://support.google.com/cloud/answer/13461325
- [S10] Setting up your OAuth consent screen (test users 100, hết hạn 7 ngày, External/Internal): https://support.google.com/cloud/answer/15549945
- [S11] Verification Requirements: https://support.google.com/cloud/answer/13464321
- [S12] Manage OAuth App Branding: https://support.google.com/cloud/answer/15549049
- [S13] Creating and managing organization resources: https://docs.cloud.google.com/resource-manager/docs/creating-managing-organization
- [S14] Perform the migration (chuyển project vào organization): https://docs.cloud.google.com/resource-manager/docs/perform-migration
- [S15] Moving a project within an organization: https://docs.cloud.google.com/resource-manager/docs/moving-projects-folders
- [S16] Project migration overview (trường hợp không có organization): https://docs.cloud.google.com/resource-manager/docs/project-migration
- [S17] OAuth 2.0 Policies (lưu token mã hóa): https://developers.google.com/identity/protocols/oauth2/policies
- [S18] Google API Services User Data Policy (Limited Use): https://developers.google.com/terms/api-services-user-data-policy

### Tổng hợp điểm CẦN KIỂM LẠI
1. Scope `webmasters.readonly` và `analytics.readonly` thuộc loại nào (xem nhãn trên trang Data Access).
2. Thời gian duyệt sensitive: 3-5 ngày [S5] hay 10 ngày [S7].
3. Có bị yêu cầu bật billing khi bật 3 API hay không.
4. Thời điểm chính xác bấm Publish app so với nộp data access.
5. Tên nút chính xác trên giao diện hiện tại (Add or remove scopes, trạng thái branding).
6. Câu Limited Use mẫu nguyên văn trong [S18].
7. Bước chuyển project "No organization" vào organization (trang Handle special cases) và ảnh hưởng đến trạng thái xác minh.
8. Giới hạn độ dài video demo.
9. Cấu hình `BACKEND_API_URL` = tên miền chính thức (dev, khi chốt tên miền). Method API và việc gửi dữ liệu sang Gemini ĐÃ đối chiếu code — xem mục 6.2 và 9.
10. Xác minh lại hằng năm có áp dụng cho sensitive-only hay không.
