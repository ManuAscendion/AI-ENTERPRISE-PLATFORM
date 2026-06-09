# Root-level entry point for Streamlit Community Cloud deployment
# Streamlit Cloud looks for this file at the repo root

import sys
import os

# Add the project root to path
sys.path.insert(0, os.path.dirname(__file__))

# Import and run the main frontend app
from frontend.app import main

if __name__ == "__main__":
    main()
