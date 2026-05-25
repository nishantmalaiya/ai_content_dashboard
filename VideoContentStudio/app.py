"""Launch the VideoContentStudio Streamlit dashboard."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

if __name__ == "__main__":
    from dashboard_app import main
    main()
