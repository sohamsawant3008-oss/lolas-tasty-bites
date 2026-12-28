import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_test_database = tempfile.TemporaryDirectory()
_previous_database_path = os.environ.get('DATABASE_PATH')
os.environ['DATABASE_PATH'] = str(Path(_test_database.name) / 'import.sqlite')
import app as app_module
if _previous_database_path is None:
    os.environ.pop('DATABASE_PATH', None)
else:
    os.environ['DATABASE_PATH'] = _previous_database_path


class FakeGitHubResponse:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return json.dumps(self.value).encode('utf-8')


class AdminContentTests(unittest.TestCase):
    def setUp(self):
        self.database_directory = tempfile.TemporaryDirectory()
        app_module.DB_PATH = Path(self.database_directory.name) / 'test.sqlite'
        app_module.ADMIN_PASSWORD = 'test admin password'
        app_module.GITHUB_CONTENT_TOKEN = 'test-token'
        app_module.app.config.update(
            TESTING=True,
            SECRET_KEY='test-session-secret',
            SESSION_COOKIE_SECURE=False,
        )
        app_module.init_db()
        self.client = app_module.app.test_client()

    def tearDown(self):
        self.database_directory.cleanup()

    def sign_in(self):
        response = self.client.post(
            '/api/admin/login',
            json={'password': 'test admin password'},
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()['csrf_token']

    def test_product_and_order_apis_require_admin_session(self):
        self.assertEqual(self.client.get('/api/admin/products').status_code, 401)
        self.assertEqual(self.client.get('/api/orders').status_code, 401)

    def test_product_update_requires_csrf_token(self):
        self.sign_in()
        response = self.client.put(
            '/api/admin/products',
            json=app_module.load_products(),
        )
        self.assertEqual(response.status_code, 403)

    def test_product_update_rejects_unsafe_image_sources(self):
        csrf_token = self.sign_in()
        products = app_module.load_products()
        products[0]['image'] = 'javascript:alert(1)'
        with patch.object(app_module, 'publish_products') as publish:
            response = self.client.put(
                '/api/admin/products',
                json=products,
                headers={'X-CSRF-Token': csrf_token},
            )
        self.assertEqual(response.status_code, 400)
        publish.assert_not_called()

    def test_product_update_publishes_valid_edits(self):
        csrf_token = self.sign_in()
        products = app_module.load_products()
        products[0]['name'] = 'Fresh Truffles'
        with patch.object(app_module, 'publish_products', return_value='https://github.com/example/commit/abc') as publish:
            response = self.client.put(
                '/api/admin/products',
                json=products,
                headers={'X-CSRF-Token': csrf_token},
            )
        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.get_json()['success'])
        self.assertEqual(publish.call_args.args[0][0]['name'], 'Fresh Truffles')

    def test_github_publish_uses_server_token_and_updates_products_file(self):
        products = app_module.load_products()
        responses = [
            FakeGitHubResponse({'sha': 'existing-sha'}),
            FakeGitHubResponse({'commit': {'html_url': 'https://github.com/example/commit/abc'}}),
        ]
        with patch.object(app_module, 'urlopen', side_effect=responses) as urlopen:
            commit_url = app_module.publish_products(products)

        self.assertEqual(commit_url, 'https://github.com/example/commit/abc')
        self.assertEqual(urlopen.call_count, 2)
        get_request = urlopen.call_args_list[0].args[0]
        put_request = urlopen.call_args_list[1].args[0]
        self.assertEqual(get_request.get_header('Authorization'), 'Bearer test-token')
        self.assertEqual(put_request.get_method(), 'PUT')
        self.assertEqual(json.loads(put_request.data)['sha'], 'existing-sha')

    def test_homepage_escapes_admin_editable_text(self):
        products = app_module.load_products()
        products[0]['name'] = '<script>alert(1)</script>'
        with patch.object(app_module, 'load_products', return_value=products):
            response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'&lt;script&gt;alert(1)&lt;/script&gt;', response.data)
        self.assertNotIn(b'<script>alert(1)</script>', response.data)


if __name__ == '__main__':
    unittest.main()
