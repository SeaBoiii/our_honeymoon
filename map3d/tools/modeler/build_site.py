"""Cross-platform mirror of build_site.sh to assemble docs/ cleanly on Windows or POSIX."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"

SUMMARY = "https://claude.ai/artifact/U9TV22y5gkKzKZtULwJ8xp"
CODEX3D = "https://claude.ai/artifact/ByqvjSzbFcSGSWeyZomBoV"
CLAUDE3D = "https://claude.ai/artifact/Rt9SjT2ckTEaW6AEVvWGua"


def wrap(src: Path, dst: Path, prefix: str) -> None:
    body = src.read_text(encoding="utf-8")
    body = body.replace(CODEX3D + "#", prefix + "3d/#")
    body = body.replace(CODEX3D, prefix + "3d/")
    body = body.replace(CLAUDE3D + "#", prefix + "claude-cut/#")
    body = body.replace(CLAUDE3D, prefix + "claude-cut/")
    body = body.replace(SUMMARY, prefix)
    body = body.replace(' target="_blank" rel="noopener"', "")
    header = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        f'<link rel="icon" type="image/png" href="{prefix}atlas/icon-64.png">\n'
        f'<link rel="apple-touch-icon" href="{prefix}atlas/icon-180.png">\n'
        '<meta name="theme-color" content="#f5f6eb" media="(prefers-color-scheme: light)">\n'
        '<meta name="theme-color" content="#12211b" media="(prefers-color-scheme: dark)">\n'
        '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style>\n'
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(header + body + "\n</html>\n", encoding="utf-8")
    if "claude.ai/artifact" in dst.read_text(encoding="utf-8"):
        raise RuntimeError(f"Artifact link survived in {dst}")


def main() -> None:
    if DOCS.exists():
        shutil.rmtree(DOCS)
    (DOCS / "3d" / "web_assets").mkdir(parents=True, exist_ok=True)
    (DOCS / "claude-cut" / "web_assets").mkdir(parents=True, exist_ok=True)
    wrap(ROOT / "honeymoon.html", DOCS / "index.html", "")
    wrap(ROOT / "map3d" / "index.html", DOCS / "3d" / "index.html", "../")
    wrap(ROOT / "map3d-claude" / "index.html", DOCS / "claude-cut" / "index.html", "../")
    for src_dir, dst_dir in [
        (ROOT / "map3d" / "web_assets", DOCS / "3d" / "web_assets"),
        (ROOT / "map3d-claude" / "web_assets", DOCS / "claude-cut" / "web_assets"),
    ]:
        for f in src_dir.iterdir():
            if f.is_file():
                shutil.copy2(f, dst_dir / f.name)
    shutil.copytree(ROOT / "atlas", DOCS / "atlas")
    shutil.copytree(ROOT / "budget", DOCS / "budget")
    shutil.copytree(ROOT / "food", DOCS / "food")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    total_mb = sum(p.stat().st_size for p in DOCS.rglob("*") if p.is_file()) / (1024 * 1024)
    print(f"site built: {total_mb:.1f} MB")


if __name__ == "__main__":
    main()
