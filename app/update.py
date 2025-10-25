from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from typing import Any, Dict

import requests


class UpdateManager:
    def __init__(self, cfg: Dict[str, Any] | None = None) -> None:
        self.cfg = cfg or {}
        self.enabled = bool(self.cfg.get("enabled", True))
        self.method = str(self.cfg.get("method", "git")).lower()
        self.repo = str(self.cfg.get("repo", "")).strip()
        self.branch = str(self.cfg.get("branch", "main")).strip()
        # project root (one level above this file's directory)
        self.root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    def check_and_apply(self) -> Dict[str, Any]:
        if not self.enabled:
            return {"updated": False, "reason": "updates disabled"}
        if self.method == "git":
            return self._git_update()
        if self.method == "zip":
            return self._zip_update()
        return {"updated": False, "error": f"unknown update method: {self.method}"}

    def _git_update(self) -> Dict[str, Any]:
        git_dir = os.path.join(self.root, ".git")
        if not os.path.isdir(git_dir):
            return {"updated": False, "reason": "not a git repository"}
        try:
            # Try to preserve local config.yaml if tracked by marking skip-worktree
            cfg_path = os.path.join(self.root, "config.yaml")
            if os.path.exists(cfg_path):
                try:
                    # Check if tracked
                    tracked = subprocess.run(
                        ["git", "-C", self.root, "ls-files", "--error-unmatch", "config.yaml"],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    if tracked.returncode == 0:
                        # Untrack config.yaml so future pulls never touch it
                        subprocess.run(["git", "-C", self.root, "rm", "--cached", "config.yaml"], check=False)
                        subprocess.run(
                            ["git", "-C", self.root, "update-index", "--skip-worktree", "config.yaml"],
                            check=False,
                        )
                except Exception:
                    pass

            subprocess.run(["git", "-C", self.root, "fetch", "--tags", "--prune"], check=False)
            local = subprocess.check_output(["git", "-C", self.root, "rev-parse", "HEAD"], text=True).strip()
            upstream = subprocess.check_output(
                ["git", "-C", self.root, "rev-parse", f"origin/{self.branch}"], text=True
            ).strip()
            if local == upstream:
                return {"updated": False, "reason": "already up-to-date"}
            # Ensure correct branch and pull
            subprocess.run(["git", "-C", self.root, "checkout", self.branch], check=False)
            res = subprocess.run(
                ["git", "-C", self.root, "pull", "--ff-only"], check=False, capture_output=True, text=True
            )
            out = (res.stdout or "").strip() or (res.stderr or "").strip()
            # Verify again
            new_local = subprocess.check_output(["git", "-C", self.root, "rev-parse", "HEAD"], text=True).strip()
            updated = new_local != local and res.returncode == 0
            return {"updated": bool(updated), "method": "git", "output": out}
        except Exception as e:  # pragma: no cover
            return {"updated": False, "error": str(e)}

    def _zip_update(self) -> Dict[str, Any]:
        if not self.repo:
            return {"updated": False, "error": "repo not configured"}
        url = f"https://codeload.github.com/{self.repo}/zip/refs/heads/{self.branch}"
        tmpdir = tempfile.mkdtemp(prefix="wdm-update-")
        try:
            zip_path = os.path.join(tmpdir, "update.zip")
            with requests.get(url, timeout=30, stream=True) as resp:
                resp.raise_for_status()
                with open(zip_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
            extract_dir = os.path.join(tmpdir, "extracted")
            shutil.unpack_archive(zip_path, extract_dir)
            subdirs = [d for d in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, d))]
            if not subdirs:
                return {"updated": False, "error": "unexpected zip structure"}
            src = os.path.join(extract_dir, subdirs[0])

            def _ignore(dirpath: str, names: list[str]):
                ignored = {"venv", ".git", "__pycache__", ".pytest_cache"}
                if os.path.abspath(dirpath) == self.root and "config.yaml" in names:
                    ignored.add("config.yaml")
                return [n for n in names if n in ignored]

            for name in os.listdir(src):
                s = os.path.join(src, name)
                d = os.path.join(self.root, name)
                if os.path.isdir(s):
                    shutil.copytree(s, d, dirs_exist_ok=True, ignore=_ignore)
                else:
                    if name == "config.yaml":
                        continue
                    shutil.copy2(s, d)
            return {"updated": True, "method": "zip"}
        except Exception as e:  # pragma: no cover
            return {"updated": False, "error": str(e)}
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
