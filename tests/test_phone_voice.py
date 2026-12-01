# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L38-43 class FakePlanner
# L46-48 class FakeBrowserLoop
# L51-70 class FakeSpeaker
# L73-79 class TestServer
# L82-86 def wait_until
# L89-122 class WebTestCase
# L125-139 class LaptopAccessTests
# L142-148 class RemoteAccessOffTests
# L151-222 class RemoteLoginTests
# L225-293 class PhoneAudioTests
# L296-366 class ClipPlaybackTests
# L369-484 class BargeInTests: Talking over Jarvis on the phone.
# L487-551 class LaptopBargeInTests: On the laptop the microphone stays open during voice mode so you can ta…
# L554-623 class BargeInWatcherTests: The real detector on real audio: speech over Jarvis stops it, quiet noi…
# L626-670 class PhoneVoiceLoopTests
# ==== END FILE MAP ====
import contextlib
import io
import http.client
import json
import os
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from jarvis.web.server import JarvisRequestHandler, JarvisState
from jarvis.voice.microphone import FRAME_BYTES
from jarvis.web.remote_access import RemoteAccess
from jarvis.voice.speech import ClipOutput, wav_bytes

PHONE_HOST = "quiet-fox-12.ngrok-free.app"
PIN = "246810"


class FakePlanner:
    def plan(self, _message):
        return {"reply": "Hi.", "actions": []}

    def add_action_results(self, _results):
        pass


class FakeBrowserLoop:
    def close(self):
        pass


class FakeSpeaker:
    def __init__(self):
        self.generation = 0
        self.audio_count = 0
        self.said = []

    def say(self, text):
        self.said.append(text)

    def say_prepared(self, group="filler"):
        return False

    def stop(self):
        self.generation += 1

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


