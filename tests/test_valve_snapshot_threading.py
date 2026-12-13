"""Bounded source/package regressions for the optimize-only build."""

import ast
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
NETWORK_SOURCE = "src/mod/perf/sendprop_optimize.cpp"
BINARY_PATHS = [Path(arg) for arg in sys.argv[1:]]


def source_lists(nodes):
    for node in nodes:
        if (isinstance(node, ast.AugAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "sourceFiles"
                and isinstance(node.value, ast.List)):
            yield from ast.literal_eval(node.value)


class ValveSnapshotThreadingTests(unittest.TestCase):
    def test_no_unconditional_legacy_network_module(self):
        tree = ast.parse((ROOT / "AMBuilder").read_text())
        self.assertNotIn(NETWORK_SOURCE, list(source_lists(tree.body)))

    def test_full_build_retains_legacy_network_module(self):
        tree = ast.parse((ROOT / "AMBuilder").read_text())
        guarded_sources = []
        for node in tree.body:
            if (isinstance(node, ast.If)
                    and ast.unparse(node.test) == "not Extension.optimize_mods_only"):
                guarded_sources.extend(source_lists(node.body))
        self.assertEqual(guarded_sources.count(NETWORK_SOURCE), 1)

    def test_config_uses_only_engine_snapshot_threading(self):
        config = (ROOT / "cfg/sigsegv_convars_optimize_only.cfg").read_text()
        commands = [line.split("//", 1)[0].strip() for line in config.splitlines()]
        self.assertIn('sv_parallel_sendsnapshot "1"', commands)
        for command in commands:
            self.assertFalse(command.startswith("sig_network_threads"))
            self.assertFalse(command.startswith("sig_perf_sendprop_optimize"))

    def test_other_optimization_sources_retained(self):
        tree = ast.parse((ROOT / "AMBuilder").read_text())
        sources = set(source_lists(tree.body))
        for name in ("attributes", "func", "hltv", "virtual_call", "input", "idle"):
            self.assertIn(f"src/mod/perf/{name}_optimize.cpp", sources)

    def test_engine_owns_model_lifetime_and_locks(self):
        source = (ROOT / "src/mod/perf/func_optimize.cpp").read_text()
        for marker in ("CPatch_CMDLCache_BeginEndLock", "CModelLoader_FlushDynamicModels",
                       "CBaseEntity_PrecacheModel", "CModelInfoServer_RegisterDynamicModel",
                       "CMDLCache_BeginLock", "CMDLCache_EndLock"):
            self.assertNotIn(marker, source)

    def test_native_wearable_lookup(self):
        source = (ROOT / "src/mod/perf/func_optimize.cpp").read_text()
        self.assertNotIn("CPatch_CTFPlayer_GetEquippedWearableForLoadoutSlot", source)
        # TF2's Eib symbol takes a force-wearable flag even for ordinary queries.
        hook = source.split("CTFPlayer_GetEntityForLoadoutSlot,", 1)[1].split("#endif", 1)[0]
        self.assertIn("int slot, bool forceCheckWearable", hook)
        self.assertIn("DETOUR_MEMBER_CALL(slot, forceCheckWearable)", hook)
        self.assertNotIn("DETOUR_MEMBER_CALL(slot)", hook)

    def test_packaged_binaries_exclude_legacy_module(self):
        if not BINARY_PATHS:
            self.skipTest("pass built .so paths for package verification")
        for path in BINARY_PATHS:
            with self.subTest(path=str(path)):
                data = path.read_bytes()
                self.assertTrue(data.startswith(b"\x7fELF"))
                for marker in (b"sig_network_threads\0", b"sig_perf_sendprop_optimize\0",
                               b"Perf:SendProp_Optimize\0", b"CModelLoader_FlushDynamicModels",
                               b"CPatch_CMDLCache_BeginEndLock",
                               b"CPatch_CTFPlayer_GetEquippedWearableForLoadoutSlot"):
                    self.assertFalse(marker in data, f"removed marker still present: {marker!r}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
