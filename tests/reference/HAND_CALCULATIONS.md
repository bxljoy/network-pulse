# M1-A Hand Calculations (Independent Derivation A2)

**Derived from:** `docs/specs/m1-telemetry-core-v0.4.md` (Spec), `docs/specs/m1-verification-plan-v0.4.md` (VPlan), and `docs/specs/M1_SPEC_FINAL_ERRATA.md` (Errata).
**Tools used:** OpenSSL 4.1.1 (`openssl dgst -sha256 -r`) and `bc` 7.0.3 only. No Python, Go, or Rust code exists at this commit.
**Purpose:** Satisfies brief §5.4 and §6.2 — the first of two independent derivations of Golden v2, plus worked values, rank tables, nested populations, CR framing, row-reason precedence, E01 phase boundaries, PI-1 controls, and physical-attempt vs canonical-observation examples.

---

## 1. VPlan §4 Published Vectors and Golden v1 Verification

### 1.1 Identity and Payload Vectors (`ds-001`)

- Vector 1:
  - Preimage: `np-id-v1|ds-001|node-A|interval-v1|0`
  - `event_id`: `16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87`
  - Preimage: `np-payload-v1|1|ds-001|node-A|interval-v1|0|16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87|2026-01-01T12:00:10.000000Z|10000000|region-1|core|100|10|1|10`
  - `payload_hash`: `3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1`
- Vector 2:
  - Preimage: `np-id-v1|ds-001|node-A|interval-v1|1`
  - `event_id`: `b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500`
  - Preimage: `np-payload-v1|1|ds-001|node-A|interval-v1|1|b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500|2026-01-01T12:00:20.000000Z|10000000|region-1|core|100|10|1|null`
  - `payload_hash`: `4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60`

Both match VPlan §4 byte-for-byte.

### 1.2 Generator Vectors (`np-gen-v1`, `node-0001`)

| Seed | Seq | `bytes_delta` | `packets_sent` | `packets_lost` | `presence % 5` | `latency_value % 1000001` | Output `latency_us` |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 633407 | 344 | 278 | 4 | 537697 | 537697 |
| 42 | 0 | 71924 | 957 | 693 | 0 | 534224 | `null` |
| 42 | 1 | 730614 | 643 | 507 | 0 | 511982 | `null` |
| 42 | 2 | 672766 | 806 | 433 | 3 | 901333 | 901333 |

All four match VPlan §4 (including the corrected seed 42 / seq 0 `packets_lost=693` and unused `latency_value=534224`).

### 1.3 Golden v1 Cross-Check

- `event_id`: `c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863`
- `payload_hash`: `91fb4d114d9eae211ae95a04c0b6bee0d52a698d14442f8e70b2cb4571c59517`
- `raw_line_sha256` (no LF): `ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90`
- Input file SHA-256 (with trailing LF): `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866`

---

## 2. VPlan §3 Worked Values, Rank Table, and Nested Populations

### 2.1 Worked Fixtures (`node-A`, `interval-v1`, `region-1`/`core`, `interval_us=10000000`, `window_us=60000000`)

