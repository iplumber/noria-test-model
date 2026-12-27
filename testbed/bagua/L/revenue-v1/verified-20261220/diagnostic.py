"""Diagnostic only. Replace three sections in temporary copies, never in evidence."""
import re, sys
from pathlib import Path
from tempfile import TemporaryDirectory

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from verify import CASES, check_export

with TemporaryDirectory() as temp:
    for case, stem in zip(CASES, ('mem','memlow')):
        text = (D/'desktop'/(case+'_epanet22.inp')).read_text()
        pre = (D/'isolation'/(stem+'_epanet22.inp')).read_text()
        for key in ('TANKS','PUMPS','VALVES'):
            pattern = r'(?ms)^\['+key+r'\].*?(?=^\[)'
            text = re.sub(pattern, lambda match: re.search(pattern,pre).group(), text)
        diag = Path(temp)/(case+'-diag.inp')
        diag.write_text(text)
        print('DIAGNOSTIC ONLY', case, 'restored TANKS PUMPS VALVES')
        check_export(diag,case)
