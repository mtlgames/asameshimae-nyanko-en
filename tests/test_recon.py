"""Phase 1 done-when: docs/re records encoding, pointer format, text ranges, free space and the graphics survey."""
import os

RE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 're')


def read(name):
    return open(os.path.join(RE, name), encoding='utf-8').read()


def test_recon_docs():
    assert 'No character encoding' in read('text.md') and 'Pointer table' in read('text.md')
    assert 'Free space' in read('rom.md')
    assert '## Format' in read('compression.md')
    survey = read('graphics.md')
    assert survey.count('\n| G') >= 20
