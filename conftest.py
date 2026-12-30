import sys
from pathlib import Path

# Add repo root to Python path so `import app` works in tests
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))