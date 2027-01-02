Last updated: 2026-12-30

# نشر الإضافة على VS Code Marketplace

الإضافة منشورة بالفعل: https://marketplace.visualstudio.com/items?itemName=AmmarBasha2011.apl-ammar

الناشر `AmmarBasha2011` والـ Trusted Publishing (OIDC) متظبطين من قبل، ومفيش token بيتحفظ في الريبو.

## إزاي تنشر إصدار جديد

1. غيّر `version` في `editors/vscode/package.json` وزوّد سطر في `CHANGELOG.md`.
2. ادمج التغيير في `main`.
3. من تبويب Actions في GitHub شغّل Publish VS Code extension على `main`، أو ادفع tag بالشكل `vscode-vX.Y.Z`.

الـ workflow بيبني الحزمة (`package`) وبعدين ينشرها (`publish`) بـ `vsce publish --oidc`.

## لو الإعداد اتمسح

1. افتح https://marketplace.visualstudio.com/manage وسجّل دخول بحساب Microsoft.
2. تأكد إن الناشر ID هو `AmmarBasha2011` (زي حقل `publisher` في `package.json`).
3. من صفحة الناشر افتح Trusted Publishing ← Create، واكتب:
   - Repository owner: `AmmarBasha2011`
   - Repository: `APL`
   - Workflow: `publish-vscode.yml`
   - Environment: سيبه فاضي

المصدر: https://code.visualstudio.com/api/working-with-extensions/publishing-extension
