# Pending business decisions (do not block Silver)

| Topic | Status |
|---|---|
| Gold duplicate survivor policy (`keep_lowest_source_record_id`) | Pending |
| Google Ads finer grain / quarantine identity collisions | Pending (default warn) |
| Missing-currency default | Pending (Silver leaves null) |
| FX conversion | Pending (not in Silver) |
| Gross vs net for Gold spend_amount | Pending |
| Flyer cost composition | Pending |
| Fiscal calendar / week start | Pending (Gold) |
| Final Gold spend_amount | Pending |
| Exact duplicate treatment in MMM reporting | Pending |
| Store/FSA/population allocation | Gold + geo pipeline |

## Facts vs engineering policies

See architecture approval thread. Silver implements engineering policies (ambiguous-date quarantine, warning-only FY/gross-net, staging publish, per-file reference hashes) without deciding the pending items above.
