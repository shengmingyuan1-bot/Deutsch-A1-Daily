"""Provider-neutral boundary. No online provider or voice model is bundled.

The public preview always starts disabled. A future adapter must be separately
reviewed, licensed and explicitly enabled by its operator.
"""
from dataclasses import dataclass
from typing import Protocol

VOICES = {'default'}
RATES = {'-25%', '-15%', '+0%'}


class SpeechUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class SpeechRequest:
    text: str
    voice: str = 'default'
    rate: str = '-15%'
    language: str = 'de-DE'


class SpeechProvider(Protocol):
    provider_id: str

    def synthesize(self, request: SpeechRequest) -> bytes:
        """Return authorized audio/mpeg data or raise a clear exception."""
        ...


class DisabledProvider:
    provider_id = 'disabled'

    def synthesize(self, request: SpeechRequest) -> bytes:
        raise SpeechUnavailable('公开技术候选版默认关闭语音；未发送文本、未调用在线服务。授权明确后才接入供应商。')


_provider: SpeechProvider = DisabledProvider()


def voice_status():
    return '语音默认关闭（无在线请求、无模型、无已发布音频）'


def get_audio(text, voice, rate):
    # Do not even read an imported MP3 cache when the provider is disabled.
    request = SpeechRequest(text=text, voice=voice, rate=rate)
    return _provider.synthesize(request)
