Last updated: 2026-12-30

# ملفات تعريف مديري الحزم

هنا ملفات winget وHomebrew وAUR. الملفات **بتتولّد** من الإصدار وبصماته، ومتنشرتش
لحد الآن: النشر بيرفع باسم صاحب المشروع في مستودعات هو بيملكها (microsoft/winget-pkgs
بعد fork، مستودع Homebrew tap، وAUR)، فده قراره هو مش قرار الأداة.

## حالة النشر

| المستودع | الحالة |
|---|---|
| winget (microsoft/winget-pkgs) | مفيش حزمة منشورة: `winget install` مش هيلاقي حاجة. الطلب المفتوح (`AmmarBasha.APL`) لسه على `1.0.0-alpha.26` وواقف على `license/cla`، والإصدار الحالي `1.0.0-alpha.30`، فلو اندمج هيشحن بناء قديم بأربع إصدارات. الطريق المدعوم هو صفحة الإصدارات. |
| Homebrew tap | مش منشور |
| AUR | مؤجل بقرار صاحب المشروع |

الملفات نفسها بتتولّد وتتحقق في الـCI زي ما تحت، بس التحقق مش نشر.

## التوليد

المدخلات هي اللي الـRelease بينتجها أصلًا: رقم الإصدار، و`SHA256SUMS.txt` اللي
بيتنشر مع كل إصدار (بيتبني في `.github/workflows/build.yml`).

```
# نزّل SHA256SUMS.txt من صفحة الإصدار
python3 tools/make_package_manifests.py --إصدار 1.2.3 --بصمات SHA256SUMS.txt

# ولملف AUR محتاج كمان أرشيف المصدر، أو بصمته
python3 tools/make_package_manifests.py --إصدار 1.2.3 --بصمات SHA256SUMS.txt \
    --مصدر APL-1.2.3.tar.gz
```

بيتولّد في `dist/manifests/`:

| الملف | لمين | بيعمل إيه |
|---|---|---|
| `winget/AmmarBasha.APL.yaml` + `.installer.yaml` + `.locale.en-US.yaml` | ويندوز | تلات ملفات على سكيما 1.28: الإصدار، والمثبّت (Inno، لمستخدم واحد، ببصمة `APL-Setup-<إصدار>.exe`)، واللغة. المستودع بيرفض الـsingleton، فالتلاتة لازم يترفعوا مع بعض |
| `homebrew/Casks/apl.rb` | ماك | cask بيختار حزمة `arm64` أو `intel` ببصمتها، وبيتشال بـ`pkgutil` |
| `aur/PKGBUILD` و`.SRCINFO` | Arch | اسم الحزمة `apl-lang` (الاسم `apl` محجوز على AUR لـGNU APL)، بينصّب الشجرة في `/usr/lib/apl` وأمرين `apl` و`عمار` بيشغّلوا بايثون النظام، وبيقول `conflicts=('apl')` لأن الاتنين بيملكوا `/usr/bin/apl` |

الأداة بترفض إصدار مش مفهوم، وبترفض لو البصمات ناقصة (وبتقول اسم الملف الناقص).
ملف AUR مش بيتولّد لو بصمة أرشيف المصدر مش معروفة، لأن `PKGBUILD` ببصمة مزيفة
أسوأ من مفيش ملف.

حزمة Arch بتشتغل على بايثون النظام (`depends=('python')`) ومش بتجمّد مفسّر جواها:
PyInstaller مش في مستودعات Arch، وبناء بيحتاج نت جوه `build()` بيفشل في chroot نضيف،
وتجميد المفسّر جوه حزمة Arch عكس عرف التوزيعة. ملفات winget وHomebrew لسه بتشاور على
المثبّتات المجمّدة (exe وpkg) زي ما هي.

## التجربة في CI

`.github/workflows/manifests.yml` بيولّد الملفات التلاتة من نفس الأداة وبيجرّبهم:

- **Arch**: بينصّب الحزمة بـ`makepkg` جوه حاوية `archlinux`، وبعدين بيشغّل `apl نسخة`.
  الأرشيف اللي بيتجرّب هو نفس الشجرة اللي في الـcheckout (مش وسم منشور)، فـ`package()`
  والأمرين اللي بينصّبوا بيتجرّبوا فعلاً.
- **ويندوز**: `winget validate` على مجلد التلات ملفات (المدقّق الرسمي بتاع مايكروسوفت).
- **ماك**: الـcask بيتحط في tap محلي و`brew audit --cask` بيفحصه.

التحقق مش نشر: مفيش حاجة بتترفع على AUR ولا winget-pkgs ولا tap من الـCI.

## النشر (بيد صاحب المشروع)

```
# ويندوز: جرّب التلات ملفات محليًا، وبعدين ارفعهم في fork من microsoft/winget-pkgs
winget validate --manifest dist/manifests/winget
winget install --manifest dist/manifests/winget
#   المسار في المستودع: manifests/a/AmmarBasha/APL/<إصدار>/

# ماك: جرّب الـcask محليًا، وبعدين ارفعه في مستودع tap باسم homebrew-apl
brew install --cask dist/manifests/homebrew/Casks/apl.rb
#   المسار في المستودع: Casks/apl.rb

# Arch: ابنِ الحزمة، وبعدين ارفعها على AUR
cd dist/manifests/aur && makepkg -si && makepkg --printsrcinfo > .SRCINFO
#   git push لـ aur@aur.archlinux.org:apl-lang.git
```

المثبّتات مش موقّعة (مفيش شهادة توقيع كود)، فـwinget وHomebrew بيعرضوا نفس التحذير
اللي على صفحة التنزيل، والـcask بيقوله في الـcaveats. التحقق من الملف:

```
عمار تحقق-تنزيل APL-<إصدار>-linux-amd64.deb --بصمات SHA256SUMS.txt
```
