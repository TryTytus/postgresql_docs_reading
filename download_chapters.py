import requests
import json
import re
import time

from bs4 import BeautifulSoup
from urllib.parse import urljoin, urldefrag
from pathlib import Path

BASE_URL = "https://www.postgresql.org/docs/19/"
JSON_FILE = Path("chapters.json")
OUTPUT_DIR = Path("chapters")

session = requests.Session()


def get_soup(url):
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser")


def download_chapters():
    soup = get_soup(BASE_URL)
    chapters = {}

    for link in soup.select(".toc .chapter a"):
        title = link.get_text(" ", strip=True)
        match = re.match(r"^(\d+)\.\s+(.+)$", title)

        if not match:
            continue

        number, name = match.groups()

        chapters[number] = {
            "number": int(number),
            "title": name,
            "url": urljoin(BASE_URL, link["href"])
        }

    if not chapters:
        raise RuntimeError("Nie znaleziono rozdziałów.")

    JSON_FILE.write_text(
        json.dumps(chapters, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    return chapters


def get_topics(chapter):
    soup = get_soup(chapter["url"])

    topics = []
    visited = set()

    for link in soup.select(".toc a"):
        title = link.get_text(" ", strip=True)

        if not title.startswith(f'{chapter["number"]}.'):
            continue

        url = urljoin(chapter["url"], link["href"])
        url = urldefrag(url)[0]

        if url in visited:
            continue

        visited.add(url)

        topics.append({
            "title": title,
            "url": url
        })

    return topics


def download_topic(url):
    soup = get_soup(url)

    content = soup.select_one(
        "div.sect1, div.sect2, div.chapter"
    )

    if content is None:
        raise RuntimeError(f"Brak treści: {url}")

    # Usuwanie nawigacji i spisu treści
    for element in content.select(
        ".toc, .navheader, .navfooter, script, style"
    ):
        element.decompose()

    # Zachowanie formatowania kodu SQL
    for element in content.select("pre"):
        code = element.get_text()
        element.replace_with(f"\n\n{code}\n\n")

    # Oddzielenie akapitów i nagłówków
    for element in content.select(
        "p, h1, h2, h3, h4, h5, li, tr, dt, dd"
    ):
        element.append("\n")

    text = content.get_text()
    text = text.replace("\xa0", " ")
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def download_chapter(chapter):
    topics = get_topics(chapter)

    chapter_title = (
        f'Chapter {chapter["number"]}. {chapter["title"]}'
    )

    parts = [
        chapter_title,
        download_topic(chapter["url"])
    ]

    for index, topic in enumerate(topics, start=1):
        print(
            f'[{index}/{len(topics)}] '
            f'{topic["title"]}'
        )

        text = download_topic(topic["url"])
        parts.append(text)

        time.sleep(0.3)

    OUTPUT_DIR.mkdir(exist_ok=True)

    filename = re.sub(
        r'[<>:"/\\|?*]', "_", chapter_title
    )

    filepath = OUTPUT_DIR / f"{filename}.txt"

    filepath.write_text(
        "\n\n".join(parts),
        encoding="utf-8"
    )

    print(f"\nZapisano: {filepath}")


def main():
    if JSON_FILE.exists():
        chapters = json.loads(
            JSON_FILE.read_text(encoding="utf-8")
        )
    else:
        print("Pobieranie listy rozdziałów...")
        chapters = download_chapters()

    while True:
        print("\nDostępne rozdziały:\n")

        for number, chapter in chapters.items():
            print(f'{number}. {chapter["title"]}')

        print("\nR - odśwież listę rozdziałów")
        print("Q - zakończ program")

        choice = input("\nWybierz rozdział: ").strip()

        if choice.lower() == "q":
            break

        if choice.lower() == "r":
            chapters = download_chapters()
            continue

        if choice not in chapters:
            print("Nieprawidłowy numer rozdziału.")
            continue

        download_chapter(chapters[choice])


if __name__ == "__main__":
    main()