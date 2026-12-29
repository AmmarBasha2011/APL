Last updated: 2026-12-30

# APL in a minute — production notes (episodes 5-8)

> **Status on 30 December 2026.** These notes were written on 11 December against
> `v1.0.0-alpha.26`. The newest release is now `v1.0.0-alpha.30`: it carries
> `عمار حزمة-بداية`, `عمار مكتبة ولّد`, `عمار بحث-كلمة` and `عمار كلمة`, ships the word
> index inside the build, and `عمار نسخة` prints the release next to the language version.
> Read `alpha.26` below as "the build at the time", not as the current one.


Production notes for the video series, written so episode 9 can be made without working
anything out again.

**القاعدة الأولى: أي قيمة في Studio مش متأكدة لحد ما تقراها من مصدر غير العنصر اللي استخدمته
عشان تحطها.** اتقالت ثلاث مرات في يوم واحد (10 ديسمبر): نص الفوتر اللي بيتحول من «Schedule»
لـ«Publish»، ونافذة بتقيس 0×0 وهي شغالة، وخانة الوقت اللي بتعرض «12:00 PM» وبيتسجل «12:00 AM».
القيمة الظاهرة على الشاشة مش دليل؛ الدليل هو قراءة القيمة من مكان تاني (بيانات الفيديو نفسه، أو
نص نافذة التأكيد).

## What exists

- Builder: `build.py` next to this file (one file, episodes defined in an `EPS` list at the
  top). Source snippets: `code/ep5-8.apl`. Rendered finals: `final/APL-in-a-minute-ep5..8.mp4`.
- The builder renders PNG frames with PIL, adds the Arabic voice, and concatenates the
  scenes with ffmpeg. It also runs every snippet with the real APL interpreter and pastes
  the real output into the "run" scene, so no episode shows output the language does not
  print.
- Episodes 1-4 (5 Dec) used the same renderer, palette and scene grammar, and that renderer
  was reused unchanged for 5-8.

## Style constants (do not drift)

| Thing | Value |
| --- | --- |
| Canvas | 1080x1920, 30 fps, h264 High, yuv420p, AAC mono 24 kHz |
| Duration | 37-42 s per episode (eps 5-8: 38.0 / 37.7 / 39.8 / 41.2 s) |
| Background | vertical gradient `#0F3A2B` -> `#06110D` |
| Cards | `#0F2A1F`, borders `#1D3D30` |
| Accent | `#3DDC97` (green), ink `#EAF6F0`, muted `#8FB0A2`, dark `#04150E` |
| Fonts | DejaVuSans-Bold / DejaVuSans (`/usr/share/fonts/truetype/dejavu/`) |
| Voice | Arabic neural voice `ar-EG-ShakirNeural`, no rate change |
| Header pill | `تعلّم APL في دقيقة · حلقة N` |
| Scenes | title, concept, code card (with a filename label), real-output card, outro |
| Outro | the GitHub link and "جرّب بنفسك" |

Synthesis occasionally drops a connection and has to be retried; run two at a time at most.

## Uploading to YouTube Studio

1. Sign in is saved for `studio.youtube.com`, channel `UCy_14n8n1vIPfGAVBLVI11g` (@inexteam).
2. Open a **fresh** upload dialog: Create -> Upload videos.
3. **The first attempt always fails.** The dialog shows a red
   "File unreadable — Your file could not be found or read" banner. This is not the file:
   every episode was checked with ffprobe and a full decode, all clean, all the same
   structure as an episode that had already uploaded fine.
4. **Putting the same file in again, in the same dialog, is the fix.** The dialog takes it,
   the title fills in from the filename, and the video preview appears with a real duration.
   Retrying inside a dialog that has already failed once does not help, and re-encoding with
   the faststart flag made no difference.
5. **The red "File unreadable" banner can stay on screen while the upload is completely
   fine.** Judge by "Video upload complete", the player preview and the Content list, never
   by the banner.
