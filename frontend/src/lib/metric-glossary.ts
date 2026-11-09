/**
 * Từ điển thuật ngữ & chỉ số — NGUỒN DUY NHẤT cho mọi chú thích trong app.
 *
 * Vì sao tập trung một chỗ: cùng một chữ "DR" xuất hiện ở Backlink Monitor,
 * Link Building, Competitive Intel… Để mỗi trang tự viết giải thích thì sớm
 * muộn cũng lệch nhau, và sửa một định nghĩa phải lùng khắp 18 trang.
 *
 * QUY TẮC KHI THÊM MỤC MỚI — bắt buộc:
 *   Chỉ mô tả thứ đã ĐỌC ĐƯỢC trong mã backend. Công thức ghi ở `formula`
 *   phải khớp từng con số với hàm tính thật, vì người dùng sẽ ra quyết định
 *   dựa trên đó. Không chắc thì bỏ trống `formula`, đừng đoán.
 *
 * Dùng **hai sao** để in đậm một đoạn trong `desc` / `formula`.
 */

export type GlossaryEntry = {
 /** Tên hiển thị ở cột trái của bảng chú thích. */
 term: string;
 /** Nghĩa, viết cho người không rành kỹ thuật. */
 desc: string;
 /** Cách tính thật, lấy từ mã backend. Bỏ trống nếu không truy được. */
 formula?: string;
 /** Nguồn số liệu, khi nó KHÔNG phải do app tự tính. */
 source?: string;
};

