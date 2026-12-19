# Run the project in Visual Studio Code (no typing)

> Use your personal computer and fictional data only.

## First-time setup
1. Install **Node.js 20+** for the tests, **Python 3.12+** (tick **"Add python.exe to PATH"**), **Visual Studio Code**, and the **Python** extension by Microsoft.
2. Open the supplied project folder. The fictional CSV is included.
3. VS Code → **File → Open Folder…** → **Discharge_Followup** → trust the authors.
4. **Ctrl+Shift+P** → **Python: Create Environment** → **Venv** → your Python → tick **requirements.txt** → **OK**.

## Every time
Open **Run and Debug** (play button with a bug), pick an option, press **F5**:

| Option | What it does |
|---|---|
| **1. Open the app** | Builds Open_Demo.html (and index.html) and opens it |
| **2. Train model + open app** | Trains from the generated CSV, prints evaluation metrics, rebuilds, opens |
| **3. Preview as a website** | Runs it at http://localhost:8000. Stop with the red ■ |
| **4. Run the checks** | Runs the tests. Expect 16 Python tests and 10 JavaScript tests |

## Changing things
- Look or wording: files in `src\`, then **1. Open the app**.
- Demo data: regenerate with `python tools/generate_demo_data.py`, then **2. Train model + open app**.
- Don't edit `Open_Demo.html` or `index.html`; they're rebuilt each time.

## If something goes wrong
| Problem | Fix |
|---|---|
| No options in the Run dropdown | Open the **Discharge_Followup** folder itself, with `.vscode` inside it. |
| *No module named sklearn* | Ctrl+Shift+P → **Python: Select Interpreter** → pick the **.venv** one. |
| *Data file not found* / *skipped=1* | Run `python tools/generate_demo_data.py` and check that Node.js is installed. |
| *Address already in use* | Stop the running preview with the red ■ first. |
