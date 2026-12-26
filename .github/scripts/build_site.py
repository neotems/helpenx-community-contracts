#!/usr/bin/env python3
"""Build the versioned HelpenX Community Contracts GitHub Pages site.

Each stable release tag (vX.Y.Z) is exported as an immutable directory at
/vX.Y.Z/. /latest/ and the site root mirror the latest stable release, so
existing $id URIs under https://contracts.helpenx.com/schemas/... resolve while
version-pinned consumers can use /vX.Y.Z/schemas/....
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any

STABLE_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
DEFAULT_BASE_URL = "https://contracts.helpenx.com"
REQUIRED_FILES = (
    "schemas/index.json",
    "publication-community.json",
    "SHA256SUMS",
    "README.md",
    "LICENSE",
)

STYLE = """
:root {
  color-scheme: light;
  --bg: #f6f7f9;
  --panel: #ffffff;
  --text: #1f2937;
  --muted: #5b6472;
  --border: #dfe4ea;
  --accent: #1f6feb;
  --accent-soft: #eaf2ff;
  --code-bg: #f1f4f8;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans SC", "PingFang SC", Helvetica, Arial, sans-serif;
  line-height: 1.6;
}
main { max-width: 960px; margin: 0 auto; padding: 48px 24px 64px; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
code {
  font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
  font-size: 0.9em;
  background: var(--code-bg);
  border-radius: 4px;
  padding: 1px 5px;
}
.crumb { color: var(--muted); font-size: 14px; margin: 0 0 28px; }
.crumb span { margin: 0 8px; }
.eyebrow {
  margin: 0 0 8px;
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
h1 { font-size: clamp(28px, 4vw, 40px); line-height: 1.2; margin: 0 0 12px; }
h1 span {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 0.55em;
  vertical-align: middle;
}
h2 { font-size: 18px; margin: 0; }
.lede { margin: 0; color: var(--muted); max-width: 720px; }
.actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 24px; }
.button {
  display: inline-flex;
  align-items: center;
  padding: 9px 16px;
  border-radius: 8px;
  background: var(--accent);
  color: #fff;
  font-weight: 600;
  border: 1px solid var(--accent);
}
.button:hover { text-decoration: none; opacity: 0.92; }
.button.secondary { background: var(--panel); color: var(--text); border-color: var(--border); }
.notice {
  margin: 28px 0 0;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 8px;
  background: var(--panel);
  color: var(--muted);
  font-size: 14px;
}
.notice strong { color: var(--text); }
.meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;
  margin: 28px 0 32px;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
}
.label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; }
.card strong, .card code { font-size: 15px; }
.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin: 32px 0 14px;
}
.section-head span { color: var(--muted); font-size: 14px; }
.links { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
.link-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
  color: var(--text);
}
.link-card:hover { border-color: var(--accent); text-decoration: none; }
.link-card span { color: var(--muted); font-size: 13px; }
.version-list { display: flex; flex-direction: column; gap: 12px; }
.version {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px 20px;
  padding: 16px 18px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
}
.version h3 { margin: 0 0 4px; font-size: 17px; }
.version p { margin: 0; color: var(--muted); font-size: 13px; }
.badge {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
}
.version-actions { display: flex; flex-wrap: wrap; gap: 12px; font-size: 13px; }
.note {
  margin: 32px 0 0;
  padding-top: 20px;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 13px;
}
"""


def _extract_tag(repo: Path, tag: str, dest: Path) -> None:
    archive = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "archive", "--format=tar", tag],
        cwd=repo,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as bundle:
        try:
            bundle.extractall(dest, filter="data")
        except TypeError:
            bundle.extractall(dest)


def _verify_checksums(dest: Path) -> None:
    checks = (dest / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in checks:
        if not line.strip():
            continue
        digest, relative = line.split("  ", 1)
        if relative.startswith("/") or ".." in Path(relative).parts:
            raise RuntimeError(f"unsafe checksum path: {relative}")
        path = dest / relative
        if not path.is_file():
            raise RuntimeError(f"missing checksummed file: {relative}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != digest:
            raise RuntimeError(f"checksum mismatch for: {relative}")


def _check_manifest(tag: str, dest: Path) -> dict[str, Any]:
    for relative in REQUIRED_FILES:
        if not (dest / relative).is_file():
            raise RuntimeError(f"{tag}: missing required file {relative}")
    manifest = json.loads((dest / "publication-community.json").read_text(encoding="utf-8"))
    version = tag[1:]
    if str(manifest.get("version")) != version:
        raise RuntimeError(f"{tag}: publication version {manifest.get('version')!r} does not match {version!r}")
    return manifest


def _write_archive(dest: Path, version: str) -> tuple[str, str]:
    archive_name = f"helpenx-community-contracts-{version}.zip"
    archive_path = dest / archive_name
    prefix = f"helpenx-community-contracts-{version}"
    files = sorted(
        (path for path in dest.rglob("*") if path.is_file() and path != archive_path),
        key=lambda path: path.relative_to(dest).as_posix(),
    )
    with zipfile.ZipFile(archive_path, "w") as archive:
        for path in files:
            relative = path.relative_to(dest).as_posix()
            entry = zipfile.ZipInfo(f"{prefix}/{relative}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.create_system = 3
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, path.read_bytes(), compresslevel=9)
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    return archive_name, digest


def _render_version_page(record: dict[str, Any], base_url: str) -> str:
    version = html.escape(record["version"])
    tag = html.escape(record["tag"])
    commit = html.escape(record["commit"])
    profiles = "、".join(
        f"<code>{html.escape(name)}</code>" for name in record["profiles"]
    ) or "—"
    base = html.escape(base_url)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HelpenX Community Contracts {version}</title>
  <style>{STYLE}</style>
</head>
<body>
<main>
  <p class="crumb"><a href="../">HelpenX Community Contracts</a><span>/</span><strong>v{version}</strong></p>
  <header>
    <p class="eyebrow">Community Contract Snapshot</p>
    <h1>HelpenX Community Contracts <span>v{version}</span></h1>
    <p class="lede">不可变契约快照，对应 tag <code>{tag}</code>。生产与可复现构建请锁定本版本路径。</p>
  </header>
  <section class="meta-grid">
    <div class="card"><span class="label">Profiles</span><span>{profiles}</span></div>
    <div class="card"><span class="label">Schemas</span><strong>{record["schema_count"]}</strong></div>
    <div class="card"><span class="label">Source commit</span><code>{commit}</code></div>
  </section>
  <section>
    <div class="section-head"><h2>入口</h2><span>版本 v{version}</span></div>
    <div class="links">
      <a class="link-card" href="schemas/index.json"><strong>schemas/index.json</strong><span>本版本 Schema 清单</span></a>
      <a class="link-card" href="{html.escape(record["archive"])}"><strong>{html.escape(record["archive"])}</strong><span>确定性契约包（含 LICENSE）</span></a>
      <a class="link-card" href="publication-community.json"><strong>publication-community.json</strong><span>发布清单与逐文件 SHA-256</span></a>
      <a class="link-card" href="SHA256SUMS"><strong>SHA256SUMS</strong><span>全部文件校验和</span></a>
      <a class="link-card" href="README.md"><strong>README.md</strong><span>发布视图说明</span></a>
      <a class="link-card" href="LICENSE"><strong>LICENSE</strong><span>Apache-2.0</span></a>
    </div>
  </section>
  <p class="note">固定版本 URL 示例：<code>{base}/v{version}/schemas/...</code>。Schema 的 <code>$id</code> 仍为不带版本的稳定标识；根路径 <code>/schemas/...</code> 与 <code>/latest/</code> 指向最新稳定版，仅作便捷入口。</p>
</main>
</body>
</html>
"""


