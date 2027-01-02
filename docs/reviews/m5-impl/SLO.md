# Service levels for learning

Written down on 2027-01-02 at 00:00 local time, after the baseline E0 and **before** any fault experiment. They do not change afterwards to make a result look better. They describe one laptop and promise nothing.

| Level | Baseline E0, 4 minutes | Target | Window | Budget in the window |
|---|---|---|---|---|
| Time in which everything older than 30 s is stored. Unknown counts as bad | 100%; the age was 2.7 s | 99% | 30 min | 18 s |
| `/v1` requests without 5xx | 100% | 99% | 30 min | 1 in 100 |
| `/v1` requests under 0.5 s | 100%; p95 was 0.05 s, p99 was 0.09 s | 95% | 30 min | 1 in 20 |

The targets are the starting values of the specification. The baseline gives no reason to change them.

**What the baseline cannot show.** Files are sent every 5 seconds and Prometheus also looks every 5 seconds, so it always looks at the same moment of this cycle. Lag 0 in every sample does not mean that the lag was always 0.

A rule with a 30-minute window still contains what happened earlier. The first run of E0 showed 87.6% availability, because outages had been rehearsed a few minutes before. E0 was repeated with a window of its own.

**What the API levels cannot show** (added after the review). A dead `np-api` counts nothing, so both API levels keep their last good value for up to 30 minutes. They measure the quality of answers, not whether the program is there. That is what `ApiDown` is for.
