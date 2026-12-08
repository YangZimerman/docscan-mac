# Example config

`contract.json` demonstrates default settings and per-page overrides for
rotation, color mode, erasing an area, and border cleanup.

The filenames `page-01.jpg` and `page-02.jpg` are for demonstration only.
Copy the config and replace the keys under `pages` with your own filenames
before processing your photos.

```bash
docscan ./photos -o contract.pdf --config examples/contract.json
```
