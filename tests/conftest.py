"""Configuración compartida de tests — agrega src/ al PYTHONPATH."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