6. **Mouse clicks inside the dialog can be swallowed** (they land on the scrim behind it) and
   the footer buttons do not show up in the page's accessibility tree. Drive the dialog with
   direct DOM clicks on its buttons, and use the accessibility tree only to locate the text
   fields.

## Per-upload checklist

1. Title (Arabic, `<topic> في APL: <benefit>`), description with the playground link, the
   repo link and `#APL #برمجة_بالعربي #بايثون #Shorts`.
2. Audience: leave "not made for kids" (the channel default), then read it back.
3. Details -> Show more -> AI use -> **Yes**. Needed because the voice is synthetic. Read it
   back after a reload.
4. Playlist: none. Episodes 1-4 are in no playlist and the playlist question is still open,
   so adding one would change the series.
5. Next three times -> Visibility: Public + Schedule, `12:00 PM`, time zone GMT+0200 (Cairo).
   The date is a dropdown; open it and click the day.
6. Click Schedule. The "Video scheduled" confirmation gives the short link.

## Read-back that was actually done

After a reload on `/video/<id>/edit`: the title, "not made for kids", and AI use = Yes.
The Content list shows the scheduled date only. The exact committed time has to be read from the
video's own stored data, not from the date and time controls (see "Reading the committed publish
time" below).

## Renderer: a Latin run next to an Arabic keyword (10 December, episode 18)

The converted-code cards read left to right, because the output mixes scripts and the reader
copies it. A line that mixes an Arabic keyword, a Latin identifier and a call with a
parenthesised argument still came apart:

- Source line: `لكل i في نطاق(3):`
- Rendered as: `لكل i (3)في نطاق:` (the parenthesised argument jumped in front of the keyword)

Cause: the Latin run is not isolated, so the RTL paragraph around it reorders it. Fix, now in
`build.py`: every Latin run in a left-to-right card is wrapped in a bidi isolate (U+2066 ... U+2069)
by `isolate_latin()` before drawing, and the card is drawn with `direction="ltr"`. The same class
of fix as the U+200E marks around comparison operators, applied to a run instead of a character.

Verified on the rendered frame for ep18: the same line now draws as `لكل i في نطاق(3):`. If a
later change touches `ltext`/`isolate_latin`, re-render that line before trusting it.

## Reading the committed publish time (10 December, episodes 5-18)

The edit page ships the video's own scheduling data in its HTML, so it can be read without
touching the date and time controls. From the Studio tab:

```js
const r = await fetch("https://studio.youtube.com/video/<ID>/edit", {credentials: "include"});
const t = await r.text();
const a = t.match(/scheduledPublishings[^\]]{0,200}/);
// a[0] holds {"scheduledTimeSeconds":"<epoch>","action":"SCHEDULED_PUBLISHING_ACTION_SET_PUBLIC",
//            "status":"SCHEDULED_PUBLISHING_STATUS_SCHEDULED"}
```

`scheduledTimeSeconds` is UTC; Cairo is UTC+2 in December. Every episode read this way on
10 December, all at 12:00 Cairo, one per day:

| Ep | Video id | Committed publish time |
| --- | --- | --- |
| 5 | b5TorK5QwIg | 11 Dec 2026 12:00 |
| 6 | ZOK7g1G-SNI | 12 Dec 2026 12:00 |
| 7 | ol9d_z7P1pA | 13 Dec 2026 12:00 |
| 8 | fYOlKSc42aw | 14 Dec 2026 12:00 |
| 9 | TLdbqk2ynHA | 15 Dec 2026 12:00 |
| 10 | i_KeL80c6Rs | 16 Dec 2026 12:00 |
| 11 | w3ocN0cAjNY | 17 Dec 2026 12:00 |
| 12 | vYVbId4zOmA | 18 Dec 2026 12:00 |
| 13 | F0pWw5z8yhg | 19 Dec 2026 12:00 |
| 14 | -88NZIIzfvs | 20 Dec 2026 12:00 |
| 15 | 2so7aF6KcHE | 21 Dec 2026 12:00 |
| 16 | G0g9w3kE4sU | 22 Dec 2026 12:00 |
| 17 | j0vhKEBeJvc | 23 Dec 2026 12:00 |
| 18 | _VrvN8BuckQ | 24 Dec 2026 12:00 |

