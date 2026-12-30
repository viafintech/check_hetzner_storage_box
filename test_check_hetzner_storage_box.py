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


def make_box(used_mib, quota_mib=100):
    return {
        'id': 7,
        'name': 'backup',
        'storage_box_type': {'size': quota_mib * MIB},
        'stats': {'size_data': used_mib * MIB},
    }


def reply(box):
    return make_response({'storage_boxes': [box]})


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
        self.assert_unknown(make_response({'storage_boxes': []}), '#7 not found')

    def test_http_error(self):
        self.assert_unknown(make_response({}, status=401), 'API request failed')

    def test_connection_error(self):
        self.assert_unknown(requests.exceptions.ConnectionError('down'), 'API request failed')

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
        self.assertEqual(get.call_args.kwargs['headers']['Authorization'], 'Bearer secret')

    def test_main_default_thresholds(self):
        with patch('requests.get', return_value=reply(make_box(90))):
            code, _ = self.run_main('-s', '7', '-t', 'secret')
        self.assertEqual(code, 1)

    def test_main_requires_arguments(self):
        with patch('requests.get') as get, contextlib.redirect_stderr(io.StringIO()):
            code, _ = self.run_main('-s', '7')
        self.assertEqual(code, 2)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
