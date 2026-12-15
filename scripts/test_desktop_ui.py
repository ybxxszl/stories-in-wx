"""Exercise the original shell against synthetic responses. No listener or service."""
from collections import Counter
import argparse
import base64
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

# 独立浏览器回归脚本，不作为 pytest 默认单元测试收集
__test__ = False

UI = Path(__file__).resolve().parents[1] / 'siwx/ui'
SITE = 'https://desktop-fixture.invalid/'
OWNER, SECOND = 'wxid_example_01', 'wxid_demo_a'
FRIEND, OTHER = 'wxid_demo_b', 'wxid_demo_c'
NOW = 1730000000
AVATAR = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFAAH/q842ZAAAAABJRU5ErkJggg==')
STATE = "SX.viewState(SX.getAccount(),'chat')"
ROWS = '#c-msgs .m-row'
FIRST = """() => {
    const box=document.querySelector('#c-msgs');
    const top=box.getBoundingClientRect().top;
    const node=[...box.querySelectorAll('.m-row')].find(n=>n.getBoundingClientRect().bottom>top);
    return [node.dataset.key, Math.round(node.getBoundingClientRect().top-top)];
}"""


def run(browser, output, baseline=None):
    ui = (baseline or UI).resolve()
    errors, requests = [], Counter()
    p = browser.new_page(viewport={'width': 1280, 'height': 825}, locale='zh-CN',
                         reduced_motion='reduce', color_scheme='light', service_workers='block')
    p.set_default_timeout(6000)
    p.on('pageerror', lambda error: errors.append(str(error)))
    if baseline:
        # Close the previous version's optional tour when taking reference screenshots.
        p.add_init_script("if(location.hostname==='desktop-fixture.invalid') localStorage.setItem('siwx-tour-done','1')")
    p.add_init_script("""if (location.hostname === 'desktop-fixture.invalid') {
      // Test profile represents a returning user in a new, isolated context.
      localStorage.setItem('siwx-setup-done','1');
      if (location.search === '?terms') localStorage.removeItem('siwx-disclaimer-ack');
      else localStorage.setItem('siwx-disclaimer-ack','20260925');
    }""")
    records = 180
    fail_once = set()

    def handler(route):
        req = route.request
        url = urlsplit(req.url)
        if not req.url.startswith(SITE):
            errors.append('unexpected request: ' + url.scheme)
            return route.abort()
        path = url.path
        requests[path] += 1
        qs = parse_qs(url.query)
        if not path.startswith('/api/'):
            if path in fail_once:
                fail_once.remove(path)
                return route.fulfill(status=503, body='')
            if path == '/pages/contacts.html' and requests[path]==1:
                # Do not let a transient page failure poison the cache or leak a page listener.
                return route.fulfill(status=503, body='')
            target = (ui / (path.lstrip('/') or 'index.html')).resolve()
            if not (target.is_relative_to(ui) and target.suffix in {'.js', '.css', '.html', '.svg', '.png'} and target.is_file()):
                return route.fulfill(status=404, body='')
            return route.fulfill(content_type=mimetypes.guess_type(target.name)[0], body=target.read_bytes())
        if path == '/api/chat/avatar':
            return route.fulfill(content_type='image/png', body=AVATAR)
        if req.method != 'GET':
            errors.append('unexpected method: ' + req.method + ' ' + path)
            return route.abort()
        data = {'ok':True,'items':[],'enabled':False}
        if path == '/api/chat/accounts':
            data = {'accounts':[{'wxid':OWNER},{'wxid':SECOND}]}
        elif path == '/api/chat/sessions':
            data = {'sessions':[{'username':user, 'display':label, 'is_group':False,
                                 'last_time':NOW, 'preview':'虚构消息'} for user,label in
                                [(FRIEND,'示例甲'),(OTHER,'示例乙')]]}
        elif path == '/api/chat/messages':
            before = int(qs.get('before', [NOW+records+1])[0])
            limit = int(qs.get('limit', [80])[0])
            end = min(records, before-NOW-1)
            start = max(0, end-limit)
            data = {'messages':[{'id':i, 'ts':NOW+i, 'text':'测试消息 '+str(i), 'kind':'text',
                    'sender_name':'示例', 'is_me':i%2==0} for i in range(start+1, end+1)],
                    'owner':qs['account'][0], 'has_more':start>0, 'has_newer':end<records}
        elif path == '/api/chat/faces':
            data = {'names':[]}
        elif path == '/api/chat/timeline':
            data = {'months':[]}
        elif path == '/api/plugins/pages':
            data = {'pages':[]}
        elif path == '/api/contacts/list':
            data = {'items':[], 'counts':{}, 'total':0}
        return route.fulfill(json=data)

    p.route("**/*", handler)
    p.goto(SITE)
    p.locator('#c-sessions .sess').first.wait_for()
    assert p.locator('#menu a[data-page]').count() == 14
    assert not p.locator('.tour-overlay').count()
    assert p.locator('.side-tour').count() == 1
    assert not p.locator(ROWS).count()
    p.locator('#c-sessions .sess').nth(1).click()
    p.locator(ROWS).first.wait_for()
    assert p.locator('#c-title').inner_text() == '示例乙'
    p.wait_for_function("() => document.querySelector('#c-msgs').scrollTop>100")
    p.mouse.move(2, 2)
    p.evaluate("document.fonts.ready")
    screenshot = p.screenshot(animations='disabled')
    if baseline:
        p.close()
        return screenshot
    p.wait_for_function("() => "+STATE+"?.session === SX.viewTag('"+OTHER+"')")
    assert not p.evaluate(STATE).get('at')
    if output:
        output.mkdir(exist_ok=True, parents=True)
        (output/'original.png').write_bytes(screenshot)
    p.locator('#c-msgs').evaluate("el=>{el.dispatchEvent(new WheelEvent('wheel'));el.scrollTo({top:1045,behavior:'instant'})}")
    p.wait_for_function("() => !!"+STATE+"?.at")
    anchor = p.evaluate(FIRST)
    keys = p.evaluate("JSON.stringify(Object.entries(localStorage).filter(([k])=>k.startsWith('siwx-reading-v1:')))")
    assert all(word not in keys for word in ('示例', '测试消息', 'wxid_', FRIEND, OTHER, OWNER))
    print('PASS: original 14 items, no forced tour, per-account position without message content', flush=True)
    records += 200  # Newest 80 now exclude the previously visible row.
    p.reload()
    p.locator(ROWS).first.wait_for()
    p.wait_for_function("() => document.querySelector('#c-msgs').scrollTop>100")
    assert p.evaluate(FIRST) == anchor, (p.evaluate(FIRST), anchor)
    assert requests['/api/chat/messages'] == 2, requests
    assert p.locator('#c-title').inner_text() == '示例乙'
    previous = requests['/pages/chat.html']
    p.locator('#menu [data-page=contacts]').click()
    p.locator('#view h2',has_text='页面加载失败').wait_for()
    fail_once.add('/pages/contacts.js')
    p.locator('#sx-page-retry').click()
    p.locator('#view h2', has_text='页面脚本错误').wait_for()
    p.locator('#sx-page-retry').click()
    p.wait_for_function("() => SX.viewState(SX.getAccount(),'page')==='contacts'")
    assert requests['/pages/contacts.js'] == 2
    p.locator('#menu [data-page=chat]').click()
    p.locator(ROWS).first.wait_for()
    p.wait_for_function("() => document.querySelector('#c-msgs').scrollTop>100")
    assert p.evaluate(FIRST) == anchor
    p.locator('#menu [data-page=contacts]').click()
    p.wait_for_function("() => SX.viewState(SX.getAccount(),'page')==='contacts'")
    assert requests['/pages/contacts.html']==2
    p.locator('#menu [data-page=chat]').click()
    p.locator(ROWS).first.wait_for()
    p.wait_for_function("() => document.querySelector('#c-msgs').scrollTop>100")
    assert p.evaluate(FIRST) == anchor
    assert previous == requests['/pages/chat.html']
    print('PASS: exact anchor across restart and template reuse after many new messages', flush=True)
    p.evaluate("SX.setAccount('"+SECOND+"')")
    p.wait_for_function("() => document.querySelectorAll('.sess').length===2 && !document.querySelector('.m-row')")
    assert p.evaluate(STATE) is None
    p.locator('#c-sessions .sess').first.click()
    p.wait_for_function("() => "+STATE+"?.session === SX.viewTag('"+FRIEND+"')")
    p.evaluate("SX.setAccount('"+OWNER+"')")
    p.wait_for_function("() => document.querySelector('#c-title')?.textContent==='示例乙' && document.querySelector('.m-row')")
    p.locator('#menu [data-page=contacts]').click()
    p.wait_for_function("() => SX.viewState(SX.getAccount(),'page')==='contacts'")
    p.goto(SITE+'?fresh=1')
    p.locator('#ct-page').wait_for()
    assert p.url.endswith('#/contacts')
    p.evaluate("sessionStorage.setItem('siwx-chat-jump', JSON.stringify({chat:'"+FRIEND+"'}))")
    p.goto(SITE+'?fresh=2#/chat')
    p.locator(ROWS).first.wait_for()
    assert p.locator('#c-title').inner_text() == '示例甲'
    p.evaluate("location.hash='#/contacts';setTimeout(()=>location.hash='#/chat',0)")
    p.wait_for_function("() => location.hash==='#/chat' && document.querySelector('#chat-wrap .sess')")
    assert not p.locator('text=页面脚本错误').count()
    p.locator('.side-tour').click()
    p.locator('.tour-overlay').wait_for()
    p.keyboard.press('Escape')
    p.locator('.tour-overlay').wait_for(state='hidden')
    p.evaluate("""() => {
       Object.defineProperty(document,'hidden',{configurable:true,value:true});
       document.dispatchEvent(new Event('visibilitychange'));
    }""")
    count=requests['/api/status']
    p.wait_for_timeout(5200)
    assert requests['/api/status']==count
    with p.expect_response(lambda r:urlsplit(r.url).path=='/api/status'):
        p.evaluate("""() => {
          delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
        }""")
    print('PASS: transient error retried, manual tour, sidebar polling pauses and resumes', flush=True)
    for number, asset in enumerate(('/app.js', '/common.js', '/vendor/vue.global.prod.js')):
        fail_once.add(asset)
        count = requests['/api/chat/accounts']
        p.goto(SITE + '?boot=' + str(number) + '#/contacts')
        assert asset not in fail_once, asset
        p.locator('#sx-boot-retry').wait_for()
        assert requests['/api/chat/accounts'] == count
        p.locator('#sx-boot-retry').click()
        p.locator('#ct-page').wait_for()
        assert p.url.endswith('#/contacts') and not p.locator('#sx-boot-retry').count()
    print('PASS: same-window refresh after each missing core script, target page retained', flush=True)
    fail_once.add('/pages/disclaimer.html')
    p.goto(SITE + '?terms#/chat')
    retry = p.locator('.disc-body button', has_text='重新加载')
    retry.wait_for()
    assert p.locator('.disc-actions .btn-primary').is_disabled()
    p.evaluate("location.hash='#/contacts'")
    retry.click()
    p.wait_for_function("() => !document.querySelector('.disc-actions .btn-primary').disabled")
    assert not p.locator('#ct-page, #chat-wrap').count()
    print('PASS: missing terms block confirmation, page navigation remains locked', flush=True)
    assert not errors, errors
    p.close()
    print('PASS: account isolation, last passive page, explicit navigation overrides saved position', flush=True)
    return screenshot


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser()
    parser.add_argument('--channel', default='chrome')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--compare-ui', type=Path, help='Pristine siwx/ui folder for an exact presentation check')
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel, headless=True)
        try:
            before = run(browser, None, args.compare_ui) if args.compare_ui else None
            after = run(browser, args.output)
            if before:
                assert before == after, 'Rendered chat screen changed'
                print('PASS: 1280 x 825 chat screenshot identical to upstream in the same browser (PNG bytes)')
        finally:
            browser.close()
