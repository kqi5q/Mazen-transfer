# MAZEN-ST Unified, Preview 1 (0.5.0 / 114)

Experimental branch only. The stable MAZEN-ST ZIP and Save Garage repositories remain untouched. A separate iOS bundle identifier intentionally avoids overwriting the user's existing app or its data; the preview may require its own legitimate sign-in and pairing.

## Source and licensing
* MAZEN-ST base: original `MAZEN-ST-Source.zip` at commit `286d73a6d62eb8a41dba0dab9abcfc3dce0cb9d4` (version 0.4.100 / 113). Existing GPLv3 and third-party notices retained. Latest separate local ZIP picker backport from `8703dd39e62d93f319853141931d2a3277e09818` is applied during build.
* Save Garage iOS: exact `8a2a1e0692a3a74361514d9a7a75c70cbfb0db4f` (1.67.4 / Build 8), GPLv3 plus original notices/credits. The original Smart Outfit implementation and its patch are unchanged. Source available in [the original pinned fork](https://github.com/kqi5q/SaveGarage-iOS/tree/8a2a1e0692a3a74361514d9a7a75c70cbfb0db4f).
* Briefcase 0.3.26 packages Python 3.13 and the existing iOS wheel dependencies; the workflow bundles the Python runtime, packages, app modules and extension frameworks into the native MAZEN-ST IPA. Runtime notices remain in the bundle.

## Architecture
The native SwiftUI transfer app is the sole UIKit entry point. A background embedded CPython interpreter starts the pinned editor on authenticated loopback; WKWebView opens the actual editor at full screen. No separate app installation or external save upload is required for the editor itself. Editing a managed slot binds a random session ID to the exact archive UUID and relative path. Only a validated saved result from that binding may enter the manager. Manually exporting an independent SARC remains possible. Original transfer wire, approval, encryption, authentication, subscription and worker behavior are unchanged; the preview adds explicit Re-Pair and Forget Pairing UI for the selected console.

Smart Save Manager imports ZIPs, folders or supported raw SARC files; duplicate basenames in different directories or archives retain distinct identities. Immutable SHA-256 objects and revision manifests preserve originals and companions, and an atomic pointer commits one revision. Validation reopens the staged ZIP, compares paths and hashes, and validates supported JSAVs. Encryption requires complete native metadata and passes the original native worker input validator. Raw standalone SARC exports cannot be encrypted without that metadata. The resulting ZIPs are queued through the existing encryption flow; the user starts/resumes the authenticated queue and transfers with the existing Upload review. Batch selection queues separate archives without flattening paths or replacing unrelated files.

Smart Garage and Smart Max use the real existing engine and catalog with dry-run previews, capacity, supported IDs and explicit Apply. Neither may silently overwrite unsaved manual edits or change unrelated story fields. Experimental vehicle appearances and outfit layering require console testing.

## Verification boundaries
Local Linux tests use synthetic data only. Swift tests and the native editor/manager smoke test are in GitHub Actions. Simulator success does not prove physical PS5 transfer or physical LiveContainer compatibility, and this branch does not claim a fix for CE-112069-9, NW-102254-4 or post-approval EOF. Existing IPv4/IPv6 diagnostics, secure approval checks and transfer error logs remain enabled. No worker key, account credential, personal save or pairing data is included in source, tests or build logs.

No new model is introduced for Smart Outfit, and exact in-game colors or unsupported accessories cannot be guaranteed. The complete integration is experimental pending build, simulator evidence and real-device validation.

## Preview 2 (0.5.1 / 115) — import reliability
Physical iPhone report: the original SwiftUI multi-select Files picker did not add a selected ZIP. The stable transfer app already avoided that iOS confirmation path. The new library uses an explicit UIKit single-file copy picker with separate folder selection; a batch picker reads app-owned Imports/Exports without the system picker. Results are reported clearly after dismissal, and the manager recognizes ZIP signatures even if a provider drops the filename extension. The simulator fixture includes 33 ZIP entries and real synthetic JSAV, and the UI regression actually taps the local picker and the single-file system picker. User data is never uploaded for CI. The physical LiveContainer issue is not declared resolved until the user runs the update.
