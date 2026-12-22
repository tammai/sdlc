import re, calendar
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
D=r"\d{4}-\d{2}-\d{2}"
RX=re.compile(rf"\s*every(?:\s+(\d+))?\s+(day|week|month)s?(?:\s+on\s+(\w+(?:\s*,\s*\w+)*))?\s+at\s+(\d\d:\d\d(?:\s*,\s*\d\d:\d\d)*)\s+in\s+(\S+)\s+from\s+({D})(?:\s+until\s+({D}))?(?:\s+except\s+({D}(?:\s*,\s*{D})*))?\s*",re.I|re.A)
W="mon tue wed thu fri sat sun".split()
def inst(d,t,z):
    l=datetime.combine(d,t,z); u=l.astimezone(timezone.utc); b=u.astimezone(z)
    if b.replace(tzinfo=None)==l.replace(tzinfo=None): return u
    # gap: find the transition
    lo=u-timedelta(hours=26); hi=u+timedelta(hours=26)
    a=l.replace(fold=1).astimezone(timezone.utc); lo,hi=min(a,u),max(a,u); o=lo.astimezone(z).utcoffset()
    while hi-lo>timedelta(seconds=1):
        m=lo+(hi-lo)/2; m=m.replace(microsecond=0)
        if m<=lo: break
        if m.astimezone(z).utcoffset()==o: lo=m
        else: hi=m
    return hi
def next_fire(rule,after):
    m=RX.fullmatch(rule)
    if not m: raise ValueError(rule)
    n=int(m[1] or 1); u=m[2].lower(); on=[x.strip().lower() for x in m[3].split(",")] if m[3] else None
    if n<1: raise ValueError("n")
    ts=sorted({time(*map(int,x.strip().split(":"))) for x in m[4].split(",")})
    try: z=ZoneInfo(m[5])
    except Exception as e: raise ValueError("zone") from e
    f=date.fromisoformat(m[6]); un=date.fromisoformat(m[7]) if m[7] else date(9999,12,30)
    if un<f: raise ValueError("until")
    ex={date.fromisoformat(x.strip()) for x in m[8].split(",")} if m[8] else set()
    if u=="day" and on: raise ValueError("on")
    if u=="week":
        if on and any(x not in W for x in on): raise ValueError("on")
        days=sorted({W.index(x) for x in on}) if on else [f.weekday()]
    if u=="month":
        if on and any(x!="last" and not (x.isdigit() and 1<=int(x)<=31) for x in on): raise ValueError("on")
        days=on or [str(f.day)]
    s=max(f,after.astimezone(z).date()-timedelta(days=2)) if after.year>1 else f
    def dates():
        if u=="day":
            k=-(-(s-f).days//n)
            while f.toordinal()+k*n<=un.toordinal(): yield f+timedelta(days=k*n); k+=1
        elif u=="week":
            w0=f.toordinal()-f.weekday(); k=max(0,(s.toordinal()-w0)//(7*n))
            while w0+k*7*n<=un.toordinal():
                for d in days:
                    o=w0+k*7*n+d
                    if f.toordinal()<=o<=un.toordinal(): yield date.fromordinal(o)
                k+=1
        else:
            m0=f.year*12+f.month-1; k=max(0,(s.year*12+s.month-1-m0)//n); c=0
            while (m0+k*n)//12<=un.year and c<5000:
                y,mo=divmod(m0+k*n,12); L=calendar.monthrange(y,mo+1)[1]
                for d in sorted({L if x=="last" else int(x) for x in days}):
                    if d<=L and f<=date(y,mo+1,d)<=un: yield date(y,mo+1,d)
                k+=1; c+=1
    for d in dates():
        if d in ex: continue
        c=[i for i in (inst(d,t,z) for t in ts) if i>after]
        if c: return min(c).astimezone(z)
    return None
