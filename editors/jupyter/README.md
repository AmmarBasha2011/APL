Last updated: 2026-12-06

# نواة Jupyter للعمار

```
pip install ipykernel
python editors/jupyter/install.py
jupyter lab        # اختار النواة "APL (عمار)"
```

كل الخلايا بتشتغل في نفس المساحة (المتغير اللي بتعرّفه في خلية بتلاقيه في اللي بعدها)،
والخطأ بيرجع بالعربي مع رقم الخلية وما بيوقفش النواة. مفيش نشر على PyPI لسه.

الاختبار: `python tests/test_jupyter_kernel.py`
