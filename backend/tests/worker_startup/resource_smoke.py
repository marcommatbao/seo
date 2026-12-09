import os, subprocess, sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
env = {'PATH': os.environ['PATH'], 'HOME': os.environ['HOME'], 'PYTHONPATH': root,
       'JWT_SECRET_KEY': 'offline-test-only-key-0123456789abcdef', 'DATABASE_URL': 'sqlite:///:memory:',
       'CELERY_BROKER_URL': 'redis://127.0.0.1:1/0', 'CELERY_RESULT_BACKEND': 'cache+memory://',
       'BL3_QUEUE': 'bl3_evidence', 'START_BL3_WORKER': 'true', 'BL3_PERIODIC_TICK_ENABLED': 'false',
       'GEO_AUTO_SCAN_ENABLED': 'false', 'MATBAO_SEARCH_ENABLED': 'false'}
base = '''import resource, socket
resource.setrlimit(resource.RLIMIT_AS, (536870912,536870912))
from app.config import Settings
Settings.model_config['env_file'] = None
# Deny every network target except the closed localhost test endpoint.
original = socket.socket.connect
def connect(self, address):
    if address != ('127.0.0.1', 1): raise RuntimeError('external integration disabled')
    return original(self, address)
socket.socket.connect = connect
'''
cases = {
'import': 'import app.bl3_celery; assert "app.main" not in __import__("sys").modules',
'no-broker-startup': '''import deploy_start
try: deploy_start.main()
except SystemExit as e: assert str(e) == 'BL3 broker preflight failed; details suppressed.'
else: raise AssertionError('unexpected launch')''',
'fake-empty-startup': '''import deploy_broker_preflight as g, deploy_worker as w, deploy_start
from unittest.mock import Mock
from kombu.transport.redis import Channel
r=Mock(); r.llen.return_value=0; r.client_list.return_value=[]; r.hlen.return_value=0; r.zcard.return_value=0; r.hscan.return_value=(0,{})
g.run=lambda: g.verify(r,Channel.__new__(Channel))
w.supervise=lambda args: 0
try: deploy_start.main()
except SystemExit as e: assert e.code == 0
else: raise AssertionError('unexpected exec')'''}
for name, code in cases.items():
    tail = '\nprint("peak_rss_kib",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)\nprint(next(x.strip() for x in open("/proc/self/status") if x.startswith("VmPeak:")))'
    p=subprocess.run([sys.executable,'-c',base+code+tail],env=env,cwd=root,capture_output=True,text=True,timeout=15)
    print(name,'exit',p.returncode, p.stdout.strip())
    if p.returncode: raise SystemExit('smoke failed (child output suppressed)')
