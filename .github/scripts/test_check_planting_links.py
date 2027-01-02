"""Offline tests for Southern Exposure product checks in check-planting-links.py."""

import importlib.util
import os
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "check-planting-links.py")
SPEC = importlib.util.spec_from_file_location("check_planting_links", SCRIPT)
cpl = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cpl)


def product(variants, restrictions=None):
    return {
        "variants": variants,
        "product": {"shippingRestrictions": restrictions or [], "slug": "example"},
    }


class SouthernExposureChecks(unittest.TestCase):
    def test_slug_from_product_url(self):
        self.assertEqual(
            cpl.se_product_slug("https://www.southernexposure.com/products/arugula-roquette/"),
            "arugula-roquette",
        )
        self.assertIsNone(cpl.se_product_slug("https://www.rareseeds.com/products/pepper-sweet-california-wonder"))
        self.assertIsNone(cpl.se_product_slug("https://www.southernexposure.com/"))

    def test_backorder_negative_quantity_is_available(self):
        variant = {"inventoryPolicy": "allowBackorder", "quantity": -12, "isActive": True}
        self.assertTrue(cpl.variant_available(variant))

    def test_unlimited_is_available(self):
        variant = {"inventoryPolicy": "unlimited", "quantity": 0, "isActive": True}
        self.assertTrue(cpl.variant_available(variant))

    def test_require_stock_zero_is_unavailable(self):
        variant = {"inventoryPolicy": "requireStock", "quantity": 0, "isActive": True}
        self.assertFalse(cpl.variant_available(variant))

    def test_sold_out_larger_size_does_not_flag_product(self):
        data = product([
            {"inventoryPolicy": "requireStock", "quantity": 4, "isActive": True},
            {"inventoryPolicy": "requireStock", "quantity": 0, "isActive": True},
        ])
        reasons, unexpected = cpl.inspect_se_product(data)
        self.assertIsNone(unexpected)
        self.assertEqual(reasons, [])

    def test_every_variant_unavailable_is_out_of_stock(self):
        data = product([
            {"inventoryPolicy": "requireStock", "quantity": 0, "isActive": True},
            {"inventoryPolicy": "requireStock", "quantity": -1, "isActive": True},
        ])
        reasons, unexpected = cpl.inspect_se_product(data)
        self.assertIsNone(unexpected)
        self.assertEqual(reasons, ["out of stock"])

    def test_florida_restriction_is_recorded(self):
        data = product(
            [{"inventoryPolicy": "allowBackorder", "quantity": 10, "isActive": True}],
            restrictions=["FL"],
        )
        reasons, unexpected = cpl.inspect_se_product(data)
        self.assertIsNone(unexpected)
        self.assertEqual(reasons, ["shipping restricted: FL"])

    def test_unexpected_shape_warns(self):
        reasons, unexpected = cpl.inspect_se_product({"product": {}})
        self.assertEqual(reasons, [])
        self.assertTrue(unexpected)

    def test_classify_still_only_breaks_on_404_410_dns(self):
        self.assertEqual(cpl.classify(404), "broken")
        self.assertEqual(cpl.classify(410), "broken")
        self.assertEqual(cpl.classify("DNS failure (no such host)"), "broken")
        self.assertEqual(cpl.classify(200), "ok")
        self.assertEqual(cpl.classify(429), "ok")
        self.assertEqual(cpl.classify("timeout"), "ok")


if __name__ == "__main__":
    unittest.main()
