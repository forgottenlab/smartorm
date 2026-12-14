<h1 align="center">SmartORM</h1>

<p align="center">Opt-in, annotation-driven enhancements for Spring Boot and MyBatis-Plus.</p>

<p align="center">🌐 <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<p align="center">
  <a href="pom.xml"><img src="https://img.shields.io/badge/Java-17%20target-b95413?style=flat-square&amp;labelColor=555555" alt="Java 17 compilation target"></a>
  <a href="pom.xml"><img src="https://img.shields.io/badge/Spring%20Boot-3.5.5%20build-4b7f2a?style=flat-square&amp;labelColor=555555" alt="Spring Boot 3.5.5 build dependency"></a>
  <a href="smartorm/pom.xml"><img src="https://img.shields.io/badge/MyBatis--Plus-3.5.14%20build-456e91?style=flat-square&amp;labelColor=555555" alt="MyBatis-Plus 3.5.14 build dependency"></a>
  <a href="https://github.com/forgottenlab/smartorm/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/forgottenlab/smartorm/test.yml?branch=main&amp;style=flat-square&amp;label=Tests" alt="Tests workflow status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-456e91?style=flat-square&amp;labelColor=555555" alt="Apache 2.0 license"></a>
</p>

## ✨ Why SmartORM?

SmartORM is an opt-in, annotation-driven enhancement library for MyBatis-Plus applications built with Spring Boot.

It removes repetitive, fixed-shape Mapper code while preserving the MyBatis-Plus programming model and its escape hatches. Adoption is incremental: choose one Mapper and one method, keep existing paths beside it, and roll back without redesigning the application.

