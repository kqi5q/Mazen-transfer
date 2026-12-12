# MAZEN-ST iOS presentation overlay

Baseline: MAZEN-ST commit `286d73a`. Reference: [GarlicTransfer v0.4.26](https://github.com/earthonion/GarlicTransfer/releases/tag/v0.4.26).

The official iOS console screen distinguishes **Pair PS5**, **Re-Pair PS5** and **Pairing…**. This branch ports that display behavior and adds Arabic labels where missing. The button's existing action, disabled rules, persisted record and approval logic are unchanged. [PR #74](https://github.com/earthonion/GarlicTransfer/pull/74/files) changes desktop and backend files, not the iOS screen; this overlay does not port Forget Pairing.

`python3 ios-ui/check.py` applies the patch to just the two affected source files in a temporary directory and checks the result. It does not run code from the source archive or run the existing application packaging workflow. The source ZIP and build workflows for the full app are unchanged. This branch does not produce an IPA and does not verify iOS, LiveContainer, connection, pairing, or PS5 transfers at runtime.
