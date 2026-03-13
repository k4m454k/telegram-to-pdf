#!/usr/bin/env -S uv run
# /// script
# dependencies = [
#   "reportlab>=4.2.0",
# ]
# ///

from __future__ import annotations

import argparse
import html
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from textwrap import dedent
from typing import Any

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet


PAGE_WIDTH = 430
PAGE_HEIGHT = 760
MARGIN = 34
TOP_MARGIN = 34
BOTTOM_MARGIN = 34

TEXT_COLOR = Color(0.12, 0.12, 0.12)
MUTED_COLOR = Color(0.45, 0.45, 0.45)
ACCENT_COLOR = Color(0.11, 0.32, 0.64)
DIVIDER_COLOR = Color(0.92, 0.92, 0.92)
CODE_BACKGROUND = HexColor("#F2F2F2")


@dataclass
class Entity:
    type: str
    text: str
    href: str | None = None
    language: str | None = None


@dataclass
class Message:
    id: int
    type: str
    date: str | None
    text: Any
    text_entities: list[Any]
    photo: str | None = None


class CenteredImage(Image):
    hAlign = "CENTER"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render Telegram export JSON into a mobile-friendly PDF.")
    parser.add_argument("input", nargs="?", default="result.json", help="Path to Telegram export JSON.")
    parser.add_argument("output", nargs="?", default="telegram_messages.pdf", help="Output PDF path.")
    return parser.parse_args()


def load_export(path: Path) -> tuple[str, list[Message]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    channel_name = data.get("name") or "Telegram Export"
    messages = [
        Message(
            id=item["id"],
            type=item.get("type", ""),
            date=item.get("date"),
            text=item.get("text", ""),
            text_entities=item.get("text_entities", []),
            photo=item.get("photo"),
        )
        for item in data.get("messages", [])
    ]
    return channel_name, messages


def system_font_dirs() -> list[Path]:
    home = Path.home()
    windows_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = [
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path("/usr/share/fonts/truetype"),
        Path("/usr/share/fonts/opentype"),
        home / ".fonts",
        home / ".local/share/fonts",
        Path("/Library/Fonts"),
        Path("/System/Library/Fonts"),
        Path("/System/Library/Fonts/Supplemental"),
        home / "Library/Fonts",
        windows_dir,
        home / "AppData/Local/Microsoft/Windows/Fonts",
    ]
    seen: set[Path] = set()
    result: list[Path] = []
    for path in candidates:
        if path.exists() and path not in seen:
            seen.add(path)
            result.append(path)
    return result


def find_font_file(candidates: list[str]) -> Path | None:
    lowered = [name.lower() for name in candidates]
    for font_dir in system_font_dirs():
        for path in font_dir.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
                continue
            filename = path.name.lower()
            if any(name in filename for name in lowered):
                return path
    return None


def register_optional_font(font_name: str, candidates: list[str], fallback: str) -> str:
    font_path = find_font_file(candidates)
    if font_path is None:
        return fallback
    try:
        pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
        return font_name
    except Exception:
        return fallback


def register_fonts() -> dict[str, str]:
    return {
        "body": register_optional_font(
            "TelegramBody",
            [
                "arial unicode",
                "dejavusans",
                "dejavu sans",
                "liberationsans-regular",
                "liberation sans",
                "noto sans",
                "freesans",
                "arial.ttf",
                "segoeui",
                "segoe ui",
            ],
            "Helvetica",
        ),
        "title": register_optional_font(
            "TelegramTitle",
            [
                "georgia bold",
                "times new roman bold",
                "dejavuserif-bold",
                "dejavu serif bold",
                "liberationserif-bold",
                "liberation serif bold",
                "noto serif bold",
                "timesbd",
                "times-bold",
            ],
            "Helvetica-Bold",
        ),
        "italic": register_optional_font(
            "TelegramItalic",
            [
                "georgia italic",
                "times new roman italic",
                "dejavuserif-italic",
                "dejavu serif italic",
                "liberationserif-italic",
                "liberation serif italic",
                "noto serif italic",
                "timesi",
                "times-italic",
            ],
            "Helvetica-Oblique",
        ),
        "header": register_optional_font(
            "TelegramHeader",
            [
                "trebuchet ms",
                "arial",
                "dejavusans",
                "dejavu sans",
                "liberationsans-regular",
                "liberation sans",
                "segoeui",
                "segoe ui",
            ],
            "Helvetica",
        ),
        "code": register_optional_font(
            "TelegramCode",
            [
                "courier new",
                "dejavusansmono",
                "dejavu sans mono",
                "liberationmono-regular",
                "liberation mono",
                "consola",
                "consolas",
                "menlo",
            ],
            "Courier",
        ),
    }


def build_styles(fonts: dict[str, str]) -> StyleSheet1:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TelegramMeta",
            parent=styles["Normal"],
            fontName=fonts["header"],
            fontSize=10,
            leading=12,
            textColor=MUTED_COLOR,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TelegramBody",
            parent=styles["BodyText"],
            fontName=fonts["body"],
            fontSize=16,
            leading=21,
            textColor=TEXT_COLOR,
            spaceAfter=10,
            splitLongWords=1,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TelegramTitle",
            parent=styles["BodyText"],
            fontName=fonts["title"],
            fontSize=23,
            leading=29,
            textColor=TEXT_COLOR,
            spaceAfter=12,
            splitLongWords=1,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TelegramPre",
            parent=styles["Code"],
            fontName=fonts["code"],
            fontSize=13,
            leading=16,
            textColor=TEXT_COLOR,
            backColor=CODE_BACKGROUND,
            leftIndent=10,
            rightIndent=10,
            borderPadding=10,
            spaceBefore=4,
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TelegramImageCaption",
            parent=styles["Normal"],
            fontName=fonts["body"],
            fontSize=13,
            leading=16,
            textColor=MUTED_COLOR,
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )
    return styles


