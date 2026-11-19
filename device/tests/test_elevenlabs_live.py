"""The ElevenLabs provider against a fake ElevenLabs server, with the real SDK.

No account, no key and no agent are involved: the server below speaks the
same websocket protocol the SDK expects. It checks the wiring that matters
in a booth: the voice reaches the speaker, the microphone reaches the agent,
tools fire, an interruption cuts the audio, and a call that drops on the
server's side is noticed.
"""

import asyncio
import base64
import json
import logging

import pytest

pytest.importorskip("elevenlabs")
serve = pytest.importorskip("websockets.asyncio.server").serve

from talking_objects import config  # noqa: E402
from talking_objects.actions import ActionRegistry  # noqa: E402
from talking_objects.audio.device import AudioDevice  # noqa: E402
from talking_objects.devices.leds import validate_light  # noqa: E402
from talking_objects.providers import elevenlabs as provider_module  # noqa: E402
from talking_objects.providers.elevenlabs import ElevenLabsProvider  # noqa: E402


class FakeElevenLabs:
    """One scripted conversation."""

    def __init__(self, output_format="pcm_16000"):
        self.output_format = output_format
        self.received: list[dict] = []
        self.got = asyncio.Condition()
        self.hang_up = asyncio.Event()

    async def handler(self, ws):
        async def reader():
            async for raw in ws:
                async with self.got:
                    self.received.append(json.loads(raw))
                    self.got.notify_all()

        reading = asyncio.create_task(reader())
        await self.wait_for(lambda m: m.get("type") == "conversation_initiation_client_data")
        await ws.send(json.dumps({
            "type": "conversation_initiation_metadata",
            "conversation_initiation_metadata_event": {
                "conversation_id": "conv_test",
                "agent_output_audio_format": self.output_format,
                "user_input_audio_format": "pcm_16000",
            },
        }))
        await ws.send(json.dumps({"type": "agent_response",
                                  "agent_response_event": {"agent_response": " Hola, soy la cabina. "}}))
        await ws.send(json.dumps({"type": "audio", "audio_event": {
            "event_id": 1, "audio_base_64": base64.b64encode(bytes(640)).decode()}}))
        await ws.send(json.dumps({"type": "user_transcript",
                                  "user_transcription_event": {"user_transcript": "hola"}}))
        await ws.send(json.dumps({"type": "client_tool_call", "client_tool_call": {
            "tool_name": "light", "tool_call_id": "call_1", "parameters": {"color": "blue"}}}))
        await self.wait_for(lambda m: m.get("type") == "client_tool_result")
        await ws.send(json.dumps({"type": "ping", "ping_event": {"event_id": 7, "ping_ms": 20}}))
        await self.wait_for(lambda m: m.get("type") == "pong")
        await self.wait_for(lambda m: "user_audio_chunk" in m)
        await ws.send(json.dumps({"type": "interruption", "interruption_event": {"event_id": 1}}))
        await self.hang_up.wait()
        reading.cancel()

    async def wait_for(self, match, timeout=5):
        async with self.got:
            await asyncio.wait_for(
                self.got.wait_for(lambda: any(match(m) for m in self.received)), timeout)
        return next(m for m in self.received if match(m))


async def run_call(monkeypatch, fake):
    async with serve(fake.handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        minted = []

        def mint(_cfg):
            minted.append(1)
            return f"ws://127.0.0.1:{port}"

        monkeypatch.setattr(provider_module, "fetch_signed_url", mint)

        audio = AudioDevice(config.AudioConfig(), null=True)
        audio.start()
        played, flushed = [], []
        monkeypatch.setattr(audio, "play", played.append)
        monkeypatch.setattr(audio, "flush_output", lambda: flushed.append(1))

        fired = []

        async def light(args):
            fired.append(args)

        actions = ActionRegistry()
        actions.register("light", light, validate=validate_light)
        heard = []

        provider = ElevenLabsProvider(config.ElevenLabsConfig("agent_test", "key_test"), audio)
        provider.set_context({"mood": "calma"})
        try:
            await provider.prefetch()
            session = await provider.start(actions, on_transcript=lambda s, t: heard.append((s, t)))
            result = await fake.wait_for(lambda m: m.get("type") == "client_tool_result")
            mic = await fake.wait_for(lambda m: "user_audio_chunk" in m)
            for _ in range(100):  # the interruption arrives last
                if flushed:
                    break
                await asyncio.sleep(0.02)

            # The server hangs up: the session must notice by itself.
            fake.hang_up.set()
            await asyncio.wait_for(session.wait_closed(), 5)
            await actions.drain()
        finally:
            if provider._renewer is not None:
                provider._renewer.cancel()
            audio.stop()
        return {"played": played, "flushed": flushed, "fired": fired, "heard": heard,
                "result": result, "mic": mic, "minted": minted, "fake": fake}


async def test_a_whole_call(monkeypatch):
    r = await run_call(monkeypatch, FakeElevenLabs())

    init = r["fake"].received[0]
    assert init["type"] == "conversation_initiation_client_data"
    assert init["dynamic_variables"] == {"mood": "calma"}  # the context reaches the agent

    assert r["heard"] == [("agent", "Hola, soy la cabina."), ("visitor", "hola")]
    assert [len(p) for p in r["played"]] == [1920]  # 640 bytes at 16 kHz -> 48 kHz
    assert r["fired"] == [{"color": "blue", "effect": "solid", "seconds": 6.0}]
    assert r["result"]["tool_call_id"] == "call_1" and r["result"]["is_error"] is False
    assert json.loads(r["result"]["result"]) == {"ok": True}
    assert len(base64.b64decode(r["mic"]["user_audio_chunk"])) == 8000  # 250 ms at 16 kHz
    assert r["flushed"]  # the interruption cut what was left to play
    assert len(r["minted"]) == 1  # the prefetched URL was used: no second round trip


async def test_a_wrong_audio_format_is_reported(monkeypatch, caplog):
    with caplog.at_level(logging.ERROR, logger="talking_objects.elevenlabs"):
        await run_call(monkeypatch, FakeElevenLabs(output_format="ulaw_8000"))
    assert any("ulaw_8000" in rec.getMessage() for rec in caplog.records)
