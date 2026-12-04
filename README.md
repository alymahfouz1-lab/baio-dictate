# BaioByte Dictate

اتكلم مصري وإنجليزي مع بعض، والكلام يتكتب مكان الكيرسر في أي برنامج: Claude، ChatGPT، VS Code، WhatsApp Web، Word. كله شغال على جهازك، ببلاش، من غير API ومن غير إنترنت بعد التسطيب. وفيه تشكيل اختياري.

Speak Egyptian Arabic mixed with English and it types where your cursor is, in any app. Runs fully on your PC, free, no API keys, no internet after setup. Optional Arabic diacritics (tashkeel). [English below](#english).

## محتاج إيه

- ويندوز 10 أو 11
- [Python 3.10 أو أحدث](https://www.python.org/downloads/). وانت بتسطبه **علّم على "Add python.exe to PATH"**.
- ميكروفون
- مساحة فاضية حوالي 6 جيجا
- كارت NVIDIA (اختياري): لو موجود الكتابة بتاخد أقل من ثانية. من غيره بيشتغل على البروسيسور وبياخد كام ثانية.

## التسطيب (مرة واحدة)

1. نزّل الملفات: دوس على الزرار الأخضر **Code** فوق، وبعدين **Download ZIP**، وفك الضغط في أي فولدر.
2. دبل كليك على `install.bat`. لو ويندوز طلّع رسالة زرقا، دوس **More info** وبعدين **Run anyway**.
3. استنى لحد ما يخلص (بيحمّل الحاجات وموديل الصوت مرة واحدة). هيعملك أيقونة على الديسكتوب اسمها **BaioByte Dictate**.

## الاستخدام

1. افتح **BaioByte Dictate** من الديسكتوب. هيظهر شباك صغير، استنى لحد ما النقطة تبقى خضرا ويكتب `Ready`.
2. اقف في أي مكان فيه كتابة، **اضغط مع الاستمرار على Ctrl اليمين** واتكلم، وسيب. الكلام هيتكتب.
3. **Ctrl+Alt+D** أو الـ checkbox يشغّل ويقفل التشكيل (مقفول في الأول).
4. النقطة: صفرا بيحمّل، خضرا جاهز، حمرا بيسمعك، زرقا بيكتب. اقفل الشباك عشان توقفه.

## تظبيطات

- الأسماء اللي عايزها تتكتب صح: عدّل `vocab.txt` (كلمة في كل سطر) وافتح البرنامج تاني.
- لو بيقول `Didn't hear you` وانت بتتكلم: قرّب من الميك، أو ارفع صوت الميك من إعدادات الصوت في ويندوز.
- لو مش بيكتب في برنامج شغال as Administrator: شغّل `start.bat` كـ Administrator.
- لو حصلت مشكلة: افتح `dictate.log` في نفس الفولدر، فيه السبب.

---

## English

**Needs:** Windows 10/11, [Python 3.10+](https://www.python.org/downloads/) (tick "Add python.exe to PATH" when installing), a microphone, about 6 GB free. An NVIDIA GPU is optional: with one, text appears in under a second (Whisper large-v3); without one it runs on the CPU with large-v3-turbo and takes a few seconds.

**Install:** Code → Download ZIP, unzip anywhere, double-click `install.bat` (if SmartScreen appears: More info → Run anyway). It installs everything, downloads the speech model once, and puts a **BaioByte Dictate** shortcut on your Desktop.

**Use:** open the shortcut, wait for the green dot and `Ready`, then hold **Right Ctrl**, speak, release. Ctrl+Alt+D toggles tashkeel. Close the window to stop; nothing runs in the background.

**Settings** (set as environment variables before starting): `DICTATE_MODEL` (e.g. `large-v3-turbo`), `DICTATE_LANG=ar` to force Arabic, `DICTATE_KEY` (a pynput key name such as `alt_r` or `f9`), `DICTATE_SILENCE` (mic level treated as silence, default 0.05). Names to spell right go in `vocab.txt`.

Built with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [Mishkal](https://github.com/linuxscout/mishkal). Made by [BaioByte](https://baiobyte.com). MIT license.
