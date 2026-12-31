# Layout Forge
Multi-page website generator: Python (Pyodide/WebAssembly). Files: `index.html`, `layout_engine.py`.
Deploy: push to GitHub → Settings → Pages → Deploy from branch `main`, folder `/ (root)`.
Upload **both** files together, because `index.html` loads `layout_engine.py` at start-up.

## Train the generator
In the sidebar, open **Train the generator**:
1. Choose the type of website your files belong to (Company, E-commerce, Hobby, Information, or Any type for style only).
2. Click **Upload files & train** (or drop files on the box) and select the `.html`, `.css` and `.js` files of one website together.
3. Repeat with other sites to give it more examples. Use **How closely to follow it** to control how strongly new layouts copy what it learned.

It reads colours, corner roundness, content width, heading font, hero layout, menu style, section order, the main headline and which JS features are used. Those few values are kept in your browser (localStorage) and remixed with each seed. Your files are not uploaded anywhere. With training off, or at 0%, output is identical to the untrained generator.