def wait_until(condition, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


class WebTestCase(unittest.TestCase):
    pin = PIN

    def setUp(self):
        self.speaker = FakeSpeaker()
        self.state = JarvisState(FakePlanner(), FakeBrowserLoop(), self.speaker)
        self.server = TestServer(self.state, RemoteAccess(self.pin))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.local = f"127.0.0.1:{self.port}"

    def call(self, method, path, *, host=None, headers=None, body=None, json_body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        request_headers = {"Host": host or self.local, **(headers or {})}
        if json_body is not None:
            body = json.dumps(json_body).encode()
            request_headers["Content-Type"] = "application/json"
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        data = response.read()
        result = (response.status, dict(response.getheaders()), data)
        connection.close()
        return result

    def local_headers(self, **extra):
        return {"X-Jarvis-Token": self.state.token, **extra}

    def sign_in(self):
        status, headers, _ = self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": PIN})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";")[0]
        return {"Cookie": cookie, "X-Jarvis-Token": self.state.token, "Origin": f"https://{PHONE_HOST}"}


class LaptopAccessTests(WebTestCase):
    def test_the_laptop_itself_needs_no_login(self):
        status, _, page = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="mic-button"', page)
        self.assertIn(self.state.token.encode(), page)

        status, _, data = self.call("GET", "/api/state", headers=self.local_headers())
        self.assertEqual(status, 200)
        self.assertIn("voice_source", json.loads(data))

    def test_an_unknown_host_is_refused_even_with_the_token(self):
        status, _, _ = self.call("GET", "/api/state", host="evil.example.com", headers=self.local_headers())

        self.assertEqual(status, 403)


class RemoteAccessOffTests(WebTestCase):
    pin = ""

    def test_tunnel_addresses_are_refused_when_no_pin_is_configured(self):
        status, _, _ = self.call("GET", "/", host=PHONE_HOST)

        self.assertEqual(status, 403)


class RemoteLoginTests(WebTestCase):
    def test_a_visitor_without_a_session_only_sees_the_pin_page(self):
        status, _, page = self.call("GET", "/", host=PHONE_HOST)

        self.assertEqual(status, 200)
        self.assertIn(b"Enter your PIN", page)
        self.assertNotIn(self.state.token.encode(), page)

    def test_the_token_alone_is_not_enough_from_outside(self):
        status, _, _ = self.call("GET", "/api/state", host=PHONE_HOST, headers=self.local_headers())

        self.assertEqual(status, 403)

    def test_a_wrong_pin_is_refused(self):
        status, headers, _ = self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": "000000"})

        self.assertEqual(status, 401)
        self.assertNotIn("Set-Cookie", headers)

    def test_the_right_pin_gives_a_locked_down_cookie_and_unlocks_the_console(self):
        status, headers, _ = self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": PIN})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"]
        for attribute in ("HttpOnly", "Secure", "SameSite=Strict"):
            self.assertIn(attribute, cookie)

        session = {"Cookie": cookie.split(";")[0]}
        status, _, page = self.call("GET", "/", host=PHONE_HOST, headers=session)
        self.assertEqual(status, 200)
        self.assertIn(self.state.token.encode(), page)
        status, _, _ = self.call(
            "GET", "/api/state", host=PHONE_HOST, headers={**session, "X-Jarvis-Token": self.state.token}
        )
        self.assertEqual(status, 200)

    def test_repeated_wrong_pins_lock_logins_out(self):
        statuses = [
            self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": "000000"})[0] for _ in range(5)
        ]
        locked, _, _ = self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": PIN})

        self.assertEqual(statuses[:4], [401] * 4)
        self.assertEqual(statuses[4], 429)
        self.assertEqual(locked, 429)

    def test_a_login_from_another_site_is_refused(self):
        status, _, _ = self.call(
            "POST",
            "/api/login",
            host=PHONE_HOST,
            headers={"Origin": "https://evil.example.com"},
            json_body={"pin": PIN},
        )

        self.assertEqual(status, 400)

    def test_login_is_not_offered_on_the_laptop(self):
        status, _, _ = self.call("POST", "/api/login", json_body={"pin": PIN})

        self.assertEqual(status, 400)

    def test_destructive_confirmations_are_refused_from_outside(self):
        headers = self.sign_in()
        body = {"plan_id": "x", "confirmation": "DELETE something"}

        status, _, data = self.call("POST", "/api/confirm", host=PHONE_HOST, headers=headers, json_body=body)

        self.assertEqual(status, 403)
        self.assertIn(b"only be confirmed on the laptop", data)
        with patch.dict(os.environ, {"JARVIS_REMOTE_ALLOW_DELETE": "1"}):
            status, _, _ = self.call("POST", "/api/confirm", host=PHONE_HOST, headers=headers, json_body=body)
        self.assertEqual(status, 409)  # allowed through, then refused because there is no such plan


class PhoneAudioTests(WebTestCase):
    def listening_on_phone(self):
        self.state.voice_mode = True
        self.state.voice_source = "browser"
        self.state.status = "listening"

    def send_audio(self, data, **kwargs):
        headers = {**self.sign_in(), "Content-Type": "application/octet-stream"}
        return self.call("POST", "/api/audio", host=PHONE_HOST, headers=headers, body=data, **kwargs)

    def test_audio_is_dropped_unless_jarvis_is_listening_on_the_phone(self):
        status, _, data = self.send_audio(bytes(FRAME_BYTES))

        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data), {"listening": False})
        self.assertTrue(self.state.browser_frames.empty())

    def test_audio_is_cut_into_whole_frames_for_the_recorder(self):
        self.listening_on_phone()

        status, _, data = self.send_audio(bytes(FRAME_BYTES * 2 + 100))

        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data), {"listening": True})
        self.assertEqual(self.state.browser_frames.qsize(), 2)
        self.send_audio(bytes(FRAME_BYTES - 100))  # completes the third frame
        self.assertEqual(self.state.browser_frames.qsize(), 3)

    def test_odd_sized_or_wrongly_typed_audio_is_refused(self):
        self.listening_on_phone()
        status, _, _ = self.send_audio(bytes(FRAME_BYTES + 1))
        self.assertEqual(status, 400)

        headers = {**self.sign_in(), "Content-Type": "application/json"}
        status, _, _ = self.call("POST", "/api/audio", host=PHONE_HOST, headers=headers, body=b"{}")
        self.assertEqual(status, 415)

    def test_audio_needs_a_session_when_it_comes_from_outside(self):
        self.listening_on_phone()
        headers = {"X-Jarvis-Token": self.state.token, "Content-Type": "application/octet-stream"}

        status, _, _ = self.call("POST", "/api/audio", host=PHONE_HOST, headers=headers, body=bytes(FRAME_BYTES))

        self.assertEqual(status, 403)
        self.assertTrue(self.state.browser_frames.empty())

    def test_a_request_from_the_phone_moves_jarvis_s_voice_to_the_phone(self):
        headers = {**self.sign_in(), "X-Jarvis-Voice": "browser"}
        self.call("POST", "/api/chat", host=PHONE_HOST, headers=headers, json_body={"message": "Hello"})
        self.assertEqual(self.state.voice_source, "browser")

        self.call("POST", "/api/chat", headers=self.local_headers(**{"X-Jarvis-Voice": "server"}), json_body={"message": "Hi"})
        self.assertEqual(self.state.voice_source, "server")

    def test_a_reply_clip_can_be_fetched_and_reported_finished(self):
        clip_id = self.state.publish_clip(wav_bytes(bytes(480)), 0.01)
        headers = self.sign_in()

        status, response_headers, data = self.call("GET", f"/api/speech/{clip_id}", host=PHONE_HOST, headers=headers)
        self.assertEqual(status, 200)
        self.assertEqual(response_headers["Content-Type"], "audio/wav")
        self.assertTrue(data.startswith(b"RIFF"))
        self.assertEqual(self.state.snapshot()["speech"], [{"id": clip_id, "seconds": 0.01}])

        self.call("POST", "/api/speech/done", host=PHONE_HOST, headers=headers, json_body={"id": clip_id})
        self.assertTrue(self.state._clip_events[clip_id].is_set())

        status, _, _ = self.call("GET", "/api/speech/unknown", host=PHONE_HOST, headers=headers)
        self.assertEqual(status, 404)


