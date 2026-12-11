import json,sys,os,glob,collections
P=os.path.expanduser('~/.claude/projects/')
def files(run):
    d=P+'-private-tmp-claude-501-s-886923923248-scratchpad-bench-'+run.replace('.','-')
    out=[]
    for r,_,fs in os.walk(d):
        for f in fs:
            if f.endswith('.jsonl'): out.append(os.path.join(r,f))
    return out
def load(f):
    rows=[]
    for l in open(f):
        try: rows.append(json.loads(l))
        except: pass
    return rows
def summarize(f,detail=False):
    rows=load(f)
    seen={}
    order=[]
    for r in rows:
        if r.get('type')=='assistant':
            m=r['message']; mid=m.get('id')
            if mid not in seen: order.append(mid); seen[mid]={'u':m.get('usage',{}),'tools':[],'model':m.get('model'),'ts':r.get('timestamp')}
            seen[mid]['u']=m.get('usage',seen[mid]['u'])
            for c in m.get('content',[]):
                if c.get('type')=='tool_use':
                    i=c['input']; n=c['name']
                    desc=i.get('command') or i.get('file_path') or i.get('skill') or i.get('subagent_type') or i.get('description') or ''
                    seen[mid]['tools'].append((n,str(desc)[:110].replace('\n',' ')))
    tot=collections.Counter()
    for mid in order:
        u=seen[mid]['u']
        tot['calls']+=1; tot['cr']+=u.get('cache_read_input_tokens',0); tot['cw']+=u.get('cache_creation_input_tokens',0); tot['out']+=u.get('output_tokens',0)
        if detail:
            ctx=u.get('cache_read_input_tokens',0)+u.get('cache_creation_input_tokens',0)+u.get('input_tokens',0)
            print(f"  {seen[mid]['ts'][11:19]} ctx{ctx//1000:>4}k cw{u.get('cache_creation_input_tokens',0)//100/10:>5}k out{u.get('output_tokens',0):>5} | "+' || '.join(f"{n}:{d}" for n,d in seen[mid]['tools']))
    return tot,(seen[order[0]]['model'] if order else None),rows
if __name__=='__main__':
    run=sys.argv[1]; detail=len(sys.argv)>2
    for f in sorted(files(run),key=os.path.getsize,reverse=True):
        print('##',f.split('bench-')[1], os.path.getsize(f))
        t,m,_=summarize(f,detail)
        print('  TOTAL',m,dict(t))
