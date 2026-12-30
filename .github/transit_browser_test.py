"""Read-only browser verification. Synthetic inputs; no real messages or purchases."""
import os,json,time,pathlib,hashlib,urllib.request,urllib.parse,traceback
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path('concepts/green-luxury/site');OUT=pathlib.Path('ui-evidence');OUT.mkdir(exist_ok=True)
BASE=os.getenv('TC_BASE','https://hangildin.github.io/tranzitcity-strategy./concepts/green-luxury/site/')
FILES=sorted(p.name for p in ROOT.glob('*.html'))
REPORT={'base':BASE,'release':'20261230R2','matrix':[],'functional':[],'accessibility':[],'links':[],'sourceParity':[]}
def save(): (OUT/'browser-report.json').write_text(json.dumps(REPORT,ensure_ascii=False,indent=2))
def fetch(path):
 return urllib.request.urlopen(BASE+path+'?verify='+str(time.time()),timeout=30).read()
# Do not test an old cached publication and call it the new release.
expected=hashlib.sha256((ROOT/'design-r2.css').read_bytes()).hexdigest()
for attempt in range(30):
 try:
  if hashlib.sha256(fetch('design-r2.css')).hexdigest()==expected and b'20261230R2' in fetch('index.html'):break
 except Exception:pass
 time.sleep(8)
else: raise RuntimeError('Published R2 release not observed; deployment is not accepted')
for name in FILES+['design-r2.css','site-r2.js','assets/irbis.svg','assets/hero-release.webp']:
 try:REPORT['sourceParity'].append({'file':name,'same':hashlib.sha256(fetch(name)).hexdigest()==hashlib.sha256((ROOT/name).read_bytes()).hexdigest()})
 except Exception as e:REPORT['sourceParity'].append({'file':name,'same':False,'error':str(e)})
