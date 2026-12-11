import json,os,sys,collections,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from an import files,load
import datetime as dt
B='/private/tmp/claude-501/s/886923923248/scratchpad/bench/'
def ts(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def calls(f):
    rows=load(f); seen={}; order=[]
    for r in rows:
        if r.get('type')=='assistant':
            m=r['message']; mid=m.get('id')
            if mid not in seen: order.append(mid); seen[mid]={'tools':[],'model':m.get('model'),'ts':r.get('timestamp')}
            seen[mid]['u']=m.get('usage',{})
            for c in m.get('content',[]):
                if c.get('type')=='tool_use': seen[mid]['tools'].append((c['name'],json.dumps(c['input'])[:4000]))
    return [seen[i] for i in order],rows
runs=sys.argv[1:]
for run in runs:
    fs=files(run)
    main=[f for f in fs if '/subagents/' not in f]; subs=[f for f in fs if '/subagents/' in f]
    res=json.load(open(B+'out/'+run.replace('run-','')+'.json'))
    if isinstance(res,list): res=res[-1]
    line=[run.replace('run-',''),'$%.2f'%res['total_cost_usd']]
    for label,group in (('main',main),('subs',subs)):
        n=cr=cw=out=0; ctx=[]
        bym=collections.Counter()
        for f in group:
            cs,_=calls(f)
            for c in cs:
                u=c['u']; n+=1; cr+=u.get('cache_read_input_tokens',0); cw+=u.get('cache_creation_input_tokens',0); out+=u.get('output_tokens',0)
                ctx.append(u.get('cache_read_input_tokens',0)+u.get('cache_creation_input_tokens',0)+u.get('input_tokens',0))
                bym[(c['model'] or '')[7:13]]+=1
        line.append(f"{label}: files{len(group)} calls{n} cr{cr//1000}k cw{cw//1000}k out{out} avgctx{(sum(ctx)//max(1,len(ctx)))//1000}k first{(ctx[0]//1000 if ctx else 0)}k {dict(bym)}")
    print(' | '.join(line))
