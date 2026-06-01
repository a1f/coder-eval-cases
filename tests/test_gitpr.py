from pathlib import Path

from harness.gitpr import materialize_local, parse_diff
from harness.types import FileStatus

_MODIFY_DIFF = """diff --git a/src/redis_lite/constants.py b/src/redis_lite/constants.py
--- a/src/redis_lite/constants.py
+++ b/src/redis_lite/constants.py
@@ -5,3 +5,5 @@
 DEFAULT_HOST: Final[str] = "127.0.0.1"
 DEFAULT_PORT: Final[int] = 6379
+
+MAX_KEYS: Final[int] = 10_000
 CRLF: Final[bytes] = b"\\r\\n"
"""

_ADD_DIFF = """diff --git a/src/redis_lite/new_mod.py b/src/redis_lite/new_mod.py
new file mode 100644
--- /dev/null
+++ b/src/redis_lite/new_mod.py
@@ -0,0 +1,2 @@
+x: int = 1
+y: int = 2
"""


def test_parse_modified_file_tracks_added_line_numbers() -> None:
    diff = parse_diff(diff_text=_MODIFY_DIFF)
    assert len(diff.files) == 1
    changed = diff.files[0]
    assert changed.path == "src/redis_lite/constants.py"
    assert changed.status is FileStatus.MODIFIED
    # The blank line is line 7, the constant is line 8 in the new file.
    assert changed.added_lines == (7, 8)
    assert changed.added_count == 2
    assert diff.added_total == 2


def test_parse_added_file_is_classified_added() -> None:
    diff = parse_diff(diff_text=_ADD_DIFF)
    changed = diff.files[0]
    assert changed.status is FileStatus.ADDED
    assert changed.path == "src/redis_lite/new_mod.py"
    assert changed.added_lines == (1, 2)


def test_path_prefix_is_stripped_to_fixture_relative() -> None:
    repo_diff = _MODIFY_DIFF.replace("src/redis_lite", "python/fixtures/redis/src/redis_lite")
    diff = parse_diff(diff_text=repo_diff, path_prefix="python/fixtures/redis/")
    assert diff.files[0].path == "src/redis_lite/constants.py"


def test_materialize_local_applies_diff_to_head_only(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture" / "src" / "redis_lite"
    fixture.mkdir(parents=True)
    (fixture / "constants.py").write_text(
        'DEFAULT_HOST: Final[str] = "127.0.0.1"\n'
        "DEFAULT_PORT: Final[int] = 6379\n"
        'CRLF: Final[bytes] = b"\\r\\n"\n'
    )
    diff_path = tmp_path / "change.diff"
    diff_path.write_text(_MODIFY_DIFF)

    snap = materialize_local(
        fixture_dir=tmp_path / "fixture",
        diff_path=diff_path,
        workdir=tmp_path / "work",
    )

    head_text = (snap.head_root / "src" / "redis_lite" / "constants.py").read_text()
    base_text = (snap.base_root / "src" / "redis_lite" / "constants.py").read_text()
    assert "MAX_KEYS" in head_text
    assert "MAX_KEYS" not in base_text
    assert snap.head_sha == "local"