save()
with sync_playwright() as pw:
 for engine in ['chromium','webkit']:
  browser=getattr(pw,engine).launch()
  widths=[320,390,768,1024,1440] if engine=='chromium' else [390,1440]
  for w in widths:
   for name in FILES:
    page=browser.new_page(viewport={'width':w,'height':844 if w<500 else 1000},device_scale_factor=1,locale='ru-RU',timezone_id='Europe/Moscow')
    page.set_default_timeout(7000);errors=[];failed=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('requestfailed',lambda r:failed.append({'url':r.url,'error':r.failure}))
    row={'engine':engine,'width':w,'page':name}
    try:
     res=page.goto(BASE+name+'?release=20261230R2',wait_until='networkidle',timeout=45000)
     row.update({'status':res.status,'overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'brokenImages':page.locator('img').evaluate_all('(imgs)=>imgs.filter(i=>!i.complete||!i.naturalWidth).length'),'errors':errors.copy(),'failedRequests':failed.copy(),'smallText':page.locator('body *').evaluate_all('(els)=>els.filter(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&e.getBoundingClientRect().width>0&&parseFloat(getComputedStyle(e).fontSize)<14).map(e=>({text:e.textContent.slice(0,40),size:getComputedStyle(e).fontSize})).slice(0,12)')})
     if engine=='chromium' and w==1440:REPORT['links'].append({'page':name,'ids':page.locator('[id]').evaluate_all('(e)=>e.map(x=>x.id)'),'links':page.locator('a[href]').evaluate_all('(e)=>e.map(x=>x.getAttribute("href"))')})
     if w in [390,1440] and name in ['index.html','products.html','request.html','buyers.html']:
      page.screenshot(path=str(OUT/f'{engine}-{name[:-5]}-{w}-full.png'),full_page=True)
      if name=='index.html':page.screenshot(path=str(OUT/f'{engine}-home-{w}.png'))
     if engine=='chromium' and w in [390,1440]:
      try:
       page.add_script_tag(path='node_modules/axe-core/axe.min.js')
       ax=page.evaluate("async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return r.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))}")
       REPORT['accessibility'].append({'page':name,'width':w,'violations':ax})
      except Exception as e:REPORT['accessibility'].append({'page':name,'width':w,'error':str(e)})
    except Exception as e:row['error']=str(e)
    REPORT['matrix'].append(row);save();page.close()
  # Actual published navigation, storage and downloadable results.
  context=browser.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',timezone_id='Europe/Moscow',accept_downloads=True)
  page=context.new_page();page.set_default_timeout(8000);posts=[];page.on('request',lambda r:posts.append(r.url) if r.method!='GET' else None)
  def go(name):page.goto(BASE+name,wait_until='networkidle',timeout=45000)
  def record(name,fn):
   try:fn();REPORT['functional'].append({'engine':engine,'name':name,'passed':True})
   except Exception as e:REPORT['functional'].append({'engine':engine,'name':name,'passed':False,'error':str(e)[:1600]})
   save()
  def yes(c):assert c
  for term in ['АИ95','АИ-95','AI95','АИ 95']:
   def run(term=term):go('products.html');page.locator('#grade-search').fill(term);yes(page.locator('.catalog-card:visible').count()==1);yes('АИ-95' in page.locator('.catalog-card:visible').inner_text())
   record('Search '+term,run)
  def prefill():
   go('products.html');page.locator('#grade-search').fill('AI95');page.locator('.catalog-card:visible a').filter(has_text='Запросить условия').click();expect(page.locator('[name=product]')).to_have_value('ai95')
  record('Catalogue to request preserves product',prefill)
  def draft():
   go('request.html?product=ai95&mode=rail');page.locator('[name=volume]').fill('20');page.locator('[name=wagons]').fill('2');page.locator('[name=place]').fill('Учебная станция');page.locator('[name=contact]').fill('qa@example.test');page.locator('button[type=submit]').click();expect(page.locator('.draft-result')).to_be_visible();yes('АИ-95' in page.locator('.draft-result pre').inner_text());yes('2' in page.locator('.draft-result pre').inner_text());page.locator('[data-edit]').click();expect(page.locator('[name=volume]')).to_have_value('20');page.locator('[name=volume]').fill('25');page.reload(wait_until='networkidle');expect(page.locator('[name=volume]')).to_have_value('25');expect(page.locator('[name=place]')).to_have_value('Учебная станция');page.locator('button[type=submit]').click()
   with page.expect_download() as di:page.locator('[data-download]').click()
   di.value.save_as(str(OUT/f'{engine}-request.txt'));yes('25' in (OUT/f'{engine}-request.txt').read_text(encoding='utf-8-sig'))
  record('Draft edit, reload restore and download',draft)
  def invalid():
   go('request.html');page.locator('[name=contact]').fill('абв');page.locator('button[type=submit]').click();expect(page.locator('.form-error')).to_be_visible();page.locator('[name=contact]').fill('');page.locator('[name=date]').fill('2000-01-01');page.locator('button[type=submit]').click();expect(page.locator('.form-error')).to_contain_text('прошла');page.locator('[name=date]').fill('');page.locator('[name=place]').fill('');page.locator('button[type=submit]').click();expect(page.locator('.draft-result')).to_be_visible()
  record('Invalid contact/date rejected; unknown place/date accepted',invalid)
  def clear():
   go('request.html');page.locator('[data-reset-draft]').click();page.reload(wait_until='networkidle');expect(page.locator('[name=volume]')).to_have_value('')
  record('Draft clear persists after reload',clear)
  def calc():
   go('logistics.html#compare');page.locator('#example-calc').click();page.locator('#compare-form button[type=submit]').click();text=page.locator('#compare-result').inner_text().replace('\xa0',' ');yes(all(x in text for x in ['1 440 000','1 430 000','10 000']));page.locator('[name=unitA]').select_option('ton');page.locator('[name=freightA]').fill('2000');page.locator('#compare-form button[type=submit]').click();yes('1 440 000' in page.locator('#compare-result').inner_text().replace('\xa0',' '))
  record('Whole-load and per-ton comparison',calc)
  def discrepancy():
   go('buyers.html#claim');page.locator('[name=order]').fill('DEMO-701');page.locator('[name=issue]').fill('DEMO-02');page.locator('[name=baseWeight]').fill('3000');page.locator('[name=actualWeight]').fill('2920');page.locator('#claim-form button[type=submit]').click();text=page.locator('#claim-form pre').inner_text();yes(all(x in text for x in ['3000','2920','80 кг']));yes('не изменены' in text)
  record('Discrepancy preserves original weights and finances',discrepancy)
  def supplier():
   go('suppliers.html');page.locator('[name=product]').fill('ДТ зимнее');page.locator('[name=volume]').fill('20');page.locator('[name=place]').fill('Учебный базис');page.locator('[name=price]').fill('70000');page.locator('button[type=submit]').click();expect(page.locator('.draft-result')).to_be_visible();yes('RUB' in page.locator('.draft-result pre').inner_text())
  record('Supplier has independent offer flow',supplier)
  def search():
   go('index.html');page.locator('.header-tools [data-search]').click();page.locator('#global-search').fill('самовывоз');page.locator('#search-results a').first.click();expect(page).to_have_url(BASE+'buyers.html#current');go('index.html');page.locator('.header-tools [data-search]').click();page.keyboard.press('Escape');expect(page.locator('#search-dialog')).not_to_be_visible()
  record('Task search, destination and Escape',search)
  def mobile():
   page.set_viewport_size({'width':390,'height':844});go('index.html');page.locator('#menu').click();expect(page.locator('#navigation')).to_be_visible();page.keyboard.press('Escape');expect(page.locator('#navigation')).not_to_be_visible()
  record('Mobile menu and Escape',mobile)
  record('Forms make no network submissions',lambda:yes(not posts))
  context.close();browser.close()
# Internal target verification, not just string matching.
ids={r['page']:set(r['ids']) for r in REPORT['links']};bad=[]
for r in REPORT['links']:
 for href in r['links']:
  url=urllib.parse.urlsplit(href)
  if url.scheme or url.netloc:continue
  name=url.path or r['page']
  if name.endswith('.html') and (name not in ids or url.fragment and url.fragment not in ids[name]):bad.append({'from':r['page'],'href':href})
REPORT['badInternalLinks']=bad
REPORT['summary']={'pages':len(FILES),'renderings':len(REPORT['matrix']),'functionalChecks':len(REPORT['functional']),'functionalPassed':sum(x['passed'] for x in REPORT['functional']),'renderFailures':sum(bool(x.get('error') or x.get('overflow') or x.get('brokenImages') or x.get('errors') or x.get('smallText')) for x in REPORT['matrix']),'sourceParity':all(x['same'] for x in REPORT['sourceParity']),'brokenLinks':len(bad),'axeViolations':sum(len(x.get('violations',[])) for x in REPORT['accessibility'])}
save();print(json.dumps(REPORT['summary'],ensure_ascii=False,indent=2))
if REPORT['summary']['renderFailures'] or REPORT['summary']['functionalPassed']!=REPORT['summary']['functionalChecks'] or bad or REPORT['summary']['axeViolations'] or not REPORT['summary']['sourceParity']:raise SystemExit(1)
