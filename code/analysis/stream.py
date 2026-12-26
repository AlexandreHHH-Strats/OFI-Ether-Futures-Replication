"""Builds the bar table from chunks (one day of per-second rows at a time) without keeping the raw data."""
import numpy as np
import pandas as pd
from core import NS, ofi_events
OFF = [30, 60, 120, 180, 240, 300, 450, 600, 660, 720, 750, 780, 840, 900, 1200, 1800, 3600, 7200, 10800, 14400, 28800, 43200, 86400]
KEYS = ['ts', 'ins', 'bp', 'ap', 'bs', 'as_', 'e', 'lo', 'hi']


class Stream:
    def __init__(self, th):
        self.th, self.res, self.eo, self.prev = th, 0.0, 0.0, None
        self.buf = {k: np.zeros(0) for k in KEYS}
        self.buf['ts'] = np.zeros(0, 'i8')
        self.pend, self.out = [], []

    def add(self, ts, ins, bp, ap, bs, as_, dv, lo, hi):
        """rows sorted by ts (ns). lo/hi = lowest/highest trade price in that second (nan if none)"""
        if len(ts) == 0:
            return
        cur = [np.asarray(x, 'f8') for x in (bp, ap, bs, as_)]
        ins = np.asarray(ins, 'i8')
        if self.prev is None:
            self.prev = [np.array([x[0]]) for x in cur] + [ins[:1]]
        full = [np.r_[p, x] for p, x in zip(self.prev, cur)] + [np.r_[self.prev[4], ins]]
        e = ofi_events(*full)[1:]
        self.prev = [x[-1:] for x in full]
        res, eo, ends, oo = self.res, self.eo, [], []
        c = np.cumsum(dv)
        ce = np.cumsum(e)
        base, eb = -res, -eo
        while True:
            j = int(np.searchsorted(c, base + self.th - 1e-6))
            if j >= len(c):
                break
            ends.append(j)
            oo.append(ce[j] - eb)
            base, eb = c[j], ce[j]
        self.res, self.eo = c[-1] - base, ce[-1] - eb
        self.pend += [(int(ts[j]), o) for j, o in zip(ends, oo)]
        new = dict(ts=np.asarray(ts, 'i8'), ins=ins, bp=cur[0], ap=cur[1], bs=cur[2], as_=cur[3], e=e, lo=np.asarray(lo, 'f8'), hi=np.asarray(hi, 'f8'))
        self.buf = {k: np.concatenate([self.buf[k], new[k]]) for k in KEYS}
        self.flush(self.buf['ts'][-1] - 86400 * NS - 4 * 3600 * NS)

    def flush(self, upto):
        k = 0
        while k < len(self.pend) and self.pend[k][0] <= upto:
            k += 1
        if k:
            b = self.buf
            ts, n = b['ts'], len(b['ts'])
            t = np.array([p[0] for p in self.pend[:k]], 'i8')
            ix = np.searchsorted(ts, t)
            nx = np.minimum(ix + 1, n - 1)
            r = dict(ts=t, ins=b['ins'][ix], bp=b['bp'][ix], ap=b['ap'][ix], bs=b['bs'][ix], as_=b['as_'][ix], ofi=np.array([p[1] for p in self.pend[:k]]),
                     nts=ts[nx], nb=b['bp'][nx].copy(), na=b['ap'][nx].copy(), nbs=b['bs'][nx], nas=b['as_'][nx])
            bad = (b['ins'][nx] != r['ins']) | (nx == ix)
            r['nb'][bad] = np.nan
            r['na'][bad] = np.nan
            pl, ps = np.zeros(k, bool), np.zeros(k, bool)
            z = np.searchsorted(ts, ts[nx] + 60 * NS, 'right')
            for i in range(k):
                a = nx[i] + 1
                if a < z[i]:
                    pl[i] = np.any(b['lo'][a:z[i]] <= b['bp'][nx[i]])
                    ps[i] = np.any(b['hi'][a:z[i]] >= b['ap'][nx[i]])
            r['pl'], r['ps'] = pl, ps
            for o in OFF:
                j = np.searchsorted(ts, t + o * NS, 'left')
                g = j < n
                j = np.minimum(j, n - 1)
                g &= b['ins'][j] == r['ins']
                r[f'b{o}'] = np.where(g, b['bp'][j], np.nan)
                r[f'a{o}'] = np.where(g, b['ap'][j], np.nan)
                r[f'w{o}'] = (ts[j] - t) / NS - o
            self.out.append(pd.DataFrame(r))
            self.pend = self.pend[k:]
        keep = self.pend[0][0] if self.pend else self.buf['ts'][-1]
        s = int(np.searchsorted(self.buf['ts'], keep))
        self.buf = {q: v[s:] for q, v in self.buf.items()}

    def table(self):
        self.flush(np.iinfo('i8').max)
        return pd.concat(self.out, ignore_index=True)
