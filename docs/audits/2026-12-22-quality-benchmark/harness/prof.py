import json,sys,collections
for f in sys.argv[1:]:
    tools=collections.Counter(); reads=[]; bash=[]; usage=collections.Counter(); skills=[]; agents=[]
    res={}
    ids={}
    for l in open(f):
        try: e=json.loads(l)
        except: continue
        if e.get('type')=='assistant':
            m=e['message']
            for c in m.get('content',[]):
                if c.get('type')=='tool_use':
                    tools[c['name']]+=1; i=c['input']; ids[c['id']]=(c['name'],i)
                    if c['name']=='Skill': skills.append(i.get('skill'))
                    if c['name'] in('Agent','Task'): agents.append((i.get('subagent_type'),i.get('description')))
        if e.get('type')=='user':
            for c in e['message'].get('content',[]) if isinstance(e['message'].get('content'),list) else []:
                if c.get('type')=='tool_result':
                    n,i=ids.get(c.get('tool_use_id'),('?',{}))
                    sz=len(json.dumps(c.get('content')))
                    if n=='Read': reads.append((sz,i.get('file_path','').split('/runs/')[-1].split('/',1)[-1]))
                    if n=='Bash': bash.append((sz,i.get('command','')[:110].replace('\n',' ')))
        if e.get('type')=='result': res=e
    print('==',f, 'cost',res.get('total_cost_usd'),'turns',res.get('num_turns'))
    u=res.get('usage',{}); print('  in',u.get('input_tokens'),'cache_w',u.get('cache_creation_input_tokens'),'cache_r',u.get('cache_read_input_tokens'),'out',u.get('output_tokens'))
    for k,v in (res.get('modelUsage') or {}).items(): print('  ',k,{a:(round(b,2) if isinstance(b,float) else b) for a,b in v.items() if a in('inputTokens','outputTokens','cacheReadInputTokens','cacheCreationInputTokens','costUSD')})
    print('  tools',dict(tools)); print('  skills',skills,'agents',agents)
    print('  reads chars',sum(s for s,_ in reads)); 
    for s,p in sorted(reads,reverse=True)[:12]: print('    ',s,p)
    print('  bash chars',sum(s for s,_ in bash))
    for s,p in bash: print('    ',s,p)
