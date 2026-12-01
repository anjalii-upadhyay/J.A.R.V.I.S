# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L41-42 class WebSocketError: The other side broke the protocol, or went away.
# L45-46 def accept_key
# L49-55 def is_upgrade_request
# L58-67 def encode_frame: A server-to-client frame. Servers never mask.
# L70-182 class WebSocket: One open connection. `send_*` can be called from any thread; `receive()…
#   L73-77 __init__
# L79 --- sending ---
#   L81-90 _send
#   L92-93 send_text
#   L95-96 send_binary
#   L98-99 send_ping
#   L101-107 close
# L109 --- receiving ---
#   L111-120 _read
#   L122-141 _read_frame
#   L143-182 receive: The next complete message as (opcode, payload), or None when the connec…
# ==== END FILE MAP ====
"""A small WebSocket (RFC 6455) server side for the Jarvis web console.

One WebSocket carries everything between a phone and the laptop: microphone audio going up, and status and
reply audio coming down, instead of the phone asking again every few hundred milliseconds. That is faster, and
it is a single request as far as a tunnel is concerned.

Only what the console needs is here: the handshake, text and binary messages, ping/pong and close. Client
messages must be masked, as the standard requires. Extensions and compression are not offered.
"""

import base64
import hashlib
import struct
import threading

import numpy as np

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
OP_CONTINUATION, OP_TEXT, OP_BINARY, OP_CLOSE, OP_PING, OP_PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA
MAX_MESSAGE_BYTES = 512 * 1024


class WebSocketError(Exception):
    """The other side broke the protocol, or went away."""


def accept_key(client_key: str) -> str:
    return base64.b64encode(hashlib.sha1((client_key + GUID).encode("ascii")).digest()).decode("ascii")


def is_upgrade_request(headers) -> bool:
    return (
        "websocket" in headers.get("Upgrade", "").casefold()
        and "upgrade" in headers.get("Connection", "").casefold()
        and headers.get("Sec-WebSocket-Version") == "13"
        and bool(headers.get("Sec-WebSocket-Key"))
    )


def encode_frame(opcode: int, payload: bytes) -> bytes:
    """A server-to-client frame. Servers never mask."""
    length = len(payload)
    if length < 126:
        header = struct.pack("!BB", 0x80 | opcode, length)
    elif length < 65536:
        header = struct.pack("!BBH", 0x80 | opcode, 126, length)
    else:
        header = struct.pack("!BBQ", 0x80 | opcode, 127, length)
    return header + payload


class WebSocket:
    """One open connection. `send_*` can be called from any thread; `receive()` from one reader thread."""

    def __init__(self, rfile, wfile):
        self._rfile = rfile
        self._wfile = wfile
        self._send_lock = threading.Lock()
        self.closed = False

    # --- sending ----------------------------------------------------------------------------

    def _send(self, opcode: int, payload: bytes) -> None:
        if self.closed:
            raise WebSocketError("The connection is closed.")
        try:
            with self._send_lock:
                self._wfile.write(encode_frame(opcode, payload))
                self._wfile.flush()
        except OSError as error:
            self.closed = True
            raise WebSocketError(str(error)) from error

    def send_text(self, text: str) -> None:
        self._send(OP_TEXT, text.encode("utf-8"))

    def send_binary(self, data: bytes) -> None:
        self._send(OP_BINARY, data)

    def send_ping(self) -> None:
        self._send(OP_PING, b"")

    def close(self, code: int = 1000) -> None:
        if not self.closed:
            try:
                self._send(OP_CLOSE, struct.pack("!H", code))
            except WebSocketError:
                pass
            self.closed = True

    # --- receiving --------------------------------------------------------------------------

    def _read(self, count: int) -> bytes:
        try:
            data = self._rfile.read(count)
        except OSError as error:  # the phone lost signal or closed the tab without saying goodbye
            self.closed = True
            raise WebSocketError(str(error)) from error
        if len(data) < count:
            self.closed = True
            raise WebSocketError("The connection was closed.")
        return data

    def _read_frame(self) -> tuple[bool, int, bytes]:
        first, second = self._read(2)
        final, opcode = bool(first & 0x80), first & 0x0F
        if first & 0x70:
            raise WebSocketError("Unsupported extension bits.")
        if not second & 0x80:
            raise WebSocketError("Client frames must be masked.")
        length = second & 0x7F
        if length == 126:
            (length,) = struct.unpack("!H", self._read(2))
        elif length == 127:
            (length,) = struct.unpack("!Q", self._read(8))
        if length > MAX_MESSAGE_BYTES:
            raise WebSocketError("Message too large.")
        mask = self._read(4)
        payload = self._read(length) if length else b""
        if payload:
            key = np.resize(np.frombuffer(mask, dtype=np.uint8), len(payload))
            payload = (np.frombuffer(payload, dtype=np.uint8) ^ key).tobytes()
        return final, opcode, payload

    def receive(self) -> tuple[int, bytes] | None:
        """The next complete message as (opcode, payload), or None when the connection has ended.

        Pings are answered and pongs are ignored without being returned.
        """
        message_opcode = None
        parts: list[bytes] = []
        size = 0
        while True:
            try:
                final, opcode, payload = self._read_frame()
            except WebSocketError:
                self.closed = True
                return None
            if opcode == OP_CLOSE:
                self.close()
                return None
            if opcode == OP_PING:
                try:
                    self._send(OP_PONG, payload)
                except WebSocketError:
                    return None
                continue
            if opcode == OP_PONG:
                continue
            if opcode in (OP_TEXT, OP_BINARY):
                if message_opcode is not None:
                    self.close(1002)
                    return None
                message_opcode = opcode
            elif opcode != OP_CONTINUATION or message_opcode is None:
                self.close(1002)
                return None
            parts.append(payload)
            size += len(payload)
            if size > MAX_MESSAGE_BYTES:
                self.close(1009)
                return None
            if final:
                return message_opcode, b"".join(parts)
