"""Hard stop for generic PlatformIO uploads that could activate irreversible eFuses."""
raise SystemExit("Secure images are preparation artifacts. Generic upload is disabled; use the reviewed activation procedure only after explicit device-specific authorization.")