Ep5's id is `b5TorK5QwIg` (with the 5); `b5TorKQwIg` opens a page that says "Oops, something
went wrong" and its HTML carries no schedule data, which is how the typo was found.

## Handoff (11 December 2026): state, paths and the commands that worked

Everything below was run, not read. Eps 5-18 are made, scheduled and verified; eps 19-25 are not.

**Where things are**

- Builder: `/downloads/apl-series-build/build.py`, episodes in the `EPS` dict (one list of scenes
  per episode number). A copy of the notes and plan sits next to it.
- Code snippets: `/tmp/aplseries/code/epNN.apl` (ep17 uses `غلط.apl`, ep18 uses `ep18.py`).
  Frames, audio, scene segments and finals: `/tmp/aplseries/{frames,audio,seg,final}`.
- Finished videos: `/downloads/APL-in-a-minute-epNN.mp4` (ep17, ep18).
- The released build the run cards execute against: `/tmp/debx/opt/apl/apl`, unpacked from
  `https://github.com/AmmarBasha2011/APL/releases/download/v1.0.0-alpha.26/APL-1.0.0-alpha.26-linux-amd64.deb`
  with `dpkg-deb -x <deb> /tmp/debx`, and run with `HOME=/tmp/fh2`. It reports "APL v1.13".
  If `/tmp/debx` is missing, re-download and unpack it again; every run card depends on it.

**Build one episode**

```bash
cd /downloads/apl-series-build
for i in 0 1 2 3 4; do timeout 60 python3 one.py 18 $i; done   # one scene per call
printf "file '/tmp/aplseries/seg/ep18_%s.mp4'\n" 0 1 2 3 4 > /tmp/aplseries/seg/ep18.txt
ffmpeg -y -f concat -safe 0 -i /tmp/aplseries/seg/ep18.txt -c copy /tmp/aplseries/final/APL-in-a-minute-ep18.mp4
cp /tmp/aplseries/final/APL-in-a-minute-ep18.mp4 /downloads/
```

A full `python3 build.py <ep>` re-renders and re-voices every scene and can exceed a two-minute
command limit; `one.py <ep> <scene>` builds exactly one scene and is the reliable path. TTS
(`edge-tts`) fails intermittently with `ConnectionClosedBeforeAudio`; delete that scene's mp3 and
re-run the scene, it usually takes on the second try.

**Checking a feature before an episode is built**

Run the command in the released build and read what it prints:

```bash
HOME=/tmp/fh2 /tmp/debx/opt/apl/apl --help
HOME=/tmp/fh2 /tmp/debx/opt/apl/apl اختبار          # ep19: "نجح 1، فشل 0" with اختبار_* files
HOME=/tmp/fh2 /tmp/debx/opt/apl/apl شارك            # ep21: asks for the program name
HOME=/tmp/fh2 /tmp/debx/opt/apl/apl مكتبة           # ep9: تحميل / قائمة / بحث / حذف
HOME=/tmp/fh2 /tmp/debx/opt/apl/apl حزمة-بداية      # ep24: "أمر غير معروف" (not shipped)
```

**What is open after ep18, and the ruling on each (11 December)**

- ep19 testing, ep21 share, ep22 calculator project, ep25 final project: ready. Their features
  were run in the shipped build (see the probe commands below).
