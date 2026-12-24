"""Проверки конфигурации сборки: ключ подписи и инструменты AppImage.

Это не тест кода, а страховка от тихого отката двух правил безопасности CI.

Запуск: python -m pytest tests/test_ci_config.py -v
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
APPIMAGE_SCRIPT = (ROOT / "scripts" / "build-appimage.sh").read_text(encoding="utf-8")


def _steps_using_the_signing_key():
    """Шаги workflow (текст от «- name:» до следующего шага), которым передан
    секрет MINISIGN_KEY."""
    steps = re.split(r"\n(?=\s+- (?:name|uses):)", WORKFLOW)
    return [s for s in steps if "secrets.MINISIGN_KEY" in s]


class TestSigningKey:
    def test_key_is_used_somewhere(self):
        assert len(_steps_using_the_signing_key()) == 3  # Linux, Windows, macOS

    def test_key_never_reaches_pull_request_builds(self):
        # Джобы сборки идут и на PR; шаг с ключом — только на теге (либо вся
        # джоба только на теге, как у macOS).
        jobs = re.split(r"\n(?=  [a-z-]+:\n)", WORKFLOW)
        for job in jobs:
            if "secrets.MINISIGN_KEY" not in job:
                continue
            job_is_tag_only = bool(re.search(
                r"\n    if: startsWith\(github\.ref, 'refs/tags/v'\)\n", job))
            for step in re.split(r"\n(?=\s+- (?:name|uses):)", job):
                if "secrets.MINISIGN_KEY" not in step:
                    continue
                step_is_tag_only = "if: startsWith(github.ref, 'refs/tags/v')" in step
                assert job_is_tag_only or step_is_tag_only, step[:200]


class TestAppImageTools:
    def test_nothing_is_taken_from_a_floating_release(self):
        code = "\n".join(line for line in APPIMAGE_SCRIPT.splitlines() if not line.lstrip().startswith("#"))
        assert "/continuous/" not in code

    def test_both_downloads_are_hash_checked(self):
        hashes = re.findall(r'_SHA256="([0-9a-f]{64})"', APPIMAGE_SCRIPT)
        assert len(hashes) == 2 and len(set(hashes)) == 2
        assert APPIMAGE_SCRIPT.count("fetch_verified \\\n") == 2
        assert "sha256sum -c" in APPIMAGE_SCRIPT

    def test_runtime_is_not_fetched_by_the_tool_itself(self):
        assert '--runtime-file "$RUNTIME"' in APPIMAGE_SCRIPT
