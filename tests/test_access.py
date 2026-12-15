import os
import tempfile
import unittest
from unittest.mock import patch
from db import get_db

class AccessTests(unittest.TestCase):
    def setUp(self):
        # No global environment or database changes during pytest collection.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database = os.path.join(tmp.name, 'test.db')
        env = patch.dict(os.environ, {'CAFE_DATABASE': database})
        env.start()
        self.addCleanup(env.stop)
        from app import app
        self.app = app
        config = patch.dict(app.config, {'TESTING': True, 'DATABASE': database,
                                         'SECRET_KEY': 'unittest-only-key'})
        config.start()
        self.addCleanup(config.stop)
        result = self.app.test_cli_runner().invoke(args=['init-db', '--staff-password', 'test-staff-123'])
        self.assertEqual(result.exit_code, 0, result.output)
        self.guest = self.app.test_client()
        self.alice = self.app.test_client()
        self.bob = self.app.test_client()
        self.staff = self.app.test_client()
        for client, name in [(self.alice, 'alice'), (self.bob, 'bob')]:
            self.assertEqual(client.post('/register', data={'username': name, 'password': 'test-customer-123'}).status_code, 302)
            self.assertEqual(client.post('/login', data={'username': name, 'password': 'test-customer-123'}).status_code, 302)
        self.assertEqual(self.staff.post('/login', data={'username': 'staff', 'password': 'test-staff-123'}).status_code, 302)

    def test_access_matrix(self):
        for client in (self.guest, self.alice, self.staff):
            self.assertEqual(client.get('/').status_code, 200)
            self.assertEqual(client.get('/does-not-exist').status_code, 404)
        for path in ('/orders', '/order/new', '/kitchen', '/admin', '/items/new', '/items/1/edit'):
            response = self.guest.get(path)
            self.assertEqual(response.status_code, 302, path)
            self.assertTrue(response.location.endswith('/login'))
        for path in ('/kitchen', '/admin', '/items/new', '/items/1/edit'):
            self.assertEqual(self.alice.get(path).status_code, 403)
            self.assertEqual(self.staff.get(path).status_code, 200)
        for path in ('/items/1/delete', '/orders/1/status'):
            self.assertEqual(self.guest.post(path).status_code, 302)
            self.assertEqual(self.alice.post(path).status_code, 403)
        for client in (self.alice, self.staff):
            self.assertEqual(client.get('/orders').status_code, 200)
            self.assertEqual(client.get('/order/new').status_code, 200)

    def test_validation_and_hash(self):
        self.assertIn(b'Invalid username or password.', self.guest.post('/login', data={'username':'alice', 'password':'wrong'}).data)
        self.assertIn(b'That username is taken', self.guest.post('/register', data={'username':'alice', 'password':'test-customer-123'}).data)
        self.assertIn(b'at least 8 characters', self.guest.post('/register', data={'username':'short', 'password':'123'}).data)
        with self.app.app_context():
            for row in get_db().execute('SELECT * FROM users'):
                self.assertTrue(row['password_hash'].startswith('scrypt:'))
                self.assertEqual(row['role'], 'staff' if row['username'] == 'staff' else 'customer')

    def test_ownership_and_logout(self):
        for client, name in [(self.alice,'AliceUnique'), (self.bob,'BobUnique')]:
            self.assertEqual(client.post('/order/new', data={'customer': name, 'quantity': '1', 'item_id': '1'}).status_code, 302)
        self.assertIn(b'AliceUnique', self.alice.get('/orders').data)
        self.assertNotIn(b'BobUnique', self.alice.get('/orders').data)
        self.assertIn(b'BobUnique', self.bob.get('/orders').data)
        self.assertNotIn(b'AliceUnique', self.bob.get('/orders').data)
        self.assertNotIn(b'AliceUnique', self.staff.get('/orders').data)
        self.assertIn(b'AliceUnique', self.staff.get('/kitchen').data)
        self.assertIn(b'BobUnique', self.staff.get('/kitchen').data)
        self.alice.post('/logout')
        self.assertEqual(self.alice.get('/orders').status_code, 302)

if __name__ == '__main__':
    unittest.main()
