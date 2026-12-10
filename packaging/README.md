# ملفات تعريف مديري الحزم

هنا ملفات winget وHomebrew وAUR. الملفات **بتتولّد** من الإصدار وبصماته، ومتنشرتش
لحد الآن: النشر بيرفع باسم صاحب المشروع في مستودعات هو بيملكها (microsoft/winget-pkgs
بعد fork، مستودع Homebrew tap، وAUR)، فده قراره هو مش قرار الأداة.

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
| `winget/AmmarBasha.APL.yaml` | ويندوز | ملف singleton: مثبّت Inno، لمستخدم واحد، ببصمة `APL-Setup-<إصدار>.exe` |
| `homebrew/Casks/apl.rb` | ماك | cask بيختار حزمة `arm64` أو `intel` ببصمتها، وبيتشال بـ`pkgutil` |
| `aur/PKGBUILD` و`.SRCINFO` | Arch | بيبني من أرشيف المصدر بـ`tools/build_exe.py` وبينصّب `apl` و`عمار` |

الأداة بترفض إصدار مش مفهوم، وبترفض لو البصمات ناقصة (وبتقول اسم الملف الناقص).
ملف AUR مش بيتولّد لو بصمة أرشيف المصدر مش معروفة، لأن `PKGBUILD` ببصمة مزيفة
أسوأ من مفيش ملف.

## النشر (بيد صاحب المشروع)

```
# ويندوز: جرّب الملف محليًا، وبعدين ارفعه في fork من microsoft/winget-pkgs
winget install --manifest dist/manifests/winget/AmmarBasha.APL.yaml
#   المسار في المستودع: manifests/a/AmmarBasha/APL/<إصدار>/

# ماك: جرّب الـcask محليًا، وبعدين ارفعه في مستودع tap باسم homebrew-apl
brew install --cask dist/manifests/homebrew/Casks/apl.rb
#   المسار في المستودع: Casks/apl.rb

# Arch: ابنِ الحزمة، وبعدين ارفعها على AUR
cd dist/manifests/aur && makepkg -si && makepkg --printsrcinfo > .SRCINFO
#   git push لـ aur@aur.archlinux.org:apl.git
```

المثبّتات مش موقّعة (مفيش شهادة توقيع كود)، فـwinget وHomebrew بيعرضوا نفس التحذير
اللي على صفحة التنزيل، والـcask بيقوله في الـcaveats. التحقق من الملف زي ما هو
مكتوب في README:

```
sha256sum APL-<إصدار>-linux-amd64.deb        # لينكس
shasum -a 256 APL-<إصدار>-macos-arm64.pkg    # ماك
```