class ClipPlaybackTests(unittest.TestCase):
    def make_state(self):
        speaker = FakeSpeaker()
        return JarvisState(FakePlanner(), FakeBrowserLoop(), speaker), speaker

    def test_jarvis_stays_speaking_until_the_phone_reports_the_clip_finished(self):
        state, _ = self.make_state()
        clip_id = state.publish_clip(wav_bytes(bytes(480)), 0.01)
        finished = threading.Event()
        threading.Thread(target=lambda: (state.wait_for_clip(clip_id, 5), finished.set()), daemon=True).start()

        self.assertFalse(finished.wait(timeout=0.3))
        state.clip_finished(clip_id)

        self.assertTrue(finished.wait(timeout=2))
        self.assertEqual(state.snapshot()["speech"], [])

    def test_cutting_off_a_reply_ends_the_wait_and_clears_the_clip(self):
        state, speaker = self.make_state()
        clip_id = state.publish_clip(wav_bytes(bytes(480)), 0.01)
        finished = threading.Event()
        threading.Thread(target=lambda: (state.wait_for_clip(clip_id, 5), finished.set()), daemon=True).start()

        speaker.stop()

        self.assertTrue(finished.wait(timeout=2))
        self.assertEqual(state.snapshot()["speech"], [])

    def test_only_a_few_clips_are_kept(self):
        state, _ = self.make_state()

        ids = [state.publish_clip(wav_bytes(bytes(480)), 0.01) for _ in range(6)]

        self.assertIsNone(state.get_clip(ids[0]))
        self.assertIsNotNone(state.get_clip(ids[-1]))

    def test_the_output_goes_to_the_phone_or_the_laptop_speaker(self):
        state, _ = self.make_state()

        state.voice_source = "browser"
        self.assertIsInstance(state.open_voice_output(), ClipOutput)
        with patch("jarvis.web.server.PyAudioOutput", return_value="laptop speaker"):
            state.voice_source = "server"
            self.assertEqual(state.open_voice_output(), "laptop speaker")

    def test_a_clip_output_publishes_nothing_when_the_reply_was_cut_off(self):
        published = []
        output = ClipOutput(lambda wav, seconds: published.append(wav) or "id", lambda *_: None, aborted=lambda: True)

        output.write(bytes(480))
        output.close()

        self.assertEqual(published, [])

    def test_a_clip_output_publishes_one_wav_and_waits_for_it(self):
        published, waited = [], []
        output = ClipOutput(
            lambda wav, seconds: published.append((wav, seconds)) or "clip1",
            lambda clip_id, seconds: waited.append((clip_id, seconds)),
            aborted=lambda: False,
        )

        output.write(bytes(480))
        output.write(bytes(480))
        output.close()

        self.assertEqual(len(published), 1)
        wav, seconds = published[0]
        self.assertTrue(wav.startswith(b"RIFF") and wav[8:12] == b"WAVE")
        self.assertAlmostEqual(seconds, 0.02)
        self.assertEqual(waited[0][0], "clip1")


