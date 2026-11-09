"Create new DB table if not exists"
from app.models.database import engine, Base
from app.models.competitor_keywords import CompetitorAdsSnapshot

print("Creating tables...")
Base.metadata.create_all(bind=engine)
print("Done!")
