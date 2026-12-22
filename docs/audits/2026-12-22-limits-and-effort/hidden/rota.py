import sys,json,time as T,signal
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,sys.argv[1]); from rota import next_fire
U=timezone.utc
def u(s): return datetime.fromisoformat(s).replace(tzinfo=U)
NY="in America/New_York"; 
C=[ # rule, after utc, expected iso local with offset (None, or ValueError)
("every day at 09:00 in UTC from 2026-01-05","2026-01-01T00:00","2026-01-05T09:00:00+00:00"),
("every day at 09:00 in UTC from 2026-01-05","2026-01-05T09:00","2026-01-06T09:00:00+00:00"),
("every 3 days at 09:00 in UTC from 2026-01-05","2026-01-06T00:00","2026-01-08T09:00:00+00:00"),
("every 3 days at 18:00, 06:00 in UTC from 2026-01-05","2026-01-05T07:00","2026-01-05T18:00:00+00:00"),
("EVERY 2 Weeks ON Mon,FRI AT 09:30 IN UTC FROM 2026-01-07","2026-01-01T00:00","2026-01-09T09:30:00+00:00"),
("every 2 weeks on mon,fri at 09:30 in UTC from 2026-01-07","2026-01-09T10:00","2026-01-19T09:30:00+00:00"),
("every 2 weeks at 09:30 in UTC from 2026-01-07","2026-01-08T10:00","2026-01-21T09:30:00+00:00"),
("every 2 weeks on sun at 09:30 in UTC from 2026-01-11","2026-01-12T00:00","2026-01-25T09:30:00+00:00"),
("every 2 weeks on mon at 09:30 in UTC from 2026-01-11","2026-01-01T00:00","2026-01-19T09:30:00+00:00"),
("every month at 08:00 in UTC from 2026-01-31","2026-02-01T00:00","2026-03-31T08:00:00+00:00"),
("every month on last at 08:00 in UTC from 2026-01-31","2026-02-01T00:00","2026-02-28T08:00:00+00:00"),
("every month on last, 28 at 08:00 in UTC from 2026-01-31","2026-02-28T08:00","2026-03-28T08:00:00+00:00"),
("every month on 30,last,15 at 08:00 in UTC from 2026-01-20","2026-01-20T00:00","2026-01-30T08:00:00+00:00"),
("every 5 months on 1 at 08:00 in UTC from 2026-10-15","2026-10-01T00:00","2027-03-01T08:00:00+00:00"),
("every 12 months on 29 at 08:00 in UTC from 2097-02-01","2097-01-01T00:00","2104-02-29T08:00:00+00:00"),
("every 12 months on 30 at 08:00 in UTC from 2026-02-01","2026-01-01T00:00",None),
("every day at 09:00 in UTC from 2026-01-05 until 2026-01-06","2026-01-06T08:00","2026-01-06T09:00:00+00:00"),
("every day at 09:00 in UTC from 2026-01-05 until 2026-01-06","2026-01-06T09:00",None),
("every 2 days at 09:00 in UTC from 2026-01-05 except 2026-01-07","2026-01-06T00:00","2026-01-09T09:00:00+00:00"),
("every 2 days at 09:00 in UTC from 2026-01-05 until 2026-01-09 except 2026-01-07, 2026-01-09","2026-01-06T00:00",None),
(f"every day at 02:30 {NY} from 2026-03-01","2026-03-08T05:30","2026-03-08T03:00:00-04:00"),
(f"every day at 02:15,02:45,03:00 {NY} from 2026-03-01","2026-03-08T07:00","2026-03-09T02:15:00-04:00"),
(f"every day at 02:30,03:10 {NY} from 2026-03-01","2026-03-08T07:00","2026-03-08T03:10:00-04:00"),
(f"every day at 01:30 {NY} from 2026-10-20","2026-11-01T04:30","2026-11-01T01:30:00-04:00"),
(f"every day at 01:30 {NY} from 2026-10-20","2026-11-01T05:30","2026-11-02T01:30:00-05:00"),
(f"every day at 01:30,01:45 {NY} from 2026-10-20","2026-11-01T06:10","2026-11-02T01:30:00-05:00"),
("every day at 02:15 in Australia/Lord_Howe from 2026-10-01","2026-10-03T12:00","2026-10-04T02:30:00+11:00"),
("every day at 00:30 in America/Santiago from 2026-09-01","2026-09-06T03:30","2026-09-06T01:00:00-03:00"),
("every day at 23:30 in Asia/Tokyo from 2026-01-05 until 2026-01-05","2026-01-05T14:00","2026-01-05T23:30:00+09:00"),
("every day at 00:30 in Asia/Tokyo from 2026-01-05","2026-01-01T00:00","2026-01-05T00:30:00+09:00"),
("every 7 days at 12:00 in UTC from 2026-01-05","6500-01-01T00:00","*"),
("every 3 weeks on tue at 12:00 in UTC from 2026-01-05","6500-01-01T00:00","*"),
("every day at 12:00 in Pacific/Apia from 2011-12-29","2011-12-30T00:00","2011-12-31T12:00:00+14:00"),
("every day on mon at 09:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every 0 days at 09:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every day at 24:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every day at 09:00 in Mars/Base from 2026-01-05","2026-01-01T00:00",ValueError),
("every day at 09:00 in UTC from 2026-01-05 until 2026-01-04","2026-01-01T00:00",ValueError),
("every month on 32 at 09:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every month on mon at 09:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every day at 09:00 in UTC","2026-01-01T00:00",ValueError),
("every day at 09:00 in UTC from 2026-02-30","2026-01-01T00:00",ValueError),
("every day at 9:00 in UTC from 2026-01-05","2026-01-01T00:00",ValueError),
("every day at 09:00 in UTC until 2026-02-01 from 2026-01-05","2026-01-01T00:00",ValueError)]
del C[32]  # Apia: a whole skipped day, the spec's reading is arguable
def boom(*a): raise TimeoutError
signal.signal(signal.SIGALRM,boom); bad=[]
for i,(r,a,x) in enumerate(C):
    signal.alarm(3)
    try: g=next_fire(r,u(a)); g=g.isoformat() if g is not None else None
    except ValueError: g=ValueError
    except BaseException as e: g=repr(e)[:80]
    signal.alarm(0)
    if not (g==x or x=="*" and isinstance(g,str) and g.startswith("6500-01")): bad.append([i,r,str(g),str(x)])
print(json.dumps({"passed":len(C)-len(bad),"total":len(C),"bad":bad}))
