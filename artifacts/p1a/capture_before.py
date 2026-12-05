"""Read baseline modules from git; render in temporary SQLite with explicit API fixtures."""
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from urllib.parse import urlsplit

os.environ['DATABASE_URL'] = 'sqlite:///' + tempfile.mkdtemp(prefix='cy-p1a-before-') + '/app.db'
os.environ['ENABLE_DEMO_SEED'] = '0'
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
base = '30b5ca75750566387612d026c8ee0119c719f5b7'
for name in ('v1_product_assistant', 'mythology_companions', 'math_arena_pages'):
    module_name = 'changying.web.' + name
    source_path = 'changying/web/' + name + '.py'
    source = subprocess.check_output(['git', 'show', base + ':' + source_path], encoding='utf-8')
    module = types.ModuleType(module_name)
    module.__file__ = str(root / source_path)
    module.__package__ = 'changying.web'
    sys.modules[module_name] = module
    exec(compile(source, module.__file__, 'exec'), module.__dict__)

from app import app
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

with TestClient(app) as client, sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width': 390, 'height': 844})
    page.add_init_script("localStorage.setItem('v717Token','fixture-A');localStorage.setItem('v717User',JSON.stringify({id:101,role:'student',name:'测试学生A'}));")
    def serve(route):
        path = urlsplit(route.request.url).path
        if path == '/session':
            route.fulfill(json={'role':'student','userID':101,'name':'测试学生A','grade':3})
        elif path.startswith(('/student/', '/teacher/', '/parent/')):
            route.fulfill(json={'items':[],'domains':[],'modules':[],'nodes':[],'sprints':[],'ok':True})
        elif path.startswith('/v1/product-feedback'):
            route.fulfill(json={'ok':True,'records':[],'rewardSummary':{}})
        else:
            response = client.get(path)
            route.fulfill(status=response.status_code, body=response.content,
                          content_type=response.headers.get('content-type','text/plain'))
    page.route('**/*', serve)
    page.goto('http://assistant.test/v1/math-star-map')
    page.wait_for_timeout(700)
    page.evaluate("""()=>{let chip=document.getElementById('identityChip');if(!chip){chip=document.createElement('span');chip.id='identityChip';document.body.prepend(chip)}chip.textContent='测试学生A · 学生'}""")
    page.locator('#cy-product-assistant-fab').click()
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    page.screenshot(path=str(root/'artifacts/p1a/before-fixture-mobile.png'), full_page=True)
    print(json.dumps({'baseline':base,'fixture':True,'viewport':[390,844],'panelCount':page.locator('#cy-product-assistant-panel').count()}))
    browser.close()
