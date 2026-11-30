import os
import unittest
from unittest.mock import patch

os.environ.setdefault("FLASK_SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
os.environ.setdefault("SUPABASE_KEY", "test-only-key")

import app as login_app


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.client = login_app.app.test_client()

    def test_login_page_loads_and_post_requires_csrf(self):
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="csrf_token"', response.data)

        response = self.client.post(
            "/login",
            data={"email": "test@example.com", "password": "not-a-real-password"},
        )
        self.assertEqual(response.status_code, 400)

    def test_role_route_access_matrix(self):
        with self.client.session_transaction() as user_session:
            user_session["access_token"] = "test-token"

        expected_statuses = {
            "employee": {"/manager": 302, "/admin": 302},
            "manager": {"/manager": 200, "/admin": 302},
            "admin": {"/manager": 200, "/admin": 200},
        }

        for role, routes in expected_statuses.items():
            for path, expected_status in routes.items():
                with self.subTest(role=role, path=path):
                    with patch.object(login_app, "get_user_role", return_value=role):
                        response = self.client.get(path, follow_redirects=False)
                    self.assertEqual(response.status_code, expected_status)

    def test_privileged_routes_require_login(self):
        for path in ("/manager", "/admin"):
            with self.subTest(path=path):
                response = self.client.get(path, follow_redirects=False)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])


if __name__ == "__main__":
    unittest.main()