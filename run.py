"""One command to use the project (VS Code users: use the Run and Debug menu instead).

    python run.py              build Open_Demo.html and open it in your browser
    python run.py train        retrain on data/synthetic_readmissions.csv, rebuild, open
    python run.py serve        rebuild and serve at http://localhost:8000 (how it will work once hosted)
    python run.py check        run the tests
"""
import functools
import http.server
import subprocess
import sys
import shutil
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def build_and_open():
    import build
    path = build.build()
    print(f"Built {path.name}. Opening it in your browser…")
    webbrowser.open(path.resolve().as_uri())


def serve(port=8000):
    import build
    build.build()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    url = f"http://localhost:{port}/"
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving {url}  (stop with Ctrl+C, or the red square in VS Code)")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "open"
    if command == "open":
        build_and_open()
    elif command == "train":
        import train_model
        train_model.main([])
        build_and_open()
    elif command == "serve":
        serve()
    elif command == "check":
        py_result = subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"], cwd=ROOT)
        node = shutil.which("node")
        if not node:
            sys.exit("Install Node.js to complete the workflow checks.")
        js_result = subprocess.call([node, "--test", "tests/workflow.test.cjs"], cwd=ROOT)
        sys.exit(py_result or js_result)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
