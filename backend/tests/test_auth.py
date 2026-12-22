import unittest
from unittest.mock import patch
from types import SimpleNamespace

from fastapi import HTTPException
from app.core import auth


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(ecommerce_admin_token="test-admin-secret", ecommerce_analyst_password="analyst-secret", ecommerce_viewer_password="viewer-secret")
        self.patch = patch.object(auth, "get_settings", return_value=self.settings)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_signed_cookie_and_tampering(self):
        token = auth._sign("analyst")
        request = SimpleNamespace(cookies={auth.COOKIE: token})
        self.assertEqual(auth.role_from_request(request), "analyst")
        request.cookies[auth.COOKIE] = token[:-1] + ("0" if token[-1] != "0" else "1")
        self.assertIsNone(auth.role_from_request(request))

    def test_role_permissions(self):
        self.assertTrue(auth.allowed("viewer", "/api/ecommerce/overview", "GET"))
        self.assertFalse(auth.allowed("viewer", "/api/chat", "POST"))
        self.assertFalse(auth.allowed("viewer", "/api/ecommerce/admin/products", "GET"))
        self.assertTrue(auth.allowed("analyst", "/api/chat", "POST"))
        self.assertFalse(auth.allowed("analyst", "/api/ecommerce/admin/products", "GET"))
        self.assertTrue(auth.allowed("admin", "/api/ecommerce/admin/products", "DELETE"))


if __name__ == "__main__":
    unittest.main()
