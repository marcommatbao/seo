import asyncio
from app.models.database import SessionLocal
from app.models.workspace import Workspace
from app.services.ga4_service import ga4_service

async def main():
    db = SessionLocal()
    workspaces = db.query(Workspace).all()
    
    with open('ga4_results.txt', 'w', encoding='utf-8') as f:
        f.write(f"Total workspaces: {len(workspaces)}\n")
        
        for ws in workspaces:
            f.write(f"Workspace {ws.id} - {ws.name}\n")
            if getattr(ws, 'ga4_property_id', None):
                f.write(f"  Property ID: {ws.ga4_property_id}\n")
                res = await ga4_service.test_connection(ws.id)
                f.write(f"  Connection Test: {res}\n")
            else:
                f.write("  No GA4 configured.\n")
    db.close()

if __name__ == "__main__":
    asyncio.run(main())
