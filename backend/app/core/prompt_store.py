"""Version history for prompt files: a git repository whose work tree is the prompts folder.

Kept separate from the project repository and never pushed. Every admin or manager edit is a
commit authored by "admin" or "manager", so changes can be compared and reverted.
"""

import asyncio
import fcntl
import hashlib
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO

PROMPT_NAME_PATTERN = re.compile(r"^[a-z_]+\.md$")
AUTHOR_EMAILS = {"admin": "admin@foodics.local", "manager": "manager@foodics.local"}


class PromptStoreError(Exception):
    pass


class PromptChanged(PromptStoreError):
    """The prompt was edited (by the admin) after it was read."""


@dataclass(frozen=True)
class PromptCommit:
    sha: str
    author: str
    committed_at: str
    message: str


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class PromptStore:
    def __init__(self, prompts_dir: Path, history_dir: Path) -> None:
        self._prompts_dir = prompts_dir
        self._git_dir = history_dir / "prompts.git"
        self._lock_path = history_dir / "prompts.lock"
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def _locked(self) -> AsyncIterator[None]:
        """One writer at a time across every process sharing the history volume."""
        async with self._lock:
            handle = await asyncio.to_thread(self._acquire_file_lock)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
                handle.close()

    def _acquire_file_lock(self) -> IO[str]:
        handle = self._lock_path.open("w")
        fcntl.flock(handle, fcntl.LOCK_EX)
        return handle

    async def _git(self, *args: str, author: str | None = None) -> str:
        command = ["git", "-c", "safe.directory=*", f"--git-dir={self._git_dir}", f"--work-tree={self._prompts_dir}"]
        if author:
            command += ["-c", f"user.name={author}", "-c", f"user.email={AUTHOR_EMAILS[author]}"]
        process = await asyncio.create_subprocess_exec(
            *command, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise PromptStoreError(stderr.decode(errors="replace").strip() or "git failed")
        return stdout.decode()

    def _path(self, name: str) -> Path:
        if not PROMPT_NAME_PATTERN.fullmatch(name):
            raise PromptStoreError("invalid prompt name")
        return self._prompts_dir / name

    async def ensure_initialized(self) -> None:
        async with self._locked():
            if not self._git_dir.exists():
                await self._git("init", "--quiet", "--initial-branch=main")
                await self._git("config", "core.bare", "false")
            await self._git("add", "--all", "*.md")
            status = await self._git("status", "--porcelain")
            if status.strip():
                await self._git("commit", "--quiet", "-m", "Record prompt files", author="admin")

    def list_names(self) -> list[str]:
        return sorted(path.name for path in self._prompts_dir.glob("*.md"))

    def read(self, name: str) -> str | None:
        path = self._path(name)
        return path.read_text(encoding="utf-8") if path.is_file() else None

    async def write(
        self, name: str, content: str, author: str, message: str, expected_hash: str | None = None
    ) -> str:
        """expected_hash makes the write conditional: it fails if the file changed since it was read."""
        async with self._locked():
            path = self._path(name)
            if expected_hash is not None:
                current = path.read_text(encoding="utf-8") if path.is_file() else ""
                if content_hash(current) != expected_hash:
                    raise PromptChanged(name)
            path.write_text(content, encoding="utf-8")
            await self._git("add", name)
            if not (await self._git("status", "--porcelain", "--", name)).strip():
                return (await self._git("rev-parse", "HEAD")).strip()
            await self._git("commit", "--quiet", "-m", message, "--", name, author=author)
            return (await self._git("rev-parse", "HEAD")).strip()

    async def revert(self, sha: str, author: str, message: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{7,40}", sha):
            raise PromptStoreError("invalid commit id")
        async with self._locked():
            await self._git("revert", "--no-edit", "--no-commit", sha)
            await self._git("commit", "--quiet", "-m", message, author=author)
            return (await self._git("rev-parse", "HEAD")).strip()

    async def history(self, name: str, limit: int = 30) -> list[PromptCommit]:
        output = await self._git("log", f"-n{limit}", "--format=%H%x1f%an%x1f%cI%x1f%s", "--", self._path(name).name)
        commits = []
        for line in output.splitlines():
            sha, author, committed_at, message = line.split("\x1f", 3)
            commits.append(PromptCommit(sha=sha, author=author, committed_at=committed_at, message=message))
        return commits
