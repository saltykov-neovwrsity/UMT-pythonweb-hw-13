import os
import sys
sys.path.insert(0, os.path.abspath('../..'))

project = 'Contacts REST API'
copyright = '2026, Antigravity'
author = 'Antigravity & Saltykov'
release = '2.0.0'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
]

templates_path = ['_templates']
exclude_patterns = []

html_theme = 'alabaster'
html_static_path = []
