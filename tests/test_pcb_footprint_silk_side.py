import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcb_footprint_silk_audit", ROOT / "scripts/audit/pcb-footprint-silk-audit.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class FootprintSilkSideTest(unittest.TestCase):
    def test_embedded_library_silk_maps_to_actual_component_side(self):
        self.assertEqual(mod.actual_silk_layer({"layerId": 1}), 3)
        self.assertEqual(mod.actual_silk_layer({"layerId": 2}), 4)
        # missing layer defaults to Top
        self.assertEqual(mod.actual_silk_layer({}), 3)

    def test_pad_exposure_is_same_side_plus_through_hole(self):
        # top silk sees Top SMD + TH; bottom silk sees Bottom SMD + TH
        self.assertTrue(mod.pad_exposed_on_side(1, 3))
        self.assertTrue(mod.pad_exposed_on_side(12, 3))
        self.assertFalse(mod.pad_exposed_on_side(2, 3))
        self.assertTrue(mod.pad_exposed_on_side(2, 4))
        self.assertTrue(mod.pad_exposed_on_side(12, 4))
        self.assertFalse(mod.pad_exposed_on_side(1, 4))
        self.assertFalse(mod.pad_exposed_on_side(15, 3))


if __name__ == "__main__":
    unittest.main()
