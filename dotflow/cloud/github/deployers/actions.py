"""GitHub Actions deployment."""

from __future__ import annotations

import os
from fnmatch import fnmatch
from pathlib import Path

from rich import print  # type: ignore

from dotflow.cloud.core import Deployer
from dotflow.cloud.github.constants import PYGITHUB_NOT_FOUND, TOKEN_NOT_FOUND
from dotflow.settings import Settings as settings

SECRET_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "id_rsa*",
    "id_ed25519*",
    "credentials.json",
    "service-account*.json",
    ".npmrc",
    ".pypirc",
    ".netrc",
)


class ActionsDeployer(Deployer):
    """Deploy dotflow pipeline to GitHub Actions."""

    def __init__(self, token: str = None):
        try:
            from github import Github, GithubException
        except ImportError as err:
            raise SystemExit(PYGITHUB_NOT_FOUND) from err

        self._token = token or os.environ.get("GITHUB_TOKEN")
        if not self._token:
            raise SystemExit(TOKEN_NOT_FOUND)

        self._github = Github(self._token)
        self._GithubException = GithubException
        self._user = self._github.get_user()

    @staticmethod
    def _sanitize_name(name: str) -> str:
        return name.replace("_", "-").lower()

    def deploy(self, name: str, **kwargs) -> None:
        """Create repo and push all project files."""
        name = self._sanitize_name(name)
        print(settings.INFO_ALERT, f"Deploying to GitHub Actions '{name}'...")

        repo = self._create_or_get_repo(name)

        if not repo.private:
            raise SystemExit(
                f"Repository '{name}' is public. "
                "Make it private or choose another project name."
            )

        self._push_files(repo)

        print(f"  {settings.STEP_ICON} Repository: {repo.html_url}")
        print(f"  {settings.STEP_ICON} Actions: {repo.html_url}/actions")
        print(settings.INFO_ALERT, "Done.")

    def _create_or_get_repo(self, name: str):
        """Create repo or get existing."""
        try:
            repo = self._user.get_repo(name)
            print(f"  {settings.STEP_ICON} Using existing repo '{name}'")
            return repo
        except self._GithubException:
            pass

        print(f"  {settings.STEP_ICON} Creating repo '{name}'...")
        return self._user.create_repo(
            name=name,
            private=True,
            auto_init=False,
        )

    def _push_files(self, repo):
        """Push all project files to the repo."""
        print(f"  {settings.STEP_ICON} Pushing files...")

        project_dir = Path.cwd()
        tracked = self._get_tracked_files(project_dir)
        count = 0

        for relative in tracked:
            filepath = project_dir / relative

            if self._is_secret_file(relative):
                print(f"  {settings.STEP_ICON} Skipped (secret): {relative}")
                continue

            try:
                content = filepath.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue

            self._create_or_update_file(repo, relative, content)
            count += 1

        print(f"  {settings.STEP_ICON} Pushed {count} files")

    @staticmethod
    def _is_secret_file(relative: str) -> bool:
        name = Path(relative).name.lower()

        if name in (".env.example", ".env.sample", ".env.template"):
            return False

        return any(fnmatch(name, pattern) for pattern in SECRET_PATTERNS)

    def _get_tracked_files(self, project_dir: Path) -> list[str]:
        """Get files that git would track, respecting .gitignore."""
        from git import Repo

        repo = Repo(project_dir)
        tracked = set(repo.git.ls_files("--cached").splitlines())
        untracked = set(
            repo.git.ls_files("--others", "--exclude-standard").splitlines()
        )
        return sorted(tracked | untracked)

    def _create_or_update_file(self, repo, path: str, content: str):
        """Create or update a single file in the repo."""
        try:
            existing = repo.get_contents(path)
            repo.update_file(
                path=path,
                message=f"update {path}",
                content=content,
                sha=existing.sha,
            )
        except self._GithubException:
            repo.create_file(
                path=path,
                message=f"add {path}",
                content=content,
            )
