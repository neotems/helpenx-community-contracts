# HelpenX Community Contracts

> 本仓库由 CI 自动生成，禁止人工修改；直接向本仓库提交的内容会在下次同步时被覆盖。

HelpenX Shared Contracts 面向开源组件的 JSON Schema 发布视图，采用 JSON Schema 2020-12。

| 项 | 值 |
| :--- | :--- |
| 契约版本 | `0.4.0` |
| 社区 Profile | `neoflow`、`neotask`、`penshot` |
| Schema 数量 | 108 |
| 权威源提交 | `5e7da103c1ac3b8a31f683064373b308ae0e5e64` |

## 目录结构

| 路径 | 说明 |
| :--- | :--- |
| `schemas/` | Community 视图内的 JSON Schema 文件 |
| `schemas/index.json` | 本视图的 Schema 清单（相对路径，已排序） |
| `profiles/` | 消费者契约画像，声明各自依赖的 Schema |
| `publication-community.json` | 发布清单：版本、提交、Profile 与每个文件的 SHA-256 |
| `SHA256SUMS` | 全部文件的校验和 |

## 在线访问

- 版本化站点：`https://contracts.helpenx.com/`
- 当前版本目录：`https://contracts.helpenx.com/v0.4.0/`
- 固定版本文件形如 `https://contracts.helpenx.com/v0.4.0/schemas/...`；`/latest/` 与根路径 `/schemas/...` 指向最新稳定版，用于解析既有 Schema `$id`，生产构建请锁定 `/vX.Y.Z/`。

## 消费方式

- 锁定 commit 或 Release tag，不要跟踪 `main`。
- Schema 的 `$id` 是稳定标识；`$ref` 为相对引用，按仓库文件路径解析。
- 实现方应将 Schema 内置或打包，不依赖运行时从网络获取。
- 版本与兼容性遵循语义化版本：MAJOR 破坏性变更使用新的大版本目录并附迁移指南。
- 未包含在本仓库的规范文档与实现不在 Apache-2.0 授权范围内。

## 许可

本仓库中的契约制品以 Apache-2.0 发布。权威源仓库及其未包含在本仓库的内容仍为 Proprietary。
