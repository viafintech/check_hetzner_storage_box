"""Offline tests: only requests.get is replaced, no token or network needed."""

import contextlib
import io
import json
import unittest
from unittest.mock import patch

import requests

import check_hetzner_storage_box as check

MIB = 1024 * 1024


def make_response(body, status=200):
    """Build a real Response; body is raw bytes or an object to JSON-encode."""
    response = requests.Response()
    response.status_code = status
    response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    return response


def make_box(used_mib, quota_mib=100, snapshots_mib=0):
    """used_mib is the total usage and includes snapshots_mib."""
    return {
        'id': 7,
        'name': 'backup',
        'storage_box_type': {'size': quota_mib * MIB},
        'stats': {
            'size': used_mib * MIB,
            'size_data': (used_mib - snapshots_mib) * MIB,
            'size_snapshots': snapshots_mib * MIB,
        },
    }


def reply(box):
    return make_response({'storage_box': box})


class CheckTestCase(unittest.TestCase):
    def capture_exit(self, func, *args):
        """Call func and return its exit code and what it printed."""
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit) as caught:
            func(*args)
        return caught.exception.code, stdout.getvalue()

    def run_check(self, response, warning=10, critical=5):
        with patch('requests.get', side_effect=[response]):
            return self.capture_exit(check.check_storage_box, '7', 'token', warning, critical)


class ThresholdTests(CheckTestCase):
    def test_threshold_boundaries(self):
        for used, expected in [(89, 0), (90, 1), (94, 1), (95, 2)]:
            with self.subTest(used=used):
                code, _ = self.run_check(reply(make_box(used)))
                self.assertEqual(code, expected)

    def test_custom_thresholds(self):
        for used, expected in [(80, 1), (85, 2)]:
            with self.subTest(used=used):
                code, _ = self.run_check(reply(make_box(used)), warning=25, critical=15)
                self.assertEqual(code, expected)

    def test_snapshots_count_as_used(self):
        code, output = self.run_check(reply(make_box(99, snapshots_mib=49)))
        self.assertEqual(code, 2)
        self.assertIn('|Usage=99.0MB;', output)

    def test_performance_data(self):
        _, output = self.run_check(reply(make_box(89)))
        self.assertTrue(output.endswith('|Usage=89.0MB;90.0;95.0;0;100.0\n'), output)


class UnknownTests(CheckTestCase):
    def assert_unknown(self, response, message):
        code, output = self.run_check(response)
        self.assertEqual(code, 3)
        self.assertTrue(output.startswith('UNKNOWN'), output)
        self.assertIn(message, output)

    def test_zero_quota(self):
        self.assert_unknown(reply(make_box(0, quota_mib=0)), 'quota invalid or zero')

    def test_box_not_found(self):
        error = {'error': {'code': 'not_found', 'message': 'Entity not found'}}
        self.assert_unknown(make_response(error, status=404), '#7 not found')

    def test_http_error(self):
        self.assert_unknown(make_response({}, status=401), 'API request failed')

    def test_connection_error(self):
        self.assert_unknown(requests.exceptions.ConnectionError('down'), 'API request failed')

    def test_timeout(self):
        self.assert_unknown(requests.exceptions.ReadTimeout('slow'), 'API request failed')

    def test_incomplete_reply(self):
        def without(key, value=None, delete=False):
            box = make_box(50)
            if delete:
                del box[key]
            else:
                box[key] = value
            return reply(box)

        replies = {
            'no box': make_response({}),
            'null box': reply(None),
            'no stats': without('stats', delete=True),
            'null stats': without('stats'),
            'empty stats': without('stats', {}),
            'null usage': without('stats', {'size': None}),
            'no type': without('storage_box_type', delete=True),
            'null type': without('storage_box_type'),
            'null quota': without('storage_box_type', {'size': None}),
        }
        for label, response in replies.items():
            with self.subTest(label):
                self.assert_unknown(response, 'UNKNOWN - API returned an invalid response')

    def test_non_json_reply(self):
        self.assert_unknown(make_response(b'<html>maintenance</html>'),
                            'UNKNOWN - API returned an invalid response')

    def test_non_object_json_reply(self):
        self.assert_unknown(make_response([]), 'UNKNOWN - API returned an invalid response')


class CommandLineTests(CheckTestCase):
    def run_main(self, *argv):
        with patch('sys.argv', ['check_hetzner_storage_box.py', *argv]):
            return self.capture_exit(check.main)

    def test_main_passes_arguments(self):
        with patch('requests.get', return_value=reply(make_box(80))) as get:
            code, _ = self.run_main('-s', '7', '-t', 'secret', '-w', '25', '-c', '15')
        self.assertEqual(code, 1)
        self.assertEqual(get.call_args.args, ('https://api.hetzner.com/v1/storage_boxes/7',))
        self.assertEqual(get.call_args.kwargs['headers']['Authorization'], 'Bearer secret')
        self.assertEqual(get.call_args.kwargs['timeout'], 10)

    def test_main_default_thresholds(self):
        for used, expected in [(89, 0), (90, 1), (94, 1), (95, 2)]:
            with self.subTest(used=used):
                with patch('requests.get', return_value=reply(make_box(used))):
                    code, _ = self.run_main('-s', '7', '-t', 'secret')
                self.assertEqual(code, expected)

    def test_main_rejects_non_numeric_id(self):
        for box_id in ['', 'backup', '7/actions', '7?name=x']:
            with self.subTest(box_id=box_id), patch('requests.get') as get:
                code, output = self.run_main('-s', box_id, '-t', 'secret')
                self.assertEqual(code, 3)
                self.assertIn('must be numeric', output)
                get.assert_not_called()

    def test_main_requires_arguments(self):
        with patch('requests.get') as get, contextlib.redirect_stderr(io.StringIO()):
            code, _ = self.run_main('-s', '7')
        self.assertEqual(code, 2)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
