import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import app

class DatabaseLifecycleTests(unittest.TestCase):
    def test_connection_closed_after_success(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'DB', Path(tmp)/'db.sqlite3'):
            with app.db() as connection:
                connection.execute("INSERT INTO records VALUES ('test', '{}', 'now')")
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute('SELECT 1')
            self.assertEqual(app.records('test'), [{}])

    def test_rollback_and_close_on_exception(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'DB', Path(tmp)/'db.sqlite3'):
            with self.assertRaisesRegex(RuntimeError, 'rollback'):
                with app.db() as connection:
                    connection.execute("INSERT INTO records VALUES ('test', '{}', 'now')")
                    raise RuntimeError('rollback')
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute('SELECT 1')
            self.assertEqual(app.records('test'), [])
