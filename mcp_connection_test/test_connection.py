from __future__ import annotations
import argparse, asyncio, json, socket
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import httpx
from config import settings
REPORT=Path(__file__).with_name('connection_report.json')
R={'target':settings.url,'started_at_utc':datetime.now(timezone.utc).isoformat(),'checks':[]}
def rec(name,status,**details):
    R['checks'].append({'name':name,'status':status,**details}); print(f'[{status}] {name}')
    for k,v in details.items():
        if v not in (None,'',[],{}): print(f'  {k}: {v}')
def challenge(r):
    b=r.text[:200000].lower(); return 'cf-chl-' in b or 'just a moment...' in b or ('cloudflare' in r.headers.get('server','').lower() and 'challenge' in b)
def info(r): return {'http_status':r.status_code,'content_type':r.headers.get('content-type'),'cloudflare_ray_id':r.headers.get('cf-ray'),'cloudflare_challenge':challenge(r),'www_authenticate_present':bool(r.headers.get('www-authenticate')),'final_url':str(r.url)}
async def probe():
    p=urlparse(settings.url)
    try: await asyncio.to_thread(socket.getaddrinfo,p.hostname,p.port or 443,type=socket.SOCK_STREAM); rec('DNS resolution','PASS',host=p.hostname)
    except OSError as e: rec('DNS resolution','FAIL',error=type(e).__name__); return None
    try:
        async with httpx.AsyncClient(timeout=settings.timeout,follow_redirects=True) as c: r=await c.get(settings.url,headers={'Accept':'application/json, text/event-stream'})
        d=info(r); rec('Network connection','PASS',https=r.url.scheme=='https')
        if r.status_code in (401,403,429): d['interpretation']={401:'Authentication required or credentials rejected.',403:'Forbidden by authorization policy or Cloudflare.',429:'Rate limited; do not retry until advised.'}[r.status_code]
        if d['cloudflare_challenge']: d['interpretation']='Cloudflare challenge HTML; HTTP response does not prove MCP availability.'
        rec('MCP server reachable','FAIL' if r.status_code>=500 or d['cloudflare_challenge'] else 'PASS',**d); R['http_probe']=d; return d
    except httpx.ConnectError as e: rec('Network connection','FAIL',error=f'Connection/TLS failure: {type(e).__name__}: {str(e)[:250]}'); return None
    except httpx.TimeoutException as e: rec('Network connection','FAIL',error=f'Timeout: {type(e).__name__}: {str(e)[:250]}'); return None
    except httpx.HTTPError as e: rec('Network connection','FAIL',error=type(e).__name__); return None
async def discover():
    p=urlparse(settings.url); url=f'{p.scheme}://{p.netloc}/.well-known/oauth-protected-resource{p.path.rstrip("/")}'
    try:
        async with httpx.AsyncClient(timeout=settings.timeout,follow_redirects=True) as c: r=await c.get(url,headers={'Accept':'application/json'})
        d={'metadata_url_checked':url,**info(r)}; data=None
        if r.status_code==200:
            try: data=r.json()
            except ValueError: pass
        if not isinstance(data,dict):
            d['interpretation']='RFC 9728 protected-resource metadata not returned as JSON.'; rec('OAuth discovery','FAIL',**d); return False
        issuers=data.get('authorization_servers',[]); d.update(resource=data.get('resource'),authorization_servers=issuers,scopes_supported=data.get('scopes_supported',[])); R['oauth_resource_metadata']=data
        asdocs=[]
        for issuer in issuers:
            ip=urlparse(issuer); wellknown=f'{ip.scheme}://{ip.netloc}/.well-known/oauth-authorization-server{ip.path.rstrip("/")}'
            try:
                async with httpx.AsyncClient(timeout=settings.timeout,follow_redirects=True) as c: ar=await c.get(wellknown,headers={'Accept':'application/json'})
                row={'issuer':issuer,'metadata_url_checked':wellknown,'http_status':ar.status_code,'content_type':ar.headers.get('content-type'),'cloudflare_ray_id':ar.headers.get('cf-ray')}
                if ar.status_code==200:
                    try:
                        md=ar.json(); row['authorization_endpoint']=md.get('authorization_endpoint'); row['token_endpoint']=md.get('token_endpoint'); row['registration_endpoint']=md.get('registration_endpoint'); row['code_challenge_methods_supported']=md.get('code_challenge_methods_supported'); row['client_id_metadata_document_supported']=md.get('client_id_metadata_document_supported'); R.setdefault('oauth_authorization_server_metadata',[]).append(md)
                    except ValueError: row['parse_error']='Not valid JSON'
                asdocs.append(row)
            except httpx.HTTPError as e: asdocs.append({'issuer':issuer,'metadata_url_checked':wellknown,'error':type(e).__name__})
        d['authorization_server_metadata']=asdocs; ok=bool(issuers) and bool(asdocs) and all(x.get('http_status')==200 for x in asdocs)
        rec('OAuth discovery','PASS' if ok else 'FAIL',**d); return ok
    except httpx.HTTPError as e: rec('OAuth discovery','FAIL',metadata_url_checked=url,error=type(e).__name__); return False
