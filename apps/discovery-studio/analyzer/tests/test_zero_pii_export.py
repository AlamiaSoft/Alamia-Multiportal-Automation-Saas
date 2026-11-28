"""Zero-PII regression tests for Discovery Studio exports and committed research artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from pii_scanner import scan_for_pii

REPO_ROOT = Path(__file__).resolve().parents[4]


def run_tests() -> int:
    # 1. Clean canonical fixture passes with 0 leaks
    valid_pkg = json.loads((REPO_ROOT / "packages" / "contracts" / "fixtures" / "discovery-package.valid.sample.json").read_text(encoding="utf-8"))
    assert scan_for_pii(valid_pkg) == [], scan_for_pii(valid_pkg)
    print("[PASS] Canonical DiscoveryPackage fixture passed Zero-PII scan")

    # 2. All committed route.json & research workflow-spec.json files pass Zero-PII scan
    checked = 0
    for jf in list(REPO_ROOT.glob("domains/*/routes/*/route.json")) + list(REPO_ROOT.glob("domains/*/research/*/workflow-spec.json")):
        data = json.loads(jf.read_text(encoding="utf-8"))
        leaks = scan_for_pii(data)
        assert leaks == [], f"PII/secret leak in {jf}: {leaks}"
        checked += 1
    assert checked >= 6
    print(f"[PASS] All {checked} committed route.json & workflow-spec.json artifacts passed Zero-PII scan")

    # 3. Synthetic leaked payload is caught by every critical rule
    dirty = {
        "email": "real.person@gmail.com",
        "passportnumber": "AB1234567",
        "password": "MyRealPassword99",
        "phone_number": "3001234567",
        "token": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abc123def456ghi789",
    }
    detected = set(scan_for_pii(dirty))
    assert {"real_email", "passport_number_like", "plaintext_password_field", "phone_number_like", "jwt_token"}.issubset(detected), detected
    print(f"[PASS] Zero-PII scanner caught all 5 synthetic leak classes: {sorted(detected)}")

    print("\nALL ZERO-PII REGRESSION TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
