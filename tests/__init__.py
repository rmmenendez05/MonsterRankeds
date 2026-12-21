import sys
from pathlib import Path

# El código del bot importa sus módulos desde src
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