async def authenticate():
    from mcp import Client
    from mcp.client.oauth import OAuthError
    from oauth_client import make_oauth_auth
    metadata=R.get('oauth_authorization_server_metadata',[]); issuer=metadata[0].get('issuer') if metadata else None
    auth=make_oauth_auth(settings.url,settings.client_id,settings.client_secret,issuer)
    try:
        async with Client(settings.url,auth=auth) as client:
            rec('OAuth authentication','PASS')
            init=client.initialize_result
            si=getattr(init,'server_info',None)
            rec('MCP initialization','PASS',server_name=getattr(si,'name',None),server_version=getattr(si,'version',None),protocol_version=getattr(init,'protocol_version',None),capabilities=str(getattr(init,'capabilities',None)))
            listing=await client.list_tools(); ts=[]
            for t in listing.tools: ts.append({'name':t.name,'description':t.description,'input_schema':getattr(t,'inputSchema',None) or getattr(t,'input_schema',None)})
            rec('List tools','PASS',count=len(ts)); R['tools']=ts
            print('\nAvailable tools:')
            for t in ts: print(f"- {t['name']}: {t['description'] or '(no description)'}\n  input_schema: {json.dumps(t['input_schema'],ensure_ascii=False)}")
            def matches(words): return [t['name'] for t in ts if any(w in (t['name']+' '+str(t.get('description'))).lower() for w in words)]
            R['tool_categories']={'image_creation':matches(('generate image','create image','image generation')),'image_editing':matches(('edit image','image edit','modify image')),'asset_retrieval':matches(('asset','list files','retrieve')),'render_status':matches(('render status','job status','task status'))}; R['final_result']='CONNECTED'
            print('Tool category matches:')
            for category, names in R['tool_categories'].items(): print(f"- {category}: {(', '.join(names))}")
            for category, names in R['tool_categories'].items(): print(f"- {category}: {(', '.join(names))}")
    except OAuthError as e:
        reason=getattr(e,'reason',None); msg=f'{type(e).__name__}: {reason or str(e)}'; d={'error':msg}
        if '403' in str(e) or 'registration' in str(e).lower(): d['possible_cause']='OAuth client registration or authorization rejected. No retry was made.'
        rec('OAuth authentication','FAIL',**d); rec('MCP initialization','SKIP',reason='OAuth did not complete.'); rec('List tools','SKIP',reason='OAuth did not complete.'); R['final_result']='AUTHENTICATION_FAILED'
    except Exception as e:
        # SDK v2 transport errors can surface outside OAuthError; suppress request headers/body.
        rec('OAuth authentication','FAIL',error=f'{type(e).__name__}: {str(e)[:300]}'); rec('MCP initialization','SKIP',reason='Authentication/connection did not complete.'); rec('List tools','SKIP',reason='Authentication/connection did not complete.'); R['final_result']='AUTHENTICATION_FAILED'
async def main():
    a=argparse.ArgumentParser(); a.add_argument('mode',choices=['basic','oauth']); mode=a.parse_args().mode
    d=await probe(); discovered=await discover()
    if mode=='oauth' and d and not d['cloudflare_challenge'] and d['http_status']!=429: await authenticate()
    else:
        if mode=='oauth': rec('OAuth authentication','SKIP',reason='Endpoint blocked, challenged, rate limited, or unavailable; no registration retry.')
        rec('MCP initialization','SKIP',reason='OAuth not completed.'); rec('List tools','SKIP',reason='OAuth not completed.')
        R['final_result']='ENDPOINT_BLOCKED' if d and d['cloudflare_challenge'] else 'NETWORK_FAILED' if not d else 'AUTHENTICATION_REQUIRED'
    R['oauth_discovery_completed']=discovered; R['finished_at_utc']=datetime.now(timezone.utc).isoformat(); REPORT.write_text(json.dumps(R,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(f"\nFINAL RESULT: {R['final_result']}\nReport saved: {REPORT}"); return 0 if R['final_result']=='CONNECTED' else 1
if __name__=='__main__': raise SystemExit(asyncio.run(main()))