- **ep20 editor: reframed, not blocked.** The shipped build has no editor support at all: the
  .deb carries only `APL-Docs/README.md` and `APL-Docs/docs`, and there is no `editors/` folder,
  no vim or sublime files. So the episode is "write APL in whatever editor you already use",
  built on what actually ships, which is the APL-Docs folder in the .deb and how to point an
  editor at it. No plugins, and nothing that promises an integration the language does not have.
  A gap in a 25-episode series is worse than a smaller episode; an episode promising editor
  support that does not exist would be the one thing in this series that lies to a viewer.
- **ep23 Docker: blocked, and it is the repo owner's decision, not ours.** The Dockerfile is on
  main and its own comment says the public image `ghcr.io/ammarbasha2011/apl` is published by a
  manual run by the repo owner and is not published yet. So no image has been built, and only he
  can publish one. Do not look for a way around it, and do not soften it into "coming soon"
  content: it drops from the series rather than shipping untested.
- **ep24 library scaffold: blocked** until a release actually carries `عمار حزمة-بداية`. In the
  shipped build it answers "أمر غير معروف", and the newest release is still v1.0.0-alpha.26.
  Same rule: no "coming soon" placeholder.

**Pushing the notes**

```bash
# in the tools box: copy the token to a private file, then
git -c credential.helper='!f() { echo username=x-access-token; echo "password=$(cat /home/sandbox/.vault/github-token-ammarbasha2011-3a3e9d/password)"; }; f' push origin docs/tutorials-notes
# then delete that file and check the directory is empty
```

Branch `docs/tutorials-notes`, PR https://github.com/AmmarBasha2011/APL/pull/585, commit author
`Ammar Elkhateeb <ammarbasha2011@gmail.com>`.

## Episode map

| Ep | Lesson | Video id | Publishes |
| --- | --- | --- | --- |
| 1 | أول برنامج | GPjxLnjtHds | 6 Dec 12:00 |
| 2 | المتغيرات | uM0wM3O3flg | 7 Dec 12:00 |
| 3 | الشروط | ZexZ4do95FM | 8 Dec 12:00 |
| 4 | التكرار | OAplFCtgQQw | 9 Dec 12:00 |
| 5 | القوائم والقواميس | b5TorK5QwIg | 11 Dec 12:00 |
| 6 | الدوال | ZOK7g1G-SNI | 12 Dec 12:00 |
| 7 | الأخطاء | ol9d_z7P1pA | 13 Dec 12:00 |
| 8 | الأصناف | fYOlKSc42aw | 14 Dec 12:00 |

## الرفع على يوتيوب: الخطوات اللي بتشتغل

1. نافذة رفع جديدة، ارفع الملف مرة (بترفض دايمًا «File unreadable»)، وبعدين ارفعه تاني في نفس
   النافذة وهو بيتمسك. البانر الأحمر ممكن يفضل ظاهر والرفع سليم، فالحكم على «Video upload complete»
   والمعاينة.
2. الأزرار جوه النافذة ما بتتقريش بالماوس (الـscrim بياكل الكليك)، فلازم تتضغط من الـDOM
   (`ytcp-button` و`tp-yt-paper-radio-button`).
3. **الجدولة:** بعد ما تحط التاريخ والوقت، اسيب المؤشر يخرج من خانة الوقت (blur) واستنى ثانيتين
   وتلاتة، وبعدين أتأكد إن `#done-button` مش `disabled` ومش `hidden`، وأدوس مرة واحدة بس.
   - لو الفوتر اختفى والنافذة بقت باهتة، ما تدوسش Escape: Escape بيقفل النافذة ويرمي العنوان
     والوصف اللي كتبتهم، والفيديو يفضل draft.
   - الطريق السليم ساعتها: اقفل النافذة، افتح صفحة الفيديو من Content، ودوس «Edit draft»، وكمّل
     من هناك للجدولة.
4. بعد الجدولة، اعمل reload لصفحة `/video/<id>/edit` واقرا: العنوان، Scheduled، not made for kids،
   وAI use = Yes.

