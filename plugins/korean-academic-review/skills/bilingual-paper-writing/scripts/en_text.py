"""영문 글을 다루는 공통 부분: 문장 나누기, 내용어"""
import re

_ABBR = re.compile(r'\b(?:e\.g|i\.e|et al|cf|vs|etc|resp|w\.r\.t|Fig|Figs|Eq|Eqs|Sec|Tab|Ref|Refs|No|Dr|Prof|approx|[A-Z])\.')
_SPLIT = re.compile(r'(?<=[.!?])["\')\]]?\s+(?=["\'(\[]?[A-Z0-9])')
STOP = set("""a an the of in on at to for from by with as is are was were be been being and or but not no nor so if than
that this these those it its we our us they their them he she his her you your i which who whom whose what when where
how why can could may might must shall should will would do does did have has had also such more most other some any all
each both between into over under through during then there here only very same just about up out one two three first
second however therefore thus while since because et al using used use based""".split())


def split_en(text):
    text = _ABBR.sub(lambda m: m.group(0)[:-1] + '\u2024', re.sub(r'\s+', ' ', text).strip())
    return [s.replace('\u2024', '.').strip() for s in _SPLIT.split(text) if s.strip()]


def content_en(s):
    w = [x for x in re.findall(r"[a-z][a-z'-]*[a-z]", s.lower()) if len(x) > 2 and x not in STOP]
    return [x[:-1] if x.endswith('s') and not x.endswith('ss') else x for x in w]


def is_ko(text):
    return len(re.findall(r'[가-힣]', text)) > len(re.findall(r'[A-Za-z]', text))
