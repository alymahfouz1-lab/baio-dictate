"""BaioByte Dictate: hold a key, speak (Egyptian Arabic + English), release, text is typed where your cursor is.
100% local: faster-whisper on your GPU. No APIs, no tokens."""
import os, sys, glob, threading, time, winsound
from pathlib import Path

HERE = Path(__file__).parent
MODEL = os.environ.get("DICTATE_MODEL", "large-v3")   # or "large-v3-turbo" (faster, a bit weaker on Arabic)
PTT_KEY = os.environ.get("DICTATE_KEY", "right ctrl")  # hold to talk
TASHKEEL_KEY = "ctrl+alt+d"                           # toggle diacritics on/off
LANG = os.environ.get("DICTATE_LANG") or None      # None = auto (Arabic or English); "ar" to force Arabic
RATE = 16000

# CUDA DLLs that pip installed (nvidia-cublas / nvidia-cudnn) must be on PATH before ctranslate2 loads
for d in glob.glob(str(HERE / ".venv/Lib/site-packages/nvidia/*/bin")):
    os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    os.add_dll_directory(d)

import numpy as np, sounddevice as sd, keyboard, pyperclip
from faster_whisper import WhisperModel


def load_prompt():
    words = [w.strip() for w in (HERE / "vocab.txt").read_text(encoding="utf-8").splitlines()
             if w.strip() and not w.startswith("#")]
    # an example sentence in the target style (Egyptian + English kept in Latin letters) + the names
    return "إحنا شغالين في BaioByte على الـ app بتاعة Claude، وبنعمل deploy النهارده. " + "، ".join(words) + "."


def load_model():
    try:
        return WhisperModel(MODEL, device="cuda", compute_type="float16")
    except Exception as e:
        print(f"GPU failed ({e}); using CPU (slower).")
        return WhisperModel(MODEL, device="cpu", compute_type="int8")


_tashkeel = None
def diacritize(text):
    global _tashkeel
    if _tashkeel is None:
        import mishkal.tashkeel
        _tashkeel = mishkal.tashkeel.TashkeelClass()
    return _tashkeel.tashkeel(text)


def paste(text):
    old = pyperclip.paste()
    pyperclip.copy(text)
    keyboard.send("ctrl+v")
    time.sleep(0.15)
    pyperclip.copy(old)


def main():
    if "--download" in sys.argv:  # installer pre-fetches the model
        WhisperModel(MODEL, device="cpu", compute_type="int8")
        print("Model ready.")
        return

    print(f"Loading {MODEL} ...")
    model, prompt = load_model(), load_prompt()
    state = {"rec": False, "frames": [], "tashkeel": False}
    stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                            callback=lambda d, *_: state["rec"] and state["frames"].append(d.copy()))
    stream.start()

    def run(audio, lang):
        segs, info = model.transcribe(audio, language=lang, initial_prompt=prompt, beam_size=5,
                                      vad_filter=True, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs).strip(), info.language

    run(np.zeros(RATE, np.float32), "ar")  # warm-up so the first real clip is fast

    def transcribe(audio):
        text, lang = run(audio, LANG)
        if lang not in ("ar", "en"):  # auto-detect misfired, force Arabic
            text, _ = run(audio, "ar")
        if not text:
            return
        if state["tashkeel"]:
            text = diacritize(text)
        print(">", text)
        paste(text + " ")

    def on_down(_):
        if not state["rec"]:
            state["frames"], state["rec"] = [], True
            winsound.Beep(880, 60)

    def on_up(_):
        if not state["rec"]:
            return
        state["rec"] = False
        winsound.Beep(440, 60)
        if len(state["frames"]) > 5:  # ignore taps
            threading.Thread(target=transcribe, args=(np.concatenate(state["frames"]).flatten(),)).start()

    def toggle():
        state["tashkeel"] = not state["tashkeel"]
        print("Tashkeel:", "ON" if state["tashkeel"] else "OFF")
        winsound.Beep(1200 if state["tashkeel"] else 300, 120)

    keyboard.on_press_key(PTT_KEY, on_down)
    keyboard.on_release_key(PTT_KEY, on_up)
    keyboard.add_hotkey(TASHKEEL_KEY, toggle)
    print(f"Ready. Hold [{PTT_KEY}] and speak. [{TASHKEEL_KEY}] toggles tashkeel. Close this window to quit.")
    keyboard.wait()


if __name__ == "__main__":
    main()
