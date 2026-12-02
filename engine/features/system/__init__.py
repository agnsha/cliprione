"""System: workspaces, proxies, browser profiles, brand and settings, setup checks, the Today summary, and moving the
old app's data in. Owner: SYS."""
import traceback

import hub
from . import workspace, prefs, status, migrate, today  # noqa: F401  each registers its routes and tools

workspace.workspaces()  # makes "main" on a fresh data folder
if not hub.GLOBAL.get("active"):
    hub.GLOBAL.set("active", "main")
try:
    migrate.migrate()
except Exception as e:  # the old file stays where it is; Help and the feed say why
    traceback.print_exc()
    hub.emit(f"Moving the old app's data failed ({e}); the old file was left as it is", "error", "Cliprione")
