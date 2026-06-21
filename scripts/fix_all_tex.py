"""一次性修复所有 LaTeX 错误"""
import re
from pathlib import Path

def fix_all(filepath):
    c = Path(filepath).read_text(encoding='utf-8')

    # 1. Remove all tabs (common source of broken LaTeX commands)
    c = c.replace('\t', ' ')

    # 2. Fix \times0 -> \times 10 (scientific notation missing 1)
    c = c.replace(r'\times0', r'\times 10')

    # 3. Fix stray double $$ -> single $
    c = c.replace('$$ ', '$ ')
    c = c.replace('$$\\', '$\\')

    # 4. Fix bare superscripts: 10^{-N} outside math mode
    c = re.sub(r'(?<!\$)10\^\{-(\d+)\}(?!\$)', r'$10^{-\1}$', c)

    # 5. Fix bare × outside math mode
    c = c.replace('×', r'$\times$')

    Path(filepath).write_text(c, encoding='utf-8')

    # Check remaining issues
    tabs = c.count('\t')
    times0 = c.count(r'\times0')
    dbl_dollar = c.count('$$ ')
    print(f'Remaining: tabs={tabs}, times0={times0}, dbl_dollar={dbl_dollar}')

if __name__ == '__main__':
    import sys
    fix_all(sys.argv[1])
