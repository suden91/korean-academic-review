#!/usr/bin/env python3
"""checker_src.html에 pdf.js(3.11.174)를 넣어 오프라인에서도 열리는 점검기.html을 만든다."""
import sys, os
src, pdfjs, worker, out = sys.argv[1:5]
s = open(src, encoding='utf-8').read()
safe = lambda t: t.replace('</script', '<\\/script')
s = s.replace('/*__PDF_WORKER__*/', safe(open(worker, encoding='utf-8').read()))
s = s.replace('/*__PDF_JS__*/', safe(open(pdfjs, encoding='utf-8').read()))
open(out, 'w', encoding='utf-8').write(s)
print(out, os.path.getsize(out) // 1024, 'KB')
