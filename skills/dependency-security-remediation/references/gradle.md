# Gradle (Kotlin)

## Detect

`build.gradle.kts` or `build.gradle`, with `settings.gradle(.kts)` at the root. A multi-project build is one target, run from the root. A `pom.xml` with no Gradle files is Maven, which is unsupported.

Always use the project's wrapper (`./gradlew`). Find where versions are declared before editing: `gradle/libs.versions.toml`, a BOM (`platform(…)`), `buildSrc`, a convention plugin, or the build file.

## Audit

Gradle has **no built-in audit command**. Use the first option that applies:

1. **The project already has a scanner**, such as OWASP Dependency-Check: `./gradlew dependencyCheckAnalyze` (or `dependencyCheckAggregate` for multi-project builds). Its first run can be slow without an NVD API key.
2. **Lockfiles exist** (`gradle.lockfile`, one per subproject): `osv-scanner scan -L <path>/gradle.lockfile`.
3. **No lockfiles:** generate them temporarily with an init script kept outside the repo, so the build files stay untouched:

   ```kotlin
   // <tmp>/lock.init.gradle.kts
   allprojects {
       dependencyLocking { lockAllConfigurations() }
   }
   ```

   ```bash
   ./gradlew --init-script <tmp>/lock.init.gradle.kts dependencies --write-locks
   ```

   On a multi-project build, `dependencies` covers only the root project. Also run `:<subproject>:dependencies` for each subproject. Scan the resulting files, then delete every `gradle.lockfile` that was not there before.

* `osv-scanner` missing: ask before installing it. Without any scanner, report the target as **not audited**.
* `osv-scanner` exits 0 when clean, 1 with findings, 127 on error and 128 when it found no packages. **128 is not a clean result.**
* It does not read `build.gradle.kts`, so scanning a folder with no lockfile finds nothing.
* Lockfiles mix runtime, test and tooling dependencies. To see where one comes from:

  ```bash
  ./gradlew :<subproject>:dependencyInsight --dependency <group>:<name> --configuration runtimeClasspath
  ```

## Direct fix

Change the version where it is declared. If a BOM manages it (Spring Boot, Ktor, Jackson and so on), upgrade the BOM instead of overriding one member, because the BOM's versions are tested together.

## Transitive fix

1. Upgrade the parent or its BOM.
2. Otherwise add a dependency constraint in the subproject that resolves it, with the reason:

   ```kotlin
   dependencies {
       constraints {
           implementation("<group>:<name>:<secure-version>") {
               because("GHSA-xxxx-xxxx-xxxx: transitive via <parent>")
           }
       }
   }
   ```

A plain constraint means "at least this version", which is what a security fix needs. Avoid `strictly` and `resolutionStrategy.force`: they also block later upgrades. If something else already uses `strictly` to hold the old version, change that declaration.

## Verify

`./gradlew build` (compiles and runs all tests), then `dependencyInsight` to confirm the resolved version, then the same audit. If the project commits lockfiles, update only the affected modules:

```bash
./gradlew dependencies --update-locks <group>:<name>
```

## Gotchas

* Build plugins resolve separately, into `buildscript-gradle.lockfile`. Report those findings as build-time, and fix them by upgrading the plugin.
* If `gradle/verification-metadata.xml` exists, new versions need new checksums: `./gradlew --write-verification-metadata sha256 help`. Review the diff.
* Kotlin libraries can require a minimum Kotlin or JDK version. Check before a major upgrade.
* Android projects have one classpath per variant, such as `releaseRuntimeClasspath`, in place of `runtimeClasspath`.
