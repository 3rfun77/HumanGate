import unittest

from humangate_core.services.keys import KeyService
from humangate_core.services.validators import (
    domain_matches_rule,
    normalize_action_name,
    normalize_domain,
    validate_cidr,
)


class KeyServiceTests(unittest.TestCase):
    def test_secret_key_hash_verification(self) -> None:
        service = KeyService()
        secret = service.generate_secret_key()
        hashed = service.hash_secret_key(secret)

        self.assertTrue(secret.startswith("secret_"))
        self.assertTrue(service.verify_secret_key(secret, hashed))
        self.assertFalse(service.verify_secret_key(f"{secret}x", hashed))


class ValidatorTests(unittest.TestCase):
    def test_domain_normalization_and_wildcard_matching(self) -> None:
        self.assertEqual(normalize_domain("*.Example.com."), ("*.example.com", True))
        self.assertTrue(domain_matches_rule("app.example.com", "*.example.com", True))
        self.assertFalse(domain_matches_rule("example.com", "*.example.com", True))

    def test_action_and_cidr_validation(self) -> None:
        self.assertEqual(normalize_action_name("vendor_apply"), "vendor_apply")
        self.assertEqual(validate_cidr("198.51.100.0/24"), "198.51.100.0/24")
        with self.assertRaises(ValueError):
            normalize_action_name("VendorApply")


if __name__ == "__main__":
    unittest.main()
