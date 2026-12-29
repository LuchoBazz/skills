# Rust Code Conventions

This document defines the Rust coding rules and preferences I follow. It is intended to instruct an AI assistant to generate code that matches these standards precisely.

Rules are based on the [Rust API Guidelines](https://rust-lang.github.io/api-guidelines/), the [Rust Style Guide](https://doc.rust-lang.org/style-guide/), [The Rust Book](https://doc.rust-lang.org/book/), and the [Clippy lint list](https://rust-lang.github.io/rust-clippy/master/index.html).

- Plain imperative bullets are **firm rules** with broad community consensus.
- Bullets marked **Recommended:** are house defaults where the community is divided. Follow them unless a project has a documented reason not to.

## Contents

- 1. Naming Conventions
- 2. Type System
- 3. Ownership, Borrowing, and Lifetimes
- 4. Toolchain and Lints
- 5. Structs and Impl Blocks
- 6. Enums and Pattern Matching
- 7. Traits and Generics
- 8. Functions and Methods
- 9. Modules, Visibility, and Imports
- 10. Error Handling and Panics
- 11. Option and Absent Values
- 12. Collections, Iterators, and Strings
- 13. Async and Concurrency
- 14. Unsafe Code
- 15. Macros
- 16. Comments and Documentation
- 17. Project and Cargo Structure
- 18. Formatting and Style
- 19. Testing Conventions
- Open questions

---

## 1. Naming Conventions

### Crates and Packages

- Use lowercase names. Never add `-rs` or `-rust` as a prefix or suffix — every crate is Rust.
- **Recommended:** use `kebab-case` package names (`order-service`). Cargo exposes them as `snake_case` in code (`order_service`). Pick one separator per workspace and never mix them.

```toml
# ✅ Do
[package]
name = "order-service"

# ❌ Don't
[package]
name = "order-service-rs"
```

### Modules and Files

- Use `snake_case` for module and file names: `user_repository.rs`, `mod payment_gateway;`.
- The file name matches the module name it declares.

### Types and Traits

- Use `UpperCamelCase` for structs, enums, traits, and type aliases.
- Treat acronyms and contractions as one word: `HttpClient`, `Uuid`, `JsonValue` — never `HTTPClient` or `UUID`.
- Name types after what they represent. Name traits after a capability (`Read`, `Serialize`) or as a noun for the role (`Repository`, `Notifier`). Do not prefix traits with `I` or suffix them with `Trait`.

```rust
// ✅ Do
struct HttpClient { ... }
trait UserRepository { ... }

// ❌ Don't
struct HTTPClient { ... }
trait IUserRepository { ... }
struct user_record { ... }
```

### Functions, Methods, and Variables

- Use `snake_case`. Name functions after what they do, verb-first.
- Lowercase acronyms in `snake_case`: `parse_json`, `is_xid_start`.
- A single letter is never a word on its own unless it is the last one: `btree_map`, not `b_tree_map`.
- Use descriptive names. Single letters only for closures over obvious values and in tight numeric loops.

```rust
// ✅ Do
fn calculate_total_price(items: &[Item]) -> Money { ... }
let retry_count = 3;

// ❌ Don't
fn calculateTotalPrice(items: &[Item]) -> Money { ... }
let n = 3;
```

### Constants and Statics

- Use `SCREAMING_SNAKE_CASE` for `const` and `static` items.
- Prefer `const` over `static` unless you need a single fixed address or interior mutability.
- Use `std::sync::LazyLock` for lazily-initialized statics. Do not add `lazy_static` or `once_cell` for this.

```rust
// ✅ Do
const MAX_RETRY_COUNT: u32 = 3;
static DEFAULT_REGION: LazyLock<Region> = LazyLock::new(Region::from_env);

// ❌ Don't
const maxRetryCount: u32 = 3;
```

### Enum Variants

- Use `UpperCamelCase` for variants. Do not repeat the enum name in the variant.

```rust
// ✅ Do
enum OrderStatus { Pending, Shipped, Delivered }

// ❌ Don't
enum OrderStatus { OrderPending, SHIPPED, delivered }
```

### Generic Type Parameters and Lifetimes

- Use concise `UpperCamelCase` for type parameters, usually a single letter (`T`, `K`, `V`, `E`). Use a descriptive name when the role is not obvious (`Repo`, `Clock`).
- Use short lowercase lifetimes, usually `'a`. Use a descriptive name when several lifetimes interact (`'de`, `'src`).

```rust
// ✅ Do
fn first<T>(items: &[T]) -> Option<&T> { ... }
struct Parser<'src> { input: &'src str }

// ❌ Don't
fn first<type_t>(items: &[type_t]) -> Option<&type_t> { ... }
```

### Conversion Methods (`as_`, `to_`, `into_`)

- Follow the API Guidelines prefixes, which signal cost and ownership:
  - `as_` — free, borrowed to borrowed (`as_str`, `as_bytes`).
  - `to_` — expensive, borrowed to owned, or a copy (`to_string`, `to_vec`).
  - `into_` — consumes `self`, owned to owned (`into_inner`, `into_bytes`).

```rust
// ✅ Do
impl Email {
    pub fn as_str(&self) -> &str { &self.0 }
    pub fn into_inner(self) -> String { self.0 }
}

// ❌ Don't
impl Email {
    pub fn to_str(&self) -> &str { &self.0 } // `to_` implies an allocation
}
```

### Getters, Predicates, and Constructors

- Getters use the field name, without a `get_` prefix.
- Boolean predicates use `is_` or `has_`.
- Constructors are associated functions: `new`, `with_*` for variants, `from_*` for conversions that are not `From` impls. Use a `try_` prefix only when an infallible counterpart also exists.

```rust
// ✅ Do
impl User {
    pub fn new(name: String, email: Email) -> Self { ... }
    pub fn name(&self) -> &str { &self.name }
    pub fn is_active(&self) -> bool { ... }
}

// ❌ Don't
impl User {
    pub fn get_name(&self) -> &str { &self.name }
    pub fn active(&self) -> bool { ... }
}
```

### Iterator Methods

- Collections expose `iter()`, `iter_mut()`, and `into_iter()`. Name the returned iterator types `Iter`, `IterMut`, and `IntoIter`.

### Cargo Feature Names

- Name features after what they enable, with no placeholder words: `std`, `serde`, `tls` — not `use-std` or `with-serde`.

---

## 2. Type System

### Making Invalid States Unrepresentable

- Model domain rules in types so the compiler rejects invalid states. Prefer an enum with data over a struct of `bool` flags and `Option` fields that must agree with each other.

```rust
// ✅ Do — each state carries exactly the data it needs
enum Connection {
    Disconnected,
    Connecting { attempt: u32 },
    Connected { session: Session },
}

// ❌ Don't — four combinations, only three are valid
struct Connection {
    is_connected: bool,
    attempt: Option<u32>,
    session: Option<Session>,
}
```

### Explicit vs. Inferred Types

- Function signatures are always explicit — the language requires it.
- Let the compiler infer local variable types. Annotate only when inference fails or a reader would have to guess, such as the target of `parse` or `collect`.

```rust
// ✅ Do
let count = 0;
let port: u16 = raw_port.parse()?;
let names: Vec<_> = users.iter().map(User::name).collect();

// ❌ Don't
let count: i32 = 0; // redundant annotation
```

### Newtypes

- Wrap primitives that carry domain meaning in a tuple struct. Newtypes cost nothing at runtime and stop you mixing up values that share a representation.
- Validate in the constructor so every instance is valid.

```rust
// ✅ Do
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct UserId(Uuid);

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct OrderId(Uuid);

fn find_user(id: UserId) -> Option<User> { ... }
// find_user(order_id) — compile error

// ❌ Don't
fn find_user(id: Uuid) -> Option<User> { ... } // any Uuid is accepted
```

### Type Aliases

- Use type aliases to shorten long types, especially the crate-level `Result` alias.
- Never use an alias to create a distinct domain type. An alias gives no type safety, so use a newtype instead.

```rust
// ✅ Do
pub type Result<T, E = Error> = std::result::Result<T, E>;

// ❌ Don't
pub type UserId = Uuid; // interchangeable with every other Uuid
```

### Conversions (`From`, `TryFrom`, `as`)

- Use `From` for lossless, infallible conversions and `TryFrom` for conversions that can fail.
- Do not use `as` between numeric types: it silently truncates, wraps, or changes sign. `clippy::pedantic` flags these casts (`cast_possible_truncation`, `cast_sign_loss`, `cast_lossless`).

```rust
// ✅ Do
let total = u64::from(item_count);
let index = usize::try_from(raw_index)?;

// ❌ Don't
let index = raw_index as usize; // negative i64 becomes a huge usize
```

### Integer Overflow

- Overflow panics in debug builds and silently wraps in release builds. When a value comes from outside the program or can grow without bound, choose the behavior explicitly with `checked_*`, `saturating_*`, or `wrapping_*`.
- **Recommended:** set `overflow-checks = true` in `[profile.release]` for services where correctness matters more than the small performance cost.

```rust
// ✅ Do
let total = price.checked_mul(quantity).ok_or(Error::AmountOverflow)?;

// ❌ Don't
let total = price * quantity; // wraps silently in release
```

### Avoiding Stringly Typed Code and `dyn Any`

- Use enums and newtypes instead of `String` for statuses, kinds, and identifiers.
- Treat untyped data such as `serde_json::Value` like TypeScript's `unknown`: parse it into a typed struct at the boundary and never pass it through the domain.
- Use `dyn Any` and downcasting only for plugin boundaries or type maps. Never use them in place of an enum.

```rust
// ✅ Do
#[derive(Debug, Deserialize)]
struct WebhookPayload { event: EventKind, order_id: OrderId }
let payload: WebhookPayload = serde_json::from_slice(&body)?;

// ❌ Don't
fn handle(payload: serde_json::Value) {
    if payload["event"] == "order.paid" { ... }
}
```

### Typestate and `PhantomData`

- **Recommended:** encode a required order of operations in the type system with the typestate pattern, for example a request that cannot be sent before it is authenticated. Use it only when misuse is costly — it adds generic noise.

```rust
// ✅ Do
pub struct Unauthenticated;
pub struct Authenticated;

pub struct Request<State> {
    inner: http::Request<Body>,
    _state: PhantomData<State>,
}

impl Request<Unauthenticated> {
    pub fn authenticate(self, token: &Token) -> Request<Authenticated> { ... }
}

impl Request<Authenticated> {
    pub async fn send(self) -> Result<Response> { ... } // only callable after authenticate
}
```

---

## 3. Ownership, Borrowing, and Lifetimes

### Borrowed Parameter Types

- Accept the most general borrowed form: `&str` instead of `&String`, `&[T]` instead of `&Vec<T>`, `&Path` instead of `&PathBuf`. Clippy's `ptr_arg` lint enforces this.

```rust
// ✅ Do
fn greet(name: &str) -> String { ... }
fn total(items: &[Item]) -> Money { ... }

// ❌ Don't
fn greet(name: &String) -> String { ... }
fn total(items: &Vec<Item>) -> Money { ... }
```

### Taking Ownership

- When a function stores or consumes an argument, take it by value. The caller then decides whether to move or clone, and no allocation is hidden.
- Do not take ownership of values you only read (`clippy::needless_pass_by_value`).

```rust
// ✅ Do
impl User {
    pub fn new(name: String) -> Self { Self { name } }
}

// ❌ Don't
impl User {
    pub fn new(name: &str) -> Self { Self { name: name.to_owned() } } // hidden allocation
}
```

### Cloning Deliberately

- Never call `.clone()` just to silence the borrow checker. First restructure the code: borrow for a shorter scope, split the struct, or pass ownership.
- Clone freely when it is cheap (`Copy` types, `Arc`) or when an independent copy is what you want.
- **Recommended:** write `Arc::clone(&handle)` rather than `handle.clone()` so readers can see it is a reference-count bump, not a deep copy, as The Rust Book does.

### Lifetime Annotations and Elision

- Rely on lifetime elision. Add explicit lifetimes only when the compiler requires them.
- Write the anonymous lifetime `'_` in paths so hidden borrows stay visible (`elided_lifetimes_in_paths`, part of `rust_2018_idioms`).
- Store references in structs only for short-lived views such as parsers and iterators. Long-lived types own their data.

```rust
// ✅ Do
impl fmt::Display for Order {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { ... }
}

// ❌ Don't
fn longest<'a, 'b>(x: &'a str, y: &'b str) -> &'a str { ... } // needless second lifetime
```

### `Cow` for Sometimes-Owned Data

- Use `Cow<'_, str>` or `Cow<'_, [T]>` when a function usually returns its input unchanged but sometimes has to allocate.

```rust
// ✅ Do
fn normalize(input: &str) -> Cow<'_, str> {
    if input.contains('\t') {
        Cow::Owned(input.replace('\t', "    "))
    } else {
        Cow::Borrowed(input)
    }
}
```

### Smart Pointers (`Box`, `Rc`, `Arc`)

- Use `Box<T>` for recursive types, large values, and owned trait objects.
- Use `Rc<T>` for shared ownership within one thread and `Arc<T>` across threads. Do not use `Arc` where nothing crosses a thread boundary.
- Prefer one clear owner. Shared ownership is a design decision, not a default.

### Interior Mutability

- Use `Cell` and `RefCell` for single-threaded interior mutability. Use `Mutex`, `RwLock`, or atomics across threads.
- Keep `RefCell` borrows and lock guards as short as possible — a second mutable `RefCell` borrow panics at runtime.
- Avoid webs of `Rc<RefCell<T>>`. They move borrow checking to runtime and usually point to a missing owner. Prefer indices into a `Vec`, an arena, or message passing.

---

## 4. Toolchain and Lints

### Edition, MSRV, and Toolchain Pinning

- Use the latest edition (`edition = "2024"`) for new crates.
- Declare `rust-version` (the minimum supported Rust version, MSRV) in every package. Cargo's resolver then avoids dependencies that need a newer compiler.
- Pin the toolchain in applications with `rust-toolchain.toml` so local builds and CI use the same compiler. Libraries also test against their declared MSRV in CI.

```toml
# rust-toolchain.toml
[toolchain]
channel = "1.97.0"
components = ["rustfmt", "clippy"]
```

```toml
# Cargo.toml
[package]
edition = "2024"
rust-version = "1.88"
```

### Required `[lints]` Configuration

- Configure lints in `Cargo.toml`, not with crate-level attributes. In a workspace, define them once in `[workspace.lints]` and set `[lints] workspace = true` in every member. The one exception is `#![forbid(unsafe_code)]` (section 14).
- Enable the following in every project:

```toml
[workspace.lints.rust]
unsafe_code = "deny"
missing_docs = "warn"
missing_debug_implementations = "warn"
unreachable_pub = "warn"
rust_2018_idioms = { level = "warn", priority = -1 }

[workspace.lints.clippy]
# Recommended: pedantic is opinionated; opt out of individual lints with a reason.
pedantic = { level = "warn", priority = -1 }
must_use_candidate = "allow"  # too noisy; apply #[must_use] by judgment (section 5)

# Restriction lints are opted into one by one — never enable the whole group.
unwrap_used = "warn"
dbg_macro = "warn"
todo = "warn"
unimplemented = "warn"
print_stdout = "warn"
print_stderr = "warn"
undocumented_unsafe_blocks = "warn"
allow_attributes_without_reason = "warn"
```

```toml
# clippy.toml
allow-unwrap-in-tests = true
allow-expect-in-tests = true
allow-print-in-tests = true
allow-dbg-in-tests = true
```

- Lint groups need `priority = -1` so that the individual lints listed after them take precedence.
- `expect_used` is deliberately not enabled: `expect("why this cannot fail")` documents a proven invariant (section 10).

### CI Gate Commands

- Every pull request must pass all of the following. Warnings are errors in CI.

```bash
cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --locked -- -D warnings
cargo test --workspace --all-features --locked
RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --all-features
cargo deny check
```

### Suppressing Lints (`#[expect]` over `#[allow]`)

- Use `#[expect(lint, reason = "...")]` instead of `#[allow(lint)]`. `expect` warns when the lint stops firing, so stale suppressions get cleaned up.
- Every suppression carries a `reason` (`allow_attributes_without_reason`). Suppress on the smallest scope possible — the expression or function, never the whole crate.

```rust
// ✅ Do
#[expect(
    clippy::cast_possible_truncation,
    reason = "value is clamped to u16::MAX on the line above"
)]
let port = clamped as u16;

// ❌ Don't
#![allow(clippy::pedantic)]
```

### No `#![deny(warnings)]` in Source

- Never put `#![deny(warnings)]` in source code. A new compiler release can add warnings and break the build for every downstream user. Fail on warnings in CI only (`-D warnings`).

---

## 5. Structs and Impl Blocks

### Field Visibility

- Keep fields private by default and expose behavior through methods. Private fields let you change the representation and enforce invariants.
- Public fields are acceptable on plain data with no invariants, such as configuration structs and DTOs.

```rust
// ✅ Do — invariant: balance is never negative
pub struct Account {
    id: AccountId,
    balance: Money,
}

// ✅ Do — passive data
pub struct RetryPolicy {
    pub max_attempts: u32,
    pub backoff: Duration,
}
```

### Constructors and `Default`

- Provide `new` as the primary constructor.
- When `new` takes no arguments, also implement `Default` (`clippy::new_without_default`).
- Derive or implement `Default` only when there is a meaningful default value.

```rust
// ✅ Do
#[derive(Debug, Default)]
pub struct Metrics { requests: u64, errors: u64 }

impl Metrics {
    pub fn new() -> Self { Self::default() }
}
```

### Fallible Construction

- When construction can fail, return `Result<Self, E>` from the constructor. Never panic on invalid input.
- Parse, don't validate: once a value exists, it is valid, and downstream code never re-checks it.

```rust
// ✅ Do
impl Email {
    pub fn parse(raw: &str) -> Result<Self, EmailError> {
        if !raw.contains('@') {
            return Err(EmailError::MissingAt);
        }
        Ok(Self(raw.to_owned()))
    }
}

// ❌ Don't
impl Email {
    pub fn new(raw: &str) -> Self {
        assert!(raw.contains('@')); // panics on user input
        Self(raw.to_owned())
    }
}
```

### Builders

- Use a builder when a type has several optional fields, or when construction needs multiple validated steps. Use plain `new` for two or three required arguments.
- **Recommended:** derive builders with the `bon` crate rather than hand-writing them, unless the builder enforces cross-field rules.

```rust
// ✅ Do
let client = HttpClient::builder()
    .base_url(url)
    .timeout(Duration::from_secs(5))
    .build()?;
```

### Deriving Common Traits

- Implement `Debug` on every public type (`missing_debug_implementations`).
- Derive `Clone`, `PartialEq`, `Eq`, `Hash`, `PartialOrd`, `Ord`, and `Default` when they are meaningful for the type. Downstream crates cannot add them later.
- Never derive `Debug` on types that hold secrets. Implement it by hand and redact the sensitive fields.
- In libraries, put `serde` derives behind an optional `serde` feature.

```rust
// ✅ Do
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Sku(String);

pub struct ApiKey(String);

impl fmt::Debug for ApiKey {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("ApiKey(***)")
    }
}

// ❌ Don't
#[derive(Debug)]
pub struct ApiKey(String); // leaks into logs
```

### `Copy` Types

- Derive `Copy` only for small, plain values with no heap data and value semantics: ids, coordinates, small enums.
- Adding `Copy` later is a compatible change; removing it is a breaking change. When unsure, leave it out.

### `#[must_use]`

- Mark functions with `#[must_use]` when ignoring the return value is almost certainly a bug, such as pure computations and methods that return a modified copy.
- Mark builder types `#[must_use]` so an unfinished builder is flagged.
- `Result` is already `#[must_use]`, so do not add it to functions that return `Result`.

```rust
// ✅ Do
#[must_use]
pub fn with_discount(self, percent: u8) -> Self { ... }
```

### Struct Update Syntax

- Use `..Default::default()` or `..other` to fill the remaining fields instead of repeating them.

```rust
// ✅ Do
let policy = RetryPolicy { max_attempts: 5, ..RetryPolicy::default() };
```

---

## 6. Enums and Pattern Matching

### Enums with Data

- Use enums for closed sets of alternatives, and attach the data each variant needs. This is Rust's counterpart to a discriminated union.

```rust
// ✅ Do
pub enum PaymentResult {
    Approved { transaction_id: TransactionId },
    Declined { reason: DeclineReason },
    RequiresAction { redirect_url: Url },
}

// ❌ Don't
pub struct PaymentResult {
    pub approved: bool,
    pub transaction_id: Option<TransactionId>,
    pub decline_reason: Option<DeclineReason>,
}
```

### Exhaustive Matching

- Match every variant of enums you own explicitly. Avoid the `_` wildcard so that adding a variant causes a compile error at every match that must handle it.
- Use `_` only for foreign enums marked `#[non_exhaustive]` and for open-ended values such as integers and strings.

```rust
// ✅ Do
match status {
    OrderStatus::Pending => schedule(order),
    OrderStatus::Shipped | OrderStatus::Delivered => notify(order),
}

// ❌ Don't
match status {
    OrderStatus::Pending => schedule(order),
    _ => notify(order), // a new `Cancelled` variant silently lands here
}
```

### `#[non_exhaustive]`

- Mark public enums and structs in published libraries `#[non_exhaustive]` when they are expected to grow, so new variants and fields are not breaking changes.
- Do not use it inside an application or workspace. It only affects other crates, and you want exhaustiveness errors in your own code.

### Enums Instead of Boolean Parameters

- Replace `bool` parameters with a two-variant enum when the meaning is not obvious at the call site. `clippy::fn_params_excessive_bools` (pedantic) flags functions with many `bool` parameters.

```rust
// ✅ Do
export_report(&report, Format::Csv, Compression::Gzip);

// ❌ Don't
export_report(&report, true, false); // what do these mean?
```

### `matches!`

- Use `matches!` for boolean checks against a pattern instead of a `match` that returns `true` or `false`.

```rust
// ✅ Do
let is_terminal = matches!(status, OrderStatus::Delivered | OrderStatus::Cancelled);

// ❌ Don't
let is_terminal = match status {
    OrderStatus::Delivered | OrderStatus::Cancelled => true,
    _ => false,
};
```

### Explicit Discriminants and `#[repr]`

- Assign explicit discriminants and `#[repr(u8)]` (or similar) only when the numeric value is part of an external contract: FFI, a binary protocol, or a database column.
- Never derive meaning from the order in which variants are declared.

```rust
// ✅ Do — the wire format fixes these values
#[repr(u8)]
pub enum MessageKind {
    Ping = 1,
    Data = 2,
    Close = 3,
}
```

### Variant Size

- An enum is as large as its largest variant. Box large variants so every value of the enum does not pay for them (`clippy::large_enum_variant`).

```rust
// ✅ Do
enum Event {
    Heartbeat,
    Snapshot(Box<StateSnapshot>),
}
```

---

## 7. Traits and Generics

### Generics vs. `impl Trait` vs. `dyn Trait`

- Use `impl Trait` in argument position for simple, single-use bounds.
- Use named generic parameters when the type appears more than once, needs a `where` clause, or callers need turbofish syntax (`::<T>`).
- Use `dyn Trait` for heterogeneous collections, plugin points, or to reduce compile time and binary size on cold paths.

```rust
// ✅ Do
fn log_all(items: impl IntoIterator<Item = impl fmt::Display>) { ... }
fn merge<T: Ord + Clone>(left: &[T], right: &[T]) -> Vec<T> { ... }
let handlers: Vec<Box<dyn Handler>> = vec![Box::new(Audit), Box::new(Metrics)];
```

### Trait Bounds and `where` Clauses

- Put bounds in a `where` clause when there is more than one bound or the signature becomes hard to read.

```rust
// ✅ Do
fn index_by<T, K, F>(items: Vec<T>, key: F) -> HashMap<K, T>
where
    K: Eq + Hash,
    F: Fn(&T) -> K,
{ ... }
```

### No Bounds on Struct Definitions

- Do not put trait bounds on struct or enum definitions. Put them on the `impl` blocks that need them. Bounds on the type spread to every use of it.

```rust
// ✅ Do
pub struct Cache<K, V> { entries: HashMap<K, V> }

impl<K: Eq + Hash, V> Cache<K, V> { ... }

// ❌ Don't
pub struct Cache<K: Eq + Hash, V> { entries: HashMap<K, V> }
```

### Implementing Standard Traits

- Implement standard traits instead of inventing equivalent methods:
  - `Display` for user-facing text.
  - `FromStr` for parsing.
  - `From` and `TryFrom` for conversions.
  - `AsRef` for cheap reference conversion.
  - `IntoIterator` for `&Collection`, so `for x in &collection` works.
  - `Error` for error types.

```rust
// ✅ Do
impl FromStr for Currency {
    type Err = ParseCurrencyError;
    fn from_str(s: &str) -> Result<Self, Self::Err> { ... }
}
let currency: Currency = "EUR".parse()?;

// ❌ Don't
impl Currency {
    pub fn parse_currency(s: &str) -> Option<Self> { ... }
}
```

### `From` over `Into`

- Implement `From`, never `Into`. The standard library's blanket impl provides `Into` automatically (`clippy::from_over_into`).

```rust
// ✅ Do
impl From<UserRow> for User { ... }

// ❌ Don't
impl Into<User> for UserRow { ... }
```

### Associated Types vs. Generic Parameters

- Use an associated type when each implementor has exactly one natural choice, as with `Iterator::Item`.
- Use a generic parameter when a type can implement the trait several times, as with `From<T>`.

### Dyn Compatibility

- Keep traits that are meant to be used as `dyn Trait` dyn-compatible (formerly "object safe"): no generic methods, and no `Self` in return position. Mark any exceptions `where Self: Sized`.

### Sealed Traits

- **Recommended:** seal public traits that downstream crates must not implement, so you can add methods without a breaking change. Use a private supertrait to do this.

```rust
// ✅ Do
mod private { pub trait Sealed {} }

pub trait Encoding: private::Sealed { ... }
```

### Avoiding Over-Generalization

- Do not make code generic just because it might be reused. Each generic instantiation is compiled separately, which costs compile time and binary size. A concrete type that works beats a generic that confuses.

```rust
// ❌ Don't
fn send_welcome_email<S: AsRef<str>, C: EmailClient + Send + Sync>(client: &C, to: S) { ... }

// ✅ Do — one client implementation, one string type in practice
fn send_welcome_email(client: &SmtpClient, to: &Email) { ... }
```

---

## 8. Functions and Methods

### Method Receivers (`&self`, `&mut self`, `self`)

- Default to `&self`. Use `&mut self` only when the method mutates.
- Take `self` by value for consuming conversions (`into_*`), builder methods, and state transitions.

### Optional Parameters and Defaults

- Rust has no default arguments or overloads. Choose by the number of options:
  - One optional value: take `Option<T>`.
  - Several related options: take a config struct that implements `Default`.
  - Complex construction: use a builder.
- Do not create `foo`, `foo_with_timeout`, `foo_with_timeout_and_retries` method families.

```rust
// ✅ Do
pub struct FetchOptions {
    pub timeout: Duration,
    pub retries: u32,
}

impl Default for FetchOptions {
    fn default() -> Self { Self { timeout: Duration::from_secs(10), retries: 3 } }
}

client.fetch(url, FetchOptions { retries: 5, ..FetchOptions::default() })?;
```

### Flexible Argument Types (`impl Into`, `AsRef`)

- Use `impl AsRef<Path>` for functions that take paths, as `std::fs` does.
- Use `impl Into<String>` for constructors that store a string.
- Do not apply these everywhere. Each one adds a generic instantiation and makes the signature harder to read. Plain `&str` or `String` is the default.

```rust
// ✅ Do
pub fn load_config(path: impl AsRef<Path>) -> Result<Config> { ... }
```

### Returning Iterators

- Return `impl Iterator<Item = T>` instead of collecting into a `Vec` the caller may not need.
- Edition 2024 captures lifetimes in `impl Trait` return types automatically, so do not add `+ '_`.

```rust
// ✅ Do
pub fn active_users(&self) -> impl Iterator<Item = &User> {
    self.users.iter().filter(|user| user.is_active())
}

// ❌ Don't
pub fn active_users(&self) -> Vec<&User> {
    self.users.iter().filter(|user| user.is_active()).collect()
}
```

### Early Returns and `let … else`

- Handle failure cases first and keep the main path unindented.
- Use `let … else` to destructure or bail out (`clippy::manual_let_else`).

```rust
// ✅ Do
let Some(user) = repository.find(id)? else {
    return Err(Error::UserNotFound(id));
};
send_invoice(&user)?;

// ❌ Don't
if let Some(user) = repository.find(id)? {
    send_invoice(&user)?;
} else {
    return Err(Error::UserNotFound(id));
}
```

### Expression-Oriented Bodies

- End a function with its final expression, not with `return` (`clippy::needless_return`). Use `return` only for early exits.
- Use `if` and `match` as expressions to initialize values.

```rust
// ✅ Do
fn shipping_cost(weight: Grams) -> Money {
    if weight.is_light() { Money::ZERO } else { rate_for(weight) }
}

// ❌ Don't
fn shipping_cost(weight: Grams) -> Money {
    let cost;
    if weight.is_light() { cost = Money::ZERO; } else { cost = rate_for(weight); }
    return cost;
}
```

### Closures vs. Function Items

- Use closures for short, local logic. Move anything longer than a few lines into a named function.
- Pass a method or function path directly instead of a closure that only forwards its argument (`clippy::redundant_closure_for_method_calls`).

```rust
// ✅ Do
let names: Vec<_> = users.iter().map(User::name).collect();

// ❌ Don't
let names: Vec<_> = users.iter().map(|user| user.name()).collect();
```

---

## 9. Modules, Visibility, and Imports

### Module File Layout

- **Recommended:** use the `foo.rs` + `foo/` layout rather than `foo/mod.rs`. The Rust Book teaches it, and it avoids many editor tabs all named `mod.rs`. Use one style per crate. `clippy::mod_module_files` can enforce it.
- Exception: shared helpers for integration tests live in `tests/common/mod.rs`, because Cargo would compile `tests/common.rs` as a test of its own.

```
src/
  lib.rs
  billing.rs          # declares `mod invoice;`
  billing/
    invoice.rs
```

### Visibility

- Use the narrowest visibility that works: private by default, then `pub(super)`, then `pub(crate)`, and `pub` only for the crate's public API.
- Mark items that are used across modules but are not exported `pub(crate)` (`unreachable_pub`).

```rust
// ✅ Do
pub(crate) fn normalize_sku(raw: &str) -> String { ... }

// ❌ Don't
pub fn normalize_sku(raw: &str) -> String { ... } // not meant to be public API
```

### Import Grouping and Ordering

- Group `use` declarations in this order, separated by a blank line:
  1. `std`, `core`, `alloc`
  2. External crates
  3. The current crate (`crate::`, `super::`, `self::`)
- rustfmt sorts imports within each group. Grouping across groups is manual: the rustfmt option that does it (`group_imports`) is nightly-only.

```rust
// ✅ Do
use std::collections::HashMap;
use std::sync::Arc;

use serde::Deserialize;
use tokio::sync::mpsc;

use crate::domain::order::Order;
use super::pricing;
```

### Idiomatic `use` Paths

- Import structs, enums, and traits by their full path. Import functions through their parent module so call sites show where they come from.
- When two types share a name, import their parent modules or rename one with `as`.
- Do not write `extern crate`; it has been unnecessary since edition 2018.

```rust
// ✅ Do
use std::collections::HashMap;
use std::fs;

let contents = fs::read_to_string(path)?;

// ❌ Don't
use std::fs::read_to_string;

let contents = read_to_string(path)?; // which read_to_string?
```

### Glob Imports

- Do not use glob imports (`use foo::*`) in production code (`clippy::wildcard_imports`). They hide where names come from and can break when a dependency adds items.
- Exceptions: preludes designed for globbing, and `use super::*;` inside a `#[cfg(test)] mod tests`.

### Re-exports and the Public API

- Shape the public API with `pub use` at the crate root, or at a deliberate module boundary, so users do not depend on your internal module tree.
- Re-export individual items. Do not glob re-export (`pub use internal::*`).

```rust
// ✅ Do — lib.rs
pub use crate::client::Client;
pub use crate::error::{Error, Result};
```

### Avoiding Cyclic Module Dependencies

- Crates cannot depend on each other in a cycle, but modules within a crate can. Keep module dependencies flowing in one direction (`domain` ← `application` ← `infrastructure`) and never let a lower layer import a higher one.

---

## 10. Error Handling and Panics

### `Result` vs. `panic!`

- Return `Result` for anything that can fail at runtime: I/O, parsing, validation, network, and user input.
- Panic only on bugs: a violated invariant that the program cannot meaningfully recover from.
- Never merge `todo!()` or `unimplemented!()` (`clippy::todo`, `clippy::unimplemented`). Use `unreachable!("reason")` only for states that are provably impossible.

### The `?` Operator

- Propagate errors with `?`. Do not write a `match` that only re-wraps an error.

```rust
// ✅ Do
let config = fs::read_to_string(path)?;

// ❌ Don't
let config = match fs::read_to_string(path) {
    Ok(config) => config,
    Err(err) => return Err(err.into()),
};
```

### `unwrap` and `expect`

- Never use `unwrap()` outside tests (`clippy::unwrap_used`).
- Use `expect("...")` only when failure is impossible by construction. The message states the invariant that makes it safe, not what went wrong.

```rust
// ✅ Do
let regex = Regex::new(r"^\d{4}$").expect("hard-coded regex is valid");

// ❌ Don't
let user = repository.find(id).unwrap();
let port: u16 = env_port.parse().expect("failed to parse port"); // runtime input: return an error
```

### Library Errors (`thiserror`)

- Library crates, including every non-binary crate in a workspace, expose typed error enums that callers can match on. Derive them with `thiserror`.
- Keep one error type per crate or per major module. Do not expose `Box<dyn Error>` or `anyhow::Error` in a library's public API.

```rust
// ✅ Do
#[derive(Debug, thiserror::Error)]
pub enum OrderError {
    #[error("order {0} not found")]
    NotFound(OrderId),
    #[error("order {id} is already {status}")]
    InvalidTransition { id: OrderId, status: OrderStatus },
    #[error("failed to load order")]
    Storage(#[from] sqlx::Error),
}
```

### Application Errors (`anyhow`)

- Binary crates, where errors are reported rather than matched on, use `anyhow::Result`. Attach context at each layer with `.context()` or `.with_context()`.
- Use `anyhow` only at the top of the call stack. Never return it from a library crate.

```rust
// ✅ Do
use anyhow::Context;

fn main() -> anyhow::Result<()> {
    let config = load_config(&path)
        .with_context(|| format!("failed to load config from {}", path.display()))?;
    run(config)
}
```

### Error Message Style

- Write error messages as concise lowercase phrases with no trailing punctuation, as the `std::error::Error` docs recommend. This lets them compose when chained: `failed to load config: permission denied`.

```rust
// ✅ Do
#[error("invalid currency code {0}")]

// ❌ Don't
#[error("Invalid currency code: {0}.")]
```

### Error Sources and Chaining

- Report an underlying error in one place only: return it from `source()` (`#[source]` or `#[from]` in `thiserror`), or include it in the `Display` message — never both. Otherwise reporters print the same text twice.
- Refer to fields in extra `thiserror` format arguments with a leading dot (`.path`).

```rust
// ✅ Do
#[derive(Debug, thiserror::Error)]
pub enum ConfigError {
    #[error("failed to read config file {}", .path.display())]
    Read { path: PathBuf, #[source] source: io::Error },
}

// ❌ Don't
#[derive(Debug, thiserror::Error)]
pub enum ConfigError {
    #[error("failed to read config file: {0}")]
    Read(#[from] io::Error), // message duplicated by source()
}
```

### Never Swallowing Errors Silently

- Never discard a `Result` without handling it. `let _ = fallible();` and `.ok();` used only to silence the compiler are forbidden.
- When ignoring an error really is correct, say why in a comment. Log it with `tracing` when it matters for operations.

```rust
// ❌ Don't
let _ = audit_log.write(&event);

// ✅ Do
if let Err(err) = audit_log.write(&event) {
    tracing::warn!(error = %err, "failed to write audit event");
}

// ✅ Do — justified
// The receiver is dropped only during shutdown; losing this message is fine.
let _ = shutdown_tx.send(());
```

---

## 11. Option and Absent Values

### `Option` over Sentinel Values

- Represent absence with `Option<T>`. Never use sentinel values such as `-1`, `0`, an empty string, or a nil UUID.

```rust
// ✅ Do
fn find_index(items: &[Sku], target: &Sku) -> Option<usize> { ... }

// ❌ Don't
fn find_index(items: &[Sku], target: &Sku) -> i64 { ... } // -1 means "not found"
```

### Combinators, `if let`, and Let Chains

- Use combinators (`map`, `and_then`, `unwrap_or`, `unwrap_or_else`, `filter`) for short transformations. Use `match`, `if let`, or `let … else` when the branches contain real logic.
- Use let chains (edition 2024) instead of nested `if let` blocks.
- Use `unwrap_or_else` or `unwrap_or_default` when the default is expensive to compute.

```rust
// ✅ Do
let display_name = user.nickname().unwrap_or(user.name());

if let Some(session) = request.session() && session.is_admin() {
    grant_access(&session);
}

// ❌ Don't
if let Some(session) = request.session() {
    if session.is_admin() {
        grant_access(&session);
    }
}
```

### Borrowing Through Options (`as_ref`, `as_deref`)

- Use `as_ref()` to turn `&Option<T>` into `Option<&T>`, and `as_deref()` to turn `Option<String>` into `Option<&str>`.
- Return `Option<&T>` from getters, not `&Option<T>`. This keeps the field's representation private.

```rust
// ✅ Do
pub fn nickname(&self) -> Option<&str> { self.nickname.as_deref() }

// ❌ Don't
pub fn nickname(&self) -> &Option<String> { &self.nickname }
```

### Converting Between `Option` and `Result`

- Use `ok_or` or `ok_or_else` to turn absence into a meaningful error, and `.ok()` only when the error really carries no information you need.

```rust
// ✅ Do
let user = repository.find(id)?.ok_or(Error::UserNotFound(id))?;
```

---

## 12. Collections, Iterators, and Strings

### Immutability by Default

- Bindings are immutable by default. Add `mut` only where mutation is needed and keep its scope small.
- Freeze a value after setup by rebinding it without `mut`.

```rust
// ✅ Do
let mut ids = load_ids()?;
ids.sort_unstable();
ids.dedup();
let ids = ids; // immutable from here on
```

### Iterators over Index Loops

- Iterate directly instead of looping over indices (`clippy::needless_range_loop`). Iterators remove bounds checks and off-by-one errors.
- Do not `collect` in the middle of a chain just to iterate again.

```rust
// ✅ Do
let total: Money = items.iter().map(Item::price).sum();
for (position, item) in items.iter().enumerate() { ... }

// ❌ Don't
let mut total = Money::ZERO;
for i in 0..items.len() {
    total += items[i].price();
}
```

### Indexing and Slicing

- `slice[i]` panics when `i` is out of bounds. Use it only when the index is guaranteed valid, such as when it comes from `enumerate` or a preceding bounds check.
- Use `.get(i)`, `.first()`, `.last()`, or `.split_first()` when the index comes from data.

```rust
// ✅ Do
let Some(first) = lines.first() else { return Err(Error::EmptyFile) };

// ❌ Don't
let first = &lines[0]; // panics on an empty file
```

### Choosing a Collection

- `Vec` is the default sequence and `HashMap` the default map.
- Use `BTreeMap` or `BTreeSet` when iteration order must be deterministic, such as in serialized output, snapshots, or hashing for signatures.
- Use `VecDeque` for queues.
- Use `with_capacity` when the final size is known.
- Use the `entry` API instead of a lookup followed by an insert.

```rust
// ✅ Do
*counts.entry(word).or_insert(0) += 1;

// ❌ Don't
if counts.contains_key(&word) {
    *counts.get_mut(&word).unwrap() += 1;
} else {
    counts.insert(word, 1);
}
```

### Destructuring

- Destructure structs and tuples in `let`, in function parameters, and in match arms when you need several fields.
- **Recommended:** in conversion functions, destructure without `..` so that adding a field is a compile error until the conversion handles it.

```rust
// ✅ Do
impl From<UserRow> for User {
    fn from(row: UserRow) -> Self {
        let UserRow { id, name, email } = row; // new columns must be mapped
        Self { id: UserId(id), name, email }
    }
}
```

### `String` vs. `&str`

- Take `&str` as input and return or store `String` when you own the data.
- Use `to_owned()` or `String::from()` to create an owned string from `&str`. Use `to_string()` when going through `Display`.

### String Formatting

- Use inline format arguments (`clippy::uninlined_format_args`).
- Build strings with `format!` or `write!`, not repeated `+` concatenation.

```rust
// ✅ Do
let message = format!("order {order_id} shipped to {city}");

// ❌ Don't
let message = format!("order {} shipped to {}", order_id, city);
let message = "order ".to_owned() + &order_id.to_string() + " shipped";
```

---

## 13. Async and Concurrency

### Async Runtime

- **Recommended:** use Tokio as the async runtime. The standard library ships no runtime, and Tokio is the ecosystem's de facto standard.
- Only the binary crate starts the runtime (`#[tokio::main]`). Library crates expose `async fn` and do not create runtimes.

### Never Blocking the Executor

- Never call blocking code inside an `async` function: `std::thread::sleep`, synchronous file or network I/O, or CPU-heavy work. Use the async equivalent (`tokio::time::sleep`, `tokio::fs`), or move the work to `tokio::task::spawn_blocking`.

```rust
// ✅ Do
let hash = tokio::task::spawn_blocking(move || argon2_hash(&password)).await??;

// ❌ Don't
let hash = argon2_hash(&password); // stalls every task on this worker thread
```

### Locks Across `.await`

- Never hold a `std::sync::Mutex` guard across an `.await` (`clippy::await_holding_lock`). It can deadlock and makes the future `!Send`.
- Prefer `std::sync::Mutex` for short critical sections that do not await. Use `tokio::sync::Mutex` only when the lock really must be held across an `.await`.

```rust
// ✅ Do
let next_id = {
    let mut state = state.lock().expect("mutex is never poisoned: no panics while held");
    state.next_id()
};
repository.save(next_id, order).await?;

// ❌ Don't
let mut state = state.lock().expect("...");
repository.save(state.next_id(), order).await?; // guard held across await
```

### `async fn` in Traits

- Use native `async fn` in traits for internal traits.
- For public traits whose futures must be `Send`, generate a `Send` variant with `trait-variant`. rustc's `async_fn_in_trait` lint warns about this case.
- Use the `async-trait` crate only when the trait must be used as `dyn Trait`. Native `async fn` in traits is not dyn-compatible.

```rust
// ✅ Do
#[trait_variant::make(UserRepository: Send)]
pub trait LocalUserRepository {
    async fn find(&self, id: UserId) -> Result<Option<User>>;
}
```

### Cancellation Safety

- Dropping a future cancels it at its current `.await` point. In `tokio::select!` loops, use only cancellation-safe operations, or pin the future outside the loop. Tokio documents cancellation safety for each method.
- Never leave shared state half-updated across an `.await` when the future can be cancelled.

### Spawned Tasks and Shutdown

- Every spawned task has an owner. Keep the `JoinHandle`, or use a `tokio::task::JoinSet`, and handle task errors and panics. Do not fire and forget.
- Implement graceful shutdown with `tokio_util::sync::CancellationToken`.

```rust
// ✅ Do
let mut workers = JoinSet::new();
for shard in shards {
    workers.spawn(process_shard(shard, token.clone()));
}
while let Some(result) = workers.join_next().await {
    result??;
}
```

### `Send` and `Sync`

- Public types that are reasonably shared across threads must be `Send` and `Sync`. Assert this in a test (section 19) so a refactor cannot remove it silently.
- Futures returned by public async APIs must be `Send` so they work with multi-threaded runtimes.

### Threads and Data Parallelism

- Use `std::thread::scope` for threads that borrow local data. Prefer channels (`std::sync::mpsc`, `tokio::sync::mpsc`) to shared mutable state.
- Use `rayon` for CPU-bound data parallelism. Do not use async for CPU-bound work.

```rust
// ✅ Do
let checksums: Vec<_> = files.par_iter().map(|file| checksum(file)).collect();
```

---

## 14. Unsafe Code

### Forbidden by Default

- `unsafe_code` is denied workspace-wide (section 4). Crates that never need unsafe code add `#![forbid(unsafe_code)]` to `lib.rs` or `main.rs`, so no module inside them can re-enable it. This is the only lint set in source: a member that inherits workspace lints cannot add its own in `Cargo.toml`.
- Write `unsafe` only for FFI, or for a measured performance need that safe code cannot meet. Never use it to work around the borrow checker.

### Isolating Unsafe Code

- Keep unsafe code in a small, dedicated module that exposes a safe API. Opt that module, and only that module, out of the lint with a reason.

```rust
// ✅ Do
#[expect(unsafe_code, reason = "FFI bindings to libsodium")]
mod ffi;
```

### `// SAFETY:` Comments

- Precede every `unsafe` block with a `// SAFETY:` comment that explains why each requirement of the unsafe operation holds (`clippy::undocumented_unsafe_blocks`).
- Keep each `unsafe` block to the smallest scope possible.

```rust
// ✅ Do
// SAFETY: `index < self.len` was checked above, so the pointer is in bounds
// and points to an initialized element.
let value = unsafe { *self.ptr.add(index) };

// ❌ Don't
let value = unsafe { *self.ptr.add(index) };
```

### `unsafe fn` and `# Safety` Docs

- Every public `unsafe fn` and `unsafe trait` documents its preconditions in a `# Safety` section (`clippy::missing_safety_doc`).
- Inside an `unsafe fn`, still wrap unsafe operations in explicit `unsafe` blocks. `unsafe_op_in_unsafe_fn` warns by default in edition 2024.

```rust
/// Reads a `u32` from `ptr` without alignment checks.
///
/// # Safety
///
/// `ptr` must be valid for reads of 4 bytes.
pub unsafe fn read_u32_unaligned(ptr: *const u8) -> u32 {
    // SAFETY: the caller guarantees `ptr` is valid for 4 bytes.
    unsafe { ptr.cast::<u32>().read_unaligned() }
}
```

### Verifying with Miri

- Run the test suite of every crate that contains unsafe code under Miri in CI (`cargo +nightly miri test`) to detect undefined behavior.

---

## 15. Macros

### Functions and Generics First

- Write a function, generic, or trait before you reach for a macro. Macros are harder to read, harder to debug, and slower to compile.
- Use a macro only to remove repetition that the type system cannot express, such as implementing a trait for many types or building a DSL.

### `macro_rules!` Conventions

- Name macros in `snake_case`, like functions.
- In exported macros, refer to items through `$crate::` so the macro works wherever it is invoked.
- Document exported macros like functions, with an `# Examples` section.

```rust
// ✅ Do
#[macro_export]
macro_rules! ensure {
    ($cond:expr, $err:expr) => {
        if !$cond {
            return ::core::result::Result::Err($crate::Error::from($err));
        }
    };
}
```

### Procedural Macros

- Put procedural macros in their own crate (required by Cargo), named after the main crate with a `-macros` or `-derive` suffix (`order-macros`). Re-export them from the main crate.
- Report errors with spans pointing at the user's code (`syn::Error::to_compile_error`). Never panic.

---

## 16. Comments and Documentation

### Doc Comments (`///` and `//!`)

- Document every public item with `///` (`missing_docs`). The first line is a one-sentence summary; details follow after a blank line.
- Document every crate and important module with `//!` at the top of `lib.rs` or the module file: what it is for, and a quick example.

```rust
// ✅ Do
/// Returns the user with the given id, or `None` if no user exists.
pub fn find_user(&self, id: UserId) -> Result<Option<User>> { ... }
```

### Standard Doc Sections

- Use these headings when they apply:
  - `# Errors` — every public function that returns `Result` (`clippy::missing_errors_doc`).
  - `# Panics` — every public function that can panic (`clippy::missing_panics_doc`).
  - `# Safety` — every `unsafe fn` (section 14).
  - `# Examples` — the main entry points of the crate.

```rust
/// Charges the customer's default payment method.
///
/// # Errors
///
/// Returns [`PaymentError::Declined`] if the issuer rejects the charge and
/// [`PaymentError::Gateway`] if the gateway cannot be reached.
pub async fn charge(&self, amount: Money) -> Result<Receipt, PaymentError> { ... }
```

### Doctests and Examples

- Examples in doc comments are compiled and run as tests, so keep them correct and runnable.
- Use `?` in examples, not `unwrap()`. Hide the setup lines with `#`.

```rust
/// # Examples
///
/// ```
/// # fn main() -> Result<(), Box<dyn std::error::Error>> {
/// let email = my_crate::Email::parse("ada@example.com")?;
/// assert_eq!(email.domain(), "example.com");
/// # Ok(())
/// # }
/// ```
```

### Intra-Doc Links

- Link to other items with intra-doc links (`` [`Order`] ``, `` [`Self::total`] ``), not URLs. `cargo doc` with `-D warnings` catches broken links.

### `#[deprecated]` and `#[doc(hidden)]`

- Deprecate with `#[deprecated(since = "...", note = "...")]`. The note says what to use instead.
- Make internal items `pub(crate)` instead of hiding them. Use `#[doc(hidden)]` only for items that must be `pub` for technical reasons, such as helpers called by macro expansions. Hidden items are not part of the stable API.

```rust
// ✅ Do
#[deprecated(since = "2.3.0", note = "use `find_user` instead")]
pub fn get_user(&self, id: UserId) -> Result<Option<User>> { self.find_user(id) }
```

### Inline Comment Standards

- Write comments that explain **why**, not **what**. If the code is clear, no comment is needed.
- `TODO` comments reference an issue: `// TODO(#123): remove once the v1 API is retired`.

```rust
// ✅ Do
// The gateway rate-limits per second, so batch requests to stay under 10 rps.
for batch in orders.chunks(10) { ... }

// ❌ Don't
// Loop over the batches
for batch in orders.chunks(10) { ... }
```

### Avoiding Self-Evident Comments

- Do not comment code that already reads like English. Every comment must add information the code itself cannot convey.

```rust
// ❌ Don't
// Increment the counter
counter += 1;

// ❌ Don't
// Return the user
Ok(user)
```

---

## 17. Project and Cargo Structure

### File Naming

- All source files use `snake_case`: `user_repository.rs`, `create_user.rs`.
- Integration test files describe the behavior they cover: `tests/checkout_flow.rs`.

### Binary and Library Split

- Keep `main.rs` thin: parse configuration, wire dependencies, start the runtime, and call into the library. All logic lives in `lib.rs` and its modules, where it can be tested.

```rust
// ✅ Do — src/main.rs
fn main() -> anyhow::Result<()> {
    let config = order_service::Config::from_env()?;
    order_service::run(config)
}
```

### Workspace Layout

- Use a Cargo workspace once a project has more than one crate. Put member crates under `crates/`, with a virtual manifest at the root.
- Declare shared dependency versions in `[workspace.dependencies]` and shared lints in `[workspace.lints]`. Members inherit them with `workspace = true`.
- Set `resolver = "3"` in virtual manifests. A virtual manifest has no edition to infer the resolver from.

```toml
# Cargo.toml (root)
[workspace]
members = ["crates/*"]
resolver = "3"

[workspace.package]
edition = "2024"
rust-version = "1.88"

[workspace.dependencies]
serde = { version = "=1.0.230", features = ["derive"] }
thiserror = "=2.0.21"
tokio = { version = "=1.54.2", features = ["rt-multi-thread", "macros"] }
```

```toml
# crates/domain/Cargo.toml
[package]
name = "domain"
edition.workspace = true
rust-version.workspace = true

[dependencies]
thiserror.workspace = true

[lints]
workspace = true
```

### Folder Organization

Follow **Hexagonal Architecture (Ports & Adapters)**. Business logic is completely isolated from infrastructure — the `domain` crate never depends on `infrastructure`.

- **Recommended:** make each layer its own crate. Cargo then enforces the boundaries at compile time: `domain` cannot import a crate it does not list as a dependency. Small services may use modules within one crate instead, where the boundaries are enforced by review only.

```
Cargo.toml                       # Virtual manifest: workspace, shared deps and lints
Cargo.lock
crates/
  domain/                        # Entities, value objects, ports (traits); no I/O
    src/
      lib.rs
      user.rs
      user/
        repository.rs            # trait UserRepository (port)
  application/                   # Use cases — orchestration only
    src/
      lib.rs
      create_user.rs
  infrastructure/                # Adapters: database, HTTP, third-party APIs
    src/
      lib.rs
      postgres.rs
      postgres/
        user_repository.rs       # impl UserRepository for PostgresUserRepository
      http.rs
      http/
        user_routes.rs
  server/                        # Binary: configuration and wiring only
    src/
      main.rs
```

### Module Boundaries

- `domain` has no I/O, framework, ORM, or HTTP dependencies. Small foundational crates with no I/O, such as `thiserror` or `uuid`, are allowed.
- `application` depends only on `domain` and talks to the outside world through the port traits it defines.
- `infrastructure` is the only layer that depends on database, HTTP, and third-party SDK crates. It implements the `domain` ports.
- The binary crate wires concrete adapters into use cases. It is the only crate that knows every layer.

### `Cargo.lock` and Dependencies

- Commit `Cargo.lock` in every repository, libraries included, and build in CI with `--locked`.
- Cargo reads a bare version such as `"1.0.230"` as a caret range (`^1.0.230`).
  - Applications and internal workspaces follow the Dependency Versioning standard and pin exact versions with `=`.
  - Libraries published to crates.io use plain caret requirements. Exact pins in a library cause unresolvable version conflicts for everyone who depends on it.
- Add dependencies at workspace level, and enable only the features you use (`default-features = false` where practical).
- Check dependencies in CI:
  - `cargo deny check` — advisories, licenses, banned and duplicate crates.
  - `cargo audit` — the RustSec advisory database.
  - **Recommended:** `cargo machete` — finds unused dependencies.

### Cargo Features

- Features must be additive. Enabling a feature never removes functionality, and any combination of features compiles, because Cargo unifies features across the dependency graph.
- Keep default features minimal in libraries.

```toml
# ✅ Do
[features]
default = []
serde = ["dep:serde"]

# ❌ Don't
[features]
no-std = []  # subtractive: breaks crates that need std
```

### Test Structure

Rust's conventions here differ from the TypeScript layout:

- **Unit tests** live in the same file as the code, in a `#[cfg(test)] mod tests` block at the bottom. They have to be inside the crate to test private items.
- **Integration tests** live in each crate's `tests/` directory and use only the public API. Each file compiles as a separate crate.
- **End-to-end tests** for a binary live in the binary crate's `tests/` directory. They locate the compiled binary through the `CARGO_BIN_EXE_<name>` environment variable.

```
crates/application/
  src/
    create_user.rs               # includes #[cfg(test)] mod tests { ... }
  tests/
    common/
      mod.rs                     # shared helpers for integration tests
    create_user_flow.rs
crates/server/
  tests/
    create_user_e2e.rs
```

---

## 18. Formatting and Style

### Indentation and Spacing

- 4 spaces. No tabs. This is rustfmt's default — do not change it.

### Line Length Limits

- 100 characters maximum per line (rustfmt's default `max_width`).

### Trailing Commas

- Use trailing commas in multi-line lists: struct fields, function arguments, match arms with blocks, and array literals. rustfmt adds them automatically.

```rust
// ✅ Do
let user = User {
    id,
    name,
    email,
};
```

### Semicolons and Tail Expressions

- A semicolon changes meaning in Rust: the final expression of a block without a semicolon is the block's value. Do not add `;` to a tail expression you mean to return, and do not write `return` at the end of a function (section 8).

```rust
// ✅ Do
fn is_adult(age: u8) -> bool {
    age >= 18
}
```

### rustfmt and Clippy Configuration

- rustfmt handles all formatting, so there are no manual style debates. Clippy handles correctness and idiom lints.
- Use rustfmt's default configuration. Do not commit a `rustfmt.toml` that relies on nightly-only options. CI uses stable rustfmt and would reject or ignore them.
- Do not disable Clippy lints without a reason (section 4).

---

## 19. Testing Conventions

### Test Naming

- Name tests after the behavior they verify, in `snake_case`, without a `test_` prefix. The `#[test]` attribute already says it is a test.
- Group the unit tests of one module in `mod tests` and import the code under test with `use super::*;`.

```rust
// ✅ Do
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_email_without_at_sign() {
        assert_eq!(Email::parse("ada.example.com"), Err(EmailError::MissingAt));
    }
}

// ❌ Don't
#[test]
fn test1() { ... }
```

### `unwrap` and `expect` in Tests

- `unwrap()` and `expect()` are allowed in tests (`clippy.toml`, section 4). A panic is a test failure with a backtrace.
- Prefer `expect("...")` when several calls in one test could fail, so the failure message says which one.

### Test Fixtures and Factories

- Create fixtures with factory structs that implement `Default` using realistic random data from the `fake` crate. Tests override only the fields they care about with struct update syntax.
- Factories build values through the real constructors, so fixtures cannot bypass validation.

```rust
// ✅ Do
use fake::Fake;
use fake::faker::internet::en::SafeEmail;
use fake::faker::name::en::Name;

pub struct UserExample {
    pub name: String,
    pub email: String,
    pub role: Role,
}

impl Default for UserExample {
    fn default() -> Self {
        Self {
            name: Name().fake(),
            email: SafeEmail().fake(),
            role: Role::Viewer,
        }
    }
}

impl UserExample {
    pub fn build(self) -> User {
        let email = Email::parse(&self.email).expect("fake emails are valid");
        User::new(self.name, email, self.role)
    }
}

// Usage — override only what the test cares about
let admin = UserExample { role: Role::Admin, ..Default::default() }.build();
```

### Mocking Dependencies

- Depend on traits (ports) at boundaries so tests can substitute implementations.
- Prefer hand-written in-memory fakes, such as an `InMemoryUserRepository` backed by a `HashMap`. They test behavior rather than call sequences.
- Use `mockall` (`#[automock]`) when a test must assert specific interactions or simulate rare failures.

```rust
// ✅ Do
#[cfg_attr(test, mockall::automock)]
pub trait PaymentGateway {
    fn charge(&self, amount: Money) -> Result<Receipt, GatewayError>;
}

#[test]
fn marks_order_failed_when_gateway_declines() {
    let mut gateway = MockPaymentGateway::new();
    gateway
        .expect_charge()
        .returning(|_| Err(GatewayError::Declined));
    ...
}
```

### Async Tests

- Use `#[tokio::test]` for async tests.
- Control time with `tokio::time::pause()` instead of real sleeps. This requires Tokio's `test-util` feature in `dev-dependencies`.

```rust
// ✅ Do
#[tokio::test]
async fn retries_three_times_before_failing() { ... }
```

### Parameterized, Property, and Snapshot Tests

- **Recommended:** `rstest` for table-driven cases, so you don't copy and paste tests.
- **Recommended:** `proptest` for parsers, serializers, and any function with invariants such as round-tripping or ordering.
- **Recommended:** `insta` for snapshot tests of large structured output. Review snapshots with `cargo insta review` and commit them.

```rust
// ✅ Do
#[rstest]
#[case("EUR", Currency::Eur)]
#[case("usd", Currency::Usd)]
fn parses_currency_codes(#[case] input: &str, #[case] expected: Currency) {
    assert_eq!(input.parse::<Currency>().unwrap(), expected);
}

proptest! {
    #[test]
    fn money_round_trips_through_string(cents in 0i64..1_000_000_000) {
        let money = Money::from_cents(cents);
        prop_assert_eq!(money.to_string().parse::<Money>().unwrap(), money);
    }
}
```

### Compile-Time Assertions

- Assert type-level guarantees in addition to runtime behavior:
  - Use `static_assertions` for trait implementations such as `Send` and `Sync`.
  - Use `compile_fail` doctests or `trybuild` to prove that misuse does not compile.

```rust
// ✅ Do
static_assertions::assert_impl_all!(Client: Send, Sync);

/// Ids of different entities are not interchangeable:
///
/// ```compile_fail
/// let order_id = my_crate::OrderId::new();
/// let user: my_crate::UserId = order_id;
/// ```
pub struct UserId(Uuid);
```

### Test Runner

- `cargo test` is the baseline and must always pass.
- **Recommended:** use `cargo nextest run` in CI for faster, isolated test execution. nextest does not run doctests, so also run `cargo test --doc`.

---

## Open questions

These are notes for the user, not rules: contradictions, ambiguities and gaps found while recording the conventions.

- **Missing document.** Section 17 says applications follow "the Dependency Versioning standard", which is not part of this skill. Only the exact-pin rule is stated here.
- **Import order.** Section 9 shows `use crate::…` before `use super::…`. rustfmt sorts `super` first, so the example fails the `cargo fmt --check` gate in section 4.
- **Where ports live.** Section 17 says `application` uses "the port traits it defines", but its folder tree puts the traits in `domain` and `infrastructure` implements "the `domain` ports".
- **Mocks across crates.** Section 19 puts `#[cfg_attr(test, mockall::automock)]` on the trait. With one crate per layer (section 17), a mock generated that way in `domain` does not exist when `application` runs its tests.
- **Parsing constructors.** Section 7 says to implement `FromStr` rather than an inherent parse method. Sections 5, 16 and 19 use an inherent `Email::parse`.
- **`as` casts.** Section 2 says not to use `as` between numeric types. Section 4 shows `clamped as u16` with a reasoned `#[expect]` as a "Do". It is unclear whether that is an accepted exception.
- **CI gate.** Section 17 lists `cargo audit` among the CI checks, but the required commands in section 4 leave it out.
- **Storage errors.** Section 10 shows `OrderError` wrapping `sqlx::Error` without naming the crate. In `domain` it would break the no-database rule in section 17.
- **Version numbers.** The toolchain, `rust-version` and dependency versions in the examples will age. The text does not say whether to use them as written or to take current releases.
