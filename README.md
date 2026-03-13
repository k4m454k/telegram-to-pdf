# Telegram to PDF

`telegram-to-pdf` is a small Python tool that turns a Telegram JSON export into a clean, mobile-friendly PDF.

It is designed for long-form reading on devices like an iPhone or iPad:

- each Telegram message starts on a new page,
- long messages can continue across multiple pages,
- formatted text from `text_entities` is preserved,
- images from the export are embedded into the PDF,
- code blocks are wrapped so they do not disappear past the page edge.

## Why this exists

Telegram exports are useful, but they are not very pleasant to read as raw JSON. This project makes it easy to turn a channel export into something you can archive, share, or read comfortably offline.

## Requirements

- Python is managed through [`uv`](https://github.com/astral-sh/uv)
- dependencies are declared directly inside the script via PEP 723

You do not need to create a virtual environment or install packages manually.

## Input format

The tool expects a Telegram export JSON file such as `result.json`, including the `messages` array and any referenced media files like images in a nearby `photos/` directory.

## Usage

Run the converter like this:

```bash
uv run telegram_to_pdf.py result.json output.pdf
```


If your Telegram export references images, keep the exported `photos/` directory next to the JSON file so the script can find and embed them automatically.

## What the PDF includes

- message date and Telegram message ID
- bold, italic, inline code, preformatted blocks, links, mentions, and hashtags
- embedded images
- page footer with the channel name and page number

## Notes about fonts

The script tries to find suitable fonts automatically on macOS, Linux, and Windows. If it cannot find the preferred fonts, it falls back to built-in ReportLab fonts. That makes the script portable, but for the best Cyrillic support it is still helpful to have a Unicode-capable system font installed.
