"""Launch the VideoContentStudio web interface."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
sys.path.insert(0, str(Path(__file__).parent / "web"))

from dotenv import load_dotenv
load_dotenv(dotenv_path=str(Path(__file__).parent / ".env"), verbose=True)

if __name__ == "__main__":
    from web.app import app
    app.run(debug=False, threaded=True, host="0.0.0.0", port=5000)