> [!NOTE]
> The [changelog](CHANGELOG.md) records the verified 2.0.x foundation. The current [Maven build](pom.xml) uses `2.1.0-SNAPSHOT`. Follow [Getting Started](docs/getting-started.md) to install core and the Starter from source. Check the [release history](https://github.com/forgottenlab/smartorm/releases) for GitHub publications.

## 🚀 What It Provides

| Capability | Status | Current behavior |
|---|---|---|
| Annotation-driven&nbsp;CRUD | ✅&nbsp;Available | `@SmartSelect`, `@SmartInsert`, `@SmartUpdate`, and `@SmartDelete` opt in per Mapper method |
| Pagination | ✅&nbsp;Available | `@SmartPage` and `PageResult`; the application registers the MyBatis-Plus pagination interceptor |
| DTO&nbsp;/&nbsp;`Map`&nbsp;mapping | ✅&nbsp;Available | Query result inference supports entity, `Map`, DTO/VO, and single-result paths |
| Native&nbsp;SQL&nbsp;path | ✅&nbsp;Available | Rendered SQL keeps placeholder order aligned with its compact bound-parameter list |
| Fixed&nbsp;JOIN&nbsp;declarations | ✅&nbsp;Available | `@SmartJoin` supports explicit or convention-inferred `ON`; the current implementation is MPJ-based |
| Mutation&nbsp;safety | ✅&nbsp;Available | Smart update/delete operations without an effective `WHERE` are blocked by default |
| Lifecycle&nbsp;hooks | ✅&nbsp;Available | `beforeSmartOperation`, `afterSmartOperation`, and `onSmartException` |
| Spring&nbsp;Boot&nbsp;Starter | 🧪&nbsp;Snapshot | `smartorm-spring-boot-starter:2.1.0-SNAPSHOT` is implemented and remotely verified; it registers its single internal Mapper while preserving application-owned MyBatis infrastructure and business Mapper scanning. It has not yet been published to Maven Central as a stable release. |

`@SmartQuery` is an inactive placeholder, not a supported execution entry point.

## 🎯 When to Use It

| Good fit | Consider alternatives |
|---|---|
| Spring Boot applications already using MyBatis-Plus; projects with fixed CRUD, deterministic pagination, DTO / `Map` projections, fixed JOINs, or repeated Mapper template SQL; teams that want gradual, reversible SmartORM adoption. | Non-Spring or reactive applications; highly dynamic or database-specific SQL; stored procedures; mature complex XML / Provider SQL with no clear maintenance pain; projects that require a fully verified multi-database dialect layer in the current version. |

## 🚫 What It Does Not Replace

> [!IMPORTANT]
> SmartORM does not replace MyBatis, MyBatis-Plus, `BaseMapper`, Wrapper, XML, Provider SQL, or MyBatis-Plus-Join. Despite its name, it is not a full ORM replacement; keep existing paths whenever they are clearer or more capable.

## ⚡ 30-Second Example

SmartORM keeps MyBatis-Plus entity metadata and adds an opt-in annotation to the Mapper method:

```java
@TableName("user")
class User {
    @TableId(type = IdType.AUTO)
    private Long id;

    @TableField("user_name")
    private String userName;

    private Integer status;
    // getters and setters
}

public interface UserMapper extends SmartMapper<User> {

    @SmartSelect(
            fields = {"id", "user_name", "status"},
            where = "status = #{0}",
            orderBy = "id"
    )
    List<User> findByStatus(Integer status);
}

List<User> activeUsers = userMapper.findByStatus(1);
```

`#{0}` refers to the first Java method argument. Unannotated methods continue to use normal MyBatis-Plus, Wrapper, XML, or Provider behavior. See [Getting Started](docs/getting-started.md) for the current Starter and Mapper-scan requirements.

## 📦 Installation

Maven Central publication is not available yet. After cloning and validating the repository, install the current reactor into your local Maven repository:

```powershell
mvn -DskipTests install
```

Then a local Spring Boot consumer can use the development Starter coordinates:

```xml
<dependency>
    <groupId>io.github.forgottenlab</groupId>
    <artifactId>smartorm-spring-boot-starter</artifactId>
    <version>2.1.0-SNAPSHOT</version>
</dependency>
```

The Starter uses Spring Boot's `AutoConfiguration.imports` discovery and does not require application component scanning for SmartORM runtime components. It precisely registers its internal `SmartNativeMapper`; applications scan only their own Mapper packages or keep MyBatis Boot's default discovery. The Starter reuses an unambiguous application `SqlSessionTemplate` or `SqlSessionFactory` and never creates a `DataSource`, session infrastructure, transaction manager, or global Mapper scanner. Existing explicit/legacy Native Mapper registration is reused for migration; missing or ambiguous session infrastructure backs off conservatively.

Run the test gates separately before relying on `-DskipTests`; the command above only installs an already-validated local build. Applications that intentionally keep the manual integration path can depend on `io.github.forgottenlab:smartorm:2.1.0-SNAPSHOT` instead. The core artifact remains an ordinary library JAR. Demo classes, `application.yaml`, and demo SQL are excluded. MyBatis-Plus-Join remains transitive because it is exposed by `SmartMapper`; JSqlParser, Spring Web, and MySQL Connector/J retain the dependency boundaries documented in [Compatibility](docs/compatibility.md).

## 🛡️ Safe by Default

> [!WARNING]
> Full-table SmartORM updates and deletes are blocked by default. Native/JOIN runtime scalar values use ordered parameter bindings, while non-JOIN `@SmartSelect` and the shared `@SmartPage` / `@SmartDelete` WHERE path keep runtime values in MyBatis-Plus Wrapper parameter state. SQL structure remains developer-authored metadata. An intentional full-table operation requires method-level `allowFullTable = true`; there is no global switch that disables this guard.

The opt-in bypasses only the missing-effective-`WHERE` refusal. It does not add authorization, transactions, rollback, input validation, or database protection. SmartORM does not claim universal SQL-injection prevention; keep structural fragments static and review the exact [Safety](docs/safety.md) boundary, including the separate current `@SmartUpdate` expression path.

## 🧪 Verified Testing

| Layer | Scope | Evidence |
|---|---|---|
| Database-independent regressions | Non-JOIN Wrapper binding, Native SQL rendering/binding, and mutation safety | Current parameter-binding preflight: 35/35 passed |
| Starter context regressions | Internal Mapper registration, default/explicit application scans, compatibility, session selection, backoff | Current hardening: 21/21 passed without a database |
| External Starter consumer | Isolated local Maven repository, real `@EnableAutoConfiguration`, default business Mapper discovery, no internal-package reference | 1/1 passed online, then 1/1 offline |
| Historical MySQL double-run | Two independently created `mysql:9.4.0` volumes | 2026-07-20: 46/46 twice, followed by cleanup |
| Historical random-order probe | Fixed seed `20260720` | 2026-07-20: 46/46, followed by cleanup |
| Current parameter-binding MySQL preflight | Fresh `smartorm-parameter-binding` Compose project | 2026-09-16: 47/47; real `BoundSql` mappings verified; residue 0/0/0 |
| Historical MySQL release preflight | Fresh `smartorm-release-preflight` Compose project | 2026-08-12: 46/46; 0 failures/errors/skips; residue 0/0/0 |
| Starter hardening MySQL regression | Fresh `smartorm-starter-mapper-hardening` Compose project | 2026-08-13: 46/46; cleanup residue 0/0/0 |
| Parameter-binding merge checkpoint CI | JDK 17, core 35, Starter 21, MySQL 47, package, reports, cleanup | Checkpoint SHA `093318aa`: exact `push/main` run `35074543269` passed; Surefire artifact `10437496726`; Compose container, volume, and network were removed |

Compilation, package, and artifact checks are also part of the local release preflight. The parameter-binding merge checkpoint workflow remotely verified the 35/21/47 test split at SHA `093318aa`; historical runs remain evidence for earlier checkpoints. See [Testing](docs/testing.md).

## 🧱 Architecture at a Glance

```text
Annotated Mapper method
  -> Aspect
  -> Handler
  -> Resolver / Meta
  -> Wrapper Builder or SQL Renderer
  -> Executor
  -> MyBatis-Plus / MyBatis
```

SmartORM now uses a parent reactor with `smartorm` and the combined `smartorm-spring-boot-starter` child modules. The core module retains the existing public coordinates and source packages; demo sources remain inside core but are excluded from release-shaped artifacts. The optional JOIN-module split remains future major-version work. See [Architecture](docs/architecture.md).

## 📚 Documentation

Use the [documentation index](docs/README.md) for setup, migration, architecture, safety and verification. See the [changelog](CHANGELOG.md) for versioned changes.

[DeepWiki](https://deepwiki.com/forgottenlab/smartorm) is an external AI-assisted knowledge entry. The project source and formal documentation remain authoritative.

## 🗺️ Roadmap

The 2.1.x development line now contains the minimal consumer-tested Starter foundation. Configuration metadata, validation, diagnostics, API-usability work, and any deeper physical split remain separately gated roadmap items rather than delivered APIs or release promises. See the [Roadmap](docs/roadmap.md).

## 🤝 Contributing and Feedback

Focused issues and pull requests are welcome. Please include the compatibility point, a minimal reproducer, and the smallest relevant test. Keep public API, safety, migration, and bilingual documentation implications explicit; contribution and security policies remain release follow-up work.

## 📜 License

SmartORM is licensed under the [Apache License 2.0](LICENSE). Current development-line verification does not imply a release, tag, Maven Central publication, or GitHub Release.
