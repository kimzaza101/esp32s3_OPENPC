"""SCons pre-hook: a secure build never writes hardware through generic PIO targets."""
Import("env")
from SCons.Script import COMMAND_LINE_TARGETS
blocked = {"upload", "uploadfs", "erase", "erase_flash", "uploadfsota", "program", "nobuild"}
if str(env.get("PIOENV", "")).startswith("secure-") and blocked.intersection(COMMAND_LINE_TARGETS):
    print("STOP: secure hardware writes are disabled in PlatformIO. Build and review the activation bundle first.")
    env.Exit(1)

# Fail early if a local USB dependency has drifted. Never check out over changes.
import runpy
from pathlib import Path
runpy.run_path(str(Path(env.subst("$PROJECT_DIR")) / "tools/bootstrap_secure_build.py"), run_name="__main__")
