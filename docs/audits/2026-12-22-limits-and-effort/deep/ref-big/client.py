import argparse,json,sys,time,urllib.request,urllib.error,uuid
p=argparse.ArgumentParser(); p.add_argument("--url",required=True); s=p.add_subparsers(dest="c",required=True); a=s.add_parser("stock"); a.add_argument("sku"); a=s.add_parser("order"); a.add_argument("customer"); a.add_argument("lines",nargs="+"); a=p.parse_args()
def call(m,u,b=None,k=None,n=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(a.url+u,method=m,data=b and json.dumps(b).encode(),headers={"Idempotency-Key":k} if k else {})) as r: return json.load(r)
    except urllib.error.HTTPError as e: sys.exit(json.load(e)["error"])
    except (urllib.error.URLError,ConnectionError) as e:
        if k and n<3: time.sleep(.2); return call(m,u,b,k,n+1)
        sys.exit(str(e))
if a.c=="stock": print(call("GET","/stock/"+a.sku)["units"])
else: print(call("POST","/orders",{"customer":a.customer,"lines":[{"sku":x.rpartition("=")[0],"units":int(x.rpartition("=")[2])} for x in a.lines]},str(uuid.uuid4()))["id"])
