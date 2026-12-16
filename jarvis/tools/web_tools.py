import urllib.parse
import urllib.request
import json
import re
import datetime
import webbrowser
from typing import Optional

from jarvis.logger import get_logger

logger = get_logger(__name__)


def get_current_datetime() -> str:
    """Returns the exact current date, time, year, and day of the week."""
    now = datetime.datetime.now()
    return now.strftime("Current Date & Time: %A, %B %d, %Y, %I:%M:%S %p")


def open_url_in_browser(url: str) -> str:
    """Opens any web URL in the user's default browser (Chrome, Edge, etc.)."""
    try:
        clean_url = url.strip()
        if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
            clean_url = "https://" + clean_url
        webbrowser.open(clean_url)
        return f"Successfully opened {clean_url} in browser."
    except Exception as e:
        logger.error("Failed to open URL %s: %s", url, e)
        return f"Failed to open {url}: {e}"


def play_youtube_video(query: str) -> str:
    """Searches YouTube for a topic or video and immediately opens and plays the top result."""
    try:
        clean_query = query.strip()
        if not clean_query:
            clean_query = "trending"

        # Search YouTube HTML to extract first video ID
        search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(clean_query)}"
        req = urllib.request.Request(
            search_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            }
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            html = response.read().decode("utf-8", errors="ignore")

        video_ids = re.findall(r"watch\?v=([a-zA-Z0-9_-]{11})", html)
        if video_ids:
            first_video_url = f"https://www.youtube.com/watch?v={video_ids[0]}"
            webbrowser.open(first_video_url)
            return f"Playing '{clean_query}' on YouTube: {first_video_url}"
        else:
            webbrowser.open(search_url)
            return f"Opened YouTube search for '{clean_query}'."
    except Exception as e:
        logger.warning("YouTube direct video lookup failed, opening search page: %s", e)
        search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        webbrowser.open(search_url)
        return f"Opened YouTube search for '{query}'."


def web_search(query: str, max_results: int = 4) -> str:
    """Searches the web via DuckDuckGo and returns extracted snippets."""
    if not query:
        return "Please provide a query to search."

    results = []
    try:
        url = "https://html.duckduckgo.com/html/"
        data = urllib.parse.urlencode({"q": query}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Content-Type": "application/x-www-form-urlencoded"
            }
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            html = response.read().decode("utf-8", errors="ignore")

        snippets = re.findall(r'<a class="result__snippet[^>]*>(.*?)</a>', html, re.DOTALL | re.IGNORECASE)
        if not snippets:
            snippets = re.findall(r'<td class=[\'"]result-snippet[\'"][^>]*>(.*?)</td>', html, re.DOTALL | re.IGNORECASE)

        for i, snip in enumerate(snippets[:max_results]):
            clean = re.sub(r'<[^>]+>', ' ', snip)
            clean = re.sub(r'\s+', ' ', clean).strip()
            if clean:
                results.append(f"Result {i+1}: {clean}")
    except Exception as e:
        logger.warning("DuckDuckGo HTML search failed: %s", e)

    if not results or len(results) < 2:
        try:
            wiki_res = wiki_search(query)
            if wiki_res and not wiki_res.startswith("No Wikipedia"):
                results.append(f"Wikipedia: {wiki_res}")
        except Exception:
            pass

    if results:
        return "\n\n".join(results)
    
    return f"No search snippets could be retrieved for '{query}'."


def wiki_search(topic: str) -> str:
    """Fetches a summary of a topic from Wikipedia's official REST API."""
    try:
        clean_topic = urllib.parse.quote(topic.strip().replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{clean_topic}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "JarvisAssistant/3.0 (contact@krish.ai)"}
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            data = json.loads(response.read().decode("utf-8"))
            extract = data.get("extract", "")
            title = data.get("title", topic)
            if extract:
                return f"Wikipedia Summary ({title}): {extract}"
        return f"No Wikipedia summary found for '{topic}'."
    except Exception as e:
        logger.warning("Wikipedia API lookup failed: %s", e)
        return f"Wikipedia lookup failed: {e}"


def fetch_webpage_summary(url: str, max_chars: int = 2000) -> str:
    """Fetches a webpage and extracts clean text summary."""
    try:
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=8) as response:
            html = response.read().decode("utf-8", errors="ignore")

        html = re.sub(r'<(script|style|header|footer|nav)[^>]*>.*?</\1>', '', html, flags=re.DOTALL | re.IGNORECASE)
        title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
        title = title_match.group(1).strip() if title_match else url

        text = re.sub(r'<[^>]+>', ' ', html)
        text = re.sub(r'\s+', ' ', text).strip()

        truncated_text = text[:max_chars]
        return f"Page Title: {title}\nContent:\n{truncated_text}..."
    except Exception as e:
        logger.error("Webpage fetch failed: %s", e)
        return f"Error fetching webpage {url}: {e}"


AVAILABLE_WEB_TOOLS = {
    "get_current_datetime": get_current_datetime,
    "open_url_in_browser": open_url_in_browser,
    "play_youtube_video": play_youtube_video,
    "web_search": web_search,
    "wiki_search": wiki_search,
    "fetch_webpage_summary": fetch_webpage_summary
}
