import sys,json,re,os,collections,statistics as st
sys.path.insert(0,'.')
from an import files,load
import datetime as dt
def T(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
PR={'sonnet':dict(out=10,cr=.1,cw=4,cwsub=2.5),'opus':dict(out=20,cr=.2,cw=5,cwsub=5)}
def cost(u,model,sub):
    p=PR['opus' if 'opus' in (model or '') else 'sonnet']
    return (u.get('output_tokens',0)*p['out']+u.get('cache_read_input_tokens',0)*p['cr']+u.get('cache_creation_input_tokens',0)*(p['cwsub'] if sub else p['cw']))/1e6
def parse(f):
    rows=load(f); seen={}; order=[]; first=None; last=None; tool_lat=[]; pend={}
    for r in rows:
        t=r.get('timestamp')
        if t:
            first=first or T(t); last=T(t)
        if r.get('type')=='assistant':
            m=r['message']; mid=m.get('id')
            if mid not in seen: order.append(mid); seen[mid]={'cmd':'','model':m.get('model'),'ts':T(t),'names':[]}
            seen[mid]['u']=m.get('usage',{}); seen[mid]['te']=T(t)
            for c in m.get('content',[]):
                if c.get('type')=='tool_use':
                    seen[mid]['cmd']+=' '+json.dumps(c['input']); seen[mid]['names'].append(c['name']); pend[c['id']]=(T(t),c['name'])
        elif r.get('type')=='user' and isinstance(r['message'].get('content'),list):
            for c in r['message']['content']:
                if c.get('type')=='tool_result' and c.get('tool_use_id') in pend:
                    t0,n=pend[c['tool_use_id']]; tool_lat.append((n,T(t)-t0))
    return [seen[i] for i in order],first,last,tool_lat
def phases(run):
    fs=files(run); main=[f for f in fs if '/subagents/' not in f][0]; subs=[f for f in fs if '/subagents/' in f]
    cs,first,last,tl=parse(main)
    ph='Define'; out=collections.OrderedDict((p,dict(calls=0,cost=0,cr=0,cw=0,out=0,start=None)) for p in ['Define','Build','Review','Ship'])
    out['Define']['start']=first
    for c in cs:
        d=out[ph]; d['calls']+=1; d['cost']+=cost(c['u'],c['model'],False)
        d['cr']+=c['u'].get('cache_read_input_tokens',0)*.1/1e6; d['cw']+=c['u'].get('cache_creation_input_tokens',0)*4/1e6; d['out']+=c['u'].get('output_tokens',0)*10/1e6
        nxt=None
        if ph=='Define' and 'state.py' in c['cmd'] and ' new ' in c['cmd']: nxt='Build'
        elif ph=='Build' and (re.search(r'advance \S+ 3 --gate pass',c['cmd']) or 'code-review' in c['cmd'] and ('Skill' in c['names'] or 'Agent' in c['names'])): nxt='Review'
        elif ph=='Review' and re.search(r'advance \S+ 4 --gate pass',c['cmd']): nxt='Ship'
        if nxt: ph=nxt; out[ph]['start']=c['te']
    names=list(out); 
    for i,p in enumerate(names):
        s=out[p]['start']; e=next((out[q]['start'] for q in names[i+1:] if out[q]['start']),last)
        out[p]['wall']=(e-s) if s else 0
    sub=dict(n=len(subs),calls=0,cost=0,out=0,wall=0,opus=0)
    for f in subs:
        c2,a,b,_=parse(f); sub['wall']+=b-a
        for c in c2:
            sub['calls']+=1; k=cost(c['u'],c['model'],True); sub['cost']+=k; sub['out']+=c['u'].get('output_tokens',0)
            if 'opus' in (c['model'] or ''): sub['opus']+=k
    return out,sub,last-first,tl,ph
for group in sys.argv[1:]:
    runs=group.split(',')
    agg=collections.defaultdict(lambda: collections.Counter()); S=collections.Counter(); tot=0; lat=[]
    for r in runs:
        o,s,w,tl,endph=phases(r); tot+=w; lat+=tl
        print(r,'wall',round(w),'end',endph,{p:(v['calls'],round(v['wall']),round(v['cost'],2)) for p,v in o.items()},'subs',s['n'],s['calls'],round(s['cost'],2),'subwall',round(s['wall']))
        for p,v in o.items():
            for k in ('calls','cost','wall','cr','cw','out'): agg[p][k]+=v[k]/len(runs)
        for k in s: S[k]+=s[k]/len(runs)
    print('MEAN wall',round(tot/len(runs)))
    for p,v in agg.items(): print(f"  {p:7} calls {v['calls']:.1f} wall {v['wall']:.0f}s main$ {v['cost']:.3f} (cr {v['cr']:.3f} cw {v['cw']:.3f} out {v['out']:.3f})")
    print('  subagents',{k:round(v,2) for k,v in S.items()})
    by=collections.defaultdict(list)
    for n,x in lat: by[n].append(x)
    print('  tool latency median s:',{n:(len(v),round(st.median(v),2)) for n,v in by.items()})
