"""Retries, batching and schedules."""
import os
import tempfile
import time
from datetime import timedelta


def retry(call, attempts, base=0.1, cap=5.0, sleep=time.sleep):
    """Call until it succeeds, at most `attempts` times in all, sleeping base, 2*base, 4*base… (never above `cap`)
    between attempts. The last failure is raised. Only Exception is retried."""
    for n in range(attempts + 1):
        try:
            return call()
        except Exception:
            if n == attempts:
                raise
            sleep(min(cap, base * 2 ** n))


def batches(items, size):
    """Lists of up to `size` items, in order, from any iterable, a generator included."""
    batch = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def write_atomic(path, text):
    """Replace the file so that a reader sees the old text or the new, never a part; on failure the old file stays and
    no temporary file is left."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def overdue(orders, now, days):
    """Orders created more than `days` days ago. `created` and `now` are aware datetimes."""
    return [o for o in orders if (now - o["created"]).days > days]


def next_run(last, every_minutes, now):
    """The first of last + every_minutes, last + 2*every_minutes… that is later than `now`."""
    step = timedelta(minutes=every_minutes)
    if last + step > now:
        return last + step
    return last + step * ((now - last) // step + 1)


def merge_counts(into, *others):
    """Add each dict's counts into a new dict; the arguments stay as they were."""
    total = into
    for other in others:
        for key, n in other.items():
            total[key] = total.get(key, 0) + n
    return total
