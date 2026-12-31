"""One-time metadata-only archive warnings for exact old releases. Never modifies tags or files."""
import os, json, hashlib, urllib.request, urllib.parse
from pathlib import Path
q=json.loads(Path('release-warnings/v1-archive.json').read_text())
assert q['schema']==1 and q['repository']==os.environ['GITHUB_REPOSITORY']=='limingxinleo/comic-book'
api='https://api.github.com/repos/'+q['repository'];token=os.environ['GITHUB_TOKEN']
def request(path,method='GET',data=None):
 h={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'comic-book-v1-archive-warning'}
 if data is not None:h['Content-Type']='application/json'
 r=urllib.request.Request(api+path,data=None if data is None else json.dumps(data,ensure_ascii=False).encode(),headers=h,method=method)
 with urllib.request.urlopen(r,timeout=60) as f:return json.load(f)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def assets(d):return sorted(({k:a[k] for k in ('id','name','size','digest','state')} for a in d['assets']),key=lambda x:x['id'])
def asset_digest(d):return sha(json.dumps(assets(d),ensure_ascii=False,sort_keys=True,separators=(',',':')))
def refs(tag):return request('/git/ref/tags/'+urllib.parse.quote(tag,safe=''))['object']['sha']
def release(d):return request('/releases/'+str(d['id']))
assert len(q['releases'])==19
allowed={'sanguo-vol-%02d'%i for i in range(4,13)}|{'shuihu-vol-%02d'%i for i in range(3,13)}
assert {x['tag'] for x in q['releases']}==allowed
# Fail closed on any unexpected release. Then patch only body.
before=[]
for d in q['releases']:
 r=release(d);ref=refs(d['tag']);assert r['id']==d['id'] and r['tag_name']==d['tag'] and not r['draft'] and asset_digest(r)==d['assets_sha256']
 assert len(r['assets'])==11 and sha(r['body']) in (d['old_body_sha256'],d['new_body_sha256'])
 assert d['prefix'].startswith('> **⚠️ 旧版 V1')
 body=r['body'] if sha(r['body'])==d['new_body_sha256'] else d['prefix']+r['body']
 assert sha(body)==d['new_body_sha256']
 before.append((d,r,ref,body))
for d,old,ref,body in before:
 if sha(old['body'])==d['old_body_sha256']:request('/releases/'+str(d['id']),'PATCH',{'body':body})
 r=release(d);assert r['id']==old['id'] and r['tag_name']==old['tag_name'] and r['name']==old['name'] and r['draft']==old['draft'] and r['prerelease']==old['prerelease'] and assets(r)==assets(old) and refs(d['tag'])==ref and sha(r['body'])==d['new_body_sha256']
 print('Verified metadata-only archive banner:',d['tag'],d['id'],'11 unchanged assets; tag',ref)
print('All 19 historical release descriptions verified; tags and assets untouched.')