def normalize_entities(message: Message) -> list[Entity]:
    entities = message.text_entities or []
    if not entities:
        if isinstance(message.text, list):
            entities = message.text
        elif isinstance(message.text, str):
            entities = [message.text]

    normalized: list[Entity] = []
    for item in entities:
        if isinstance(item, str):
            normalized.append(Entity(type="plain", text=item))
        elif isinstance(item, dict):
            normalized.append(
                Entity(
                    type=item.get("type", "plain"),
                    text=item.get("text", ""),
                    href=item.get("href"),
                    language=item.get("language"),
                )
            )
    return normalized


def has_meaningful_text(text: str) -> bool:
    return any(char.isalnum() for char in text)


def format_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        date = datetime.fromisoformat(value)
        months = [
            "",
            "января",
            "февраля",
            "марта",
            "апреля",
            "мая",
            "июня",
            "июля",
            "августа",
            "сентября",
            "октября",
            "ноября",
            "декабря",
        ]
        return f"{date.day} {months[date.month]} {date.year}, {date:%H:%M}"
    except ValueError:
        return value


def escape_text(text: str) -> str:
    return html.escape(text, quote=True)


def wrap_code_block(text: str, style: ParagraphStyle, page_width: float) -> str:
    available_width = (
        page_width
        - MARGIN * 2
        - style.leftIndent
        - style.rightIndent
        - style.borderPadding * 2
    )
    glyph_width = pdfmetrics.stringWidth("M", style.fontName, style.fontSize)
    if available_width <= 0 or glyph_width <= 0:
        return text

    wrapped_lines: list[str] = []
    for raw_line in dedent(text).rstrip("\n").splitlines():
        line = raw_line.expandtabs(4)
        if not line:
            wrapped_lines.append("")
            continue

        indent_match = re.match(r"\s*", line)
        indent = indent_match.group(0) if indent_match else ""
        continuation_indent = indent if len(indent) < 12 else indent[:12]
        current = line

        while current:
            if pdfmetrics.stringWidth(current, style.fontName, style.fontSize) <= available_width:
                wrapped_lines.append(current)
                break

            low = 1
            high = len(current)
            best = 1
            while low <= high:
                mid = (low + high) // 2
                chunk = current[:mid]
                if pdfmetrics.stringWidth(chunk, style.fontName, style.fontSize) <= available_width:
                    best = mid
                    low = mid + 1
                else:
                    high = mid - 1

            split_at = best
            soft_break = max(current.rfind(" ", 0, best), current.rfind(",", 0, best), current.rfind(")", 0, best))
            if soft_break > len(continuation_indent) + 8:
                split_at = soft_break + 1

            chunk = current[:split_at].rstrip()
            if not chunk:
                chunk = current[:best]
                split_at = best

            wrapped_lines.append(chunk)
            current = continuation_indent + current[split_at:].lstrip()

    if text.endswith("\n"):
        return "\n".join(wrapped_lines) + "\n"
    return "\n".join(wrapped_lines)


def markup_for_entity(entity: Entity, fonts: dict[str, str]) -> str:
    text = escape_text(entity.text).replace("\n", "<br/>")
    if not text:
        return ""
    if entity.type == "bold":
        return f"<b>{text}</b>"
    if entity.type == "italic":
        return f'<font name="{fonts["italic"]}">{text}</font>'
    if entity.type == "code":
        return f'<font name="{fonts["code"]}" color="#444444">{text}</font>'
    if entity.type in {"text_link", "link"}:
        href = entity.href or entity.text
        if href:
            return f'<link href="{escape_text(href)}" color="{ACCENT_COLOR.hexval()}"><u>{text}</u></link>'
    if entity.type in {"mention", "hashtag"}:
        return f'<font color="{ACCENT_COLOR.hexval()}"><u>{text}</u></font>'
    return text


