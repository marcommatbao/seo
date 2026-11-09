import uuid
from app.models.database import SessionLocal
from app.models.schemas import Project, Page, Issue, SeverityEnum

db = SessionLocal()

# 1. Tạo 1 mock project với ID mặc định
project_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
project = db.query(Project).filter(Project.id == project_id).first()
if not project:
    project = Project(id=project_id, domain_url="https://niic.vn", project_name="NIIC.vn SEO Automation")
    db.add(project)
    db.commit()

# 2. Xóa dữ liệu Page cũ nếu có (để đổ data mới)
db.query(Page).filter(Page.project_id == project_id).delete()
db.commit()

# 3. Tạo một số Page
pages = [
    Page(id=uuid.uuid4(), project_id=project_id, url="https://niic.vn/", current_title="Trang chủ NIIC", seo_score=85, status="scanned"),
    Page(id=uuid.uuid4(), project_id=project_id, url="https://niic.vn/about", current_title="Giới thiệu", seo_score=45, status="scanned"),
    Page(id=uuid.uuid4(), project_id=project_id, url="https://niic.vn/services", current_title="Các dịch vụ của NIIC - Hệ sinh thái phát triển bền vững", seo_score=38, status="scanned")
]
db.add_all(pages)
db.commit()

# 4. Thêm Issue cho từng page
issues_to_add = []
# Page 1 (ít lỗi)
issues_to_add.append(Issue(page_id=pages[0].id, severity=SeverityEnum.INFO, issue_type="missing_og", description="Thiếu Open Graph"))
issues_to_add.append(Issue(page_id=pages[0].id, severity=SeverityEnum.WARNING, issue_type="meta_desc_too_long", description="Meta dài"))

# Page 2 (nhiều lỗi)
issues_to_add.append(Issue(page_id=pages[1].id, severity=SeverityEnum.CRITICAL, issue_type="missing_h1", description="Thiếu H1"))
issues_to_add.append(Issue(page_id=pages[1].id, severity=SeverityEnum.CRITICAL, issue_type="missing_title", description="Thiếu Title"))
issues_to_add.append(Issue(page_id=pages[1].id, severity=SeverityEnum.WARNING, issue_type="missing_jsonld", description="Thiếu Schema"))

# Page 3 (title dài)
issues_to_add.append(Issue(page_id=pages[2].id, severity=SeverityEnum.WARNING, issue_type="title_too_long", description="Title > 60 ký tự"))
issues_to_add.append(Issue(page_id=pages[2].id, severity=SeverityEnum.CRITICAL, issue_type="missing_h1", description="Nhiều H1"))

db.add_all(issues_to_add)
db.commit()

print("✅ Đã chèn dữ liệu test thành công vào Database!")
