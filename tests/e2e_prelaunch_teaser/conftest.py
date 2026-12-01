"""Pytest configuration, programmatic tier markers, and dual-mode (--self-test / live) fixtures."""

from __future__ import annotations

import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

from dataclasses import dataclass
from pathlib import Path
import shutil
from typing import Any, Callable, Iterator

import pytest

from .helpers import (
    CANONICAL_OUT_ROOT,
    PostizReadOnlyClient,
    load_voice_profile,
    resolve_live_postiz_api_key,
)
from .self_test_factory import (
    MockPostizServer,
    build_negative_and_boundary_media_suite,
    build_synthetic_positive_tree,
)


def pytest_configure(config: pytest.Config) -> None:
    """Register tier1..tier5 markers programmatically without modifying workspace pytest.ini."""
    config.addinivalue_line("markers", "tier1: Category-partition positive feature coverage tests")
    config.addinivalue_line("markers", "tier2: Boundary value analysis and negative fault-injection tests")
    config.addinivalue_line("markers", "tier3: Pairwise cross-feature interaction tests")
    config.addinivalue_line("markers", "tier4: End-to-end realistic acceptance workload scenarios")
    config.addinivalue_line("markers", "tier5: White-box adversarial coverage hardening tests")


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("e2e_prelaunch_teaser")
    group.addoption(
        "--self-test",
        action="store_true",
        default=(os.environ.get("E2E_SELF_TEST", "0") == "1"),
        help="Run against isolated synthetic fixtures and loopback MockPostizServer.",
    )
    group.addoption(
        "--output-root",
        action="store",
        default=os.environ.get("E2E_OUTPUT_ROOT", str(CANONICAL_OUT_ROOT)),
        help="Target teaser output directory for live mode verification.",
    )
    group.addoption(
        "--postiz-url",
        action="store",
        default=os.environ.get("E2E_POSTIZ_URL", "http://localhost:4007"),
        help="Base URL for self-hosted Postiz read-only inspection.",
    )


@dataclass(frozen=True)
class E2EEnvironment:
    output_root: Path
    postiz: PostizReadOnlyClient
    is_self_test: bool
    voice_profile: dict[str, Any]
    mock_server: MockPostizServer | None = None


@pytest.fixture(scope="session")
def e2e_env(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Iterator[E2EEnvironment]:
    """Provide the opaque-box E2E target environment (--self-test synthetic or live M5)."""
    is_self_test = bool(request.config.getoption("--self-test"))
    vp = load_voice_profile()
    dl_tmp = tmp_path_factory.mktemp("postiz_dl_cache")

    if is_self_test:
        synth_root = tmp_path_factory.mktemp("e2e_selftest_prod")
        expected_mp4 = synth_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
        server = MockPostizServer(expected_mp4)
        server.start()
        try:
            build_synthetic_positive_tree(synth_root, postiz_base_url=server.base_url)
            client = server.make_client(temp_download_dir=dl_tmp)
            yield E2EEnvironment(
                output_root=synth_root,
                postiz=client,
                is_self_test=True,
                voice_profile=vp,
                mock_server=server,
            )
        finally:
            server.stop()
    else:
        out_root = Path(str(request.config.getoption("--output-root"))).resolve()
        postiz_url = str(request.config.getoption("--postiz-url")).rstrip("/")
        api_key = resolve_live_postiz_api_key()
        client = PostizReadOnlyClient(
            base_url=postiz_url,
            api_key=api_key,
            temp_download_dir=dl_tmp,
        )
        yield E2EEnvironment(
            output_root=out_root,
            postiz=client,
            is_self_test=False,
            voice_profile=vp,
            mock_server=None,
        )


@pytest.fixture(scope="session")
def fault_baseline_root(
    e2e_env: E2EEnvironment, tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Provide an isolated synthetic baseline root so Tier 2 & S9 execute with 0 skips in ALL modes."""
    if e2e_env.is_self_test:
        return e2e_env.output_root
    baseline = tmp_path_factory.mktemp("fault_baseline")
    build_synthetic_positive_tree(baseline, postiz_base_url="http://127.0.0.1:4007")
    return baseline


@pytest.fixture(scope="session")
def negative_media(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Build negative fault-injection and exact-boundary audio/video media fixtures once per session."""
    neg_dir = tmp_path_factory.mktemp("negative_media_suite")
    return build_negative_and_boundary_media_suite(neg_dir)


@pytest.fixture
def clone_baseline(
    fault_baseline_root: Path, tmp_path: Path
) -> Callable[[list[str] | None], Path]:
    """Copy either specific stage folders or the full baseline tree into an isolated per-test tmp_path."""
    counter = {"idx": 0}

    def _cloner(subdirs: list[str] | None = None) -> Path:
        counter["idx"] += 1
        dst = tmp_path / f"sandbox_{counter['idx']}"
        if subdirs is None:
            shutil.copytree(fault_baseline_root, dst)
            return dst
        dst.mkdir(parents=True, exist_ok=True)
        for sd in subdirs:
            src_sd = fault_baseline_root / sd
            if src_sd.exists():
                shutil.copytree(src_sd, dst / sd)
        return dst

    return _cloner