def flush_paragraph(buffer: list[str], styles: StyleSheet1, story: list[Any]) -> None:
    markup = "".join(buffer).strip()
    buffer.clear()
    if markup:
        story.append(Paragraph(markup, styles["TelegramBody"]))


def append_inline_chunks(text: str, markup: str, buffer: list[str], styles: StyleSheet1, story: list[Any]) -> None:
    if not text:
        return
    parts = re.split(r"(\n{2,})", text)
    markup_parts = re.split(r"(\n{2,})", markup.replace("<br/><br/>", "\n\n"))
    markup_iter = iter(markup_parts)

    for part in parts:
        mark = next(markup_iter, "")
        if re.fullmatch(r"\n{2,}", part):
            flush_paragraph(buffer, styles, story)
            continue
        buffer.append(mark or mark.replace("\n", "<br/>"))


def entity_to_inline_markup(entity: Entity, fonts: dict[str, str]) -> str:
    return markup_for_entity(entity, fonts)


def build_message_flowables(message: Message, styles: StyleSheet1, fonts: dict[str, str], base_dir: Path) -> list[Any]:
    if message.type != "message":
        return []

    entities = normalize_entities(message)
    text_content = "".join(entity.text for entity in entities).strip()
    has_photo = bool(message.photo)
    if not text_content and not has_photo:
        return []

    story: list[Any] = []
    story.append(Paragraph(f"#{message.id}  {escape_text(format_date(message.date))}", styles["TelegramMeta"]))

    seen_meaningful = False
    title_used = False
    inline_buffer: list[str] = []

    for entity in entities:
        if not entity.text:
            continue

        title_candidate = entity.type == "bold" and not title_used and not seen_meaningful and has_meaningful_text(entity.text)
        if title_candidate:
            flush_paragraph(inline_buffer, styles, story)
            story.append(Paragraph(escape_text(entity.text).replace("\n", "<br/>"), styles["TelegramTitle"]))
            title_used = True
            seen_meaningful = True
            continue

        if entity.type == "pre":
            flush_paragraph(inline_buffer, styles, story)
            wrapped_code = wrap_code_block(entity.text, styles["TelegramPre"], PAGE_WIDTH)
            story.append(Preformatted(wrapped_code.rstrip("\n"), styles["TelegramPre"]))
        else:
            inline_markup = entity_to_inline_markup(entity, fonts)
            inline_buffer.append(inline_markup.replace("\n\n", "<br/><br/>"))

        if has_meaningful_text(entity.text):
            seen_meaningful = True

    flush_paragraph(inline_buffer, styles, story)

    if has_photo:
        image_flowable = build_image_flowable(base_dir / message.photo, styles, has_text=bool(text_content))
        if image_flowable is not None:
            story.insert(1, image_flowable)
            story.insert(2, Spacer(1, 14))

    if len(story) == 1 and has_photo:
        story.append(Spacer(1, 1))

    story.append(Spacer(1, 8))
    return story


def build_image_flowable(path: Path, styles: StyleSheet1, has_text: bool) -> Flowable | None:
    if not path.exists():
        return Paragraph(f"Изображение не найдено: {escape_text(path.name)}", styles["TelegramImageCaption"])

    image_reader = ImageReader(str(path))
    width, height = image_reader.getSize()
    max_width = PAGE_WIDTH - MARGIN * 2
    max_height = 330 if has_text else 500
    scale = min(max_width / width, max_height / height)
    draw_width = width * scale
    draw_height = height * scale
    image = CenteredImage(str(path), width=draw_width, height=draw_height)
    return image


def draw_page(canvas, doc, channel_name: str) -> None:
    canvas.saveState()
    canvas.setStrokeColor(DIVIDER_COLOR)
    canvas.setLineWidth(1)
    canvas.line(MARGIN, PAGE_HEIGHT - MARGIN + 2, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - MARGIN + 2)

    canvas.setFont("TelegramHeader", 10)
    canvas.setFillColor(MUTED_COLOR)
    canvas.drawString(MARGIN, 14, f"{channel_name} · стр. {doc.page}")
    canvas.restoreState()


def build_pdf(input_path: Path, output_path: Path) -> None:
    channel_name, messages = load_export(input_path)
    fonts = register_fonts()
    styles = build_styles(fonts)

    story: list[Any] = []
    for message in messages:
        flowables = build_message_flowables(message, styles, fonts, input_path.parent)
        if not flowables:
            continue
        if story:
            story.append(PageBreak())
        story.extend(flowables)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=(PAGE_WIDTH, PAGE_HEIGHT),
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=channel_name,
        author="Codex",
    )
    doc.build(story, onFirstPage=lambda c, d: draw_page(c, d, channel_name), onLaterPages=lambda c, d: draw_page(c, d, channel_name))


def main() -> None:
    args = parse_args()
    input_path = Path(args.input).resolve()
    output_path = Path(args.output).resolve()
    build_pdf(input_path, output_path)
    print(f"PDF saved to {output_path}")


if __name__ == "__main__":
    main()
