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
                    categories.push({ code: catCode, name: catName, subcategories });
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

    catalog = {
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "centers": centers,
    }

    route_raw = json.loads(route_file_path.read_text(encoding="utf-8"))
    route_raw.setdefault("route_config", {})["catalog"] = catalog
    route_raw["route_config"]["vac_codes"] = [c["code"] for c in centers]
    validate_contract("PortalContext", route_raw)
    route_file_path.write_text(json.dumps(route_raw, indent=2) + "\n", encoding="utf-8")
    return catalog
