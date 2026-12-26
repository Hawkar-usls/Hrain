"""Live published GitHub Pages native JANUS source-graph smoke test.
Requires playwright + Chromium. No fixtures, no writes, no synthetic relations.
"""
import re
from playwright.sync_api import sync_playwright

URLS=[
 "https://hawkar-usls.github.io/Hrain/janus.html",
 "https://hawkar-usls.github.io/iNaiHR/janus.html",
]
NEEDLE="COSMOS-ALI-V2-LATTICE-TOF-PROTOCOL-2026-10-18"
def audit_published(manifests,url,counts):
 import hashlib,json,sys
 from pathlib import Path
 root=Path(__file__).resolve().parents[1]
 sys.path.insert(0,str(root/"tools"))
 import janus_full_json_relations as rel
 assert manifests,(url,"PINNED_RELATION_RESPONSE_MISSING")
 response=manifests[-1]
 assert response.ok
 raw=response.body()
 if counts[-1]:
  assert hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()=="bf3e915015a5b19c02a020e2a1cc1a23be57878c",url
 m=json.loads(raw)
 assert not m["complete"] and counts==tuple(m[k] for k in (
  "sourceCatalogJsonCount","scannedVerifiedFiles","directEdges","heldFiles","truncatedFiles"))
 _,digest,rows=rel.read_catalog(root)
 assert digest==m["sourceCatalogSha256"]
 for ident,blob in {
  "json:840bed57a0e38bf6f891cd2c":"09e9a46ce46661e8d11fb6d8dc023eb030700f66",
  "json:79939125bc51700a3abeb13f":"d556065f3648f455b1d1cf5b62e4c17e5c207927",
  "json:223ff6e6ea2f4fc5abbba5cc":"11f94e2564af4abe99f760163313538000976f29",
  "json:a905139584af176944c7d7fc":"d86db6212d62b23621fb023c0317f38b94c21ef4",
  "json:3bd4f8144d7a972b618716a5":"00dae1d15cc4f521a24e257511fbcc5910fef609"}.items():
  row=rows[ident]
  assert row["gitBlobSha"]==blob
  result=rel.scan(row)
  print("LIVE_RECHECK",row["path"],result["status"],str(result.get("reason",""))[:90],flush=True)
  if ident in ("json:840bed57a0e38bf6f891cd2c","json:79939125bc51700a3abeb13f"):
   assert result["status"]=="VERIFIED"
  else:
   assert result["status"]=="HOLD" and "refs" not in result
   assert result["reason"].startswith(("Extra data","Invalid \\escape","Expecting value"))
 print("PUBLIC_PARTIAL_NOT_COMPLETE",url,counts,flush=True)

def run():
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True)
  for url in URLS:
   page=browser.new_page(viewport={"width":1440,"height":900})
   from hrain_public_heads import public_heads
   public_heads(page)
   manifests=[]
   def capture(response):
    if re.fullmatch(r"https://raw\.githubusercontent\.com/Hawkar-usls/Hrain/[a-f0-9]{40}/assets/janus-json-relations/manifest\.json",response.url):
     manifests.append(response)
   page.on("response",capture)
   errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
   page.goto(url,wait_until="domcontentloaded",timeout=45000)
   page.wait_for_selector(".janus-native-atlas-launch",timeout=30000)
   page.wait_for_function("document.querySelector('#loading')?.classList.contains('hidden')",timeout=30000)
   assert page.locator("svg").count(),url+": ORIG_D3_MISSING"
   page.locator(".janus-native-atlas-launch").click()
   page.wait_for_function("!document.querySelector('#janus-atlas-drawer').hidden",timeout=10000)
   page.wait_for_function("document.querySelector('#janus-atlas-repo').options.length>=15",timeout=25000)
   page.select_option("#janus-atlas-repo","Hawkar-usls/Janus-Cosmos")
   page.wait_for_function("document.querySelectorAll('#janus-atlas-results .janus-atlas-hit').length>=2",timeout=25000)
   page.locator("#janus-atlas-query").fill(NEEDLE)
   page.wait_for_function("document.querySelector('#janus-atlas-shown').textContent.startsWith('1 matching')",timeout=10000)
   page.locator("#janus-atlas-results .janus-atlas-hit").first.click()
   page.get_by_role("button",name="INDEXED LINKS · FULL PUBLIC CATALOG").click()
   page.wait_for_function("document.querySelector('#janus-atlas-focus')?.textContent.includes('DIRECT edges') || document.querySelector('#janus-atlas-focus')?.textContent.includes('RELATION INDEX HOLD')",timeout=30000)
   text=page.locator("#janus-atlas-focus").inner_text()
   assert "RELATION INDEX HOLD" not in text,(url,text[:1500])
   # Verify real live counts and source class, without pinning the browser
   # test to yesterday's valid manifest (new sources may legitimately publish).
   match=re.search(r"(\d[\d,]*) / (\d[\d,]*) source JSON byte-verified.*?(\d[\d,]*) DIRECT edges.*?(\d+) PENDING.*?(\d+) HOLD.*?(\d+) TRUNCATED",text,re.S)
   assert match,(url,text[:1500])
   checked,total,edges,pending,held,truncated=(
       int(v.replace(",","")) for v in match.groups())
   assert total>=19624,(url,total)
   assert checked>=19622,(url,checked)
   assert edges>=5878,(url,edges)
   assert pending==0,(url,pending)
   counts=(total,checked,edges,held,truncated)
   if counts in ((43578,43571,9898,3,2),(43578,43572,9898,3,0)) or (total==43578 and checked==43572 and held==3 and truncated==0):
    audit_published(manifests,url,counts)
   else:
    assert truncated==0 and held<=2,(url,"UNRECOGNIZED_INCOMPLETE_PUBLIC_SNAPSHOT",counts)
   assert "/sources/prior_v1/url" in text,(url,text[:1500])
   assert "TOPA scientific claims remain NOT ADJUDICATED" in text,(url,text[:1500])
   page.get_by_role("button",name="VERIFY ALL TARGET SHARDS & PROJECT SOURCE EDGES").click()
   page.wait_for_function("document.querySelector('#janus-atlas-drawer').hidden",timeout=40000)
   page.wait_for_function("document.querySelectorAll('.link[data-source-pointer=\"/sources/prior_v1/url\"]').length>0",timeout=25000)
   if "iNaiHR" in url:
    assert page.locator("#btn-synth").evaluate("(e)=>!e.classList.contains('active')"),"SYNTH_AUTHORITY_DRIFT"
   page.evaluate("window.JANUSAtlasNativeRestore()")
   assert not errors,(url,errors)
   print("JANUS_FULL_PUBLIC_LIVE_BROWSER_PASS",url,flush=True)
   page.close()
  browser.close()
if __name__=="__main__":run()
