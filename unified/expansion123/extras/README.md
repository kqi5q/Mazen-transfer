# Build123 app-wide extras
- Native upstream center checks official public HTTPS release metadata on user action only; existing MAZEN updater is not replaced.
- Native global search navigates to existing app tabs and settings pages, including the actual My Saves manager for clothing, hair, tint, maps, etc. A save must be selected before opening its editor.
- Native export and preview/apply imports contain precisely the validated UI preferences (language, built-in theme, appearance, custom accent and covers toggle). It intentionally does not migrate credentials, console pairing, user data, or save files.
- Separate Save Garage vehicle/gallery and map-design sharing use their existing / new validated editor code workflows. UI preferences JSON is NOT a combined archive; it does not silently export editor preferences/favorites/designs. Bundled cross-engine export will require authenticated stable editor storage and per-asset validators before inclusion; never export arbitrary localStorage or copy the entire data directory.
## Staging and test
Run `python3 apply_extras123.py path/to/prepared/ios` after other native overlays. On macOS run `swiftc MazenExtrasCore.swift extras_test.swift -o /tmp/mazen-extras-test && /tmp/mazen-extras-test`; Swift was unavailable locally. Apply script was tested against exact prepared Build122.