## جدولة فيديو بعد ما اترفع: الطريق الأضمن

بعد ما الفيديو يبقى موجود في الاستوديو (draft أو private أو متجدول)، ما تعملش الجدولة من نافذة
الرفع. اعملها من صفحة الفيديو نفسها:
1. افتح `/video/<id>/edit`.
2. في قسم Visibility دوس على كلمة «Scheduled» (أو «Private») نفسها، بتفتح لوحة فيها التاريخ والوقت
   وزر «Done».
3. غيّر التاريخ والوقت، ودوس «Done»، وبعدين **دوس «Save» اللي فوق الصفحة**. من غير Save التغيير
   بيضيع، والصفحة بتسأل «beforeunload» لما تخرج منها.
4. اعمل reload، ودوس على «Scheduled» تاني، واقرا التاريخ والوقت من اللوحة. ده الإثبات الوحيد.

**خانة الوقت بتكدب:** ممكن الخانة توري «12:00 PM» والقيمة اللي اتسجلت تفضل «12:00 AM». اللي بيثبّت
الكتابة هو الـblur: بعد ما تكتب الوقت، اعمل blur للخانة واستنى ثانيتين، وبعدين اقرا القيمة تاني.
والدليل النهائي هو نص التأكيد «will be set to public on ... at ...»، وبعده الـreload.

## مشكلة الفوتر اللي بيختفي (اتأكدت منها 10 ديسمبر)

في نافذة الرفع، ساعات أزرار الفوتر التلاتة (Back/Next/Schedule) كلها بتاخد `hidden` في خطوة
Visibility، ومابترجعش تاني: استنيت 20 ثانية، وجربت أوسع قسم «Save or publish»، وجربت أضغط على
خطوة Checks وأرجع، وجربت أحرك الماوس وأعمل scroll، وكله مابيرجّعش الفوتر.
- المشكلة مش مرتبطة بخانة الوقت: حصلت مرة بعد ما حددت التاريخ بس، ومرة قبل أي تفاعل مع الوقت.
- القفل أو Escape بضيّعوا الرفع كله: الفيديو مابيتحفظش لا draft ولا private (اتأكدت من فلتر Drafts
  ومن قايمة Private). يعني الرفع بيتعمل من الأول.
- الطريق اللي بيشتغل دايمًا: ما تحاولش تجدول من النافذة. اقفل النافذة بعد الرفع، وكمّل من صفحة
  الفيديو (لو الفيديو اتحفظ private أو draft)، أو اعمل الرفع تاني لما النافذة تسيب الفوتر يظهر.
- القاعدة العملية: قبل أي كتابة في النافذة، أتأكد إن `#done-button` ظاهر؛ ولو اختفى بعد تحديد التاريخ،
  سيب الفيديو وابدأ رفع جديد بدل ما تصرف وقت في محاولات إصلاح.

## Open items

- Lessons 9-25 are planned but not built; see `LESSON-PLAN.md`. The plan is reviewed before
  anything is built.
- The series is 25 lessons, one per day at 12:00 Cairo, so lesson 25 lands 31 Dec 2026.
- Budget 6-8 minutes per episode for the upload and the read-back.
## النافذة بتنهار لصفر حجم: القياس الصح (10 ديسمبر، حلقة 14)

- على نافذة كانت خلاص بايظة: `#done-button` كان `display: none`، و`ytcp-uploads-dialog` نفسه
  الـbounding box بتاعه 0×0 وtop = 0، والشباك 1280×720. ونص النافذة كان نزل من حوالي 4350 حرف
  لـ933 حرف قبل ما الفوتر يختفي. يعني راقب عدد الحروف: نافذة بتقصر = بتنهار.
- زر `display: none` مش ممكن يوصله focus، فاختبار Tab من آخر خانة مش بيثبت حاجة. وتكبير الشاشة
  أو zoom out أو scroll جوّه حاوية النافذة مش بيرجّع الفوتر.
