# SPDX-License-Identifier: MIT
"""Exercise the optional TTS transport without credentials or network access."""
import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/tw-voice/scripts"))
import directed


def make_wav(rate=24000, channels=1, sample=b"\x00\x10"):
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((channels, 2, rate, 0, "NONE", ""))
        wav.writeframes(sample * channels * 2400)
    return audio.getvalue()


def response(data):
    return json.dumps({"audioContent": base64.b64encode(data).decode("ascii")}).encode("utf-8")


class DirectedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.plan = Path(temp.name, "plan.json")
        self.out = Path(temp.name, "take.wav")
        self.doc = {"text": "到台中再轉車。", "direction": "用台中與台北融合的台灣華語。",
                    "source": "private", "cues": [{"text": "private"}], "key": "private"}
        self.plan.write_text(json.dumps(self.doc), encoding="utf-8")
        credentials = patch.dict(os.environ, {"GOOGLE_OAUTH_ACCESS_TOKEN": "fake-token",
                                             "GOOGLE_CLOUD_PROJECT": "fake-project"})
        credentials.start()
        self.addCleanup(credentials.stop)
        network = patch.object(directed.urllib.request, "build_opener")
        self.opener = network.start()
        self.addCleanup(network.stop)
        self.open = self.opener.return_value.open

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = directed.main([str(self.plan), *args])
        for secret in ("private", "fake-token", "fake-project"):
            self.assertNotIn(secret, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def test_preview_is_local_and_allowlisted(self):
        with patch.dict(os.environ, clear=True):
            code, text, err = self.run_cli("--out", str(self.out))
        self.assertEqual((code, err), (0, ""))
        body = json.loads(text)
        self.assertEqual(body["input"], {"text": self.doc["text"], "prompt": self.doc["direction"]})
        self.assertEqual(body["voice"]["languageCode"], "cmn-TW")
        self.assertEqual(body["voice"]["name"], "Kore")
        self.opener.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_field_limit_in_utf8_bytes(self):
        for field in ("text", "direction"):
            active = dict(self.doc, **{field: "文" * 1333 + "!"})
            directed.payload(active, "Kore")
            for invalid in ("文" * 1334, " ", None, 12):
                active[field] = invalid
                with self.assertRaises(directed.Problem):
                    directed.payload(active, "Kore")

    def test_explicit_send(self):
        audio = make_wav()
        reply = io.BytesIO(response(audio))
        reply.status = 200
        self.open.return_value = reply
        code, text, err = self.run_cli("--voice", "Charon", "--send", "--out", str(self.out))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(text)["seconds"], 0.1)
        self.assertIsInstance(self.opener.call_args.args[0], directed.NoRedirect)
        self.open.assert_called_once()
        req = self.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://texttospeech.googleapis.com/v1/text:synthesize")
        self.assertEqual(json.loads(req.data), directed.payload(self.doc, "Charon"))
        self.assertEqual(self.out.read_bytes(), audio)
        with self.assertRaises(directed.Problem):
            directed.NoRedirect().redirect_request()

    def test_missing_credentials_and_existing_output(self):
        args = ("--send", "--out", str(self.out))
        with patch.dict(os.environ, clear=True):
            self.assertEqual(self.run_cli(*args)[0], 1)
        self.assertEqual(self.run_cli("--send")[0], 1)
        self.out.write_bytes(b"old")
        self.assertEqual(self.run_cli(*args)[0], 1)
        self.assertEqual(self.out.read_bytes(), b"old")
        self.opener.assert_not_called()

    def test_network_error_is_redacted(self):
        for exc in (urllib.error.HTTPError(directed.API, 403, "private", {}, None),
                    OSError("fake-token fake-project")):
            self.open.side_effect = exc
            code, text, err = self.run_cli("--send", "--out", str(self.out))
            self.assertEqual((code, text), (1, ""))
            self.assertTrue(err)
            self.assertFalse(self.out.exists())

    def test_reject_invalid_audio(self):
        for data in (b"broken", b"{}", response(b"invalid"), response(make_wav(rate=8000)),
                     response(make_wav(channels=2)), response(make_wav()[:-8]),
                     response(make_wav(sample=b"\x00\x00"))):
            with self.assertRaises(directed.Problem):
                directed.decode_audio(data)