| Dataset | Seq | `observed_at` | `interval_start` | Bytes | Sent | Lost | Latency | `event_id` | `payload_hash` |
|---|---:|---|---|---:|---:|---:|---|---|---|
| `worked-base-v1` | 0 (A) | `2026-01-01T12:00:10.000000Z` | `12:00:00` | 100 | 10 | 1 | 10 | `035756488f700c7d7505091bacee19d8248fb5e0743995dc6e45c6adc58fb6e0` | `4fdd97d6d4c638de072ce9b2133c8737b2733a7dfb039ec6a25102dc56e528d9` |
| `worked-base-v1` | 1 (B) | `2026-01-01T12:00:20.000000Z` | `12:00:10` | 200 | 90 | 9 | 40 | `f752d9cefc86c9a137febbdf0a152604767a10a5cbc6125eff2ca439ff8ebd3b` | `5f3a63abe3098ba06b4fbcdc43430769db7dda921c7838112258bcb377401287` |
| `worked-base-v1` | 2 (C) | `2026-01-01T12:00:30.000000Z` | `12:00:20` | 30 | 0 | 0 | `null` | `246d62d0355ff38c20bff623423c00f52d0c3b95a0685d5beab6994aaef6a23a` | `b5900c878a21eb463eeb7d6e7afed68bbe9dbc71784cd8d97943bf3a4fbf3ea6` |
| `worked-base-v1` | 0 (A') | `2026-01-01T12:00:10.000000Z` | `12:00:00` | 120 | 10 | 1 | 10 | `035756488f700c7d7505091bacee19d8248fb5e0743995dc6e45c6adc58fb6e0` | `bebc77d3d94585bbfbce888b087c5407bddfffa6488eb1cc11968cd80494bb05` |
| `worked-loss-v1` | 0 (A) | `2026-01-01T12:00:10.000000Z` | `12:00:00` | 100 | 10 | 1 | 10 | `7f22494977b0e5417875df74cb534799c6cc4a5067cc5235d4199025a2a4b405` | `75f241d87884b58989cd16d81c49d774c2ef15d713f039edd6b19d97f6ca1a62` |
| `worked-loss-v1` | 1 (B) | `2026-01-01T12:00:20.000000Z` | `12:00:10` | 200 | 90 | 0 | 40 | `cbe89288e8d2e3176697825385b04831e66e6438759499925b6570c32e0eecb8` | `3bdb81d860582a193abceb61535a8ce294ffa9e27395203bebefbdd026d7787c` |
| `worked-loss-v1` | 2 (C) | `2026-01-01T12:00:30.000000Z` | `12:00:20` | 30 | 0 | 0 | `null` | `d358fe9043ff3a2f0f2c36499ed9954e2c7d9b419b8a614d6c94ed3e86ca1a9c` | `ee187ced19bf697fb43060d24db983aa92048e88529762458289424945375752` |
| `worked-boundary-v1` | 3 (D) | `2026-01-01T12:01:00.000000Z` | `12:00:50` | 1 | 1 | 0 | `null` | `429bf164cfe0e941e7d770266e78351dabb7585aa2c3d6e5f63c37943f67ba75` | `dbd7a376820c1f15e5cd6db4848948bbb24d3d9e215606f896a013f606ee54a0` |
| `worked-boundary-v1` | 4 (E) | `2026-01-01T12:01:10.000000Z` | `12:01:00` | 1 | 1 | 0 | `null` | `5f0b130289a0807866a0c75cee679905f5bbf1be7df9583dea0a830fbd57cf54` | `f1f011eb02bc03c842c8c14ae028b8c013e8cce1f24d8ab088abd9677a7e3a7d` |

- `worked-base-v1` bucket `[12:00:00, 12:01:00)`:
  - `observation_count`: `"3"` (equivalent duplicate of A contributes no second canonical observation)
  - `bytes_sum`: `100 + 200 + 30 = 330`
  - `packets_sent_sum`: `10 + 90 + 0 = 100`
  - `packets_lost_sum`: `1 + 9 + 0 = 10`
  - `packet_loss`: `{"numerator":"10","denominator":"100"}` (unreduced)
  - Non-null sorted samples: `[10, 40]` (`n = 2`), `latency_sum_us = "50"`, `latency_mean_us = {"numerator":"50","denominator":"2"}`
  - Ranks: `r95 = (95*2 + 99)/100 = 289/100 = 2` -> `"40"`; `r99 = (99*2 + 99)/100 = 297/100 = 2` -> `"40"`
- `worked-base-v1` conflict variant (A + A'):
  - Same `event_id` `03575648...`, two distinct payload hashes sorted lexically:
    `["4fdd97d6d4c638de072ce9b2133c8737b2733a7dfb039ec6a25102dc56e528d9", "bebc77d3d94585bbfbce888b087c5407bddfffa6488eb1cc11968cd80494bb05"]`
  - Status `conflicted`, `certified=false`, `aggregates=null`, exit 2.
- `worked-loss-v1`: `packets_lost_sum = 1 + 0 + 0 = 1`, `packet_loss = {"numerator":"1","denominator":"100"}` (weighted, NOT `(1/10 + 0/90)/2 = 5%`).
- `worked-boundary-v1` with `window_us=60000000`, range `[12:00:00, 12:02:00)`:
  - D ends at `12:01:00` with `interval_start = 12:00:50` -> bucket `[12:00:00, 12:01:00)`.
  - E starts at `12:01:00` (`observed_at = 12:01:10`) -> bucket `[12:01:00, 12:02:00)`.

### 2.2 Nearest-Rank Table (1-based `(p * n + 99) // 100`)

For population `[1, 2, ..., n]` (`sum = n*(n+1)/2`):

| `n` | `sample_count` | `latency_sum_us` | `latency_mean_us` | `r95` | `latency_p95_us` | `r99` | `latency_p99_us` |
|---:|---:|---:|---|---:|---:|---:|---:|
| 0 | `"0"` | `"0"` | `null` | — | `null` | — | `null` |
| 1 | `"1"` | `"1"` | `1/1` | 1 | `"1"` | 1 | `"1"` |
| 2 | `"2"` | `"3"` | `3/2` | 2 | `"2"` | 2 | `"2"` |
| 3 | `"3"` | `"6"` | `6/3` | 3 | `"3"` | 3 | `"3"` |
| 5 | `"5"` | `"15"` | `15/5` | 5 | `"5"` | 5 | `"5"` |
| 19 | `"19"` | `"190"` | `190/19` | 19 | `"19"` | 19 | `"19"` |
| 20 | `"20"` | `"210"` | `210/20` | 19 | `"19"` | 20 | `"20"` |
| 21 | `"21"` | `"231"` | `231/21` | 20 | `"20"` | 21 | `"21"` |
| 99 | `"99"` | `"4950"` | `4950/99` | 95 | `"95"` | 99 | `"99"` |
| 100 | `"100"` | `"5050"` | `5050/100` | 95 | `"95"` | 99 | `"99"` |
| 101 | `"101"` | `"5151"` | `5151/101` | 96 | `"96"` | 100 | `"100"` |

- Repeated samples `V11-10` (nineteen `1`s and one `100`, `n=20`): `r95 = 19` -> `"1"`, `r99 = 20` -> `"100"`, `sample_count = "20"`, `latency_sum_us = "119"`.
- Mutant `M29` shifts `r95` from 19 to 20 on `V11-04` (`[1..20]`): `latency_p95_us` `"19"` -> `"20"`, `latency_p99_us` remains `"20"`.

### 2.3 Nested Populations (`V14-03`, `V14-04`)

- `V14-03` (`[12:00:00, 12:01:00)`):
  - Fine bucket 0 `[12:00:00, 12:00:20)`: samples `[1, 100]`, plus 1 `null`-latency row; `observation_count="3"`, `sample_count="2"`, `latency_sum_us="101"`, `latency_mean_us="101/2"`, `p95="100"`, `p99="100"`, `packets_sent_sum="10"`, `packets_lost_sum="1"`, `packet_loss="1/10"`.
  - Fine bucket 1 `[12:00:20, 12:00:40)`: samples `[2, 3, 4]`; `observation_count="3"`, `sample_count="3"`, `latency_sum_us="9"`, `latency_mean_us="9/3"`, `p95="4"`, `p99="4"`, `packets_sent_sum="90"`, `packets_lost_sum="0"`, `packet_loss="0/90"`.
  - Fine bucket 2 `[12:00:40, 12:01:00)`: empty (`observation_count="0"`, sums `"0"`, ratios and ranks `null`).
  - Coarse bucket `[12:00:00, 12:01:00)`: pooled `[1, 2, 3, 4, 100]` (`n=5`), `observation_count="6"`, `sample_count="5"`, `latency_sum_us="110"`, `latency_mean_us="110/5"`, `r95 = (95*5+99)/100 = 5` -> `"100"`, `r99 = 5` -> `"100"`, `packets_sent_sum="100"`, `packets_lost_sum="1"`, `packet_loss="1/100"` (NOT `(1/10+0/90)/2` and NOT `(100+4)/2`).
- `V14-04`: `[1, 1, 100]` retains all 3 samples: `sample_count="3"`, `latency_sum_us="102"`, `latency_mean_us="102/3"`, `r95 = (95*3+99)/100 = 3` -> `"100"`, `r99 = 3` -> `"100"`.

### 2.4 Large Integer and Timestamp Arithmetic (`V12`, `V13-07`, `V16-14`)

- `i64::MAX = 2^63 - 1 = 9223372036854775807` (19 digits)
- `2 * (2^63 - 1) = 18446744073709551614` (`V12-01`; `i64::wrapping_add` in M31 gives `-2`)
- `3 * (2^63 - 1) = 27670116110564327421` (`V12-02`)
- `100000 * (2^63 - 1) = 922337203685477580700000` (80 bits, well below `i128::MAX`)
- `2^53 = 9007199254740992`, `2^53 - 1 = 9007199254740991`, `2^53 + 1 = 9007199254740993`
  - `[2^53 - 1, 2^53, 2^53 + 1, 2^53 + 1]`: exact sum = `36028797018963969`, `f64` sum = `36028797018963968` (loses 1); exact `p95=p99=9007199254740993`, `f64` rounds to `9007199254740992`.
- `V13-07` (`window_us = 7 * 3600 * 1000000 = 25200000000`):
  - Days `1970-01-01` to `2000-01-01`: `30 * 365 + 7 = 10957` days (leap years 1972, 1976, 1980, 1984, 1988, 1992, 1996).
  - Hours: `10957 * 24 = 262968`.
  - `262968 mod 7 = 6` (`epoch_us = 946684800000000`, `rem_us = 21600000000`).
  - Floor bucket start = `262962` hours after epoch = `1999-12-31T18:00:00.000000Z`.
  - Bucket end = `2000-01-01T01:00:00.000000Z`.
- `V16-14` (`100000` 1-second windows starting `2026-01-01T00:00:00.000000Z`):
  - `100000 = 24*3600 + 3*3600 + 46*60 + 40` -> end `2026-01-02T03:46:40.000000Z`.

---

## 3. Golden v2 Full Hand Derivation (E04, §5.4, §6.3)

**Configuration:**
- `dataset_id`: `"golden-gen-v2"`
- `generator_version`: `"np-gen-v1"`
- `seed`: `42`
- `node_count`: `2`, `observations_per_node`: `3` (6 records total)
- `interval_us`: `10000000` (10 s)
- `base_time`: `"2026-01-01T12:00:00.000000Z"`
- `region`: `"region-1"`, `network_domain`: `"core"`, `mode`: `"fixed"`
- `window_us`: `20000000` (20 s), `window_start`: `"2026-01-01T12:00:00.000000Z"`, `window_end`: `"2026-01-01T12:00:40.000000Z"` (2 buckets)
- Delivery order: `node-0001` (`seq` 0, 1, 2), then `node-0002` (`seq` 0, 1, 2).

### 3.1 Every `np-gen-v1|...` Preimage, `H(field)` (`u64`), and Derived Values

#### Delivery index 0 — `node-0001`, `source_seq=0`, `interval_start=12:00:00`, `observed_at=2026-01-01T12:00:10.000000Z`, bucket 0
- `np-gen-v1|42|node-0001|0|bytes_delta` -> first 8 bytes `1D997142F80DC1F4` -> `2132860430980071924` -> `% 1000000 = 71924`
- `np-gen-v1|42|node-0001|0|packets_sent` -> `AB38EE1EB6ACCB7D` -> `12337872994862680957` -> `% 1000 = 957`
- `np-gen-v1|42|node-0001|0|packets_lost` -> `5D10A93316035933` -> `6706045882032412979` -> `% 958 = 693`
- `np-gen-v1|42|node-0001|0|latency_presence` -> `421B3A957E690AB8` -> `4763465444619782840` -> `% 5 = 0` (null)
- `np-gen-v1|42|node-0001|0|latency_value` -> `73AC74840C7317EC` -> `8335165120849319916` -> `% 1000001 = 534224` (unused) -> `latency_us = null`
- `event_id` (`np-id-v1|golden-gen-v2|node-0001|interval-v1|0`): `dad58b5d50c0dba0a730e35cab5444ceabfd5fd1a31bc0797d3c1877ef442079`
- `payload_hash` (`np-payload-v1|1|golden-gen-v2|node-0001|interval-v1|0|dad58b5d...|2026-01-01T12:00:10.000000Z|10000000|region-1|core|71924|957|693|null`): `2974d258196b1524ee1084195da3fff1115d4bba79657b9765b3f1b65391ddc7`
- `raw_line_sha256` (no LF): `a851f6a89be3e3fc582ec74aca9d6420b42454c5b68b61c153ad2e981d493360`

#### Delivery index 1 — `node-0001`, `source_seq=1`, `interval_start=12:00:10`, `observed_at=2026-01-01T12:00:20.000000Z`, bucket 0
- `np-gen-v1|42|node-0001|1|bytes_delta` -> `A328B000ECB93AF6` -> `11756840345268730614` -> `% 1000000 = 730614`
- `np-gen-v1|42|node-0001|1|packets_sent` -> `499A4261825EF99B` -> `5303624497748703643` -> `% 1000 = 643`
- `np-gen-v1|42|node-0001|1|packets_lost` -> `3977F6D3F30FEADB` -> `4141049772566899419` -> `% 644 = 507`
- `np-gen-v1|42|node-0001|1|latency_presence` -> `A882EDC9C6BA7F76` -> `12142528996222599030` -> `% 5 = 0` (null)
- `np-gen-v1|42|node-0001|1|latency_value` -> `7752856332EAF4EF` -> `8598081299706213615` -> `% 1000001 = 511982` (unused) -> `latency_us = null`
- `event_id`: `5c988dc93d642bc18e616076d4658f6df70286bd0caab17f40dfb83c2126913f`
- `payload_hash`: `c60e40151a79565a7f2d2ee199e7fc2aae90fb7e6a3caea7b11ac45221cc756d`
- `raw_line_sha256` (no LF): `2d6ffc58aca309b8a76a531b5cb838e72f9354e28386febc09e10ded92b9c801`

#### Delivery index 2 — `node-0001`, `source_seq=2`, `interval_start=12:00:20`, `observed_at=2026-01-01T12:00:30.000000Z`, bucket 1
- `np-gen-v1|42|node-0001|2|bytes_delta` -> `A0F241861D22837E` -> `11597404034702672766` -> `% 1000000 = 672766`
- `np-gen-v1|42|node-0001|2|packets_sent` -> `542AC210E88B3D76` -> `6064873226084498806` -> `% 1000 = 806`
- `np-gen-v1|42|node-0001|2|packets_lost` -> `42B2E1A228A5005F` -> `4806151838940594271` -> `% 807 = 433`
- `np-gen-v1|42|node-0001|2|latency_presence` -> `7DB8EBBAE2BF07C7` -> `9059249838356367303` -> `% 5 = 3` (present)
- `np-gen-v1|42|node-0001|2|latency_value` -> `B149BD06A077C818` -> `12774949654172780568` -> `% 1000001 = 901333` -> `latency_us = 901333`
- `event_id`: `e2b82b99b00ebe8c300b181ef3b2c0afdf8044e831abd424642420118d2cf02b`
- `payload_hash`: `7f9279db67b3571febe3ee3faa59ea3b2e42cf7b4331cadee4338456751a41e6`
- `raw_line_sha256` (no LF): `1df897231d7b3a5a68bf9116206d372e6c4c575bbb68b2bb05e5a19514bebcfe`

#### Delivery index 3 — `node-0002`, `source_seq=0`, `interval_start=12:00:00`, `observed_at=2026-01-01T12:00:10.000000Z`, bucket 0
- `np-gen-v1|42|node-0002|0|bytes_delta` -> `AB2706F99EA88B47` -> `12332833773755861831` -> `% 1000000 = 861831`
- `np-gen-v1|42|node-0002|0|packets_sent` -> `84728793CEAA96B9` -> `9543839629248730809` -> `% 1000 = 809`
- `np-gen-v1|42|node-0002|0|packets_lost` -> `F65A4E90228FCDA0` -> `17751587262196338080` -> `% 810 = 260`
- `np-gen-v1|42|node-0002|0|latency_presence` -> `4B2073FABC69D8FD` -> `5413454272839407869` -> `% 5 = 4` (present)
- `np-gen-v1|42|node-0002|0|latency_value` -> `135E97F7A4597841` -> `1395720024401475649` -> `% 1000001 = 846967` -> `latency_us = 846967`
- `event_id`: `d29798526352b7ebbbc0fe0187af9bedaf01e0c0c702b200207799a9fcbc219a`
- `payload_hash`: `a6c2105b5780d1f239959184959ed0751890adfb59ba7c36806cde94a9486b6c`
- `raw_line_sha256` (no LF): `8dfdafa02b3ff4e44f79197f341b41d28c347a0405b111dd51a73271cea74537`

#### Delivery index 4 — `node-0002`, `source_seq=1`, `interval_start=12:00:10`, `observed_at=2026-01-01T12:00:20.000000Z`, bucket 0
- `np-gen-v1|42|node-0002|1|bytes_delta` -> `D0E530F8DDADAC90` -> `15052491174984920208` -> `% 1000000 = 920208`
- `np-gen-v1|42|node-0002|1|packets_sent` -> `DCAC893E31F1BF0B` -> `15901235284557283083` -> `% 1000 = 83`
- `np-gen-v1|42|node-0002|1|packets_lost` -> `F879ACBA3E0195AA` -> `17904531709492303274` -> `% 84 = 14`
- `np-gen-v1|42|node-0002|1|latency_presence` -> `BDDE048740660DCD` -> `13681377696945671629` -> `% 5 = 4` (present)
- `np-gen-v1|42|node-0002|1|latency_value` -> `A3C257724AD793EA` -> `11800090122057651178` -> `% 1000001 = 329199` -> `latency_us = 329199`
- `event_id`: `65f76a436040039902817bd6a6d753f3a3dcacf6d2d5f13e57ce042d21815140`
- `payload_hash`: `733490435685fb09b53bba87ab3b400175e26fedfa4bbfc9c21ef78f80658273`
- `raw_line_sha256` (no LF): `fdaf0b8e45c90699b0317371c69114ccaf81be4197fa91aa937d3269f19b5a73`

#### Delivery index 5 — `node-0002`, `source_seq=2`, `interval_start=12:00:20`, `observed_at=2026-01-01T12:00:30.000000Z`, bucket 1
- `np-gen-v1|42|node-0002|2|bytes_delta` -> `1740723A16082BB8` -> `1675464655185128376` -> `% 1000000 = 128376`
- `np-gen-v1|42|node-0002|2|packets_sent` -> `5DF81B5B51214122` -> `6771192118768648482` -> `% 1000 = 482`
- `np-gen-v1|42|node-0002|2|packets_lost` -> `122915AAD79F6849` -> `1308600990234011721` -> `% 483 = 345`
- `np-gen-v1|42|node-0002|2|latency_presence` -> `DC3CBEB07D34AC7F` -> `15869768852170910847` -> `% 5 = 2` (present)
- `np-gen-v1|42|node-0002|2|latency_value` -> `3655BB2266BAE9F2` -> `3915241207495322098` -> `% 1000001 = 29840` -> `latency_us = 29840`
- `event_id`: `45ffc120551c471210a362a2e1a3fe276e28aec1d6c37abd196af80b4193a829`
- `payload_hash`: `8395e368bb094b8bb6d11ed68fe5220d6f8f3244c097104bbf09df30c7c3a991`
- `raw_line_sha256` (no LF): `e6943e58d69c21b51839b314890301214e921cbe9d78a9efc64f9549dcb00daf`

### 3.2 Delivery Order vs Sorted `expected_logical` Order

| Position | Delivery order (`expected_attempts`) | Sorted `event_id` order (`expected_logical`) | Original delivery index |
|---:|---|---|---:|
| 0 | `dad58b5d50c0dba0a730e35cab5444ceabfd5fd1a31bc0797d3c1877ef442079` | `45ffc120551c471210a362a2e1a3fe276e28aec1d6c37abd196af80b4193a829` | 5 |
| 1 | `5c988dc93d642bc18e616076d4658f6df70286bd0caab17f40dfb83c2126913f` | `5c988dc93d642bc18e616076d4658f6df70286bd0caab17f40dfb83c2126913f` | 1 |
| 2 | `e2b82b99b00ebe8c300b181ef3b2c0afdf8044e831abd424642420118d2cf02b` | `65f76a436040039902817bd6a6d753f3a3dcacf6d2d5f13e57ce042d21815140` | 4 |
| 3 | `d29798526352b7ebbbc0fe0187af9bedaf01e0c0c702b200207799a9fcbc219a` | `d29798526352b7ebbbc0fe0187af9bedaf01e0c0c702b200207799a9fcbc219a` | 3 |
| 4 | `65f76a436040039902817bd6a6d753f3a3dcacf6d2d5f13e57ce042d21815140` | `dad58b5d50c0dba0a730e35cab5444ceabfd5fd1a31bc0797d3c1877ef442079` | 0 |
| 5 | `45ffc120551c471210a362a2e1a3fe276e28aec1d6c37abd196af80b4193a829` | `e2b82b99b00ebe8c300b181ef3b2c0afdf8044e831abd424642420118d2cf02b` | 2 |

### 3.3 File Digests and 6.3 Condition Check

- `golden-gen-v2.jsonl`: `2278` bytes, SHA-256 `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8`
- `golden-gen-v2.manifest.json`: `5347` bytes, SHA-256 `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc`

Check of §6.3 / E04 conditions:
1. Both null (`idx 0, 1`) and non-null (`idx 2, 3, 4, 5`) latency samples: **YES**.
2. At least two buckets with data (bucket 0 has 4 observations, bucket 1 has 2): **YES**.
3. Sorted `event_id` order differs from delivery order (positions 0, 2, 4, 5 move): **YES**.

### 3.4 Expected Aggregates (`OK0`, exit 0, `certified=true`)

- **Bucket 0** `[2026-01-01T12:00:00.000000Z, 2026-01-01T12:00:20.000000Z)` (indices 0, 1, 3, 4):
  - `observation_count`: `"4"`
  - `bytes_sum`: `71924 + 730614 + 861831 + 920208 = "2584577"`
  - `packets_sent_sum`: `957 + 643 + 809 + 83 = "2492"`
  - `packets_lost_sum`: `693 + 507 + 260 + 14 = "1474"`
  - `packet_loss`: `{"numerator":"1474","denominator":"2492"}`
  - Non-null sorted samples: `[329199, 846967]` (`sample_count="2"`)
  - `latency_sum_us`: `329199 + 846967 = "1176166"`
  - `latency_mean_us`: `{"numerator":"1176166","denominator":"2"}`
  - `r95 = (95*2+99)/100 = 2`, `r99 = (99*2+99)/100 = 2` -> `latency_p95_us = "846967"`, `latency_p99_us = "846967"`
- **Bucket 1** `[2026-01-01T12:00:20.000000Z, 2026-01-01T12:00:40.000000Z)` (indices 2, 5):
  - `observation_count`: `"2"`
  - `bytes_sum`: `672766 + 128376 = "801142"`
  - `packets_sent_sum`: `806 + 482 = "1288"`
  - `packets_lost_sum`: `433 + 345 = "778"`
  - `packet_loss`: `{"numerator":"778","denominator":"1288"}`
  - Non-null sorted samples: `[29840, 901333]` (`sample_count="2"`)
  - `latency_sum_us`: `29840 + 901333 = "931173"`
  - `latency_mean_us`: `{"numerator":"931173","denominator":"2"}`
  - `r95 = 2`, `r99 = 2` -> `latency_p95_us = "901333"`, `latency_p99_us = "901333"`

---

## 4. Lexical, Framing, and Precedence Examples (§6.2)

### 4.1 CR Hold-Back Framing Rule (Spec §2, V04)

Rule: split on `0x0A` (LF). Remove LF and at most ONE immediately preceding `0x0D` (CR). Final unterminated record retains any trailing CR as content. Final LF creates no extra record. Content cap is `65536` bytes inclusive.

| Raw byte sequence | Records | Content bytes | Content length | Result |
|---|---:|---|---:|---|
| `` (empty) | 0 | — | — | `OK0`, 0 attempts |
| `\n` | 1 | `b""` | 0 | `INVALID_JSON`, SHA-256 of `b""` |
| `payload\n` | 1 | `payload` | `len(payload)` | Final LF adds no 2nd record |
| `payload\r\n` | 1 | `payload` | `len(payload)` | CR held back and dropped with LF |
| `payload\r\r\n` | 1 | `payload\r` | `len(payload)+1` | Only 2nd CR dropped; 1st CR hashed; valid JSON whitespace |
| `{a,\rb}` + `\n` | 1 | `{a,\rb}` | `len` | Mid-line CR kept, hashed, legal JSON whitespace between tokens |
| `65536 bytes` + `\r\n` | 1 | `65536 bytes` | `65536` | `VALID` (CR excluded) |
| `65536 bytes` + `\r` (EOF) | 1 | `65536 bytes` + `\r` | `65537` | `LINE_TOO_LARGE` (CR retained and hashed) |
| `65537 bytes` + `\n` | 1 | `65537 bytes` | `65537` | `LINE_TOO_LARGE` (all 65537 bytes hashed) |
| `100000 * "x\n"` | 100000 | `b"x"` each | 1 | Normal EOF, no cap abort |
| `100000 * "x\n" + "\n"` | 100001st seen | — | — | Abort at extra LF: `RE4(RESOURCE_LIMIT; full, null)` |

### 4.2 Every Adjacent Pair of Row Reasons (Spec §2, V03)

Precedence: `1 LINE_TOO_LARGE < 2 INVALID_JSON < 3 DUPLICATE_KEY < 4 SCHEMA_VERSION < 5 FIELD_SHAPE < 6 DOMAIN_RANGE < 7 IDENTITY_MISMATCH < 8 DATASET_MISMATCH`.

| Adjacent pair | Compound input (single line, otherwise legal) | Winner | Why |
|---|---|---|---|
| 1 vs 2 (`V03-50`) | 65537 bytes containing invalid UTF-8 `\xff` | `LINE_TOO_LARGE` | Content length checked across whole line before JSON scan |
| 2 vs 3 (`V03-51`, `V03-52`) | Bad escape `\x` (or depth 33) + duplicate key `"region"` | `INVALID_JSON` | Syntax/UTF-8/depth failure precedes decoded duplicate check |
| 3 vs 4 (`V03-53`) | Duplicate key `"region"` + `"schema_version":"1"` | `DUPLICATE_KEY` | Duplicate decoded key check runs before `schema_version` check |
| 4 vs 5 (`V03-55..57`) | `"schema_version":"1"` (or `1.0`, or missing) + unknown field `"extra":1` | `SCHEMA_VERSION` | `schema_version` check precedes other shape/unknown-key checks |
| 5 vs 6 (`V03-61`) | `"bytes_delta":-1` + 400-digit `"packets_sent"` | `FIELD_SHAPE` | Noncanonical lexical token `-1` fails before magnitude bound |
| 6 vs 7 (`V03-62`, `V03-63`) | `packets_lost > packets_sent` (or 400-digit uint) + wrong `event_id` | `DOMAIN_RANGE` | Domain validation precedes identity recomputation |
| 7 vs 8 (`V03-64`) | Foreign `dataset_id` + wrong `event_id` (does not match foreign tuple) | `IDENTITY_MISMATCH` | Identity recomputation precedes manifest dataset comparison |

Standalone boundary note: `V03-42` (`foreign-valid`) has a foreign `dataset_id` AND an `event_id` computed for that foreign `dataset_id`, so step 7 passes and step 8 emits `DATASET_MISMATCH` with attempt `event_id = null`.

### 4.3 E01 Manifest and Input Phase Boundaries

| Phase | Boundary case | Outcome | Hashes (`M`, `I`) | `dataset_id` |
|---|---|---|---|---|
| 1 (raw cap) | Manifest `134217728` bytes (padded spaces) | Proceed to phase 2 (`OK0` if valid) | `full`, `full` | set |
| 1 (raw cap) | Manifest `134217729` bytes (E01-d, `V16-09`) | `RESOURCE_LIMIT` / 4 | `null`, `null` | `null` |
| 1 (I/O) | Manifest missing or read fails before cap (`V16-21`, `V16-22`) | `MANIFEST_IO` / 4 | `null`, `null` | `null` |
| 2 (byte-order scan) | Depth-33 `{`/`[` before later syntax fault (E01-c, `V16-16`) | `RESOURCE_LIMIT` / 4 | `full`, `null` | `null` |
| 2 (byte-order scan) | Syntax fault or lone surrogate `\uD800` before depth 33 (`V16-17`, `V16-18`) | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 2 (depth cap) | Depth 32 in unknown field (`V16-19`) | `MANIFEST_INVALID` / 4 (not a limit) | `full`, `null` | `null` |
| 2 (duplicates) | Decoded duplicate key after clean syntax/depth scan (`V18-01`) | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 3 (root & lengths) | Non-object root `[]` (`V18-13`) | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 3 (root & lengths) | 100001 `expected_attempts` (or `"expected\u005fattempts"`), item 0 missing field, or sibling `expected_logical` is number (`V16-10..13`) | `RESOURCE_LIMIT` / 4 | `full`, `null` | `null` |
| 4a (single values) | Shape, required/unknown keys, types, scalar lexical/domain bounds, profile nullability | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 4b (window range) | `start >= end`, unaligned `start`/`end`, or outside analytical domain | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 4c (window count) | Positive aligned range > 100000 windows (`V16-15`) | `RESOURCE_LIMIT` / 4 | `full`, `null` | `null` |
| 4d (cross-field) | Product, `lost<=sent`, interval underflow/range, hashes, grid, plan | `MANIFEST_INVALID` / 4 | `full`, `null` | `null` |
| 5 (input cap) | 100001st short record established (E01-b, `V16-04`, `V16-05/extra-lf`) | `RESOURCE_LIMIT` / 4 | `full`, `null` | set |
| 5 (input cap) | `268435457`th raw byte with no newline (`V16-07`) | `RESOURCE_LIMIT` / 4 | `full`, `null` | set |
| 5 (input I/O) | Input missing or read fails before cap (`V16-21`, `V16-23`) | `INPUT_IO` / 4 | `full`, `null` | set |

### 4.4 PI-1 Phase Controls (100001 aligned 1-us windows: `2026-01-01T00:00:00.000000Z` to `2026-01-01T00:00:00.100001Z`)

| ID | Extra defect | Phase | 100001 windows | Few windows |
|---|---|---|---|---|
| E01-01 | `node_count="2"`, `observations_per_node="50001"` (each in 1..100000, product 100002 > 100000) | 4d vs 4c | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-02 | `packets_lost > packets_sent` in `business_content` | 4d vs 4c | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-03 | `observed_at="2000-01-01T00:00:00.000000Z"`, `interval_us=1` (interval start underflow) | 4d vs 4c | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-04 | Well-formed 64-hex but wrong `payload_hash` | 4d vs 4c | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-05 | `INVALID` attempt with valid 64-hex `event_id` | 4d vs 4c | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-06 | `payload_hash` with 63 hex digits | 4a vs 4c | `MANIFEST_INVALID` | — |
| E01-07 | `node_count="0"` (normal profile) | 4a vs 4c | `MANIFEST_INVALID` | — |
| E01-08 | Unaligned range otherwise > 100000 windows | 4b vs 4c | `MANIFEST_INVALID` | — |
| E01-09 | Reversed range (`window_start > window_end`) | 4b vs 4c | `MANIFEST_INVALID` | — |

All E01-01..09 rows emit exit 4, `manifest_sha256=full`, `input_sha256=null`, `dataset_id=null`.

---

## 5. Physical Attempts vs Canonical Observations (Duplicates and Conflicts)

| Scenario | Physical attempts | `attempt_counts` (`total/valid/dup/conflict/invalid`) | Per-attempt dispositions | Canonical observations | `conflicts` | Status / Exit (when planned) |
|---|---:|---|---|---:|---|---|
| Equivalent duplicate (`X, X`, `V06-01`) | 2 | `2 / 1 / 1 / 0 / 0` | idx 0 `VALID` (`eid`), idx 1 `DUPLICATE` (`eid`) | 1 (representative `X`) | `[]` | `complete` / 0 |
| Valid + malformed (`X, bad`, `V06-02`) | 2 | `2 / 1 / 0 / 0 / 1` | idx 0 `VALID` (`eid`), idx 1 `INVALID` (`DOMAIN_RANGE`, `null`) | 1 (representative `X`) | `[]` | `complete` / 0 |
| Valid + malformed, wrong planned reason (`V06-03`) | 2 | `2 / 1 / 0 / 0 / 1` | idx 0 `VALID`, idx 1 `INVALID` (`matched=false`) | 1 | `[]` | `incomplete` / 3 |
| Conflict (`X, X, Y`, `V06-04`) | 3 | `3 / 0 / 0 / 3 / 0` | idx 0, 1, 2 all `CONFLICT` (`eid`) | 0 (omitted from canonical set) | `[{event_id: eid, payload_hashes: sorted([H(X), H(Y)])}]` | `conflicted` / 2 |
| Conflict (`Y, X, X`, `V06-05`) | 3 | `3 / 0 / 0 / 3 / 0` | idx 0, 1, 2 all `CONFLICT` (`eid`) | 0 (omitted from canonical set) | identical sorted `[H(X), H(Y)]` | `conflicted` / 2 |
