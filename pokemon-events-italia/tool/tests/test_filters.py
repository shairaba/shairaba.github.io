"""Country matching and region tagging for Italy + Switzerland addresses."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pokemon_events.filters import matches_coverage, region_from_address


class CoverageTest(unittest.TestCase):
    def test_italian_and_swiss_addresses_are_kept(self):
        for addr in [
            "144 CORSO LOMBARDIA, TORINO, PIEMONTE 10149, IT",
            "VIA X, 20015 PARABIAGO MI, ITALY",
            "15 VIA MADONNETTA, LUGANO, TI 6900, CH",
            "GRABENSTRASSE 36, 7000 CHUR, SWITZERLAND",
        ]:
            self.assertTrue(matches_coverage(addr), addr)

    def test_other_countries_are_dropped(self):
        for addr in ["1 RUE, ANNECY, 74000, FR", "10 MAIN, MUNICH, DE", "RING 1, WIEN, AT", None, ""]:
            self.assertFalse(matches_coverage(addr), addr)


class RegionTest(unittest.TestCase):
    def test_every_swiss_address_is_svizzera(self):
        self.assertEqual(region_from_address("15 VIA MADONNETTA, LUGANO, TI 6900, CH"), "SVIZZERA")
        self.assertEqual(region_from_address("RUE DU SCEX 49, 1950 SION, SWITZERLAND"), "SVIZZERA")

    def test_canton_codes_that_collide_with_italian_provinces(self):
        # GE is both Genève and Genova, LU both Luzern and Lucca.
        self.assertEqual(region_from_address("1 RUE X, GENEVE, GE 1201, CH"), "SVIZZERA")
        self.assertEqual(region_from_address("1 VIA X, GENOVA, GE 16100, IT"), "LIGURIA")
        self.assertEqual(region_from_address("PILATUSSTRASSE 1, LUZERN, LU 6003, CH"), "SVIZZERA")
        self.assertEqual(region_from_address("VIA X, LUCCA, LU 55100, IT"), "TOSCANA")


if __name__ == "__main__":
    unittest.main()
