# Caching

First fix the query. A missing index or an N+1 is cheaper to repair than a cache is to keep correct. Add a cache when the query is already good and still too frequent or too slow.

## Default: Redis with cache-aside

1. Read the key. On a hit, return it.
2. On a miss, read the database, then write the key with a TTL.
3. On a write, commit to the database, then **delete** the key.

- **Delete, do not update.** Two concurrent writers can leave the older value in the cache.
- **Invalidate after the commit**, never inside the transaction. Before the commit, another request can read the old row and cache it again. After a rollback, you removed a valid key for nothing.
- **A small race remains:** a reader that loaded the old row can write it after your delete. The TTL limits how long that lasts. If it is not acceptable, put the row version in the key or do not cache that data.
- If a lost invalidation is not acceptable, send it through the [outbox](transactions.md#transactional-outbox).

## Keys and TTL

- Key format: `<service>:<entity>:v<schema>:<id>`, for example `shop:product:v2:0197…`. Increase `v` when the cached structure changes, so old and new code can run together.
- Include the tenant, and every permission or locale that changes the result. A missing one leaks data between users.
- **Every key has a TTL**, even with explicit invalidation.
- **Add jitter:** `ttl = base + random(0, base × 0.1)`. Without it, keys written together expire together.
- Cache "not found" for a short time (for example 30 s) if missing IDs are requested often.

## Stampede protection

When a popular key expires, all requests go to the database at once. In order of complexity:

1. **Coalesce inside the process:** concurrent misses for one key share a single load.
2. **Lock in Redis:** `SET lock:<key> <token> NX PX 5000`. The winner loads; the others wait briefly or serve the old value. Release it only if the token is yours.
3. **Serve stale while refreshing:** store a soft expiry inside the value and refresh in the background.

## Failure

- If Redis is down, read from the database with a short Redis timeout, and limit concurrency so the fallback does not take the database down too.
- Never cache balances, stock, or permissions when a decision depends on the exact value. Read them from the database, in the same transaction as the decision.
- Measure the hit rate. A cache below about 50% may cost more than it saves.
