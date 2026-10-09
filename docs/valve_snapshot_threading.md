# Optimize-only with Valve snapshot threading

The `optimize/valve-snapshot-threading` branch retains the October 5 TF2
compatibility fixes and the non-sendprop optimization modules.

The optimize-only package no longer compiles
`src/mod/perf/sendprop_optimize.cpp`. Its custom packing and snapshot workers,
shared encoded-property/change-frame caches, transmit replacements, and
network-visibility throttles are one coupled module. Leaving selected pieces
attached to the engine's parallel snapshot sender would require a separate
thread-safety audit; setting `sig_network_threads` to zero is not removal.

Valve's October 5, 2026 update fixed `sv_parallel_sendsnapshot`. The packaged
configuration enables it, and the extension no longer forces it off or
overrides `sv_parallel_packentities`/`sv_maxreplay` through that module.
`sig_network_threads` and `sig_perf_sendprop_optimize` are intentionally absent
from this build. Full/non-optimize-only builds retain the legacy module.

The common-function bundle also no longer hooks model registration or
precaching, flushes dynamic models, or patches model-cache locks. Both
`CMDLCache::BeginLock()` and `EndLock()` retain their original implementations.

Retained modules include attribute caching, other common-function
patches, HLTV processing, virtual-call optimization, entity I/O, idle,
filesystem, smokestack, flame, shield, population-file and squad optimizations.
SendProxy/ProxySend compatibility support remains; it is not the worker
pipeline removed here. No performance improvement or resolution of the
custom-model stalls is claimed without measurement.

## Verification

Run `python3 tests/test_valve_snapshot_threading.py` before building. After
building, pass each packaged TF2 `.so` to the same script to verify the legacy
network-module/convar markers are absent, for example:

```sh
python3 tests/test_valve_snapshot_threading.py \
  build/tf2-optimize/package/addons/sourcemod/extensions/sigsegv-optimize-only.ext.2.tf2.so \
  build/tf2-optimize/package/addons/sourcemod/extensions/x64/sigsegv-optimize-only.ext.2.tf2.so
```

Build with `ambuild -j 1 build/tf2-optimize` to bound concurrent compiler/linker
memory use. Install the package with an explicit rollback backup, preserving
existing non-network runtime settings. Restart the processes rather than
hot-unloading patched engine code. Verify the extension's loaded status and
binary hash, `sv_parallel_sendsnapshot 1`, the absence of the two old convars,
and server query health after startup.