def _render_root_page(records: list[dict[str, Any]], base_url: str) -> str:
    latest = records[-1]
    latest_version = html.escape(latest["version"])
    base = html.escape(base_url)
    newest_first = list(reversed(records))
    rows = []
    for record in newest_first:
        version = html.escape(record["version"])
        tag = html.escape(record["tag"])
        commit = html.escape(record["commit"][:12])
        profiles = "、".join(record["profiles"]) or "—"
        badge = '<span class="badge">latest</span>' if record["version"] == latest["version"] else ""
        rows.append(
            f"""      <article class="version">
        <div>
          <h3><a href="{tag}/">v{version}</a>{badge}</h3>
          <p>{record["schema_count"]} schemas · profiles: {html.escape(profiles)} · commit <code>{commit}</code></p>
        </div>
        <div class="version-actions">
          <a href="{tag}/schemas/index.json">Schema 清单</a>
          <a href="{tag}/{html.escape(record['archive'])}">契约包</a>
          <a href="{tag}/publication-community.json">发布清单</a>
          <a href="{tag}/SHA256SUMS">SHA256SUMS</a>
        </div>
      </article>"""
        )
    version_rows = "\n".join(rows)
    count = len(records)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HelpenX Community Contracts</title>
  <style>{STYLE}</style>
