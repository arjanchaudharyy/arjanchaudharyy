import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

# fontTools stamps the subset fonts with the current time unless this is set.
# Pin it so two renders are byte-identical.
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
