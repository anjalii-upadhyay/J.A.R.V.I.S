# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L42-54 def masked_frame: What a browser sends: always masked.
# L57-62 class Wire: Both ends of a connection in memory, for the protocol tests.
# L65-122 class ProtocolTests
# L125-130 class FakePlanner
# L133-135 class FakeBrowserLoop
# L138-155 class FakeSpeaker
# L158-164 class TestServer
# L167-224 class Client: A browser-style WebSocket client over a raw socket, so Host, Origin and…
# L227-342 class LiveConnectionTests
# ==== END FILE MAP ====
import base64
import hashlib
import io
import json
import os
import socket
import struct
import threading
import time
import unittest
from http.server import ThreadingHTTPServer

from jarvis.web.server import JarvisRequestHandler, JarvisState
from jarvis.web.live import (
    OP_BINARY,
    OP_CLOSE,
    OP_PING,
    OP_PONG,
    OP_TEXT,
    WebSocket,
    WebSocketError,
    accept_key,
    encode_frame,
    is_upgrade_request,
)
from jarvis.voice.microphone import FRAME_BYTES
from jarvis.web.remote_access import RemoteAccess
from jarvis.voice.speech import wav_bytes


def masked_frame(opcode, payload, final=True):
    """What a browser sends: always masked."""
    mask = bytes([1, 2, 3, 4])
    body = bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload))
    first = (0x80 if final else 0) | opcode
    length = len(payload)
    if length < 126:
        header = struct.pack("!BB", first, 0x80 | length)
    elif length < 65536:
        header = struct.pack("!BBH", first, 0x80 | 126, length)
    else:
        header = struct.pack("!BBQ", first, 0x80 | 127, length)
    return header + mask + body


class Wire:
    """Both ends of a connection in memory, for the protocol tests."""

    def __init__(self, incoming=b""):
        self.sent = io.BytesIO()
        self.ws = WebSocket(io.BytesIO(incoming), self.sent)