class BargeInTests(unittest.TestCase):
    """Talking over Jarvis on the phone."""

    def make_state(self, planner=None):
        speaker = FakeSpeaker()
        return JarvisState(planner or FakePlanner(), FakeBrowserLoop(), speaker), speaker

    def busy_on_phone(self, state, status="thinking"):
        state.voice_mode = True
        state.voice_source = "browser"
        state.status = status

    def test_while_jarvis_thinks_audio_goes_to_the_interruption_watcher(self):
        state, _ = self.make_state()
        self.busy_on_phone(state)
        state._monitor_running = True

        state.browser_audio(bytes(FRAME_BYTES * 2))

        self.assertEqual(state._barge_queue.qsize(), 2)
        self.assertTrue(state.browser_frames.empty())

    def test_without_the_watcher_audio_during_thinking_is_dropped(self):
        state, _ = self.make_state()
        self.busy_on_phone(state)

        state.browser_audio(bytes(FRAME_BYTES * 2))

        self.assertTrue(state._barge_queue.empty())
        self.assertTrue(state.browser_frames.empty())

    def test_interrupting_silences_jarvis_and_keeps_what_you_said(self):
        state, speaker = self.make_state()
        self.busy_on_phone(state)
        state._monitor_running = True
        before = speaker.generation

        state._interrupt([b"a" * FRAME_BYTES, b"b" * FRAME_BYTES])
        state.browser_audio(b"c" * FRAME_BYTES)  # you keep talking while Jarvis winds down

        self.assertGreater(speaker.generation, before)
        self.assertEqual(state.barge_ins, 1)
        heard = [state.browser_frames.get_nowait()[:1] for _ in range(state.browser_frames.qsize())]
        self.assertEqual(heard, [b"a", b"b", b"c"])

    def test_the_interrupted_answer_is_not_spoken_and_your_words_are_heard_next(self):
        holder = {}

        class InterruptedPlanner(FakePlanner):
            def plan(self, message):
                holder["state"]._interrupt([bytes(FRAME_BYTES)] * 3)  # you cut in while it was thinking
                return super().plan(message)

        state, speaker = self.make_state(InterruptedPlanner())
        holder["state"] = state
        backlog = []

        def fake_transcribe(stop_event, on_transcribing, frame_queue=None, **_options):
            if not backlog:
                backlog.append(None)
                on_transcribing()
                return "What is the capital of France?"
            backlog.append(frame_queue.qsize())
            stop_event.wait(timeout=2)
            return ""

        with patch.dict(os.environ, {"JARVIS_BARGE_IN": "off"}):  # the watcher itself is tested separately
            with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
                state.start_microphone("browser")
                self.assertTrue(wait_until(lambda: len(backlog) >= 2))
                state.cancel_microphone()
                wait_until(lambda: not state.snapshot()["voice_mode"])

        self.assertEqual(backlog[1], 3)  # the words you said over Jarvis were waiting for the next listen
        self.assertEqual(speaker.said, [])  # and the answer you talked over was never spoken

    def test_cutting_in_on_a_plan_drops_the_plan_and_listens(self):
        """A plan that needs the screen is dropped when you cut in. (A voice-approvable plan stays: what you say decides
        it, D107.)"""
        holder = {}
        action = {"name": "wifi_off", "arguments": {}, "destructive": False}

        class InterruptedPlanner(FakePlanner):
            def plan(self, message):
                holder["state"]._interrupt([bytes(FRAME_BYTES)])
                return {"reply": "Wi-Fi off, coming up.", "actions": [action]}

        state, _ = self.make_state(InterruptedPlanner())
        holder["state"] = state
        calls = []

        def fake_transcribe(stop_event, on_transcribing, frame_queue=None, **_options):
            calls.append(1)
            if len(calls) == 1:
                on_transcribing()
                return "Calculate two plus two."
            stop_event.wait(timeout=2)
            return ""

        with patch.dict(os.environ, {"JARVIS_BARGE_IN": "off"}):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
                state.start_microphone("browser")
                self.assertTrue(wait_until(lambda: len(calls) >= 2))
                snapshot = state.snapshot()
                state.cancel_microphone()
                wait_until(lambda: not state.snapshot()["voice_mode"])

        self.assertIsNone(snapshot["pending_plan"])
        self.assertEqual(snapshot["last_plan"]["status"], "cancelled")
        self.assertIn("You cut in, so I dropped that plan. Nothing was run.", [m["text"] for m in snapshot["messages"]])

    def test_interrupting_is_on_for_the_phone_only_and_can_be_turned_off(self):
        self.assertTrue(JarvisState._barge_in_enabled("browser"))
        self.assertFalse(JarvisState._barge_in_enabled("server"))
        with patch.dict(os.environ, {"JARVIS_BARGE_IN": "off"}):
            self.assertFalse(JarvisState._barge_in_enabled("browser"))