- تصحيح مهم: نفس الـ0×0 بيظهر على نافذة سليمة تمامًا (اتقاس على 1600×1000 و1280×720 في جلسة
  جديدة قبل أي رفع). العنصر بيقول 0×0 وهو شغال وبيتعرض عادي، فماتحكمش على صحة النافذة من
  `getBoundingClientRect()`؛ الحكم من screenshot ومن `display` بتاع `#done-button`.

## الطريق اللي اشتغل فعلاً في رفع حلقة 14 (10 ديسمبر)

1. lease جديد على config-h (الجلسة اللي فيها تسجيل الدخول)، viewport desktop.
2. صفحة المحتوى ← Create ← Upload videos. زرار Create مالهوش id ثابت: دوس على العنصر نصه
   «Create» بالظبط، وبعده على العنصر النص بتاعه «Upload videos».
3. `upload-file` على ref «Select files». المرة دي أول محاولة اتقبلت (مفيش «File unreadable»)،
   فجرّب مرة واحدة واتأكد من الفورم قبل ما تعيد.
4. العنوان والوصف بـ`form-input` على الـrefs اللي `find` بيرجعها (`#title-textarea` و
   `#description-textarea` موجودين جوّه النافذة).
5. راديو الجمهور `VIDEO_MADE_FOR_KIDS_NOT_MFK` بـDOM click، وبعدين «Show more» (ytcp-button نصه
   «Show more») وراديو `VIDEO_HAS_ALTERED_CONTENT_YES`.
6. الفوتر «Next» تلات مرات لحد Visibility، وبعدين راديو `PUBLIC`، وده اللي بيطلّع كارت Schedule.
7. خانة التاريخ هي `ytcp-text-dropdown-trigger#datepicker-trigger`. الـJS `.click()` عليها مابتعملش
   حاجة؛ لازم click حقيقي على زرار «Dec 11, 2026» علشان التقويم يفتح. واختيار اليوم بـ
   `document.elementFromPoint(x,y).click()` على خلية اليوم، لأن الـAX tree مابيشوفش الـoverlay.
8. خانة الوقت input عادي: ركّز عليها، `form-input --value "12:00 PM"`، وبعدين Enter علشان تثبّت
   وتقفل القايمة.
9. نص زرار الفوتر بيتغير مع القسم: «Schedule» لما كارت Schedule مفتوح، و«Publish» لما يكون مقفول.
   اقراه قبل ما تدوس.
10. نافذة التأكيد بتقول الوقت اللي اتسجل فعلًا («will be set to public on December 20, 2026 at
    12:00PM») وبتدي لينك /shorts/.
11. الإثبات النهائي من صفحة الفيديو نفسها بعد reload: الشريط اليمين بيقول «Scheduled»، والجمهور
    «set to not made for kids»، ولوحة الـvisibility بتوري «Schedule as public، Dec 20, 2026، 12:00 PM».

## قاعدة إجبارية قبل أي دوسة في الفوتر (10 ديسمبر، حلقة 15)

- نص زرار الفوتر بيتغير لوحده: «Schedule» لما كارت Schedule مفتوح، و«Publish» لما يكون مقفول.
  والكارت بيتقفل من نفسه أحيانًا بعد ما تختار Public، فبتلاقي الفوتر بقى «Publish» في نفس المكان
  اللي هتدوس فيه. دوسة واحدة على «Publish» بتنشر الحلقة فورًا بدل ما تجدولها.
- القاعدة: اقرا نص زرار الفوتر قبل كل دوسة، وما تدوسش زرار مش قاريش نصه في اللحظة دي.
- الترتيب الآمن: حدّد التاريخ والوقت، اقرأهم تاني من اللوحة، اتأكد إن الكارت مفتوح وإن الفوتر
  مكتوب عليه «Schedule»، وبعد كده دوس.
