import asyncio,csv,re,base64,aiohttp,sys
from selectolax.parser import HTMLParser
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0 Safari/537.36"}
us=[r['url'] for r in csv.DictReader(open(sys.argv[1]+'/pages.csv')) if r['site']=='metaratings.tj' and 'promomostbet' not in r['url']]
def dec(v):
    out=[v]
    for f in (lambda x:x, lambda x:x[::-1]):
        try: out.append(base64.b64decode(f(v)+'===').decode('utf8','ignore'))
        except Exception: pass
    return ' '.join(out)
async def main():
    async with aiohttp.ClientSession(headers=UA) as s:
        async def one(u):
            try:
                async with s.get(u,timeout=aiohttp.ClientTimeout(total=25)) as r: h=await r.text(); c=r.status
            except Exception as e: return u,type(e).__name__,[]
            x={n.text(strip=True)[:40] for n in HTMLParser(h).css('*') if n.tag in('a','span','div','button') and any('promomostbet' in dec(v) for v in n.attributes.values() if v and len(v)<400)}
            return u,c,sorted(x)
        for r in await asyncio.gather(*map(one,us)): print(r[1],r[0].split('/',3)[-1][:60],r[2][:4])
asyncio.run(main())