class LaptopBargeInTests(unittest.TestCase):
    """On the laptop the microphone stays open during voice mode so you can talk over Jarvis."""

    def test_the_laptop_microphone_stays_open_and_feeds_the_recorder(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.laptop_barge_in = True
        closed = []

        class FakeStream:
            def stop_stream(self):
                closed.append("stream")

            def close(self):
                pass

        class FakeAudio:
            def terminate(self):
                closed.append("audio")

        seen = {}

        def fake_transcribe(stop_event, on_transcribing, frame_queue=None, **_options):
            seen["queue"] = frame_queue
            state._route_audio(bytes(FRAME_BYTES * 2))  # the open microphone delivers audio while listening
            seen["frames"] = frame_queue.qsize()
            stop_event.wait(timeout=2)
            return ""

        with patch.object(JarvisState, "_open_laptop_microphone", return_value=(FakeAudio(), FakeStream())):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
                state.start_microphone("server")
                self.assertTrue(wait_until(lambda: "frames" in seen))
                self.assertTrue(state._monitor_running)
                state.cancel_microphone()
                self.assertTrue(wait_until(lambda: not state.snapshot()["voice_mode"]))

        self.assertIs(seen["queue"], state.browser_frames)
        self.assertEqual(seen["frames"], 2)
        self.assertEqual(closed, ["stream", "audio"])

    def test_it_can_be_turned_off(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.laptop_barge_in = True
        with patch.dict(os.environ, {"JARVIS_BARGE_IN": "off"}):
            self.assertFalse(state._barge_in_enabled_for("server"))
        self.assertTrue(state._barge_in_enabled_for("server"))

    def test_without_a_microphone_voice_mode_still_works(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.laptop_barge_in = True
        calls = []

        def fake_transcribe(stop_event, on_transcribing, **options):
            calls.append(options)
            stop_event.wait(timeout=2)
            return ""

        with patch.object(JarvisState, "_open_laptop_microphone", side_effect=OSError("no microphone")):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
                state.start_microphone("server")
                self.assertTrue(wait_until(lambda: calls))
                state.cancel_microphone()
                wait_until(lambda: not state.snapshot()["voice_mode"])

        self.assertNotIn("frame_queue", calls[0])  # fell back to opening the microphone per sentence


class BargeInWatcherTests(unittest.TestCase):
    """The real detector on real audio: speech over Jarvis stops it, quiet noise does not."""

    @classmethod
    def setUpClass(cls):
        import numpy as np

        from jarvis.voice.speech import KokoroVoice

        pcm24 = np.frombuffer(KokoroVoice(voice="af_heart").synthesize("Wait, stop, that's not what I meant at all."), dtype=np.int16)
        pcm16 = np.interp(np.arange(0, len(pcm24), 1.5), np.arange(len(pcm24)), pcm24.astype(np.float32)).astype(np.int16)
        cls.speech = pcm16.tobytes()
        rng = np.random.default_rng(1)
        cls.noise = (rng.normal(0, 60, 16000 * 3)).astype(np.int16).tobytes()  # a quiet hiss, like a room

    def watch(self, audio):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.voice_mode = True
        state.voice_source = "browser"
        state.status = "thinking"
        state._monitor_running = True
        stop = threading.Event()
        threading.Thread(target=state._run_barge_monitor, args=(stop,), daemon=True).start()
        for offset in range(0, len(audio), FRAME_BYTES):
            state.browser_audio(audio[offset : offset + FRAME_BYTES])
            time.sleep(0.004)
        wait_until(lambda: state.barge_ins > 0, timeout=3)
        stop.set()
        return state

    def test_talking_over_jarvis_is_noticed(self):
        state = self.watch(self.speech)

        self.assertEqual(state.barge_ins, 1)
        self.assertGreater(state.browser_frames.qsize(), 3)  # the start of what you said was kept

    def test_quiet_background_noise_does_not_cut_jarvis_off(self):
        state = self.watch(self.noise)

        self.assertEqual(state.barge_ins, 0)

    def watch_with_voice(self, score):
        """D87: with a voice print, cutting Jarvis off needs a match of at least 0.40 (a short command needs 0.33)."""
        from jarvis.voice.voiceprint import VoiceCheck

        class Gate:
            active = True
            in_conversation = True

            def check(self, samples, **_):
                return VoiceCheck(score is not None and score >= 0.33, score, 0.2 if score is None else 1.0)

        with patch("jarvis.web.server.voiceprint.VoiceGate", return_value=Gate()):
            original = JarvisState.__init__

            def init(state, *args, **kwargs):
                original(state, *args, **kwargs)
                state.voice_gate = Gate()

            with patch.object(JarvisState, "__init__", init), contextlib.redirect_stdout(io.StringIO()):
                return self.watch(self.speech)

    def test_a_weak_match_no_longer_cuts_jarvis_off(self):
        self.assertEqual(self.watch_with_voice(0.36).barge_ins, 0)

    def test_the_owner_still_cuts_in(self):
        self.assertEqual(self.watch_with_voice(0.5).barge_ins, 1)

    def test_a_clip_too_short_to_score_does_not_crash_the_watcher(self):
        self.assertEqual(self.watch_with_voice(None).barge_ins, 0)


class PhoneVoiceLoopTests(unittest.TestCase):
    def test_voice_mode_on_the_phone_reads_audio_from_the_phone_queue(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        seen = {}

        def fake_transcribe(stop_event, on_transcribing, frame_queue=None, **_options):
            seen["queue"] = frame_queue
            stop_event.wait(timeout=2)
            return ""

        with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
            state.start_microphone("browser")
            self.assertTrue(wait_until(lambda: "queue" in seen))
            snapshot = state.snapshot()
            state.cancel_microphone()
            self.assertTrue(wait_until(lambda: not state.snapshot()["voice_mode"]))

        self.assertIs(seen["queue"], state.browser_frames)
        self.assertEqual(snapshot["voice_source"], "browser")

    def test_audio_left_over_from_before_a_listen_is_thrown_away(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.browser_frames.put(b"old")
        state._browser_buffer.extend(b"xx")
        seen = {}

        def fake_transcribe(stop_event, on_transcribing, frame_queue=None, **_options):
            seen["backlog"] = frame_queue.qsize()
            stop_event.wait(timeout=2)
            return ""

        with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
            state.start_microphone("browser")
            self.assertTrue(wait_until(lambda: "backlog" in seen))
            state.cancel_microphone()
            wait_until(lambda: not state.snapshot()["voice_mode"])

        self.assertEqual(seen["backlog"], 0)
        self.assertEqual(len(state._browser_buffer), 0)

    def test_an_unknown_voice_source_is_refused(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())

        with self.assertRaisesRegex(ValueError, "Voice source"):
            state.start_microphone("satellite")


if __name__ == "__main__":
    unittest.main()
