"""تقارير الاختبارات: JUnit XML لأدوات الـCI، وصفحة HTML للبني آدمين.

المخرجين بيتكتبوا من نفس السجلات اللي `--json` بيستخدمها، فالنتيجة واحدة في
التلاتة. مفيش أي ملف خارجي في صفحة HTML: ستايل مدمج، وتشتغل أوفلاين.
"""
from __future__ import annotations

STATUS_AR = {'ok': 'نجح', 'failed': 'فشل', 'skipped': 'اتخطى', 'xfail': 'فشل متوقع',
             'timeout': 'اتجاوز المهلة'}
STATUS_COLOR = {'ok': '#1a7f37', 'failed': '#b42318', 'skipped': '#9a6700',
                'xfail': '#9a6700', 'timeout': '#b42318'}


def junit_xml(report, total_pass, total_fail, total_skip, total_xfail, elapsed):
    """JUnit XML اللي GitHub Actions وأي أداة CI بتقراه."""
    from xml.sax.saxutils import escape, quoteattr

    def attrs(**pairs):
        return ' '.join(f'{name}={quoteattr(str(value))}' for name, value in pairs.items())

    total = total_pass + total_fail + total_skip + total_xfail
    lines = ['<?xml version="1.0" encoding="utf-8"?>']
    lines.append(f'<testsuites name="APL" tests="{total}" failures="{total_fail}"'
                 f' skipped="{total_skip + total_xfail}" time="{elapsed:.3f}">')
    for entry in report:
        tests = entry['tests']
        seconds = round(sum(test['ms'] for test in tests) / 1000, 3)
        lines.append('  <testsuite ' + attrs(name=entry['path'], tests=len(tests),
                                             failures=entry['failed'],
                                             skipped=entry['skipped'] + entry['xfailed'],
                                             time=seconds) + '>')
        for test in tests:
            lines.append('    <testcase ' + attrs(classname=entry['path'], name=test['name'],
                                                  time=round(test['ms'] / 1000, 3)) + '>')
            status = test['status']
            message = test.get('message', '')
            if status in ('failed', 'timeout'):
                lines.append('      <failure ' + attrs(message=message) + '>'
                             + escape(message) + '</failure>')
            elif status == 'skipped':
                lines.append('      <skipped ' + attrs(message=message) + '/>')
            elif status == 'xfail':
                lines.append('      <skipped ' + attrs(message='فشل متوقع: ' + message) + '/>')
            lines.append('    </testcase>')
        lines.append('  </testsuite>')
    lines.append('</testsuites>')
    return '\n'.join(lines) + '\n'


def html_report(report, total_pass, total_fail, total_skip, total_xfail, elapsed):
    """صفحة HTML واحدة فيها كل اختبار وحالته، عربي RTL، ومن غير أي ملف خارجي."""
    from html import escape
    rows = []
    for entry in report:
        for test in entry['tests']:
            status = test['status']
            where = f' سطر {test["line"]}' if test.get('line') else ''
            rows.append(
                f'<tr><td class="st" style="color:{STATUS_COLOR.get(status, "#333")}">'
                f'{STATUS_AR.get(status, status)}</td>'
                f'<td>{escape(entry["path"])}</td>'
                f'<td>{escape(test["name"])}{escape(where)}</td>'
                f'<td class="ms">{test["ms"]:.1f}</td>'
                f'<td>{escape(test.get("message", ""))}</td></tr>')
    counts = f'{total_pass} نجح، {total_fail} فشل'
    if total_skip:
        counts += f'، {total_skip} اتخطى'
    if total_xfail:
        counts += f'، {total_xfail} فشل متوقع'
    headline = 'سليمة' if not total_fail else 'فيها فشل'
    color = '#b42318' if total_fail else '#1a7f37'
    body = '\n'.join(rows) if rows else '<tr><td colspan="5">مفيش اختبارات</td></tr>'
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>تقرير اختبارات APL</title>
<style>
 body {{ font-family: system-ui, "Segoe UI", Tahoma, sans-serif; margin: 0; padding: 24px;
        background: #f7f7f8; color: #1f2328; }}
 h1 {{ font-size: 22px; margin: 0 0 8px; }}
 .sum {{ margin: 0 0 18px; color: #57606a; }}
 .sum b {{ color: {color}; }}
 table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 10px;
          overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
 th, td {{ padding: 8px 10px; text-align: right; border-bottom: 1px solid #eaecef;
           font-size: 14px; vertical-align: top; }}
 th {{ background: #f0f2f4; font-weight: 600; }}
 .st {{ font-weight: 700; white-space: nowrap; }}
 .ms {{ color: #57606a; white-space: nowrap; }}
 tr:last-child td {{ border-bottom: 0; }}
</style>
</head>
<body>
<h1>تقرير اختبارات APL: {headline}</h1>
<p class="sum"><b>{counts}</b> في {len(report)} ملف، الوقت {elapsed:.2f} ثانية.</p>
<table>
<thead><tr><th>الحالة</th><th>الملف</th><th>الاختبار</th><th>مللي ثانية</th><th>الرسالة</th></tr></thead>
<tbody>
{body}
</tbody>
</table>
</body>
</html>
"""