</head>
<body>
<main>
  <header>
    <p class="eyebrow">HelpenX Shared Contracts · Community View</p>
    <h1>HelpenX Community Contracts</h1>
    <p class="lede">HelpenX 共享契约的 Community 发布视图（JSON Schema 2020-12），按稳定版本提供不可变 HTTPS 快照，供开源组件与外部工具直接读取。</p>
    <div class="actions">
      <a class="button" href="latest/">浏览最新版本 v{latest_version}</a>
      <a class="button secondary" href="versions.json">versions.json</a>
    </div>
  </header>
  <p class="notice"><strong>使用方式：</strong>生产与可复现构建请锁定版本路径 <code>{base}/vX.Y.Z/...</code>。根路径 <code>/schemas/...</code> 与 <code>/latest/</code> 指向最新稳定版，用于解析 Schema 既有 <code>$id</code>（<code>https://contracts.helpenx.com/schemas/...</code>）和便捷访问。</p>
  <section>
    <div class="section-head"><h2>版本</h2><span>共 {count} 个稳定版本</span></div>
    <div class="version-list">
{version_rows}
    </div>
  </section>
  <p class="note">本页面由公开契约仓库 CI 从各 <code>vX.Y.Z</code> tag 构建；契约版本遵循语义化版本，破坏性变更使用新的大版本目录并提供迁移指南。</p>
</main>
</body>
</html>
"""


def build_site(repo: Path, output: Path, base_url: str) -> list[dict[str, Any]]:
    repo = repo.resolve()
    output = output.resolve()
    base_url = base_url.rstrip("/")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    raw_tags = subprocess.check_output(
        ["git", "tag", "--list", "v*"], cwd=repo, text=True
    ).splitlines()
    versions: list[tuple[tuple[int, int, int], str]] = []
    for tag in raw_tags:
        match = STABLE_TAG.fullmatch(tag)
        if match:
            versions.append((tuple(int(part) for part in match.groups()), tag))
    versions.sort(key=lambda item: item[0])
    if not versions:
        raise RuntimeError("no stable vX.Y.Z tags found; refusing to publish an empty site")

    records: list[dict[str, Any]] = []
    for _, tag in versions:
        version = tag[1:]
        dest = output / tag
        dest.mkdir(parents=True)
        _extract_tag(repo, tag, dest)
        _verify_checksums(dest)
        manifest = _check_manifest(tag, dest)
        archive_name, archive_sha256 = _write_archive(dest, version)
        record = {
            "version": version,
            "tag": tag,
            "commit": str(manifest.get("commit", "")),
            "profiles": list(manifest.get("profiles", [])),
            "schema_count": int(manifest.get("schema_count", 0)),
            "archive": archive_name,
            "archive_sha256": archive_sha256,
        }
        (dest / "index.html").write_text(
            _render_version_page(record, base_url), encoding="utf-8", newline="\n"
        )
        records.append(record)

    latest = records[-1]
    latest_dir = output / latest["tag"]
    shutil.copytree(latest_dir, output / "latest")

    for item in latest_dir.iterdir():
        target = output / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        elif item.name != "index.html":
            shutil.copy2(item, target)

    (output / "index.html").write_text(
        _render_root_page(records, base_url), encoding="utf-8", newline="\n"
    )
    versions_document = {
        "site": base_url,
        "latest": latest["version"],
        "versions": [
            {
                "version": record["version"],
                "tag": record["tag"],
                "url": f"{base_url}/{record['tag']}/",
                "schemas_index": f"{base_url}/{record['tag']}/schemas/index.json",
                "manifest": f"{base_url}/{record['tag']}/publication-community.json",
                "checksums": f"{base_url}/{record['tag']}/SHA256SUMS",
                "archive": f"{base_url}/{record['tag']}/{record['archive']}",
                "archive_sha256": record["archive_sha256"],
                "schema_count": record["schema_count"],
                "profiles": record["profiles"],
                "commit": record["commit"],
            }
            for record in reversed(records)
        ],
    }
    (output / "versions.json").write_text(
        json.dumps(versions_document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output / ".nojekyll").write_text("", encoding="utf-8")
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."), help="Git repository containing version tags.")
    parser.add_argument("--output", type=Path, default=Path("_site"), help="Directory that receives the static site.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Public site base URL without trailing slash.")
    args = parser.parse_args()

    print("HelpenX Community Contracts Pages Build")
    print("---------------------------------------")
    try:
        records = build_site(args.repo, args.output, args.base_url)
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    for record in records:
        print(f"[PASS] {record['tag']}: {record['schema_count']} schemas, commit {record['commit'][:12]}")
    print(f"[PASS] Latest: {records[-1]['tag']}")
    print(f"[PASS] Output: {args.output.resolve()}")
    print("Pages site build completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