class ProtocolTests(unittest.TestCase):
    def test_the_handshake_key_matches_the_example_in_the_standard(self):
        self.assertEqual(accept_key("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_only_real_upgrade_requests_are_accepted(self):
        good = {"Upgrade": "websocket", "Connection": "keep-alive, Upgrade", "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "abc"}

        self.assertTrue(is_upgrade_request(good))
        self.assertFalse(is_upgrade_request({**good, "Upgrade": "h2c"}))
        self.assertFalse(is_upgrade_request({**good, "Sec-WebSocket-Version": "8"}))
        self.assertFalse(is_upgrade_request({k: v for k, v in good.items() if k != "Sec-WebSocket-Key"}))

    def test_frames_use_the_right_length_encoding(self):
        self.assertEqual(encode_frame(OP_TEXT, b"hi"), b"\x81\x02hi")
        self.assertEqual(encode_frame(OP_BINARY, b"x" * 200)[:4], b"\x82\x7e\x00\xc8")
        self.assertEqual(encode_frame(OP_BINARY, b"x" * 70000)[:10], b"\x82\x7f" + struct.pack("!Q", 70000))

    def test_it_reads_masked_text_and_binary_messages(self):
        wire = Wire(masked_frame(OP_TEXT, b'{"a": 1}') + masked_frame(OP_BINARY, bytes(range(200))))

        self.assertEqual(wire.ws.receive(), (OP_TEXT, b'{"a": 1}'))
        self.assertEqual(wire.ws.receive(), (OP_BINARY, bytes(range(200))))
        self.assertIsNone(wire.ws.receive())

    def test_it_joins_fragmented_messages(self):
        data = masked_frame(OP_TEXT, b"hel", final=False) + masked_frame(0x0, b"lo", final=True)

        self.assertEqual(Wire(data).ws.receive(), (OP_TEXT, b"hello"))

    def test_a_ping_is_answered_and_not_returned(self):
        wire = Wire(masked_frame(OP_PING, b"x") + masked_frame(OP_TEXT, b"after"))

        self.assertEqual(wire.ws.receive(), (OP_TEXT, b"after"))
        self.assertEqual(wire.sent.getvalue(), encode_frame(OP_PONG, b"x"))

    def test_unmasked_client_frames_are_refused(self):
        wire = Wire(encode_frame(OP_TEXT, b"hi"))  # a server-style frame: not allowed from a client

        self.assertIsNone(wire.ws.receive())

    def test_a_close_message_ends_the_connection_politely(self):
        wire = Wire(masked_frame(OP_CLOSE, struct.pack("!H", 1000)))

        self.assertIsNone(wire.ws.receive())
        self.assertTrue(wire.ws.closed)
        self.assertEqual(wire.sent.getvalue()[0], 0x88)

    def test_oversized_messages_are_refused(self):
        wire = Wire(struct.pack("!BBQ", 0x82, 0x80 | 127, 10 * 1024 * 1024) + bytes(4))

        self.assertIsNone(wire.ws.receive())

    def test_sending_on_a_closed_connection_raises(self):
        wire = Wire()
        wire.ws.close()

        with self.assertRaises(WebSocketError):
            wire.ws.send_text("late")


class FakePlanner:
    def plan(self, _message):
        return {"reply": "Hi.", "actions": []}

    def add_action_results(self, _results):
        pass


class FakeBrowserLoop:
    def close(self):
        pass


class FakeSpeaker:
    generation = 0
    audio_count = 0

    def say(self, text):
        pass

    def say_prepared(self, group="filler"):
        return False

    def stop(self):
        pass

    def is_busy(self):
        return False

    def close(self):
        pass


class TestServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, state, access):
        super().__init__(("127.0.0.1", 0), JarvisRequestHandler)
        self.state = state
        self.access = access


class Client:
    """A browser-style WebSocket client over a raw socket, so Host, Origin and Cookie headers can be set freely."""

    def __init__(self, port, *, path, host=None, headers=None):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host or f'127.0.0.1:{port}'}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
            *[f"{name}: {value}" for name, value in (headers or {}).items()],
        ]
        self.sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        self.reader = self.sock.makefile("rb")
        self.status = int(self.reader.readline().split()[1])
        self.response_headers = {}
        while True:
            line = self.reader.readline().strip()
            if not line:
                break
            name, _, value = line.decode().partition(":")
            self.response_headers[name.strip().lower()] = value.strip()
        self.expected_accept = hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        self.body = b"" if self.status == 101 else self.reader.read()

    def send_text(self, value):
        self.sock.sendall(masked_frame(OP_TEXT, json.dumps(value).encode()))

    def send_binary(self, data):
        self.sock.sendall(masked_frame(OP_BINARY, data))

    def receive(self, timeout=3):
        self.sock.settimeout(timeout)
        first, second = self.reader.read(2)
        length = second & 0x7F
        if length == 126:
            (length,) = struct.unpack("!H", self.reader.read(2))
        elif length == 127:
            (length,) = struct.unpack("!Q", self.reader.read(8))
        return first & 0x0F, self.reader.read(length)

    def receive_until(self, predicate, timeout=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            opcode, payload = self.receive(timeout=max(0.1, deadline - time.monotonic()))
            if opcode == OP_TEXT:
                message = json.loads(payload)
                if predicate(message):
                    return message
            elif opcode == OP_BINARY and predicate(payload):
                return payload
        raise AssertionError("expected message did not arrive")

    def close(self):
        self.sock.close()


class LiveConnectionTests(unittest.TestCase):
    pin = "246810"
    phone = "quiet-fox-12.ngrok-free.app"

    def setUp(self):
        self.state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        self.server = TestServer(self.state, RemoteAccess(self.pin))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.clients = []
        self.addCleanup(lambda: [client.close() for client in self.clients])

    def connect(self, **kwargs):
        client = Client(self.port, **kwargs)
        self.clients.append(client)
        return client

    def path(self, token=None):
        return f"/api/ws?t={token or self.state.token}"

    def test_the_laptop_connects_and_gets_the_state_pushed(self):
        client = self.connect(path=self.path())

        self.assertEqual(client.status, 101)
        self.assertEqual(client.response_headers["sec-websocket-accept"], base64.b64encode(client.expected_accept).decode())
        first = client.receive_until(lambda m: m.get("type") == "state")
        self.assertEqual(first["state"]["status"], "online")

        self.state.messages.append({"speaker": "Jarvis", "text": "Something new."})
        update = client.receive_until(lambda m: m.get("type") == "state" and len(m["state"]["messages"]) == 2)
        self.assertEqual(update["state"]["messages"][-1]["text"], "Something new.")

    def test_a_wrong_or_missing_token_is_refused(self):
        self.assertEqual(self.connect(path=self.path("not-the-token")).status, 403)
        self.assertEqual(self.connect(path="/api/ws").status, 403)

    def test_a_page_from_another_site_cannot_connect(self):
        client = self.connect(path=self.path(), headers={"Origin": "https://evil.example.com"})

        self.assertEqual(client.status, 403)

    def test_an_outside_visitor_needs_the_session_cookie_too(self):
        headers = {"Origin": f"https://{self.phone}"}
        self.assertEqual(self.connect(path=self.path(), host=self.phone, headers=headers).status, 403)

        session = self.server.access.login(self.pin)
        headers["Cookie"] = f"jarvis_session={session}"
        client = self.connect(path=self.path(), host=self.phone, headers=headers)
        self.assertEqual(client.status, 101)

    def test_microphone_audio_goes_straight_in_while_jarvis_listens_on_the_phone(self):
        client = self.connect(path=self.path())
        self.state.voice_mode = True
        self.state.voice_source = "browser"
        self.state.status = "listening"

        client.send_binary(bytes(FRAME_BYTES * 2 + 40))
        deadline = time.monotonic() + 2
        while self.state.browser_frames.qsize() < 2 and time.monotonic() < deadline:
            time.sleep(0.01)

        self.assertEqual(self.state.browser_frames.qsize(), 2)

    def test_audio_is_ignored_when_jarvis_is_not_listening(self):
        client = self.connect(path=self.path())

        client.send_binary(bytes(FRAME_BYTES))
        time.sleep(0.2)

        self.assertTrue(self.state.browser_frames.empty())

    def test_reply_clips_are_pushed_the_moment_they_exist_to_a_phone_that_asked_for_them(self):
        client = self.connect(path=self.path())
        client.send_text({"type": "hello", "voice": "browser"})
        client.receive_until(lambda m: m.get("type") == "state")  # connected and listening for clips
        time.sleep(0.2)

        clip_id = self.state.publish_clip(wav_bytes(bytes(960)), 0.02)
        pushed = client.receive_until(lambda m: isinstance(m, bytes))

        name_length = pushed[0]
        self.assertEqual(pushed[1 : 1 + name_length].decode(), clip_id)
        self.assertTrue(pushed[1 + name_length :].startswith(b"RIFF"))
        self.assertEqual(self.state.voice_source, "browser")

    def test_a_laptop_page_is_not_sent_clips(self):
        client = self.connect(path=self.path())
        client.send_text({"type": "hello", "voice": "server"})
        time.sleep(0.2)

        self.state.publish_clip(wav_bytes(bytes(960)), 0.02)

        with self.assertRaises((socket.timeout, AssertionError, TimeoutError)):
            client.receive_until(lambda m: isinstance(m, bytes), timeout=0.6)

    def test_the_phone_reports_a_clip_finished(self):
        client = self.connect(path=self.path())
        clip_id = self.state.publish_clip(wav_bytes(bytes(960)), 0.02)

        client.send_text({"type": "clip_done", "id": clip_id})

        self.assertTrue(self.state._clip_events[clip_id].wait(timeout=2))

    def test_garbage_messages_do_not_break_the_connection(self):
        client = self.connect(path=self.path())

        client.sock.sendall(masked_frame(OP_TEXT, b"not json"))
        client.sock.sendall(masked_frame(OP_TEXT, b"[1, 2]"))
        client.sock.sendall(masked_frame(OP_BINARY, b"\x01"))  # odd number of bytes: not audio
        client.send_text({"type": "unknown"})
        self.state.messages.append({"speaker": "Jarvis", "text": "Still here."})

        update = client.receive_until(lambda m: m.get("type") == "state" and m["state"]["messages"][-1]["text"] == "Still here.")
        self.assertEqual(update["type"], "state")


if __name__ == "__main__":
    unittest.main()