export const GLOSSARY: Record<string, GlossaryEntry> = {
 // ══ Backlink ═══════════════════════════════════════════════════════
 source: {
  term: "Source",
  desc: "Website **đang đặt link trỏ về** trang của bạn — bên cho link. Rê chuột lên tên miền để xem URL đầy đủ của trang chứa link.",
 },
 source_lost: {
  term: "Source",
  desc: "Website **trước đây có đặt link** trỏ về bạn nhưng nay đã gỡ.",
 },
 target: {
  term: "Target",
  desc: "Trang **trên website của bạn** mà link đó trỏ tới — bên nhận link.",
 },
 dr: {
  term: "DR",
  desc: "Domain Rating — sức mạnh của website nguồn, thang **0-100**. Càng cao thì link càng giá trị.",
  formula: "Màu: xanh = trên 50 · vàng = 21-50 · xám = 20 trở xuống.",
  source: "DataForSEO (gốc thang 0-1000, app quy về 0-100)",
 },
 link_type: {
  term: "Type",
  desc: "**DoF** (dofollow) = link **có truyền** sức mạnh SEO sang bạn, loại đáng giá nhất. **NoF** (nofollow) = không truyền, chỉ còn giá trị về lượt truy cập và độ nhận diện thương hiệu.",
 },
 anchor: {
  term: "Anchor",
  desc: "Đoạn chữ mà người đọc **nhìn thấy và bấm vào**. Dấu gạch ngang — nghĩa là link đặt trên ảnh hoặc hiện nguyên URL, không có chữ.",
  formula: "Một anchor lặp lại quá nhiều lần là dấu hiệu tối ưu quá đà — đó chính là thứ điểm Anchor Text ở thanh Health Score đo.",
 },
 link_status: {
  term: "Trạng thái",
  desc: "**Mới** = vừa được phát hiện trong lần rà gần đây · **Đang có** = đã tồn tại từ trước và vẫn còn sống · **Đã mất** = link không còn trên trang nguồn nữa.",
  source: "Cờ is_new / is_lost của DataForSEO, không phải so sánh giữa hai lượt quét của app",
 },
 quality_grade: {
  term: "Quality",
  desc: "Hạng **A/B/C/D** của link. Dấu **~** phía trước kèm chữ mờ nghĩa là hạng này **chỉ suy ra từ DR, chưa qua AI chấm** — rê chuột để xem nhận xét.",
  formula: "A từ DR 50 trở lên · B từ 30 · còn lại C.",
 },
 lost_reason: {
  term: "Reason",
  desc: "Lý do mất link. `not_found_in_latest_scan` = lượt rà gần nhất không còn thấy link trên trang nguồn (bài bị sửa, bị xoá, hoặc trang đã chết).",
 },
 outreach_action: {
  term: "Action",
  desc: "Nút **Outreach** chỉ hiện với link có **DR trên 40** — đáng bỏ công xin lại. Bấm để AI soạn sẵn email liên hệ chủ trang.",
 },
 toxic_domain: {
  term: "Domain",
  desc: "Website đặt link bị chấm là **độc hại** — link từ đây có thể kéo tụt thứ hạng của bạn.",
 },
 spam_score: {
  term: "Spam Score",
  desc: "Điểm spam thang **0-100**.",
  formula: "Từ **30 trở lên** bị coi là độc và đưa vào tab này · từ **60 trở lên** thì app khuyên từ chối luôn.",
  source: "DataForSEO",
 },
 toxic_reason: {
  term: "Reason",
  desc: "Vì sao bị chấm là độc — hiện dựa trên điểm spam mà DataForSEO trả về.",
 },
 disavow: {
  term: "Disavow",
  desc: "**⚠️ Yes** = nên đưa domain này vào file `disavow.txt` gửi Google để từ chối link. Bấm nút Tải Disavow ở cuối bảng để lấy file.",
 },

 // ══ SEO Audit — quét nhiều trang ═══════════════════════════════════
 audit_overall: {
  term: "Overall",
  desc: "Điểm tổng của trang, thang **0-100** — do app tự tính, không so được với điểm của Ahrefs hay Semrush.",
  formula: "Trung bình có trọng số: **On-Page 35% · Technical 30% · Speed 25% · Links 10%**. Nếu chưa có khoá PageSpeed thì phần Speed được bỏ ra và chia lại trọng số cho ba phần còn lại — app **không bịa** điểm tốc độ.",
 },
 audit_onpage: {
  term: "On-Page",
  desc: "Chất lượng các thẻ SEO ngay trên trang, thang **0-100**. Bắt đầu từ 100 rồi trừ dần theo lỗi tìm được.",
  formula: "Thiếu title **−20** (dài quá 60 hoặc ngắn dưới 30 ký tự **−8**) · thiếu meta description **−15** (dài quá 160 **−5**) · không có H1 **−15** (có nhiều hơn 1 H1 **−8**) · thiếu canonical **−10** · thiếu schema **−5** · bài dưới 300 chữ **−10** · mỗi ảnh thiếu alt **−2**, tối đa −10.",
 },
 audit_technical: {
  term: "Technical",
  desc: "Sức khoẻ kỹ thuật của trang, thang **0-100**.",
  formula: "Trang lỗi **404 thì 0 điểm luôn**. Còn lại bắt đầu từ 100 rồi trừ: lỗi 5xx **−50** · không có HTTPS **−30** · dính thẻ noindex **−40** · trang nặng hơn 500KB **−10**.",
 },
 audit_speed: {
  term: "Speed",
  desc: "Điểm tốc độ trang, thang **0-100**. Đây là điểm **do chính Google chấm**, không phải app tự tính.",
  source: "PageSpeed Insights, bản mobile — cần khoá PSI mới có số",
 },
 audit_links: {
  term: "Links",
  desc: "Sức khoẻ liên kết trong trang, thang **0-100**.",
  formula: "Bắt đầu từ 100: mỗi link hỏng **−10** (tối đa −50) · không có link nội bộ nào **−20** · có dưới 3 link nội bộ **−10**.",
 },
 audit_agent_readiness: {
  term: "Agent Readiness",
  desc: "Website của bạn **dễ đọc tới đâu đối với AI** (ChatGPT, trợ lý ảo, bot thu thập dữ liệu) — khác với SEO cho Google. Quét **một lần cho cả site**, không phải từng trang.",
  formula: "Tỷ lệ mục **đạt** trên tổng số mục trong bộ kiểm, có đánh trọng số theo mức ưu tiên của từng mục — nên trượt một mục quan trọng trừ nhiều hơn trượt một mục phụ.",
 },
 audit_severity: {
  term: "Critical / High / Medium",
  desc: "Mức nghiêm trọng của lỗi tìm được. **Critical** là thứ đang chặn Google đọc hoặc xếp hạng trang — sửa trước. **Medium** có thể xếp lịch sửa sau.",
 },

 // ══ Audit một URL ══════════════════════════════════════════════════
 url_audit_score: {
  term: "Điểm tổng",
  desc: "Điểm của riêng URL vừa kiểm, thang **0-100**.",
  formula: "Bắt đầu từ 100, mỗi lỗi **Nghiêm trọng −15** · **Cảnh báo −7** · **Cơ hội −3**. Mục Đạt không trừ điểm.",
 },
 url_audit_grade: {
  term: "Hạng",
  desc: "Quy điểm tổng thành chữ cho dễ đọc.",
  formula: "**A+** từ 95 · **A** từ 85 · **B** từ 70 · **C** từ 50 · **D** từ 30 · dưới nữa là **F**.",
 },
 cwv_lcp: {
  term: "LCP",
  desc: "Largest Contentful Paint — bao lâu thì phần nội dung **lớn nhất** của trang hiện ra. Đây là thứ người dùng cảm nhận là trang nhanh hay chậm.",
  formula: "Dưới **2,5 giây** là tốt · 2,5-4,0 giây cần cải thiện · trên 4 giây là kém.",
  source: "Google Core Web Vitals",
 },
 cwv_inp: {
  term: "INP",
  desc: "Interaction to Next Paint — bấm vào một nút thì bao lâu trang mới phản hồi.",
  formula: "Dưới **200 mili-giây** là tốt · 200-500ms cần cải thiện · trên 500ms là kém.",
  source: "Google Core Web Vitals",
 },
 cwv_cls: {
  term: "CLS",
  desc: "Cumulative Layout Shift — trang có bị **nhảy lung tung** khi đang tải không (đang đọc thì chữ bị đẩy xuống).",
  formula: "Dưới **0,1** là tốt · 0,1-0,25 cần cải thiện · trên 0,25 là kém.",
  source: "Google Core Web Vitals",
 },

 // ══ ROI Dashboard ══════════════════════════════════════════════════
 roi_score: {
  term: "ROI Score",
  desc: "Một bài viết đang **đáng giá đến đâu**, thang **0-100**. Do app tự tính từ số liệu Search Console và GA4.",
  formula: "Doanh thu ước tính **35%** + lượt bấm **25%** + tỷ lệ chuyển đổi **20%** + thời gian đọc **10%** + thứ hạng **10%**, cộng thêm tối đa **5 điểm thưởng** từ E-E-A-T. Mốc để một phần đạt tối đa: doanh thu 5.000.000đ · 500 lượt bấm · tỷ lệ chuyển đổi 10% · đọc 3 phút · hạng 1 (hạng 30 trở xuống thì phần này bằng 0).",
 },
 roi_label: {
  term: "Xếp loại",
  desc: "Quy ROI Score thành lời khuyên nên làm gì với bài đó.",
  formula: "Từ **70** = Top Performer · từ **40** = Tốt · từ **20** = cần cải thiện · dưới 20 = nên viết lại hẳn.",
 },
 revenue_est: {
  term: "Revenue (est.)",
  desc: "**Là số ƯỚC TÍNH, không phải doanh thu thật.** Đừng dùng để đối chiếu sổ sách.",
  formula: "Số chuyển đổi (từ GA4) × **Giá trị mỗi Lead** × **Tỷ lệ chốt**. Chưa cấu hình thì app lấy mặc định 500.000đ và 30% — sửa hai con số này trong Cài đặt để số ước tính bám thực tế của bạn.",
 },
 overall_seo: {
  term: "Overall SEO",
  desc: "Chất lượng nội dung của bài, thang **0-100** — chấm trên bản thảo, không liên quan tới thứ hạng thực tế.",
  formula: "E-E-A-T **40%** + Dễ đọc **30%** + Độc nhất **30%**.",
 },
 eeat_score: {
  term: "E-E-A-T Score",
  desc: "Độ tin cậy & chuyên môn của bài, thang **0-100**. **Do AI (Gemini) tự chấm lúc viết bài — không phải điểm của Google.** Hãy coi là gợi ý để cải thiện, không phải phán quyết.",
 },
 readability: {
  term: "Readability",
  desc: "Bài có dễ đọc không, thang **0-100** — câu ngắn, đoạn ngắn, ít từ chuyên ngành thì điểm cao.",
 },
 organic_sessions: {
  term: "Organic Sessions",
  desc: "Số phiên truy cập đến **từ tìm kiếm không trả tiền**, trong khoảng thời gian đang chọn.",
  source: "Google Analytics 4",
 },
 engaged_sessions: {
  term: "Engaged Sessions",
  desc: "Số phiên mà người dùng **thực sự có tương tác** — ở lại trên 10 giây, hoặc xem từ 2 trang, hoặc có chuyển đổi.",
  source: "Google Analytics 4",
 },
 bounce_rate: {
  term: "Bounce Rate",
  desc: "Tỷ lệ phiên **vào rồi thoát ngay** mà không tương tác gì. Càng thấp càng tốt.",
  source: "Google Analytics 4",
 },
 conversions: {
  term: "Conversions",
  desc: "Số lần khách làm việc bạn muốn (điền form, gọi, mua…). App chỉ đếm những sự kiện bạn **đã đánh dấu là chuyển đổi** trong GA4.",
  source: "Google Analytics 4",
 },

 // ══ GSC Command ════════════════════════════════════════════════════
 gsc_clicks: {
  term: "Total Clicks",
  desc: "Số lần người dùng **bấm vào kết quả** của bạn trên Google.",
  source: "Google Search Console",
 },
 gsc_impressions: {
  term: "Impressions",
  desc: "Số lần trang của bạn **xuất hiện** trong kết quả tìm kiếm — kể cả khi người dùng không cuộn tới.",
  source: "Google Search Console",
 },
 gsc_ctr: {
  term: "Avg CTR",
  desc: "Tỷ lệ bấm: cứ 100 lần hiện ra thì bao nhiêu lần được bấm. Hiện ra nhiều mà CTR thấp thường là do **tiêu đề và mô tả chưa hấp dẫn**, không phải do thứ hạng.",
  formula: "Lượt bấm ÷ lượt hiển thị.",
  source: "Google Search Console",
 },
 gsc_position: {
  term: "Avg Position",
  desc: "Thứ hạng trung bình trên Google. **Số càng NHỎ càng tốt** — 1 là đứng đầu.",
  source: "Google Search Console",
 },
 gsc_indexed: {
  term: "Indexed",
  desc: "Số trang Google **đã lập chỉ mục** — tức là có thể xuất hiện trong kết quả tìm kiếm.",
  source: "Google Search Console",
 },
 gsc_not_indexed: {
  term: "Not Indexed / Excluded",
  desc: "Trang Google biết nhưng **chưa hoặc không đưa vào** kết quả tìm kiếm: bị chặn bởi noindex/robots, trùng nội dung, hoặc Google đánh giá chưa đáng lập chỉ mục.",
  source: "Google Search Console",
 },
 decay_score: {
  term: "Decay Score",
  desc: "Mức **tụt dốc** của một bài so với cùng kỳ trước đó, thang 0-100. Càng cao càng tụt mạnh.",
  formula: "Lượt bấm giảm **40%** + lượt hiển thị giảm **30%** + tụt hạng **20%** + CTR giảm **10%**. Từ **70** là nghiêm trọng · từ **40** là cảnh báo · từ **20** là nhẹ; dưới 20 coi như khoẻ và không đưa vào danh sách. Chỉ xét trang có **ít nhất 5 lượt bấm**, nên bài quá ít traffic sẽ không xuất hiện ở đây.",
 },

 // ══ Keyword Intelligence ═══════════════════════════════════════════
 kw_volume: {
  term: "Volume",
  desc: "Số lượt tìm kiếm trung bình **mỗi tháng** cho từ khoá đó. Xem cột **Source** để biết con số này là đo thật hay AI đoán.",
 },
 kw_kd: {
  term: "KD",
  desc: "Keyword Difficulty — giành được top 10 cho từ khoá này **khó tới đâu**, thang **0-100**. Càng cao càng khó.",
  formula: "Nút ✨ cạnh số là nhờ AI chấm lại dựa trên trang kết quả THẬT; rê chuột lên số sẽ thấy tách ba phần: Thương hiệu (DA) · Chất lượng bài · Cạnh tranh chung.",
  source: "DataForSEO",
 },
 kw_ctr: {
  term: "CTR",
  desc: "Tỷ lệ bấm **thực tế của bạn** ở từ khoá này — cứ 100 lần hiện ra thì bao nhiêu lần được bấm. Là số đo thật, không phải AI đoán.",
  source: "Google Search Console",
 },
 kw_cpc: {
  term: "CPC",
  desc: "Giá mỗi lượt bấm nếu **chạy quảng cáo** Google cho từ khoá này (đơn vị USD). CPC cao thường có nghĩa từ khoá đó ra tiền — đối thủ sẵn sàng trả để mua.",
  source: "DataForSEO",
 },
 kw_competition: {
  term: "Competition",
  desc: "Mức cạnh tranh **QUẢNG CÁO** (Google Ads) — HIGH / MEDIUM / LOW. **Đừng nhầm với KD**: đây là có bao nhiêu người đấu giá quảng cáo, không phải khó SEO tới đâu. Một từ khoá có thể Competition LOW nhưng KD rất cao và ngược lại.",
  source: "DataForSEO",
 },
 kw_intent: {
  term: "Intent",
  desc: "Người gõ từ khoá này đang muốn gì. **transactional** = định mua ngay · **commercial** = đang so sánh, cân nhắc · **info** = mới tìm hiểu. Từ khoá transactional ít lượt tìm nhưng ra đơn tốt hơn.",
 },
 kw_business_value: {
  term: "Value 🔥",
  desc: "Giá trị kinh doanh, 1 đến 3 ngọn lửa. **Do AI nhận định**, là ý kiến chứ không phải số đo — dùng để sắp thứ tự ưu tiên, đừng dùng để báo cáo.",
 },
 kw_source: {
  term: "Source",
  desc: "**Cột quan trọng nhất bảng này** — cho biết số liệu trên dòng đó lấy từ đâu, tức là có nên tin hay không.",
  formula: "**LIVE** = DataForSEO (số đo thật) · **GSC** = Search Console của bạn (số đo thật) · **SUGGEST** = gợi ý tự động của Google · **PAA** = hộp Mọi người cũng hỏi · **TRENDS** = Google Trends · **MANUAL** = bạn tự nhập · **AI** = Gemini đoán, KHÔNG phải số đo.",
 },
 kw_serp: {
  term: "SERP",
  desc: "Bấm 🔍 để xem trang kết quả Google **thật** của từ khoá — biết ai đang đứng top và họ viết kiểu gì.",
 },
 kw_traffic_opp: {
  term: "Traffic Opp.",
  desc: "Lượt truy cập ước tính giành được nếu bạn lên top. **Do AI (Gemini) ước lượng**, không phải số đo — dùng để so tương đối giữa các từ khoá, đừng đưa vào báo cáo như con số thật.",
 },
 kw_priority: {
  term: "Priority",
  desc: "critical / high / medium / low — **AI tự gán** theo cơ hội traffic nó ước lượng, không phải quy tắc cố định.",
 },

 // ══ Competitive Intel ══════════════════════════════════════════════
 ci_traffic_potential: {
  term: "Traffic Potential",
  desc: "Lượt truy cập/tháng có thể giành được nếu bạn vượt lên trên đối thủ. Dấu **—** nghĩa là chưa lấy được lượt tìm thật cho từ khoá đó, nên app **không ước tính bừa**.",
  formula: "Lượt tìm thật mỗi tháng × (1 ÷ hạng đối thủ) × 0,3.",
  source: "Lượt tìm lấy từ DataForSEO (Google Ads), khu vực Việt Nam",
 },
 ci_data_source: {
  term: "Volume / KD trống (—)",
  desc: "Dấu **—** ở cột Volume, KD hoặc Traffic Potential nghĩa là **lượt quét không lấy được số thật** từ DataForSEO (hết số dư, gói không hỗ trợ, hoặc mạng lỗi). App để trống thay vì điền một con số trông như đã đo — quét lại khi API hoạt động là có số.",
 },
 ci_priority: {
  term: "Priority",
  desc: "Mức đáng ưu tiên, thang **0-100**. Càng cao càng nên làm trước.",
  formula: "(10 − hạng đối thủ + 1) × 10, cộng **20** nếu bạn chưa có hạng nào, cộng **5** nếu đã có hạng.",
 },
 ci_window: {
  term: "Window",
  desc: "Ước tính còn **bao lâu để bắt kịp sóng** trước khi từ khoá hạ nhiệt.",
  formula: "Suy từ tốc độ tăng Google Trends: tăng trên **200%** → 1-2 tuần · trên **100%** → 2-3 tuần · trên **50%** → 3-4 tuần · còn lại → 4-6 tuần.",
 },
 ci_gtrends: {
  term: "G.Trends",
  desc: "Điểm Google Trends **0-100** — là **mức quan tâm tương đối** so với đỉnh của chính từ khoá đó, KHÔNG phải số lượt tìm. Hai từ khoá cùng 80 điểm có thể chênh nhau hàng nghìn lượt tìm.",
  source: "Google Trends",
 },
 ci_volume_est: {
  term: "Volume",
  desc: "Ở bảng xu hướng này, Volume là **số ước tính** quy từ điểm Google Trends (điểm × 100), không phải lượt tìm thật của DataForSEO.",
 },
 ci_kd: {
  term: "KD",
  desc: "Keyword Difficulty — giành top 10 cho từ khoá này **khó tới đâu**, thang **0-100**. Dấu **—** = chưa lấy được số thật, không phải KD bằng 0.",
  source: "DataForSEO (bulk_keyword_difficulty), khu vực Việt Nam",
 },
 ci_ranks: {
  term: "Your Rank / Their Rank",
  desc: "Hạng của bạn và của đối thủ cho từ khoá đó. **Số càng nhỏ càng tốt**; 0 hoặc dấu — nghĩa là chưa lọt vào phạm vi theo dõi.",
 },

 // ══ AI Defense ═════════════════════════════════════════════════════
 aid_has_ai: {
  term: "AI Overview?",
  desc: "Google có hiện **hộp trả lời AI** ở đầu trang kết quả cho từ khoá này không. Có thì phần lớn người tìm đọc xong ngay trên Google và không bấm vào web của bạn — đó là lý do lượt bấm tụt dù thứ hạng không đổi.",
 },
 aid_ctr_drop: {
  term: "CTR Drop",
  desc: "Tỷ lệ bấm giảm bao nhiêu **điểm phần trăm** so với kỳ trước (CTR Now trừ CTR Before).",
  formula: "App chỉ đưa từ khoá vào danh sách khi **giảm hơn 1,5 điểm** HOẶC **mất hơn 15 lượt bấm** — nên từ khoá dao động nhẹ sẽ không xuất hiện ở đây.",
  source: "Google Search Console",
 },
 aid_traffic_lost: {
  term: "Traffic Lost",
  desc: "Số lượt bấm **ước tính** đã mất vì CTR tụt.",
  formula: "Lượt hiển thị × mức CTR giảm ÷ 100. Là phép nhân đơn giản, không phải đo đếm từng lượt.",
 },
 aid_severity: {
  term: "Severity",
  desc: "Mức nghiêm trọng của việc mất lượt bấm.",
  formula: "**critical** = có AI Overview + CTR giảm từ 5 điểm + mất trên 200 lượt · **high** = có AI Overview + giảm từ 3 điểm · **medium** = giảm từ 2 điểm · còn lại **low**.",
 },

 // ══ Index Manager ══════════════════════════════════════════════════
 im_status: {
  term: "Trạng thái",
  desc: "**indexed** = Google đã đưa vào kết quả tìm kiếm · **not_indexed** = chưa/không đưa vào · **pending** = chưa xác định được.",
 },
 im_confidence: {
  term: "Độ tin cậy",
  desc: "App **chắc chắn tới đâu** về kết luận ở cột Trạng thái, thang 0-100.",
  formula: "**100** = Search Console xác nhận trực tiếp · **95** = thấy URL trong kết quả Google · **90** = Google báo không có URL nào khớp · **70** = không rõ, có thể URL còn mới hoặc Google đang chậm.",
 },
 im_layers: {
  term: "Layers / Phương pháp",
  desc: "Các cách đã thử để kiểm tra, **theo thứ tự**: `gsc_api` (chính xác nhất) → `google_search` → `crawler`. Tầng sau chỉ chạy khi tầng trước không trả lời được, nên thấy `crawler` nghĩa là hai cách chắc chắn hơn đều không dùng được.",
 },

 // ══ Health Monitor ═════════════════════════════════════════════════
 hm_status: {
  term: "Status",
  desc: "Trạng thái cầu dao của API đó. **CLOSED** = bình thường, gọi được · **OPEN** = đang bị ngắt, app chỉ dùng phương án dự phòng · **HALF_OPEN** = đang thử một lượt xem API hồi chưa.",
 },
 hm_failures: {
  term: "Failures / Threshold",
  desc: "Số lần lỗi **liên tiếp** hiện tại / ngưỡng để cắt. Chạm ngưỡng là cầu dao nhảy sang OPEN và app ngừng gọi API đó một lúc, tránh đốt tiền và đốt hạn mức vào những lệnh chắc chắn hỏng.",
  formula: "Ngưỡng theo từng API: DataForSEO 5 · Gemini 3 · Google Indexing 5 · WordPress 3.",
 },
 hm_cooldown: {
  term: "Cooldown",
  desc: "Chờ bao lâu rồi mới thử lại sau khi cầu dao nhảy.",
  formula: "DataForSEO 300 giây · Gemini 300 giây · GSC 600 giây · Google Indexing 900 giây.",
 },
 hm_trips: {
  term: "Trips",
  desc: "**Tổng số lần** API này đã bị ngắt từ trước tới nay (cộng dồn, không reset). Số cao nghĩa là dịch vụ đó hay hỏng — đáng xem lại hạn mức hoặc đổi nhà cung cấp.",
 },
 hm_fallback: {
  term: "Fallback",
  desc: "Có phương án dự phòng khi API này chết hay không. **Không có** nghĩa là tính năng phụ thuộc nó sẽ dừng hẳn chứ không chạy kém đi.",
 },
 hm_retry: {
  term: "Attempts / Next Retry",
  desc: "Tác vụ nền đã thử lại **bao nhiêu lần** và **lúc nào** sẽ thử tiếp.",
 },

 // ══ Link Building ══════════════════════════════════════════════════
 lb_relevance: {
  term: "Relevance",
  desc: "Mức **liên quan chủ đề** giữa website đặt link và website của bạn, thang **0-100**. Một link từ trang cùng ngành giá trị hơn hẳn link từ trang không liên quan, dù DR thấp hơn.",
 },
 lb_traffic: {
  term: "Traffic",
  desc: "Lượt truy cập **ước tính** của website nguồn. Website có người đọc thật thì link từ đó vừa có giá trị SEO vừa mang khách sang.",
 },
 lb_status: {
  term: "Status",
  desc: "Trạng thái của link trong quy trình đi link: đang nhắm tới, đã liên hệ, đã có link, hay đã mất.",
 },

 // ══ KPI Dashboard ══════════════════════════════════════════════════
 visibility_score: {
  term: "Visibility Score",
  desc: "Điểm hiển thị của một nhân viên/website — **không phải thang 100**, mà là điểm cộng dồn nên càng nhiều từ khoá theo dõi thì trần điểm càng cao. Chỉ nên dùng để **so giữa các nhân viên**, đừng đọc như phần trăm.",
  formula: "(A × 3) + (B × 1) + (C × 5) + (D × 5).",
 },
 kpi_abcd: {
  term: "Chỉ số (A / B / C / D)",
  desc: "Bốn thành phần tạo nên Visibility Score.",
  formula: "**A** = số từ khoá đang ở hạng 1-3 · **B** = hạng 4-10 · **C** = số Featured Snippet website đang giữ · **D** = số lần được AI Overview của Google trích dẫn. C và D nhân 5 vì khó giành nhất.",
 },
 kpi_stale: {
  term: "Dữ liệu cũ",
  desc: "App đánh dấu là cũ khi lượt quét thứ hạng gần nhất đã **quá 72 giờ**. Số liệu cũ vẫn hiện bình thường nên hãy xem mốc thời gian trước khi kết luận.",
 },
};

/** Chuỗi phẳng cho thuộc tính title= (tooltip gốc của trình duyệt). */
export function glossaryTitle(key: string): string {
 const e = GLOSSARY[key];
 if (!e) return "";
 // Dấu nháy kép làm vỡ thuộc tính JSX; ** chỉ dùng để in đậm khi render.
 const flat = [e.desc, e.formula, e.source ? `Nguồn: ${e.source}` : ""]
  .filter(Boolean)
  .join(" ");
 return flat.replace(/\*\*/g, "").replace(/"/g, "").replace(/`/g, "");
}
