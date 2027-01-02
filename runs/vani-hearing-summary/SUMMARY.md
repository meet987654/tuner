# Side test: Vani Ultra Realtime (speech recognition part only)

Counts, percentages, intervals, versions and settings only. This is a side test and is
not part of the main Hinglish ranking.

Only the speech recognition encoder and its own decoder were run, not the full
speech-to-speech system. [Vani Ultra Realtime](https://github.com/subscriptions-vaniagent-com/vani-speech-speech-v1)
is by Kumar Gautam and Kumar Gagan (VaniAgent), licensed CC BY-NC 4.0. Its encoder is
modified from NVIDIA nemotron-3.5-asr-streaming-0.6b (OpenMDW-1.1).

## Main score (42 items: 15 Amounts, 10 Phone numbers, 9 PIN codes, 8 IDs)

Correct / total = percent (95% Wilson interval).

| Model | Audio | Strict | Sound-alike | Human-judged |
|---|---|---|---|---|
| Vani Ultra Realtime (speech recognition part only) | Clean | 34/42 = 81.0 (66.7-90.0) | 35/42 = 83.3 (69.4-91.7) | 40/42 = 95.2 (84.2-98.7) |
| Original Nemotron 3.5 | Clean | 35/42 = 83.3 (69.4-91.7) | 35/42 = 83.3 (69.4-91.7) | 38/42 = 90.5 (77.9-96.2) |
| Vani Ultra Realtime (speech recognition part only) | Phone audio (G.711) | 34/42 = 81.0 (66.7-90.0) | 35/42 = 83.3 (69.4-91.7) | 39/42 = 92.9 (81.0-97.5) |
| Original Nemotron 3.5 | Phone audio (G.711) | 33/42 = 78.6 (64.1-88.3) | 34/42 = 81.0 (66.7-90.0) | 38/42 = 90.5 (77.9-96.2) |

## By type

Dates and names are not in the main score and were not human-judged.

### Clean

| Type | Vani, strict | Vani, sound-alike | Vani, human-judged | Original, strict | Original, sound-alike | Original, human-judged |
|---|---|---|---|---|---|---|
| Amounts | 13/15 | 14/15 | 14/15 | 14/15 | 14/15 | 14/15 |
| Phone numbers | 7/10 | 7/10 | 9/10 | 9/10 | 9/10 | 10/10 |
| PIN codes | 8/9 | 8/9 | 9/9 | 6/9 | 6/9 | 7/9 |
| IDs | 6/8 | 6/8 | 8/8 | 6/8 | 6/8 | 7/8 |
| Dates | 12/16 | 12/16 | - | 12/16 | 12/16 | - |
| Names | 14/17 | 14/17 | - | 12/17 | 12/17 | - |

### Phone audio (G.711)

| Type | Vani, strict | Vani, sound-alike | Vani, human-judged | Original, strict | Original, sound-alike | Original, human-judged |
|---|---|---|---|---|---|---|
| Amounts | 13/15 | 14/15 | 14/15 | 13/15 | 14/15 | 14/15 |
| Phone numbers | 7/10 | 7/10 | 9/10 | 9/10 | 9/10 | 10/10 |
| PIN codes | 8/9 | 8/9 | 9/9 | 6/9 | 6/9 | 9/9 |
| IDs | 6/8 | 6/8 | 7/8 | 5/8 | 5/8 | 5/8 |
| Dates | 13/16 | 13/16 | - | 14/16 | 14/16 | - |
| Names | 12/17 | 12/17 | - | 11/17 | 11/17 | - |

## Paired difference, Vani minus original

Main score, percentage points, paired bootstrap over clips, 5000 resamples, seed 0.

| Audio | Score | Difference | 95% interval |
|---|---|---|---|
| Clean | Strict | -2.4 | -15.0 to +10.0 |
| Clean | Sound-alike | -0.0 | -11.9 to +11.4 |
| Clean | Human-judged | +4.8 | -4.3 to +14.3 |
| Phone audio (G.711) | Strict | +2.4 | -8.1 to +13.0 |
| Phone audio (G.711) | Sound-alike | +2.4 | -8.1 to +13.0 |
| Phone audio (G.711) | Human-judged | +2.4 | -5.3 to +10.6 |

## Clips and judging

- 59 scored clips per model and condition; 39 carry a main-score item.
- Failed answers: 0. Empty answers: 0.
- Human-judged = strict passes plus the author's Yes answers on strict misses.
- New answers, no AI suggestions: 25 judged, 14 Yes.
- Carried over from the first, AI-assisted judging round: 2, of which 2 Yes.

## Pinned versions

| What | Pin |
|---|---|
| Vani code | commit `8723573c5b3f53cda19425f8234eff99bc3ee98a` |
| Vani encoder `encoder/nemotron-hiphone-v2.nemo` | revision `b6ebc2b04597244d18a981aa241e630cee1ac48f`, SHA-256 `ab735bceedfa210c17a46977c479b9bbaa017545389b4f462714de12ef613f48` |
| Original `nemotron-3.5-asr-streaming-0.6b.nemo` | revision `ea30d66debe3740a08b573244286791d423d6b3e`, SHA-256 `210214ed94039bf6bfbb9a047c7fa289628db75b103e2bf6381fa78285436a74` |
| Decoder head | same for both, fingerprint `376c95189b637121` |
| Python | 3.12.16, WSL Ubuntu, CPU only |

## Settings, the same for both models

- Vani's loader (`amphionlive1/encoder.py`) and decoder head (`amphionlive1/user_asr.py`).
- Decoding as in Vani's `checks/heard.py`: language `hi-IN`, attention context `[56, 1]`
  (160 ms streaming window), 0.5 s of silence before each clip and 1 s after, greedy,
  at most 6 tokens per frame.
- fp32 on CPU, 6 threads, seed 0, one clip at a time, no network during transcription.
- No prompts, keyterms or retries. No setting changed after a score was seen.
- Same clips, answer key and frozen scoring rules (docs/scoring.md) as the main test.
  Phone audio is G.711 made from the same recordings.

## Limits

One speaker (the author), scripted lines, 42 items. The author judged the misses,
with model names hidden and no AI suggestions for the new answers, but knew they came from
these two models. 2 answers were carried over from the first judging round, which was
AI-assisted. Both models ran with a [56, 1] look-ahead, which is not in the model's
supported list. The recordings are private, so this test can't be fully reproduced.

## Installed packages

```
absl-py==2.5.1
accelerate==1.16.0
aiohappyeyeballs==2.7.1
aiohttp==3.14.5
aiosignal==1.4.0
alembic==1.20.1
annotated-doc==0.0.7
annotated-types==0.8.0
antlr4-python3-runtime==4.9.3
anyio==4.16.0
asttokens==3.0.2
attrs==26.1.0
audioread==3.1.0
braceexpand==0.1.7
certifi==2026.11.20
cffi==2.1.1
charset-normalizer==3.5.3
click==8.5.1
cloudpickle==3.0.0
colorlog==6.12.0
contourpy==1.3.3
cycler==0.12.1
cytoolz==1.2.0
datasets==3.6.0
decorator==5.3.2
defusedxml==0.7.1
dill==0.3.8
distance==0.1.3
docopt==0.6.2
editdistance==0.8.1
einops==0.8.2
executing==2.3.0
fiddle==0.3.0
filelock==4.6.1
flatbuffers==26.12.11
fonttools==4.69.1
frozenlist==1.8.0
fsspec==2024.12.0
g2p-en==2.1.0
gitdb==4.0.12
gitpython==3.2.1
graphviz==0.21
grpcio==1.86.1
h11==0.16.0
hf-xet==1.8.2
httpcore==1.0.9
httpx==0.29.0
huggingface-hub==1.33.0
hydra-core==1.3.2
idna==3.22
indic-numtowords==1.1.0
inflect==7.6.0
intervaltree==3.2.1
ipython==9.19.1
ipython-pygments-lexers==1.2.0
jaraco-functools==4.6.0
jedi==0.20.2
jinja2==3.1.6
jiwer==4.0.0
joblib==1.6.0
kaldi-python-io==1.2.2
kiwisolver==1.5.1
lazy-loader==0.6
levenshtein==0.28.0
lhotse==1.32.2
libcst==1.9.0
librosa==0.11.0
lightning==2.4.0
lightning-utilities==0.15.3
lilcom==1.8.2
llvmlite==0.49.0
loguru==0.7.3
mako==1.4.3
markdown==3.11.4
markdown-it-py==4.4.0
markupsafe==3.0.3
marshmallow==3.26.2
matplotlib==3.11.2
matplotlib-inline==0.2.2
mdurl==0.1.2
more-itertools==11.2.1
mpmath==1.3.0
msgpack==1.2.4
multidict==7.3.0
multiprocess==0.70.16
narwhals==2.31.0
nemo-toolkit==2.4.0rc0
networkx==3.7
nltk==3.10.4
numba==0.67.0
numpy==1.26.4
omegaconf==2.3.0
onnx==1.17.0
onnxruntime==1.32.0
optuna==4.9.0
packaging==24.2
pandas==3.0.6
parso==0.8.8
peft==0.20.0
pexpect==4.9.0
pillow==13.0.0
pip==26.3.1
plac==1.4.7
platformdirs==4.16.0
pooch==1.9.0
prompt-toolkit==3.0.53
propcache==0.5.4
protobuf==7.37.0
psutil==7.2.2
ptyprocess==0.7.0
pure-eval==0.2.4
pyannote-core==5.0.0
pyannote-database==5.1.3
pyannote-metrics==3.2.1
pyarrow==19.0.1
pybind11==3.1.0
pycparser==3.12
pydantic==2.14.4
pydantic-core==2.50.5
pydub==0.25.1
pygments==2.21.0
pyloudnorm==0.2.0
pyparsing==3.3.4
python-dateutil==2.9.0.post0
pytorch-lightning==2.6.6
pyyaml==6.0.3
rapidfuzz==4.0.1
regex==2026.12.10
requests==2.34.2
resampy==0.4.3
rich==15.0.0
ruamel-yaml==0.18.17
ruamel-yaml-clib==0.2.15
safetensors==0.8.0
scikit-learn==1.9.0
scipy==1.17.1
sentencepiece==0.2.2
sentry-sdk==3.1.0
setuptools==84.2.1
shellingham==1.5.4
silero-vad==6.2.1
six==1.17.0
smmap==5.0.3
sortedcontainers==2.4.0
soundfile==0.14.0
sox==1.5.0
soxr==1.2.0
sqlalchemy==2.1.10
stack-data==0.6.3
sympy==1.14.0
tabulate==0.10.0
tensorboard==2.20.0
tensorboard-data-server==0.7.2
termcolor==3.4.0
text-unidecode==1.3
text2num==3.1.0
texterrors==0.5.1
threadpoolctl==3.8.0
tokenizers==0.22.2
toolz==1.2.0
torch==2.10.0+cpu
torchaudio==2.10.0+cpu
torchdiffeq==0.2.5
torchmetrics==1.9.0
tqdm==4.70.2
traitlets==5.16.1
transformers==5.14.1
typeguard==4.7.0
typer==0.29.5
typing-extensions==4.16.0
typing-inspection==0.4.5
urllib3==2.8.1
wandb==0.28.0
wcwidth==0.9.6
webdataset==1.0.2
websockets==17.0.1
werkzeug==3.1.9
wget==3.2
wheel==0.48.0
whisper-normalizer==0.1.15
wrapt==2.3.0
xxhash==4.1.0
yarl==1.25.1
```
