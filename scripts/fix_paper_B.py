"""Fix B paper LaTeX issues"""
from pathlib import Path

def fix(filepath):
    c = Path(filepath).read_text(encoding='utf-8')

    # Remove duplicate section headers (keep first)
    lines = c.split('\n')
    result = []
    last_section = ''
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(r'\section{') and not stripped.startswith(r'\section*'):
            name = stripped[9:stripped.index('}')]
            if name == last_section:
                continue  # skip duplicate
            last_section = name
        result.append(line)
    c = '\n'.join(result)

    # Replace figure with center
    c = c.replace(r'\begin{figure}[htbp]', r'\begin{center}')
    c = c.replace(r'\end{figure}', r'\end{center}')

    # Comment out captions and fig labels
    c = c.replace(r'\caption{', r'% caption: {')
    c = c.replace(r'\label{fig:', r'% label: fig:')

    # Fix refs
    c = c.replace(r'\ref{fig:production}', '')
    c = c.replace(r'\ref{fig:profit}', '')
    c = c.replace(r'\ref{fig:utilization}', '')
    c = c.replace(r'\ref{fig:data_dist}', '')
    c = c.replace(r'\ref{tab:dataset_summary}', '')
    c = c.replace(r'\ref{tab:factor}', '')

    # Remove Figure references
    c = c.replace(r'图\ref{fig:production}', '下图')
    c = c.replace(r'图\ref{fig:profit}', '下图')
    c = c.replace(r'图\ref{fig:utilization}', '下图')
    c = c.replace(r'图\ref{fig:data_dist}', '下图')

    Path(filepath).write_text(c, encoding='utf-8')
    print(f'Fixed: {filepath}')

if __name__ == '__main__':
    import sys
    fix(sys.argv[1])
