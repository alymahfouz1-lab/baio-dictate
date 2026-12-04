"""BaioByte Dictate: hold a key, speak (Egyptian Arabic + English), release, text is typed where your cursor is.
100% local: faster-whisper on your GPU. No APIs, no tokens."""
import os, sys, glob, threading, time, queue, socket, logging, traceback, winsound
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

HERE = Path(__file__).parent
MODEL = os.environ.get("DICTATE_MODEL", "large-v3")   # or "large-v3-turbo" (faster, a bit weaker on Arabic)
PTT_KEY = os.environ.get("DICTATE_KEY", "ctrl_r")  # hold to talk (pynput Key name: ctrl_r, alt_r, f9 ...)
TASHKEEL_KEY = "<ctrl>+<alt>+d"                       # toggle diacritics on/off
LANG = os.environ.get("DICTATE_LANG") or None         # None = auto (Arabic or English); "ar" to force Arabic
RATE = 16000
SILENCE = float(os.environ.get("DICTATE_SILENCE", "0.05"))  # mic peak below this = no speech (room noise + beep here ~0.02)

logging.basicConfig(filename=HERE / "dictate.log", level=logging.INFO, encoding="utf-8", format="%(asctime)s %(message)s")
log = logging.info

# CUDA DLLs that pip installed (nvidia-cublas / nvidia-cudnn) must be on PATH before ctranslate2 loads
for d in glob.glob(str(HERE / ".venv/Lib/site-packages/nvidia/*/bin")):
    os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    os.add_dll_directory(d)

import numpy as np, sounddevice as sd, pyperclip
from pynput import keyboard as kb
from faster_whisper import WhisperModel


def load_prompt():
    # vocab.local.txt (optional, not in git) holds your own private names on top of vocab.txt
    files = [f for f in (HERE / "vocab.txt", HERE / "vocab.local.txt") if f.exists()]
    words = [w.strip() for f in files for w in f.read_text(encoding="utf-8").splitlines()
             if w.strip() and not w.startswith("#")]
    # an example sentence in the target style (Egyptian + English kept in Latin letters) + the names
    return "إحنا شغالين في BaioByte على الـ app بتاعة Claude، وبنعمل deploy النهارده. " + "، ".join(words) + "."


def has_gpu():
    import ctranslate2
    return ctranslate2.get_cuda_device_count() > 0


def cpu_model():  # large-v3 is too slow on a CPU; turbo is the best Arabic that still answers in seconds
    return os.environ.get("DICTATE_MODEL", "large-v3-turbo")


def load_model():
    if has_gpu():
        try:
            return WhisperModel(MODEL, device="cuda", compute_type="float16"), "GPU"
        except Exception as e:
            log(f"GPU failed: {e}")
    return WhisperModel(cpu_model(), device="cpu", compute_type="int8"), "CPU"


# loaded up front on the main thread: importing mishkal from a worker thread while Tk runs crashed the app
import mishkal.tashkeel
_tashkeel = mishkal.tashkeel.TashkeelClass()
def diacritize(text):
    return _tashkeel.tashkeel(text)


KB = kb.Controller()


def paste(text):
    old = pyperclip.paste()
    pyperclip.copy(text)
    with KB.pressed(kb.Key.ctrl):
        KB.tap("v")
    time.sleep(0.15)
    pyperclip.copy(old)


def normalize(audio):
    peak = float(np.abs(audio).max())
    # quiet USB mics: boost to a healthy level so VAD doesn't throw the speech away (max 20x)
    return audio * min(0.9 / peak, 20.0) if peak > 0 else audio


BG, FG, MUTED, ACCENT = "#14161a", "#e8e8e8", "#8a8f98", "#4f8cff"
COLORS = {"loading": "#d9a400", "ready": "#2fbf71", "rec": "#ff4d4f", "busy": ACCENT, "error": "#ff4d4f"}