- حلقة 15 (21 ديسمبر 2026، 12:00 PM): https://youtube.com/shorts/2so7aF6KcHE
- لو صفحة تعديل الفيديو طلعت «Oops, something went wrong» بعد الرفع على طول، ده لأن الفيديو لسه
  بيتعالج. استنى دقيقة وافتحها تاني؛ مش معناه إن الجدولة فشلت.
- حلقة 16 (22 ديسمبر 2026، 12:00 PM): https://youtube.com/shorts/G0g9w3kE4sU

## تصحيح: زرار «Retry» جوّه نافذة الرفع هو الحل (10 ديسمبر، حلقة 16)

- في حلقة 16 أول `upload-file` اترفض: بانر أحمر «File unreadable — Your file could not be found
  or read»، والمعاينة واقفة على «Processing will begin shortly».
- اللي حلّها: زرار «Retry» اللي جوّه النافذة نفسها. دوسة واحدة عليه شالت البانر والفيديو اترفع
  عادي، من غير ما تختار الملف تاني ولا تفتح نافذة جديدة.
- ده بيصحّح اللي فوق: «إعادة المحاولة جوّه نافذة بايظة مش بتفيد» كانت عن إعادة اختيار الملف أو
  الرفع من الأول. زرار «Retry» بتاع النافذة بالتحديد بيفيد، وهو أول حاجة تتجرب.
- لو الـ«Retry» مش موجود أو النافذة مقفولة خالص: افتح نافذة رفع جديدة، وده اللي كان بيكفي قبل كده.

## خانة الوقت: النص اللي بتكتبه مش القيمة اللي بتتسجل (10 ديسمبر، حلقة 17)

- كتبت «12:00 PM» في خانة الوقت ودوست Enter. الخانة فضلت مكتوب فيها «12:00 PM» والاسكرين شوت كان
  بيوري «12:00 PM»، ونافذة التأكيد قالت «set to public on December 23, 2026 at 12:00 AM».
- يعني الكتابة في الخانة مش بتغيّر الاختيار اللي جوّه القايمة. القايمة بتبدأ بـ«12:00 AM»، فأول
  اختيار هو اللي بيتسجل، والخانة بتعرض النص المكتوب بس.
- الطريق الصح: دوس على خانة الوقت تفتح القايمة، وبعدين دوس على «12:00 PM» نفسه من القايمة، وبعدين
  Done وبعدها Save من الصفحة، وبعدين اعمل reload واقرا اللوحة تاني.
- قبل ما تدوس Schedule: اقرا نص الفوتر. بعده بس دوس. ونفس القاعدة على خانة الوقت: النص الظاهر
  مش دليل، والدليل هو اللوحة بعد reload.
- حلقة 17 (23 ديسمبر 2026، 12:00 PM): https://youtube.com/shorts/j0vhKEBeJvc

## البانر المقفول: «File unreadable» مع فوتر مقفول (10 ديسمبر، حلقة 17)

- حصل نفس بانر «File unreadable»، بس المرة دي زرار «Retry» كان `display: none` وزرارات
  Back/Next/Schedule كلها `display: none` كمان، فالنافذة شكلها خلص ومش بتتقدم.
- زرار الـ«Retry» المخفي (`#error-retry-button`) لسه شغال لما تدوس عليه من الـDOM، وبعده النافذة
  رجعت طبيعية (البانر اختفى و`#done-button` ظهر).
- لو رجع تاني بعد الـRetry: اقفل النافذة وارفع في نافذة جديدة.

## ناتج خطأ اللغة على كارت التشغيل (10 ديسمبر، حلقة 17)

- رسالة الخطأ بتطلع على stderr مش stdout، فكارت التشغيل لازم يجمع الاتنين، وإلا الكارت يطلع فاضي.
- الرسالة بتطبع المسار المطلق للملف، فبنشغّل نسخة من الملف من مجلد قصير (`/tmp/aplrun`) علشان
  المسار يبان على الكارت.
