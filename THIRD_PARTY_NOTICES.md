# Third-party and service rights / 第三方与服务权利

This public technical candidate uses only the Python standard library and browser primitives. It does **not** bundle the personal edition's Edge TTS adapter, installed packages, audio or voice models. Optional test execution uses separately installed Node.js. These runtimes are not distributed as binaries here.

## Personal-edition dependency audit (not installed by this candidate)

The installed `edge-tts 7.4.2` wheel declares **LGPL-3.0-only AND MIT**. Its LICENSE assigns MIT to `src/edge_tts/srt.py` and LGPLv3 to the remaining library, with referenced GPL text. The personal application imports the library through its public Python interface; it does not modify or vendor the library. Existing notices were retained in the personal project. This is a technical compliance observation, not a blanket legal opinion for every future distribution.

Redistribution/packaging of that library or a modified/bundled combined work requires the applicable notices, license texts and source/replacement/relinking conditions. Do not label the complete library MIT. This library license does not grant Microsoft service, voice-model or MP3 redistribution rights.

The personal Python 3.10/3.14 environments also used aiohttp (Apache-2.0 AND MIT), certifi (MPL-2.0), tabulate/attrs (MIT), typing-extensions/aiohappyeyeballs (PSF-2.0), aiosignal/frozenlist/multidict/propcache/yarl/async-timeout (Apache-family terms) and idna (BSD-3-Clause). Exact installed-version notices remain in the private project's audited snapshot. If any are later redistributed with this candidate, copy/review the actual version's notices and obligations rather than relying on this summary.

Primary library evidence: [version 7.4.2 LICENSE](https://github.com/rany2/edge-tts/blob/7.4.2/LICENSE), [current upstream LICENSE](https://github.com/rany2/edge-tts/blob/master/LICENSE).

Exact observed versions, metadata and distribution sources: [dependency inventory](docs/DEPENDENCY_INVENTORY.md). No runtime/package binary is included in this candidate.

## Four separate rights layers

- **Client code:** Edge TTS library licenses govern its code.
- **Hosted service:** Microsoft must authorize the intended third-party/API/service use; no unrestricted grant for the Edge consumer endpoint was established.
- **Voice model:** Katja/Conrad are hosted voice identifiers, not model files licensed to this project. A client license does not authorize redistribution of Microsoft model weights.
- **Output audio:** No explicit applicable Edge-output redistribution/commercial grant was established. No MP3 is included.

For a future paid Azure Speech integration, the reviewed Azure MCA terms contain a paid-tier prebuilt-neural-TTS output commercial-use provision. That is not an Edge consumer endpoint license and is subject to the actual applicable agreement and other requirements. No Azure service/account has been created here.

See [SPEECH_REVIEW.md](docs/SPEECH_REVIEW.md), [Microsoft Azure terms](https://www.microsoft.com/licensing/terms/en-US/product/MicrosoftAzure/MCA) and [Edge privacy documentation](https://learn.microsoft.com/en-us/legal/microsoft-edge/privacy#read-aloud).