class App:
    def __init__(self):
        self.q = queue.Queue()
        self.rec, self.frames, self.level, self.model = False, [], 0.0, None
        self.root = r = tk.Tk()
        r.title("BaioByte Dictate")
        r.configure(bg=BG)
        r.geometry("380x230")
        r.attributes("-topmost", True)
        r.resizable(False, False)

        top = tk.Frame(r, bg=BG); top.pack(fill="x", padx=14, pady=(14, 6))
        self.dot = tk.Canvas(top, width=14, height=14, bg=BG, highlightthickness=0)
        self.dot_id = self.dot.create_oval(2, 2, 12, 12, fill=COLORS["loading"], outline="")
        self.dot.pack(side="left")
        self.status = tk.Label(top, text="Loading speech model ...", bg=BG, fg=FG, font=("Segoe UI", 11, "bold"))
        self.status.pack(side="left", padx=8)

        self.meter = tk.Canvas(r, height=6, bg="#262a31", highlightthickness=0)
        self.meter.pack(fill="x", padx=14)
        self.bar = self.meter.create_rectangle(0, 0, 0, 6, fill=ACCENT, outline="")

        self.out = tk.Text(r, height=4, bg="#1d2026", fg=FG, relief="flat", wrap="word",
                           font=("Segoe UI", 11), padx=8, pady=6)
        self.out.pack(fill="both", expand=True, padx=14, pady=8)
        self.out.insert("1.0", "Your last dictation shows here.")
        self.out.configure(state="disabled")

        bottom = tk.Frame(r, bg=BG); bottom.pack(fill="x", padx=14, pady=(0, 12))
        self.tashkeel = tk.BooleanVar(value=False)
        tk.Checkbutton(bottom, text="Tashkeel  (Ctrl+Alt+D)", variable=self.tashkeel, bg=BG, fg=FG,
                       selectcolor="#262a31", activebackground=BG, activeforeground=FG,
                       font=("Segoe UI", 9)).pack(side="left")
        tk.Button(bottom, text="Copy", command=self.copy_last, bg="#262a31", fg=FG, relief="flat",
                  activebackground="#333842", activeforeground=FG, padx=10).pack(side="right")
        tk.Label(bottom, text="Hold Right Ctrl to talk", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="right", padx=10)

        threading.Thread(target=self.boot, daemon=True).start()
        self.tick()

    # ---- UI helpers (main thread only) ----
    def set_status(self, text, state):
        self.status.configure(text=text)
        self.dot.itemconfigure(self.dot_id, fill=COLORS[state])

    def show(self, text):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.insert("1.0", text)
        self.out.configure(state="disabled")

    def copy_last(self):
        pyperclip.copy(self.out.get("1.0", "end").strip())

    def tick(self):  # drain messages from worker threads + animate the mic meter
        while not self.q.empty():
            fn, args = self.q.get()
            fn(*args)
        w = self.meter.winfo_width()
        self.meter.coords(self.bar, 0, 0, w * min(self.level * 8, 1.0) if self.rec else 0, 6)
        self.root.after(50, self.tick)

    def ui(self, fn, *args):
        self.q.put((fn, args))

    def on_main(self, fn, *args):  # run on the Tk thread and wait for the result
        box, done = [], threading.Event()
        def call():
            try: box.append(fn(*args))
            except Exception as e: box.append(e)
            done.set()
        self.ui(call)
        done.wait()
        if isinstance(box[0], Exception):
            raise box[0]
        return box[0]

    # ---- worker side ----
    def boot(self):
        try:
            self.model, dev = load_model()
            self.prompt = load_prompt()
            self.run(np.zeros(RATE, np.float32), "ar")  # warm-up so the first real clip is fast
            sd.InputStream(samplerate=RATE, channels=1, dtype="float32", callback=self.on_audio).start()
            ptt = getattr(kb.Key, PTT_KEY)
            def press(k):  # must return None: returning False makes pynput stop listening
                if k == ptt: self.on_down()
            def release(k):
                if k == ptt: self.on_up()
            kb.Listener(on_press=press, on_release=release, daemon=True).start()
            kb.GlobalHotKeys({TASHKEEL_KEY: lambda: self.ui(self.tashkeel.set, not self.tashkeel.get())}).start()
            log(f"ready on {dev}")
            self.ui(self.set_status, f"Ready  ({dev})", "ready")
        except Exception as e:
            log(traceback.format_exc())
            self.ui(self.set_status, "Error, see dictate.log", "error")
            self.ui(self.show, str(e))

    def on_audio(self, data, *_):
        if self.rec:
            self.frames.append(data.copy())
            self.level = float(np.abs(data).max())

    def run(self, audio, lang):
        segs, info = self.model.transcribe(audio, language=lang, initial_prompt=self.prompt, beam_size=5,
                                           vad_filter=True, condition_on_previous_text=False)
        # drop segments Whisper itself thinks are not speech (it invents words from silence otherwise)
        keep = [s.text.strip() for s in segs if not (s.no_speech_prob > 0.5 and s.avg_logprob < -0.7)]
        return " ".join(keep).strip(), info.language

    def on_down(self):
        if not self.rec:
            self.frames, self.rec = [], True
            winsound.Beep(880, 60)
            self.ui(self.set_status, "Listening ...", "rec")

    def on_up(self):
        if not self.rec:
            return
        self.rec = False
        winsound.Beep(440, 60)
        if len(self.frames) > 5:  # ignore taps
            threading.Thread(target=self.transcribe, args=(np.concatenate(self.frames).flatten(),)).start()
        else:
            self.ui(self.set_status, "Ready", "ready")

    def transcribe(self, audio):
        self.ui(self.set_status, "Writing ...", "busy")
        try:
            audio = audio[int(RATE * 0.15):]  # skip the start beep the mic hears
            peak = float(np.abs(audio).max())
            log(f"clip {len(audio) / RATE:.1f}s peak {peak:.3f}")
            if peak < SILENCE:  # nobody spoke: don't boost room noise into fake words
                self.ui(self.set_status, "Didn't hear you, speak closer to the mic", "ready")
                return
            audio = normalize(audio)
            text, lang = self.run(audio, LANG)
            if lang not in ("ar", "en"):  # auto-detect misfired, force Arabic
                text, _ = self.run(audio, "ar")
            if not text:
                self.ui(self.set_status, "Didn't catch that, try again", "ready")
                return
            if self.tashkeel.get():
                text = self.on_main(diacritize, text)  # mishkal's sqlite only works on the thread that made it
            log(f"> {text}")
            paste(text + " ")
            self.ui(self.show, text)
            self.ui(self.set_status, "Ready", "ready")
        except Exception as e:
            log(traceback.format_exc())
            self.ui(self.set_status, "Error, see dictate.log", "error")
            self.ui(self.show, str(e))


def main():
    if "--download" in sys.argv:  # installer pre-fetches the model
        name = MODEL if has_gpu() else cpu_model()
        print(f"Downloading {name} ({'NVIDIA GPU found' if has_gpu() else 'no NVIDIA GPU, CPU mode'}) ...")
        WhisperModel(name, device="cpu", compute_type="int8")
        print("Model ready.")
        return
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", 47823))  # one instance only, two would type everything twice
    except OSError:
        tk.Tk().withdraw()
        messagebox.showinfo("BaioByte Dictate", "Already running.")
        return
    App().root.mainloop()
    os._exit(0)  # stop keyboard hook / audio threads with the window


if __name__ == "__main__":
    main()
