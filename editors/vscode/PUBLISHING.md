# نشر الإضافة على VS Code Marketplace

كل حاجة جاهزة في الريبو. الخطوات اللي لازم تتعمل بإيدك مرة واحدة بس، لأنها بحسابك على مايكروسوفت:

1. افتح https://marketplace.visualstudio.com/manage وسجّل دخول بحساب Microsoft.
2. اضغط Create publisher. الـ ID لازم يكون `AmmarBasha2011` (ده المكتوب في `package.json`، ولو اخترت غيره غيّر حقل `publisher`). الاسم أي اسم تعرضه.
3. من صفحة الناشر افتح Trusted Publishing ← Create، واكتب:
   - Repository owner: `AmmarBasha2011`
   - Repository: `APL`
   - Workflow: `publish-vscode.yml`
   - Environment: سيبه فاضي
4. من تبويب Actions في GitHub شغّل Publish VS Code extension، أو ادفع tag اسمه `vscode-v1.0.0`.

مفيش token بيتحفظ في الريبو. (الـ PATs العامة بتتقفل في 1 ديسمبر 2026، عشان كده الإعداد ده بالـ OIDC.)

المصدر: https://code.visualstudio.com/api/working-with-extensions/publishing-extension
