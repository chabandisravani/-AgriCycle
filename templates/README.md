# AgriWaste Marketplace – Module 1

A responsive Flask homepage foundation for the AgriWaste Marketplace.

## Run in VS Code (Windows PowerShell)

1. Extract the ZIP.
2. Open the `AgriWaste_Module1` folder in VS Code.
3. Open Terminal → New Terminal.
4. Create a virtual environment:

   `py -m venv .venv`

5. Activate it:

   `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`

   `.\.venv\Scripts\Activate.ps1`

6. Install dependencies:

   `python -m pip install -r requirements.txt`

7. Start the website:

   `python app.py`

8. Open `http://127.0.0.1:5000` in your browser.

## Included in Module 1

- Responsive green agricultural landing page
- Navigation and hero section
- Waste category cards
- How-it-works section
- Farmer and company entry buttons (visual placeholders for Module 2)
- About and footer sections

This module does not yet save users, products, orders, or payments. Firebase and authentication are planned for later modules.
