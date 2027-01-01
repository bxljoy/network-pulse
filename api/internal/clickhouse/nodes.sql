-- One page of a dataset's nodes, with the region and domain they had when observed.
--
-- There is always at least one row. If the page is empty, its node is '' and only the
-- columns about the whole dataset mean anything.
WITH
canonical AS (                              -- whole dataset: conflicts come first
  SELECT event_id,
         uniqExact(payload_hash) AS versions,
         any(toUnixTimestamp64Micro(interval_start)) AS at,
         any(node_id) AS node, any(region) AS reg, any(network_domain) AS dom,
         max(toUnixTimestamp64Micro(observed_at)) AS observed,
         max(toUnixTimestamp64Milli(broker_time)) AS arrived
  FROM observations
  WHERE dataset_id = {dataset:String}
  GROUP BY event_id),
summary AS (
  SELECT 1 AS one,
         throwIf(countIf(versions > 1) > 0, 'dataset is conflicted') AS failed,
         count() AS total, max(observed) AS newest_observed, max(arrived) AS newest_arrived
  FROM canonical),
labels AS (
  SELECT node, reg, dom, count() AS n, min(at) AS first_at, max(at) AS last_at
  FROM canonical WHERE node > {after:String}
  GROUP BY node, reg, dom),
page AS (
  SELECT 1 AS one, node, sum(n) AS n_observations, min(first_at) AS node_first, max(last_at) AS node_last,
         arraySort(groupArray((first_at, toString(reg), toString(dom), last_at))) AS sorted
  FROM labels GROUP BY node ORDER BY node LIMIT {limit:UInt64})
SELECT toString(page.node) AS node_id,
       toString(page.n_observations) AS observation_count,
       toString(page.node_first) AS first_us, toString(page.node_last) AS last_us,
       toString(length(page.sorted)) AS label_count,
       arrayMap(l -> [toString(l.1), l.2, l.3, toString(l.4)], arraySlice(page.sorted, 1, 10)) AS first_labels,
       toString(summary.total) AS dataset_observations,
       toString(summary.newest_observed) AS newest_observed_us,
       toString(summary.newest_arrived) AS newest_broker_ms
FROM summary LEFT JOIN page ON page.one = summary.one
WHERE summary.failed = 0
ORDER BY page.node
