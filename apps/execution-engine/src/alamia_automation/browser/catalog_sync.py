"""Live VFS Master Catalog Sync (Centers -> Appointment Categories -> Sub-Categories).

Executes inside an authenticated Playwright Chrome tab using the live observed
`authorize`, `clientsource`, and `route` headers so VFS Lift API returns exact
up-to-date center/category/sub-category options and persists them into `route.json`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from alamia_contracts import validate_contract
from alamia_automation.context.portal_context import PortalContext


def sync_vfs_route_catalog(
    page: Any,
    context: PortalContext,
    route_file_path: Path,
    *,
    auth_token: str | None = None,
    observed_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Fetch live centers, categories, and sub-categories from VFS and persist into route.json."""
    rc = context.route_config
    mission = str(rc["mission_code"])
    country = str(rc["country_code"])
    lang = str(rc.get("language_code", "en-US"))
    api_base = (context.api_base_url or "https://lift-api.vfsglobal.com").rstrip("/")

    hdrs: dict[str, str] = {
        "accept": "application/json, text/plain, */*",
        "clientsource": str((observed_headers or {}).get("clientsource") or rc.get("clientsource", "WEB")),
        "route": str((observed_headers or {}).get("route") or rc.get("route_header", "")),
    }
    if auth_token:
        hdrs["authorize"] = auth_token

    raw_catalog = page.evaluate(
        """async ({ apiBase, mission, country, lang, headers }) => {
            const getJson = async (url) => {
                const r = await fetch(url, { headers, credentials: "include" });
                const body = await r.json().catch(() => null);
                return { status: r.status, body };
            };
            const cRes = await getJson(`${apiBase}/master/center/${mission}/${country}/${lang}`);
            const cList = Array.isArray(cRes.body) ? cRes.body : [];
            const centers = [];
            for (const c of cList) {
                const cCode = String(c.isoCode || c.centerCode || c.code || "").trim();
                const cName = String(c.centerName || c.name || cCode).trim();
                if (!cCode) continue;
                const catRes = await getJson(`${apiBase}/master/visacategory/${mission}/${country}/${cCode}/${lang}`);
                const catList = Array.isArray(catRes.body) ? catRes.body : (catRes.body?.visaCategories || catRes.body?.data || []);
                const categories = [];
                for (const cat of catList) {
                    const catCode = String(cat.code || cat.isoCode || cat.visaCategoryCode || "").trim();
                    const catName = String(cat.name || cat.visaCategoryName || catCode).trim();
                    if (!catCode) continue;
                    const subRes = await getJson(`${apiBase}/master/subvisacategory/${mission}/${country}/${cCode}/${catCode}/${lang}`);
                    const subList = Array.isArray(subRes.body) ? subRes.body : (subRes.body?.subVisaCategories || subRes.body?.data || []);
                    const subcategories = [];
                    for (const sub of subList) {
                        const subCode = String(sub.code || sub.isoCode || sub.subVisaCategoryCode || "").trim();
                        const subName = String(sub.name || sub.subVisaCategoryName || subCode).trim();
                        if (!subCode) continue;
                        subcategories.push({ code: subCode, name: subName });
                    }
                    categories.push({
                        code: catCode,
                        name: catName,
                        sub_type_policy: subcategories.length > 0 ? "required" : "none",
                        subcategories
                    });
                }
                centers.push({ code: cCode, name: cName, categories });
            }
            return { centers_status: cRes.status, centers };
        }""",
        {"apiBase": api_base, "mission": mission, "country": country, "lang": lang, "headers": hdrs},
    )

    centers = raw_catalog.get("centers") or []
    if not centers:
        raise RuntimeError(
            f"VFS /master/center returned 0 centers (HTTP {raw_catalog.get('centers_status')}). Ensure you are signed in."
        )

    synced_at = datetime.now(timezone.utc).isoformat()
    catalog = {
        "synced_at": synced_at,
        "centers": centers,
    }

    route_raw = json.loads(route_file_path.read_text(encoding="utf-8"))
    rc_out = route_raw.setdefault("route_config", {})
    rc_out["catalog"] = catalog
    rc_out["vac_codes"] = [c["code"] for c in centers]

    # Non-destructive merge into appointment_paths[]: preserve verified evidence, add new as CATALOG_OBSERVED
    route_code = str(route_raw.get("route_code") or "")
    existing_paths = {
        str(p.get("path_id") or ""): p
        for p in (rc_out.get("appointment_paths") or [])
        if isinstance(p, dict) and p.get("path_id")
    }
    observed_ids: set[str] = set()
    merged_paths: list[dict[str, Any]] = []

    for c in centers:
        c_code = str(c["code"])
        for cat in c.get("categories") or []:
            cat_code = str(cat["code"])
            subs = cat.get("subcategories") or []
            sub_entries: list[str | None] = [str(s["code"]) for s in subs] if subs else [None]
            for sub_code in sub_entries:
                pid = f"{route_code}::{c_code}::{cat_code}::{sub_code if sub_code is not None else 'null'}"
                observed_ids.add(pid)
                if pid in existing_paths:
                    merged_paths.append(existing_paths[pid])
                else:
                    merged_paths.append({
                        "path_id": pid,
                        "center_code": c_code,
                        "appointment_type_code": cat_code,
                        "sub_type_code": sub_code,
                        "workflow_ref": "default",
                        "status": "CATALOG_OBSERVED",
                        "bookable": False,
                        "evidence": {
                            "package_id": "live_catalog_sync",
                            "verified_at": synced_at,
                            "notes": "Observed via live /master/* catalog sync; pending independent verification.",
                        },
                    })

    # Mark previously tracked paths that disappeared from live /master/* as UNAVAILABLE
    for pid, old_entry in existing_paths.items():
        if pid not in observed_ids and old_entry.get("status") != "PENDING":
            updated_old = dict(old_entry)
            updated_old["status"] = "UNAVAILABLE"
            updated_old["bookable"] = False
            merged_paths.append(updated_old)

    rc_out["appointment_paths"] = merged_paths
    validate_contract("PortalContext", route_raw)
    route_file_path.write_text(json.dumps(route_raw, indent=2) + "\n", encoding="utf-8")
    return catalog
