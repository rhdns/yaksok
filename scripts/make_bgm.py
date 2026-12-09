"""시연 영상 밑에 깔 배경음악을 직접 만든다 (저작권 걱정 없는 자작곡).

잔잔한 F장조 4마디 반복: 패드 + 베이스 + 실로폰 같은 분산화음 + 아주 작은 셰이커.
실행: python scripts/make_bgm.py <초> <출력.wav>   (record_demo.py 가 불러 쓴다)
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 84
BEAT = 60 / BPM
BAR = BEAT * 4

# 화음(미디 번호): Fmaj7 · Am7 · Dm7 · B♭maj7 — 한 마디씩
CHORDS = [
    (41, [53, 57, 60, 64]),   # F
    (45, [52, 57, 60, 64]),   # Am
    (38, [53, 57, 60, 62]),   # Dm
    (46, [53, 58, 62, 65]),   # B♭
]
ARP = [0, 1, 2, 3, 2, 1, 2, 3]   # 8분음표 순서 (화음 안 음 번호)


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def add(buf: np.ndarray, start: float, sig: np.ndarray, pan: float = 0.0) -> None:
    i = int(start * SR)
    if i < 0:                       # 시작 전 부분은 잘라 낸다
        sig, i = sig[-i:], 0
    if i >= buf.shape[1]:
        return
    sig = sig[: buf.shape[1] - i]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[0, i:i + len(sig)] += sig * l
    buf[1, i:i + len(sig)] += sig * r


def pad(m: int, dur: float) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = sum(np.sin(2 * np.pi * f * d * t + p) for d, p in ((1.0, 0), (1.003, 1.3), (0.997, 2.1)))
    s += 0.25 * np.sin(2 * np.pi * 2 * f * t) + 0.08 * np.sin(2 * np.pi * 3 * f * t)
    env = np.minimum(1, t / 0.9) * np.minimum(1, (dur - t) / 0.9)
    lfo = 1 + 0.08 * np.sin(2 * np.pi * 0.25 * t)
    return s * env * lfo / 3.4


def bass(m: int, dur: float) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return s * np.exp(-t * 2.2) * np.minimum(1, t / 0.01)


def bell(m: int, dur: float = 1.6) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6) \
        + 0.12 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 10)
    return s * np.exp(-t * 3.2) * np.minimum(1, t / 0.004)


def shaker(rng: np.random.Generator) -> np.ndarray:
    n = int(0.08 * SR)
    noise = rng.standard_normal(n)
    noise = np.diff(noise, prepend=0)          # 높은 소리만 남기기
    return noise * np.exp(-np.arange(n) / SR * 60)


def reverb(x: np.ndarray, rng: np.random.Generator, secs: float = 2.4, wet: float = 0.28) -> np.ndarray:
    n = int(secs * SR)
    ir = rng.standard_normal((2, n)) * np.exp(-np.arange(n) / SR * 3.0)
    ir[:, : int(0.02 * SR)] = 0
    size = 1 << int(np.ceil(np.log2(x.shape[1] + n)))
    out = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, : x.shape[1]]
    out /= np.max(np.abs(out)) + 1e-9
    return x * (1 - wet) + out * wet * np.max(np.abs(x))


def make(seconds: float, path: Path) -> None:
    rng = np.random.default_rng(7)
    total = seconds + 4
    buf = np.zeros((2, int(total * SR)))
    bars = int(np.ceil(total / BAR))
    for b in range(bars):
        t0 = b * BAR
        root, notes = CHORDS[b % 4]
        section = (b // 8) % 2             # 8마디마다 분산화음 세기를 바꿔 덜 지루하게
        for k, m in enumerate(notes):
            add(buf, t0 - 0.3, pad(m, BAR + 0.9) * 0.16, pan=(k - 1.5) * 0.35)
        add(buf, t0, bass(root, BEAT * 2) * 0.34)
        add(buf, t0 + BEAT * 2, bass(root, BEAT * 2) * 0.26)
        if b >= 2:                           # 처음 두 마디는 패드만
            for e, idx in enumerate(ARP):
                vel = (0.10 if section == 0 else 0.13) * (1.0 if e % 2 == 0 else 0.75) * rng.uniform(0.85, 1.05)
                add(buf, t0 + e * BEAT / 2 + rng.uniform(0, 0.008), bell(notes[idx] + 12) * vel,
                    pan=0.4 if e % 2 else -0.4)
        if b >= 4:
            for e in range(8):
                add(buf, t0 + e * BEAT / 2, shaker(rng) * (0.05 if e % 2 else 0.025), pan=0.25)
    buf = reverb(buf, rng)
    buf = buf[:, : int(seconds * SR)]
    buf /= np.max(np.abs(buf)) + 1e-9
    buf *= 0.85
    pcm = (buf.T * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    make(float(sys.argv[1]), Path(sys.argv[2]))
    print("배경음악", sys.argv[2])
