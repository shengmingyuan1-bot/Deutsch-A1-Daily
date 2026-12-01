# Speech authorization review and adapter boundary

Reviewed: 2026-12-01. This document grants no license or service permission.

## Findings

| Question | Finding / unresolved issue | Candidate action |
| --- | --- | --- |
| Edge TTS client code | Installed 7.4.2: LGPL-3.0-only AND MIT. Public Python imports, no library patch/vendoring observed. Distribution mode still matters. | No Edge package/adapter required or bundled here. |
| Edge Read Aloud service | Browser feature documentation is not a third-party SDK/service contract. No explicit unrestricted third-party consumer-endpoint grant was found in the reviewed materials. | No default request or fallback. |
| Katja / Conrad models | Hosted identifiers do not transfer a model license or right to ship weights. | No model files. |
| Existing MP3 output | No applicable public redistribution/commercial grant was established for the Edge-generated files. This is uncertainty, not a finding that every private use is illegal. | No MP3/cache/test/Base64 audio or backup assets. |
| Commercial use | Library use may be commercial subject to license duties. That does not clear the Edge service/output. Azure paid-tier terms address its own prebuilt-neural output and cannot be substituted for Edge terms. | Select an explicitly authorized service/agreement before a paid feature. |
| Limits / stability | No formal third-party quota/SLA for this consumer integration was established. Interfaces and availability can change; no numerical quota or uptime promise is asserted here. | Do not promise unlimited/free stable service or bypass controls. |
| Privacy | Online synthesis sends learning text and connection metadata to a third party. Edge's browser privacy documentation describes its browser flow; it is not a project-specific contract for a Python client. | Default is disabled and never sends text. Any future online adapter needs informed opt-in and a privacy review. |

## Implemented boundary

`voice_service.py` defines an immutable `SpeechRequest` and `SpeechProvider.synthesize(request) -> bytes`. A disabled provider is the only shipped default; `/api/tts` returns a clear 503 response. The frontend playback controls also do not create an audio request or invoke system speech. Changing a rate only changes local learning settings.

No adapter loading from an untrusted request or arbitrary module path is supported. Provider identity/configuration belongs to the operator, not to query parameters. Tests use an in-memory local stub; it is not a real audio service. Actual Edge/system/Piper/Azure adapters remain future work.

## Alternatives to review before implementation

- **System German speech:** confirm OS/browser terms, the installed voice and whether synthesis is local or remote; do not infer offline privacy from a friendly voice name. No recording/redistribution grant is assumed.
- **Piper:** review a specific engine/version and every actual model card plus its training/base-model chain. The current OHF engine is GPL-3.0-or-later; its project does not itself grant voice-model rights. A model-card dataset license is not automatically a model/output license. No engine/model was installed here.
- **Azure Speech:** an official authenticated service path is a stronger candidate for a paid feature, subject to the actual paid tier, agreement, output-use rights, limits, data handling and content permissions. This task does not create an account, key, paid resource or commercial entitlement.

## Primary sources and limits

- [edge-tts](https://github.com/rany2/edge-tts), [LICENSE](https://github.com/rany2/edge-tts/blob/master/LICENSE)
- [Edge Read Aloud feature](https://www.microsoft.com/en-us/edge/features/read-aloud): the supplied feature URL redirected and could not be fully retrieved by the review tool; no grant is inferred from that failure.
- [Edge Read Aloud privacy](https://learn.microsoft.com/en-us/legal/microsoft-edge/privacy#read-aloud)
- [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement)
- [Azure MCA Product Terms](https://www.microsoft.com/licensing/terms/en-US/product/MicrosoftAzure/MCA), Text-to-Speech Services section
- [Piper voice licensing](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md)

The personal edition's working Edge service was intentionally left unchanged. Personal use continuing to work is not evidence that hosted/commercial redistribution is authorized.
