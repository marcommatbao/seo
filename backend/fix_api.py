with open('app/api/routes/link_building.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re

text = text.replace('first_seen_date', 'first_seen_at')
text = text.replace('lost_date', 'lost_at')
text = text.replace('referring_traffic', 'ref_domain_traffic')

text = text.replace('l.category', '""')
text = text.replace('l.link_position', '""')
text = text.replace('body.category', '""')
text = text.replace('body.link_position', '""')

text = text.replace('link.notes', 'None')
text = text.replace('l.notes', 'None')
text = text.replace('body.notes', 'None')
text = text.replace('l.source', 'getattr(l, "data_source", "manual")')
text = text.replace('body.source', 'getattr(body, "data_source", "manual")')

text = text.replace('l.tier', 'l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)')
text = text.replace('Body.tier', 'Body.dr_tier')

with open('app/api/routes/link_building.py', 'w', encoding='utf-8') as f:
    f.write(text)

print("FIXED API MAPS")
