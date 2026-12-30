# Phone number standard

Applies to every system that stores, processes, or sends a phone number.

## Why

- SMS providers expect E.164. Other formats are rejected or not delivered.
- Mixed formats create duplicate records, duplicate messages, and extra cost.
- A unique index only works on normalized data.
- Inconsistent data corrupts analytics, CRM exports, and compliance reports. The bug happens when writing, but the symptoms appear when reading.

## Standard

Store every phone number in **E.164**: `+`, then the country code and number, digits only.

- At most 15 digits, not counting the `+`.
- No spaces, hyphens, parentheses, or other characters.
- Normalize when writing. Never store raw user input as the canonical value.

| User input | Default region | Stored value |
|---|---|---|
| `(415) 555-0100` | US | `+14155550100` |
| `415-555-0100` | US | `+14155550100` |
| `+1 415 555 0100` | not needed | `+14155550100` |
| `001 415 555 0100` | a region that dials `00` abroad, such as GB or MX | `+14155550100` |
| `+44 20 7946 0958` | not needed | `+442079460958` |
| `+52 55 1234 5678` | not needed | `+525512345678` |

`001 …` needs care: `00` is not the international prefix in the US or Canada (it is `011`), so libphonenumber does not read it as `+1` when the default region is `US`. Do not strip the `00` yourself. Parse with the user's real region, or reject the input and ask for a `+`.

## Parsing rules

- Pass an explicit default region for input without a country code. Take it from the user's profile or a form field, not from a global constant.
- Reject numbers that fail validation.
- Do not write custom validators or regular expressions. This includes a regex in a `CHECK` constraint.
- Do not use libraries other than the approved ones without approval from the platform team.

| Language | Approved library |
|---|---|
| Node.js / TypeScript | `awesome-phonenumber` |
| Go | `github.com/nyaruka/phonenumbers/v2` |
| Python | `phonenumbers` ([python-phonenumbers](https://github.com/daviddrysdale/python-phonenumbers)) |
| Rust | `phonenumber` ([crate](https://crates.io/crates/phonenumber)) |
| Kotlin (JVM) | `com.googlecode.libphonenumber:libphonenumber` |
| Kotlin (Android) | `io.michaelrocks:libphonenumber-android` |
| Ruby | `phonelib` ([gem](https://github.com/daddyz/phonelib)) |

All are based on, or ports of, Google's libphonenumber. **Any other language has no approved library.** In those projects, stop and tell the user that they need the platform team's approval before you add one.

```ts
import { parsePhoneNumber } from 'awesome-phonenumber';

export function toE164(input: string, regionCode: string): string {
  const parsed = parsePhoneNumber(input, { regionCode });
  if (!parsed.valid) throw new Error('Invalid phone number');
  return parsed.number.e164;
}
```

## Database

- **Type:** `VARCHAR(20)` or `TEXT`. Never a numeric type: it loses the `+`.
- **Content:** plain ASCII, only `+` and digits.
- **Nullability:** nullable only if the phone number is optional for the entity.
- **Default:** none. Use `NULL`, never an empty string.
- **Indexes:** always index columns used for lookups. Use a unique index where one number must belong to one record. A partial unique index that excludes `NULL` is acceptable.
- **Lookups:** normalize the search input first, then use exact equality.

```sql
CREATE UNIQUE INDEX idx_users_phone_number_partial ON users (phone_number) WHERE phone_number IS NOT NULL;
```

## Sending

Keep the `+` in the database and adapt the format at the provider boundary. Twilio and AWS SNS take the number with `+`. Vonage's API asks for the same digits **without** the leading `+`, so remove it in the Vonage client only.

## Migrating existing data

Do not migrate inline. Agree on a plan with the data team first.

1. Add a new E.164 column.
2. Backfill it with a script that normalizes each row, and log failures.
3. Verify that all rows converted.
4. Swap the columns.
5. Apply the index. On a live table, build it before reads move to the new column, so lookups never run without one.
6. Drop the old column in a separate migration.

Never backfill and drop in the same migration, because it cannot be reversed. Duplicates usually appear in step 3, when two formats of one number become equal; resolve them before creating a unique index. For batching and locks, see [safe-migrations.md](migrations/safe-migrations.md).

## Quick reference

- ✅ Store: `+14155550100`
- ❌ Never store: `(415) 555-0100`, `415-555-0100`, `4155550100`, `1 415 555 0100`
